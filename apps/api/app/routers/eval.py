
import hashlib
import json
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])

ALLOWED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1)
    budget: int = Field(gt=0)


@router.post("/token")
def create_eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    diet = payload.diet.strip().lower()

    if diet not in ALLOWED_DIETS:
        raise HTTPException(
            status_code=422,
            detail="Unsupported diet",
        )

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    # Generate a unique internal email for this evaluation user.
    eval_email = f"eval-{uuid.uuid4().hex}@twiggy-genie.test"

    try:
        db.execute(
            text("""
                INSERT INTO users (
                    email,
                    password_hash,
                    city,
                    diet,
                    allergens_json,
                    budget_inr,
                    bearer_token_hash
                )
                VALUES (
                    :email,
                    :password_hash,
                    :city,
                    :diet,
                    CAST(:allergens AS JSONB),
                    :budget,
                    :token_hash
                )
            """),
            {
                "email": eval_email,
                "password_hash": secrets.token_urlsafe(32),
                "city": payload.city.strip(),
                "diet": diet,
                "allergens": json.dumps(
                    [a.strip().lower() for a in payload.allergens if a.strip()]
                ),
                "budget": payload.budget,
                "token_hash": token_hash,
            },
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {"token": token}
