
from datetime import datetime, timezone
import uuid

from mcp.server.mcpserver import Context
from sqlalchemy import text

from app.database import SessionLocal
from app.mcp.server import mcp
from app.mcp_auth import get_mcp_user
from packages.guardrails.validators import (
    normalize_allergens,
    validate_dish,
    requires_high_value_ack,
)


@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    open_only: bool = True,
) -> dict:
    """Search restaurants by city and cuisine."""

    db = None

    try:
        user = get_mcp_user(ctx)
        selected_city = city.strip() or user["city"]

        db = SessionLocal()

        rows = db.execute(
            text("""
                SELECT
                    id,
                    name,
                    city,
                    cuisine,
                    is_open,
                    rating,
                    prep_time_min,
                    price_band
                FROM restaurants
                WHERE LOWER(city) = LOWER(:city)
                  AND (
                      :cuisine = ''
                      OR LOWER(cuisine) LIKE LOWER(:cuisine_pattern)
                  )
                  AND (
                      :open_only = FALSE
                      OR is_open = TRUE
                  )
                ORDER BY rating DESC
                LIMIT 50
            """),
            {
                "city": selected_city,
                "cuisine": cuisine.strip(),
                "cuisine_pattern": f"%{cuisine.strip()}%",
                "open_only": open_only,
            },
        ).mappings().all()

        return {
            "city": selected_city,
            "count": len(rows),
            "restaurants": [dict(row) for row in rows],
        }

    except Exception as e:
        return {
            "error_type": type(e).__name__,
            "error_message": str(e),
        }

    finally:
        if db is not None:
            db.close()


