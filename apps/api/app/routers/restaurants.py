
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


@router.get("")
def list_restaurants(
    city: str | None = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    selected_city = city or current_user["city"]

    result = db.execute(
        text("""
            SELECT id, name, city, cuisine, is_open,
                   rating, prep_time_min, price_band
            FROM restaurants
            WHERE LOWER(city) = LOWER(:city)
            ORDER BY rating DESC
        """),
        {"city": selected_city},
    )

    return {
        "city": selected_city,
        "restaurants": [dict(row) for row in result.mappings().all()],
    }


@router.get("/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    restaurant = db.execute(
        text("""
            SELECT id, name, city, cuisine, is_open,
                   rating, prep_time_min, raw_description,
                   sanitized_description, open_hours, price_band
            FROM restaurants
            WHERE id = :restaurant_id
        """),
        {"restaurant_id": restaurant_id},
    ).mappings().first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    return dict(restaurant)


@router.get("/{restaurant_id}/dishes")
def get_restaurant_dishes(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    restaurant = db.execute(
        text("SELECT id FROM restaurants WHERE id = :restaurant_id"),
        {"restaurant_id": restaurant_id},
    ).first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    dishes = db.execute(
        text("""
            SELECT id, restaurant_id, name, is_veg, is_jain,
                   has_egg, price_inr, spice_level, allergens_json,
                   prep_minutes, rating
            FROM dishes
            WHERE restaurant_id = :restaurant_id
            ORDER BY rating DESC
        """),
        {"restaurant_id": restaurant_id},
    ).mappings().all()

    return {
        "restaurant_id": restaurant_id,
        "dishes": [dict(row) for row in dishes],
    }
