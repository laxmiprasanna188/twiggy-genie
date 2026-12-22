
import hashlib
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from sqlalchemy import text

security = HTTPBearer(auto_error=False)


def generate_bearer_token() -> tuple[str, str]:
    """Generate a secure token and return its SHA-256 hash."""
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return token, token_hash


def hash_bearer_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
        )

    token_hash = hash_bearer_token(credentials.credentials)

    user = db.execute(
        text("""
            SELECT id, email, city, address, diet,
                   allergens_json, budget_inr
            FROM users
            WHERE bearer_token_hash = :token_hash
        """),
        {"token_hash": token_hash},
    ).mappings().first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )

    return dict(user)