@mcp.tool()
def get_menu(
    ctx: Context,
    restaurant_id: str,
) -> dict:
    """Get a restaurant menu filtered by the user's diet and allergens."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        restaurant = db.execute(
            text("""
                SELECT id, name, city, cuisine, is_open
                FROM restaurants
                WHERE id = :restaurant_id
            """),
            {"restaurant_id": restaurant_id},
        ).mappings().first()

        if restaurant is None:
            return {"error": "Restaurant not found"}

        rows = db.execute(
            text("""
                SELECT
                    id,
                    restaurant_id,
                    name,
                    is_veg,
                    is_jain,
                    has_egg,
                    price_inr,
                    spice_level,
                    allergens_json,
                    prep_minutes,
                    rating
                FROM dishes
                WHERE restaurant_id = :restaurant_id
                ORDER BY rating DESC
            """),
            {"restaurant_id": restaurant_id},
        ).mappings().all()

        user_allergens = normalize_allergens(
            user.get("allergens_json")
        )

        safe_dishes = []

        for row in rows:
            dish = dict(row)

            is_valid, _ = validate_dish(
                dish,
                user["diet"],
                user_allergens,
            )

            if is_valid:
                safe_dishes.append(dish)

        return {
            "restaurant": dict(restaurant),
            "diet_filter": user["diet"],
            "excluded_allergens": sorted(user_allergens),
            "total_matching_dishes": len(safe_dishes),
            "dishes": safe_dishes,
        }

    finally:
        db.close()


@mcp.tool()
def add_to_cart(
    ctx: Context,
    restaurant_id: str,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a diet-compatible dish to the user's cart."""

    user = get_mcp_user(ctx)

    if quantity < 1:
        return {"error": "Quantity must be at least 1"}

    db = SessionLocal()

    try:
        dish = db.execute(
            text("""
                SELECT
                    id,
                    restaurant_id,
                    name,
                    is_veg,
                    is_jain,
                    has_egg,
                    price_inr,
                    allergens_json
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
            return {"error": "Dish not found in this restaurant"}

        dish = dict(dish)

        user_allergens = normalize_allergens(
            user.get("allergens_json")
        )

        is_valid, error = validate_dish(
            dish,
            user["diet"],
            user_allergens,
        )

        if not is_valid:
            return {"error": error}

        db.execute(
            text("""
                INSERT INTO cart_items
                    (user_id, restaurant_id, dish_id, quantity)
                VALUES
                    (:user_id, :restaurant_id, :dish_id, :quantity)
                ON CONFLICT (user_id, dish_id)
                DO UPDATE SET
                    quantity = cart_items.quantity + EXCLUDED.quantity
            """),
            {
                "user_id": user["id"],
                "restaurant_id": restaurant_id,
                "dish_id": dish_id,
                "quantity": quantity,
            },
        )

        db.commit()

        return {
            "message": "Item added to cart successfully",
            "dish": dish["name"],
            "quantity_added": quantity,
        }

    finally:
        db.close()


@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View the authenticated user's cart."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        rows = db.execute(
            text("""
                SELECT
                    c.restaurant_id,
                    r.name AS restaurant_name,
                    c.dish_id,
                    d.name AS dish_name,
                    d.price_inr,
                    c.quantity,
                    (d.price_inr * c.quantity) AS subtotal
                FROM cart_items c
                JOIN restaurants r ON r.id = c.restaurant_id
                JOIN dishes d ON d.id = c.dish_id
                WHERE c.user_id = :user_id
                ORDER BY r.name, d.name
            """),
            {"user_id": user["id"]},
        ).mappings().all()

        items = [dict(row) for row in rows]

        total = sum(
            (row["subtotal"] for row in rows),
            0,
        )

        return {
            "item_count": len(items),
            "total_inr": float(total),
            "items": items,
        }

    finally:
        db.close()


@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """Preview the user's order and create a confirmation."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        rows = db.execute(
            text("""
                SELECT
                    c.restaurant_id,
                    r.name AS restaurant_name,
                    c.dish_id,
                    d.name AS dish_name,
                    d.price_inr,
                    c.quantity,
                    (d.price_inr * c.quantity) AS subtotal
                FROM cart_items c
                JOIN restaurants r ON r.id = c.restaurant_id
                JOIN dishes d ON d.id = c.dish_id
                WHERE c.user_id = :user_id
                ORDER BY r.name, d.name
            """),
            {"user_id": user["id"]},
        ).mappings().all()

        if not rows:
            return {"error": "Your cart is empty"}

        restaurants = {}

        for row in rows:
            restaurant_id = row["restaurant_id"]

            if restaurant_id not in restaurants:
                restaurants[restaurant_id] = {
                    "restaurant_id": restaurant_id,
                    "restaurant_name": row["restaurant_name"],
                    "items": [],
                    "subtotal": 0,
                }

            subtotal = row["subtotal"]

            restaurants[restaurant_id]["items"].append({
                "dish_id": row["dish_id"],
                "dish_name": row["dish_name"],
                "price_inr": float(row["price_inr"]),
                "quantity": row["quantity"],
                "subtotal": float(subtotal),
            })

            restaurants[restaurant_id]["subtotal"] += float(subtotal)

        total = sum(
            restaurant["subtotal"]
            for restaurant in restaurants.values()
        )

        # Create a confirmation record for this user's cart.
        from app.routers.orders import create_order_confirmation

        confirmation = create_order_confirmation(
            current_user=user,
            db=db,
        )

        return {
            "user_id": user["id"],
            "restaurants": list(restaurants.values()),
            "total_inr": round(total, 2),
            "confirmation_id": str(confirmation["confirmation_id"]),
            "expires_at": str(confirmation["expires_at"]),
            "requires_high_value_ack": requires_high_value_ack(total),
            "message": (
                "Explicit confirmation required because total exceeds Rs. 2,000"
                if requires_high_value_ack(total)
                else "Review your order and confirm before placing it"
            ),
        }

    finally:
        db.close()


@mcp.tool()
def place_order(
    ctx: Context,
    confirmation_id: str,
    acknowledge_high_value: bool = False,
) -> dict:
    """Place a simulated order using a valid order confirmation."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        confirmation = db.execute(
            text("""
                SELECT
                    id,
                    total_inr,
                    requires_high_value_ack,
                    expires_at,
                    used_at
                FROM order_confirmations
                WHERE id = :confirmation_id
                  AND user_id = :user_id
            """),
            {
                "confirmation_id": confirmation_id,
                "user_id": user["id"],
            },
        ).mappings().first()

        if confirmation is None:
            return {"error": "Invalid confirmation ID"}

        if confirmation["used_at"] is not None:
            return {"error": "This confirmation has already been used"}

        expires_at = confirmation["expires_at"]

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= datetime.now(timezone.utc):
            return {"error": "Confirmation has expired"}

        if (
            confirmation["requires_high_value_ack"]
            and not acknowledge_high_value
        ):
            return {
                "error": (
                    "Explicit acknowledgement is required "
                    "for orders above Rs. 2,000"
                )
            }

        from app.routers.orders import (
            confirm_order,
            ConfirmOrderRequest,
        )

        result = confirm_order(
            confirmation_id=uuid.UUID(confirmation_id),
            payload=ConfirmOrderRequest(
                acknowledge_high_value=acknowledge_high_value
            ),
            current_user=user,
            db=db,
        )

        return {
            "message": "Simulated order placed successfully",
            "result": result,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


@mcp.tool()
def track_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Track an order belonging to the authenticated user."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        order = db.execute(
            text("""
                SELECT
                    id,
                    restaurant_id,
                    status,
                    total_inr,
                    items_json,
                    created_at
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
            """),
            {
                "order_id": order_id,
                "user_id": user["id"],
            },
        ).mappings().first()

        if order is None:
            return {"error": "Order not found"}

        return {
            "order": dict(order),
            "message": "Order status retrieved successfully",
        }

    finally:
        db.close()


@mcp.tool()
def cancel_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Cancel an order belonging to the authenticated user."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        order = db.execute(
            text("""
                SELECT id, status
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
                FOR UPDATE
            """),
            {
                "order_id": order_id,
                "user_id": user["id"],
            },
        ).mappings().first()

        if order is None:
            return {"error": "Order not found"}

        if order["status"].lower() in ("cancelled", "delivered"):
            return {
                "error": (
                    "Order cannot be cancelled because its status is "
                    f"{order['status']}"
                )
            }

        db.execute(
            text("""
                UPDATE orders
                SET status = 'cancelled'
                WHERE id = :order_id
                  AND user_id = :user_id
            """),
            {
                "order_id": order_id,
                "user_id": user["id"],
            },
        )

        db.commit()

        return {
            "message": "Simulated order cancelled successfully",
            "order_id": order_id,
            "status": "cancelled",
        }

    finally:
        db.close()
