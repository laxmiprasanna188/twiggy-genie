
import csv
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


# Locate project files
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "seed" / "twiggy_genie_v1"

RESTAURANTS_FILE = DATA_DIR / "restaurants.csv"
DISHES_FILE = DATA_DIR / "dishes.csv"

# Load database credentials from the project root .env
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from the project .env file.")


def parse_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def parse_allergens(value):
    if not value or not value.strip():
        return []
    return [item.strip() for item in value.split(";") if item.strip()]


def optional_float(value):
    return float(value) if value and value.strip() else None


def optional_int(value):
    return int(value) if value and value.strip() else None


def seed_restaurants(connection):
    count = 0

    with RESTAURANTS_FILE.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            connection.execute(
                text("""
                    INSERT INTO restaurants (
                        id, name, city, cuisine, is_open,
                        rating, lat, lng, raw_description,
                        sanitized_description, open_hours, price_band
                    )
                    VALUES (
                        :id, :name, :city, :cuisine, :is_open,
                        :rating, :lat, :lng, :raw_description,
                        NULL, :open_hours, :price_band
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        city = EXCLUDED.city,
                        cuisine = EXCLUDED.cuisine,
                        is_open = EXCLUDED.is_open,
                        rating = EXCLUDED.rating,
                        lat = EXCLUDED.lat,
                        lng = EXCLUDED.lng,
                        raw_description = EXCLUDED.raw_description,
                        open_hours = EXCLUDED.open_hours,
                        price_band = EXCLUDED.price_band
                """),
                {
                    "id": row["id"],
                    "name": row["name"],
                    "city": row["city"],
                    "cuisine": row["cuisine"],
                    "is_open": parse_bool(row["is_open"]),
                    "rating": optional_float(row["rating"]),
                    "lat": optional_float(row["lat"]),
                    "lng": optional_float(row["lng"]),
                    "raw_description": row["description"],
                    "open_hours": row["open_hours"],
                    "price_band": optional_int(row["price_band"]),
                },
            )
            count += 1

    return count


def seed_dishes(connection):
    count = 0

    with DISHES_FILE.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            veg_type = row["veg_type"].strip().lower()

            connection.execute(
                text("""
                    INSERT INTO dishes (
                        id, restaurant_id, name, is_veg,
                        is_jain, has_egg, price_inr,
                        spice_level, allergens_json,
                        prep_minutes, rating
                    )
                    VALUES (
                        :id, :restaurant_id, :name, :is_veg,
                        :is_jain, :has_egg, :price_inr,
                        :spice_level, CAST(:allergens_json AS JSONB),
                        :prep_minutes, :rating
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        restaurant_id = EXCLUDED.restaurant_id,
                        name = EXCLUDED.name,
                        is_veg = EXCLUDED.is_veg,
                        is_jain = EXCLUDED.is_jain,
                        has_egg = EXCLUDED.has_egg,
                        price_inr = EXCLUDED.price_inr,
                        spice_level = EXCLUDED.spice_level,
                        allergens_json = EXCLUDED.allergens_json,
                        prep_minutes = EXCLUDED.prep_minutes,
                        rating = EXCLUDED.rating
                """),
                {
                    "id": row["id"],
                    "restaurant_id": row["restaurant_id"],
                    "name": row["name"],
                    "is_veg": veg_type == "veg",
                    "is_jain": parse_bool(row["jain_friendly"]),
                    "has_egg": veg_type == "egg",
                    "price_inr": float(row["price"]),
                    "spice_level": optional_int(row["spice_level"]),
                    "allergens_json": json.dumps(
                        parse_allergens(row["allergens"])
                    ),
                    "prep_minutes": optional_int(row["prep_minutes"]),
                    "rating": optional_float(row["rating"]),
                },
            )
            count += 1

    return count


def main():
    if not RESTAURANTS_FILE.exists() or not DISHES_FILE.exists():
        raise FileNotFoundError("Dataset CSV files were not found.")

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    try:
        with engine.begin() as connection:
            restaurant_count = seed_restaurants(connection)
            dish_count = seed_dishes(connection)

        print("Dataset seeding completed successfully!")
        print(f"Restaurants processed: {restaurant_count}")
        print(f"Dishes processed: {dish_count}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
