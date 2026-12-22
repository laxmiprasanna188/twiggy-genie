from sqlalchemy import text

from app.auth import hash_bearer_token
from app.database import SessionLocal


def get_mcp_user(ctx):
    """Authenticate an MCP request using its bearer token."""

    headers = ctx.headers or {}

    authorization = next(
        (
            value
            for key, value in headers.items()
            if key.lower() == "authorization"
        ),
        None,
    )

    if not authorization:
        raise ValueError("Bearer token required")

    scheme, _, token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not token.strip():
        raise ValueError("Invalid bearer token")

    token_hash = hash_bearer_token(token.strip())

    db = SessionLocal()

    try:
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
            raise ValueError("Invalid bearer token")

        return dict(user)

    finally:
        db.close()