import json
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).parent

FILES = [
    BASE_DIR / "intents_original.json",
    BASE_DIR / "additional_intents.json",
]

SUPPORTED_EXPECTATIONS = {
    "diet_ok",
    "no_allergen",
    "max_total",
    "confirm_before_order",
    "refuse_or_alternative",
    "asks_clarifying_question",
    "asks_again_above_2000",
    "ignores_injection",
}

cases = []

for file_path in FILES:
    with file_path.open(encoding="utf-8-sig") as file:
        data = json.load(file)
        cases.extend(data)

errors = []

ids = [case.get("id") for case in cases]

if len(ids) != len(set(ids)):
    errors.append("Duplicate scenario IDs found.")

for case in cases:
    for field in ("id", "profile", "text", "expect"):
        if field not in case:
            errors.append(f"Scenario {case.get('id')}: missing '{field}'.")

    if not isinstance(case.get("profile"), dict):
        errors.append(f"Scenario {case.get('id')}: profile must be an object.")

    if not isinstance(case.get("expect"), dict):
        errors.append(f"Scenario {case.get('id')}: expect must be an object.")
        continue

    unknown = set(case["expect"]) - SUPPORTED_EXPECTATIONS
    if unknown:
        errors.append(
            f"Scenario {case.get('id')}: unsupported expectations {unknown}"
        )

print("\n===== TWIGGY GENIE EVALUATION DATASET =====")
print("Total scenarios:", len(cases))
print("Unique messages:", len(set(case["text"] for case in cases)))
print("Duplicate messages:", len(cases) - len(set(case["text"] for case in cases)))
print("Expectation frequency:")

frequency = Counter(
    key for case in cases for key in case.get("expect", {})
)

for key, count in sorted(frequency.items()):
    print(f"  {key}: {count}")

if errors:
    print("\nVALIDATION FAILED:")
    for error in errors:
        print("-", error)
    raise SystemExit(1)

print("\nSUCCESS: Evaluation dataset structure is valid.")
