
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from packages.guardrails.validators import validate_dish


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


class CartAcknowledgementRequest(BaseModel):
    acknowledged: bool = False


def get_validated_dish(db, dish_id, restaurant_id, user):
    dish = db.execute(
        text("""
            SELECT
                id,
                restaurant_id,
                name,
                is_veg,
                is_jain,
                has_egg,
                allergens_json,
                price_inr
            FROM dishes
            WHERE id = :dish_id
              AND restaurant_id = :restaurant_id
        """),
        {
            "dish_id": dish_id,
            "restaurant_id": restaurant_id,
        },
    ).mappings().first()

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in this restaurant",
        )

    dish = dict(dish)

    valid, reason = validate_dish(
        dish,
        user.get("diet", "nonveg"),
        user.get("allergens_json", []),
    )

    if not valid:
        raise HTTPException(
            status_code=403,
            detail=reason,
        )

    return dish


@router.post("/items")
def add_cart_item(
    payload: AddCartItemRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    dish = get_validated_dish(
        db,
        payload.dish_id,
        payload.restaurant_id,
        current_user,
    )

    db.execute(
        text("""
            INSERT INTO cart_items (
                user_id,
                restaurant_id,
                dish_id,
                quantity
            )
            VALUES (
                :user_id,
                :restaurant_id,
                :dish_id,
                :quantity
            )
            ON CONFLICT (user_id, dish_id)
            DO UPDATE SET
                quantity = cart_items.quantity + EXCLUDED.quantity,
                restaurant_id = EXCLUDED.restaurant_id
        """),
        {
            "user_id": current_user["id"],
            "restaurant_id": payload.restaurant_id,
            "dish_id": payload.dish_id,
            "quantity": payload.quantity,
        },
    )

    db.commit()

    return {
        "message": "Dish added to cart successfully",
        "dish_id": payload.dish_id,
        "dish_name": dish["name"],
        "quantity_added": payload.quantity,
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
                d.is_veg,
                d.is_jain,
                d.has_egg,
                d.allergens_json,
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
    ).mappings().all()

    items = []
    excluded_items = 0

    for row in result:
        item = dict(row)

        valid, _ = validate_dish(
            item,
            current_user.get("diet", "nonveg"),
            current_user.get("allergens_json", []),
        )

        if not valid:
            excluded_items += 1
            continue

        item.pop("is_veg", None)
        item.pop("is_jain", None)
        item.pop("has_egg", None)
        item.pop("allergens_json", None)

        items.append(item)

    total = sum(
        (item["subtotal"] for item in items),
        0,
    )

    return {
        "items": items,
        "total_items": sum(
            item["quantity"] for item in items
        ),
        "total_inr": total,
        "excluded_items": excluded_items,
    }


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    cart_item = db.execute(
        text("""
            SELECT restaurant_id
            FROM cart_items
            WHERE user_id = :user_id
              AND dish_id = :dish_id
        """),
        {
            "user_id": current_user["id"],
            "dish_id": dish_id,
        },
    ).mappings().first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    get_validated_dish(
        db,
        dish_id,
        cart_item["restaurant_id"],
        current_user,
    )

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
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    db.commit()

    return {
        "message": "Cart quantity updated successfully"
    }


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
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    db.commit()

    return {
        "message": "Dish removed from cart successfully"
    }


@router.post("/acknowledge")
def acknowledge_high_value_cart(
    payload: CartAcknowledgementRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = db.execute(
        text("""
            SELECT COALESCE(SUM(d.price_inr * c.quantity), 0) AS total
            FROM cart_items c
            JOIN dishes d ON d.id = c.dish_id
            WHERE c.user_id = :user_id
        """),
        {"user_id": current_user["id"]},
    ).mappings().first()

    total = float(result["total"] or 0)

    if total > 2000 and not payload.acknowledged:
        raise HTTPException(
            status_code=400,
            detail="Please acknowledge your cart total above ₹2,000.",
        )

    return {
        "success": True,
        "acknowledged": payload.acknowledged,
        "total_inr": total,
        "message": (
            "Cart acknowledgement accepted for this demo."
            if total > 2000
            else "High-value acknowledgement not required."
        ),
    }
