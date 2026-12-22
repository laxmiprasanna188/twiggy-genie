
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db

router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"],
)


class AddCartItemRequest(BaseModel):
    restaurant_id: str
    dish_id: str
    quantity: int = Field(default=1, ge=1)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1)


@router.post("/items")
def add_cart_item(
    payload: AddCartItemRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    dish = db.execute(
        text("""
            SELECT id, restaurant_id
            FROM dishes
            WHERE id = :dish_id
              AND restaurant_id = :restaurant_id
        """),
        {
            "dish_id": payload.dish_id,
            "restaurant_id": payload.restaurant_id,
        },
    ).first()

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in this restaurant",
        )

    db.execute(
        text("""
            INSERT INTO cart_items (
                user_id, restaurant_id, dish_id, quantity
            )
            VALUES (
                :user_id, :restaurant_id, :dish_id, :quantity
            )
            ON CONFLICT (user_id, dish_id)
            DO UPDATE SET
                quantity = cart_items.quantity + EXCLUDED.quantity,
                restaurant_id = EXCLUDED.restaurant_id
        """),
        {
            "user_id": user_id,
            "restaurant_id": payload.restaurant_id,
            "dish_id": payload.dish_id,
            "quantity": payload.quantity,
        },
    )

    db.commit()

    return {
        "message": "Dish added to cart successfully",
        "dish_id": payload.dish_id,
    }


@router.get("")
def get_cart(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = db.execute(
        text("""
            SELECT
                c.dish_id,
                d.name AS dish_name,
                c.restaurant_id,
                r.name AS restaurant_name,
                d.price_inr,
                c.quantity,
                (d.price_inr * c.quantity) AS subtotal
            FROM cart_items c
            JOIN dishes d ON d.id = c.dish_id
            JOIN restaurants r ON r.id = c.restaurant_id
            WHERE c.user_id = :user_id
            ORDER BY r.name, d.name
        """),
        {"user_id": current_user["id"]},
    )

    items = [dict(row) for row in result.mappings().all()]
    total = sum(item["subtotal"] for item in items)

    return {
        "items": items,
        "total_items": sum(item["quantity"] for item in items),
        "total_inr": total,
    }


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = db.execute(
        text("""
            UPDATE cart_items
            SET quantity = :quantity
            WHERE user_id = :user_id
              AND dish_id = :dish_id
        """),
        {
            "quantity": payload.quantity,
            "user_id": current_user["id"],
            "dish_id": dish_id,
        },
    )

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.commit()

    return {"message": "Cart quantity updated successfully"}


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = db.execute(
        text("""
            DELETE FROM cart_items
            WHERE user_id = :user_id
              AND dish_id = :dish_id
        """),
        {
            "user_id": current_user["id"],
            "dish_id": dish_id,
        },
    )

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.commit()

    return {"message": "Dish removed from cart successfully"}
