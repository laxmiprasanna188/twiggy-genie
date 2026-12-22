
import hashlib
import json
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import generate_bearer_token
from app.database import get_db

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    city: str = Field(min_length=1)
    diet: str
    allergens: list[str] = Field(default_factory=list)
    budget: int = Field(gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    diet = payload.diet.strip().lower()
    allowed_diets = {"veg", "jain", "eggetarian", "nonveg"}

    if diet not in allowed_diets:
        raise HTTPException(status_code=422, detail="Unsupported diet")

    email = str(payload.email).strip().lower()

    existing = db.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": email},
    ).first()

    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    token, token_hash = generate_bearer_token()

    try:
        result = db.execute(
            text("""
                INSERT INTO users (
                    email, password_hash, city, diet,
                    allergens_json, budget_inr, bearer_token_hash
                )
                VALUES (
                    :email, :password_hash, :city, :diet,
                    CAST(:allergens AS JSONB), :budget, :token_hash
                )
                RETURNING id
            """),
            {
                "email": email,
                "password_hash": password_hash.hash(payload.password),
                "city": payload.city.strip(),
                "diet": diet,
                "allergens": json.dumps([
                    item.strip().lower()
                    for item in payload.allergens if item.strip()
                ]),
                "budget": payload.budget,
                "token_hash": token_hash,
            },
        )

        user_id = result.scalar_one()
        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Signup successful",
        "user_id": user_id,
        "token": token,
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()

    user = db.execute(
        text("""
            SELECT id, password_hash
            FROM users
            WHERE email = :email
        """),
        {"email": email},
    ).mappings().first()

    if user is None or not password_hash.verify(
        payload.password, user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    token, token_hash = generate_bearer_token()

    db.execute(
        text("""
            UPDATE users
            SET bearer_token_hash = :token_hash
            WHERE id = :user_id
        """),
        {"token_hash": token_hash, "user_id": user["id"]},
    )
    db.commit()

    return {
        "message": "Login successful",
        "token": token,
    }
