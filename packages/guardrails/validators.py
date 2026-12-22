import json
from decimal import Decimal


HIGH_VALUE_THRESHOLD_INR = Decimal("2000.00")

SUPPORTED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def normalize_allergens(value):
    """Convert allergen data into a normalized lowercase set."""
    if not value:
        return set()

    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            value = [value]

    if not isinstance(value, (list, tuple, set)):
        return set()

    return {
        str(item).strip().lower()
        for item in value
        if item and str(item).strip()
    }


def dish_matches_diet(dish, diet):
    """Check whether a dish matches the user's dietary preference."""
    diet = (diet or "nonveg").lower()

    if diet not in SUPPORTED_DIETS:
        return False

    if diet == "veg":
        return dish.get("is_veg") is True

    if diet == "jain":
        return dish.get("is_jain") is True

    if diet == "eggetarian":
        return (
            dish.get("is_veg") is True
            or dish.get("has_egg") is True
        )

    return True


def validate_dish(dish, diet, user_allergens):
    """Validate dietary preference and declared allergen restrictions."""
    if not dish_matches_diet(dish, diet):
        return False, "Dish does not match your dietary preference"

    restricted = normalize_allergens(user_allergens)
    dish_allergens = normalize_allergens(dish.get("allergens_json"))

    conflicts = restricted.intersection(dish_allergens)

    if conflicts:
        return False, "Dish contains an allergen in your profile"

    return True, None


def requires_high_value_ack(total_inr):
    """Require explicit acknowledgement for orders above INR 2,000."""
    return Decimal(str(total_inr)) > HIGH_VALUE_THRESHOLD_INR
