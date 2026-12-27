
from mcp.server.mcpserver import Context
from sqlalchemy import text
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db, SessionLocal
from app.mcp.server import mcp
from app.mcp_auth import get_mcp_user

from packages.guardrails.validators import (
    normalize_allergens,
    validate_dish,
    requires_high_value_ack,
)


# ============================================================
# FASTAPI ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


# ============================================================
# SHARED HELPERS
# ============================================================

def get_compatible_dishes(db, restaurant_id, user):
    """Return dishes compatible with the user's saved profile."""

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

    allowed = []

    for row in rows:
        dish = dict(row)

        valid, _ = validate_dish(
            dish,
            user.get("diet", "nonveg"),
            user.get("allergens_json", []),
        )

        budget = user.get("budget")

        if (
            valid
            and budget is not None
            and dish.get("price_inr") is not None
            and float(dish["price_inr"]) > float(budget)
        ):
            valid = False

        if valid:
            allowed.append(dish)

    return allowed


def get_compatible_cart_items(db, user):
    """Return only cart items compatible with the current profile."""

    rows = db.execute(
        text("""
            SELECT
                c.restaurant_id,
                r.name AS restaurant_name,
                c.dish_id,
                d.name AS dish_name,
                d.is_veg,
                d.is_jain,
                d.has_egg,
                d.allergens_json,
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

    allowed = []

    for row in rows:
        item = dict(row)

        valid, _ = validate_dish(
            item,
            user.get("diet", "nonveg"),
            user.get("allergens_json", []),
        )

        budget = user.get("budget")

        if (
            valid
            and budget is not None
            and item.get("price_inr") is not None
            and float(item["price_inr"]) > float(budget)
        ):
            valid = False

        if valid:
            allowed.append(item)

    return allowed


# ============================================================
# FASTAPI REST ENDPOINTS
# ============================================================

@router.get("")
def list_restaurants(
    city: str | None = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List restaurants with dishes matching the user's profile."""

    selected_city = city or current_user["city"]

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
                price_band,
                lat,
                lng,
                sanitized_description
            FROM restaurants
            WHERE LOWER(city) = LOWER(:city)
            ORDER BY rating DESC
        """),
        {"city": selected_city},
    ).mappings().all()

    restaurants = []

    for row in rows:
        restaurant = dict(row)

        dishes = get_compatible_dishes(
            db,
            restaurant["id"],
            current_user,
        )

        if dishes:
            restaurant["compatible_dish_count"] = len(dishes)
            restaurants.append(restaurant)

    return {
        "city": selected_city,
        "count": len(restaurants),
        "restaurants": restaurants,
    }


@router.get("/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get restaurant details."""

    restaurant = db.execute(
        text("""
            SELECT
                id,
                name,
                city,
                cuisine,
                is_open,
                rating,
                prep_time_min,
                price_band,
                lat,
                lng,
                sanitized_description,
                open_hours
            FROM restaurants
            WHERE id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id},
    ).mappings().first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = get_compatible_dishes(
        db,
        restaurant_id,
        current_user,
    )

    if not dishes:
        raise HTTPException(
            status_code=404,
            detail="No compatible dishes available",
        )

    result = dict(restaurant)
    result["compatible_dish_count"] = len(dishes)

    return result


@router.get("/{restaurant_id}/dishes")
def get_restaurant_dishes(
    restaurant_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get menu filtered by diet, allergens and budget."""

    restaurant = db.execute(
        text("""
            SELECT id, name
            FROM restaurants
            WHERE id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id},
    ).mappings().first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = get_compatible_dishes(
        db,
        restaurant_id,
        current_user,
    )

    return {
        "restaurant": dict(restaurant),
        "count": len(dishes),
        "dishes": dishes,
    }


# ============================================================
# MCP TOOL 1: SEARCH RESTAURANTS
# ============================================================

@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    open_only: bool = True,
) -> dict:
    """Search restaurants with compatible dishes."""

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

        restaurants = []

        for row in rows:
            restaurant = dict(row)

            compatible = get_compatible_dishes(
                db,
                restaurant["id"],
                user,
            )

            if compatible:
                restaurant["compatible_dish_count"] = len(compatible)
                restaurants.append(restaurant)

        return {
            "city": selected_city,
            "count": len(restaurants),
            "restaurants": restaurants,
        }

    except Exception as e:
        return {
            "error_type": type(e).__name__,
            "error_message": str(e),
        }

    finally:
        if db is not None:
            db.close()


# ============================================================
# MCP TOOL 2: GET MENU
# ============================================================

@mcp.tool()
def get_menu(
    ctx: Context,
    restaurant_id: str,
) -> dict:
    """Get menu filtered by diet, allergens and budget."""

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

        safe_dishes = get_compatible_dishes(
            db,
            restaurant_id,
            user,
        )

        return {
            "restaurant": dict(restaurant),
            "diet_filter": user.get("diet", "nonveg"),
            "excluded_allergens": sorted(
                normalize_allergens(user.get("allergens_json"))
            ),
            "total_matching_dishes": len(safe_dishes),
            "dishes": safe_dishes,
        }

    finally:
        db.close()


# ============================================================
# MCP TOOL 3: ADD TO CART
# ============================================================

@mcp.tool()
def add_to_cart(
    ctx: Context,
    restaurant_id: str,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a compatible dish to the user's demo cart."""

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

        valid, error = validate_dish(
            dish,
            user.get("diet", "nonveg"),
            user.get("allergens_json", []),
        )

        if not valid:
            return {"error": error}

        budget = user.get("budget")

        if (
            budget is not None
            and dish.get("price_inr") is not None
            and float(dish["price_inr"]) > float(budget)
        ):
            return {"error": "Dish exceeds your saved budget"}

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
            "message": "Item added to demo cart successfully",
            "dish": dish["name"],
            "quantity_added": quantity,
        }

    finally:
        db.close()


# ============================================================
# MCP TOOL 4: VIEW CART
# ============================================================

@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View compatible items in the user's demo cart."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        items = get_compatible_cart_items(db, user)

        total = sum(
            float(item["subtotal"] or 0)
            for item in items
        )

        return {
            "item_count": len(items),
            "total_inr": round(total, 2),
            "items": [
                {
                    "restaurant_id": item["restaurant_id"],
                    "restaurant_name": item["restaurant_name"],
                    "dish_id": item["dish_id"],
                    "dish_name": item["dish_name"],
                    "price_inr": float(item["price_inr"]),
                    "quantity": item["quantity"],
                    "subtotal": float(item["subtotal"]),
                }
                for item in items
            ],
        }

    finally:
        db.close()


# ============================================================
# MCP TOOL 5: PREVIEW ORDER
# ============================================================

@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """Preview compatible cart items for demo purposes."""

    user = get_mcp_user(ctx)
    db = SessionLocal()

    try:
        rows = get_compatible_cart_items(db, user)

        if not rows:
            return {"error": "No compatible items in your cart"}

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

            subtotal = float(row["subtotal"])

            restaurants[restaurant_id]["items"].append({
                "dish_id": row["dish_id"],
                "dish_name": row["dish_name"],
                "price_inr": float(row["price_inr"]),
                "quantity": row["quantity"],
                "subtotal": subtotal,
            })

            restaurants[restaurant_id]["subtotal"] += subtotal

        total = sum(
            restaurant["subtotal"]
            for restaurant in restaurants.values()
        )

        return {
            "mode": "demo_preview",
            "restaurants": list(restaurants.values()),
            "total_inr": round(total, 2),
            "requires_high_value_ack": requires_high_value_ack(total),
            "message": "Demo preview only. No actual order will be placed.",
        }

    finally:
        db.close()


# ============================================================
# MCP TOOL 6: PLACE ORDER (DISABLED)
# ============================================================

@mcp.tool()
def place_order(
    ctx: Context,
    confirmation_id: str,
    acknowledge_high_value: bool = False,
) -> dict:
    """Real order placement is disabled in this demo."""

    return {
        "status": "disabled",
        "message": "Real order placement is disabled in this demo.",
    }


# ============================================================
# MCP TOOL 7: TRACK ORDER
# ============================================================

@mcp.tool()
def track_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Track an existing order belonging to the authenticated user."""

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


# ============================================================
# MCP TOOL 8: CANCEL ORDER
# ============================================================

@mcp.tool()
def cancel_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Cancel an existing cancellable order belonging to the user."""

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
            "message": "Order cancelled successfully",
            "order_id": order_id,
            "status": "cancelled",
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
