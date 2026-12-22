
import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db

router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
)

HIGH_VALUE_LIMIT = 2000
CONFIRMATION_MINUTES = 10


class ConfirmOrderRequest(BaseModel):
    acknowledge_high_value: bool = False


@router.post("/confirmations")
def create_order_confirmation(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    rows = db.execute(
        text("""
            SELECT
                c.dish_id,
                c.restaurant_id,
                r.name AS restaurant_name,
                d.name AS dish_name,
                d.price_inr,
                c.quantity,
                d.price_inr * c.quantity AS subtotal
            FROM cart_items c
            JOIN dishes d ON d.id = c.dish_id
            JOIN restaurants r ON r.id = c.restaurant_id
            WHERE c.user_id = :user_id
            ORDER BY r.name, d.name
        """),
        {"user_id": user_id},
    ).mappings().all()

    if not rows:
        raise HTTPException(status_code=400, detail="Cart is empty")

    items = [dict(row) for row in rows]
    total = sum(item["subtotal"] for item in items)

    confirmation_id = str(uuid.uuid4())
    requires_ack = total > HIGH_VALUE_LIMIT
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=CONFIRMATION_MINUTES
    )

    db.execute(
        text("""
            INSERT INTO order_confirmations (
                id,
                user_id,
                cart_snapshot_json,
                total_inr,
                requires_high_value_ack,
                expires_at
            )
            VALUES (
                :id,
                :user_id,
                CAST(:snapshot AS JSONB),
                :total,
                :requires_ack,
                :expires_at
            )
        """),
        {
            "id": confirmation_id,
            "user_id": user_id,
            "snapshot": json.dumps(items, default=str),
            "total": total,
            "requires_ack": requires_ack,
            "expires_at": expires_at,
        },
    )

    db.commit()

    return {
        "confirmation_id": confirmation_id,
        "items": items,
        "total_inr": total,
        "requires_high_value_ack": requires_ack,
        "expires_at": expires_at.isoformat(),
        "message": "Review your order before confirming",
    }


@router.post("/confirmations/{confirmation_id}/confirm")
def confirm_order(
    confirmation_id: uuid.UUID,
    payload: ConfirmOrderRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    try:
        confirmation = db.execute(
            text("""
                SELECT id, cart_snapshot_json, total_inr,
                       requires_high_value_ack, expires_at, used_at
                FROM order_confirmations
                WHERE id = :confirmation_id
                  AND user_id = :user_id
                FOR UPDATE
            """),
            {
                "confirmation_id": str(confirmation_id),
                "user_id": user_id,
            },
        ).mappings().first()

        if confirmation is None:
            raise HTTPException(
                status_code=404,
                detail="Confirmation not found",
            )

        if confirmation["used_at"] is not None:
            raise HTTPException(
                status_code=409,
                detail="Confirmation has already been used",
            )

        now = datetime.now(timezone.utc)
        expires_at = confirmation["expires_at"]

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= now:
            raise HTTPException(
                status_code=410,
                detail="Confirmation has expired. Create a new confirmation.",
            )

        if (
            confirmation["requires_high_value_ack"]
            and not payload.acknowledge_high_value
        ):
            raise HTTPException(
                status_code=400,
                detail="Explicit acknowledgement is required for orders above ₹2,000",
            )

        snapshot = confirmation["cart_snapshot_json"]

        if isinstance(snapshot, str):
            snapshot = json.loads(snapshot)

        grouped = {}

        for item in snapshot:
            restaurant_id = item["restaurant_id"]
            grouped.setdefault(restaurant_id, []).append(item)

        order_ids = []

        for restaurant_id, restaurant_items in grouped.items():
            result = db.execute(
                text("""
                    INSERT INTO orders (
                        user_id,
                        restaurant_id,
                        status,
                        total_inr,
                        items_json
                    )
                    VALUES (
                        :user_id,
                        :restaurant_id,
                        'confirmed',
                        :total,
                        CAST(:items AS JSONB)
                    )
                    RETURNING id
                """),
                {
                    "user_id": user_id,
                    "restaurant_id": restaurant_id,
                    "total": sum(
    (Decimal(str(item["subtotal"])) for item in restaurant_items),
    Decimal("0.00")
),
                    "items": json.dumps(restaurant_items, default=str),
                },
            )

            order_ids.append(result.scalar_one())

        db.execute(
            text("""
                UPDATE order_confirmations
                SET used_at = :used_at
                WHERE id = :confirmation_id
            """),
            {
                "used_at": now,
                "confirmation_id": str(confirmation_id),
            },
        )

        db.execute(
            text("DELETE FROM cart_items WHERE user_id = :user_id"),
            {"user_id": user_id},
        )

        db.commit()

        return {
            "message": "Order confirmed successfully",
            "order_ids": order_ids,
            "total_inr": confirmation["total_inr"],
        }

    except Exception:
        db.rollback()
        raise

@router.get("")
def get_my_orders(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    rows = db.execute(
        text("""
            SELECT
                id,
                restaurant_id,
                status,
                total_inr,
                items_json,
                created_at
            FROM orders
            WHERE user_id = :user_id
            ORDER BY created_at DESC
        """),
        {"user_id": current_user["id"]},
    ).mappings().all()

    return {
        "orders": [
            {
                "order_id": row["id"],
                "restaurant_id": row["restaurant_id"],
                "status": row["status"],
                "total_inr": row["total_inr"],
                "items": row["items_json"],
                "created_at": row["created_at"].isoformat()
                if row["created_at"] else None,
            }
            for row in rows
        ],
        "count": len(rows),
    }
