"""Client for USDA FoodData Central (https://fdc.nal.usda.gov/api-guide).

All nutrient values FoodData Central returns in ``foodNutrients`` are per
100 g of food (for every data type, including Branded). We keep those
per-100 g numbers and scale them to whatever portion the user picks.
"""

from __future__ import annotations

from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

TIMEOUT_SECONDS = 8
CACHE_SECONDS = 60 * 60 * 24

# Nutrient numbers (``nutrientNumber`` / ``nutrient.number``) in priority order.
ENERGY_KCAL = ("208", "958", "957")  # Energy kcal, then Atwater specific/general
ENERGY_KJ = ("268",)
PROTEIN = ("203",)
FAT = ("204",)
CARBS = ("205", "205.2")  # by difference, then by summation

# Simple mass units the API accepts in addition to a food's own portions.
UNIT_GRAMS = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "oz": 28.3495,
    "ounce": 28.3495,
    "ounces": 28.3495,
    "lb": 453.592,
    "lbs": 453.592,
    "pound": 453.592,
    # Liquids: treated as ~1 g per ml (water density), good enough for logging.
    "ml": 1.0,
}


class USDAError(Exception):
    """FoodData Central could not be reached or returned an error."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


class UnknownUnit(ValueError):
    pass


@dataclass
class Food:
    fdc_id: int
    name: str
    brand: str
    data_type: str
    per_100g: dict[str, float]
    portions: list[dict]  # [{"label": str, "grams": float}]
    gtin: str = ""  # barcode (GTIN/UPC) of branded foods, used to find a product photo

    def scaled(self, qty: float, unit: str) -> dict:
        grams = self.grams_for(qty, unit)
        factor = grams / 100.0
        return {
            "fdc_id": self.fdc_id,
            "name": self.name,
            "brand": self.brand,
            "data_type": self.data_type,
            "calories": round(self.per_100g["calories"] * factor, 1),
            "protein": round(self.per_100g["protein"] * factor, 1),
            "carbs": round(self.per_100g["carbs"] * factor, 1),
            "fat": round(self.per_100g["fat"] * factor, 1),
            "serving_qty": qty,
            "serving_unit": unit,
            "grams": round(grams, 1),
            "per_100g": self.per_100g,
            "portions": self.portions,
            "gtin": self.gtin,
        }

    def grams_for(self, qty: float, unit: str) -> float:
        key = (unit or "g").strip().lower()
        if key in UNIT_GRAMS:
            return qty * UNIT_GRAMS[key]
        for portion in self.portions:
            if portion["label"].lower() == key:
                return qty * portion["grams"]
        if key == "serving":
            return qty * (self.portions[0]["grams"] if self.portions else 100.0)
        raise UnknownUnit(
            f"Unknown unit '{unit}'. Use g, oz, lb, kg, ml, serving, or one of: "
            + ", ".join(p["label"] for p in self.portions)
        )


def _get(path: str, params: dict) -> dict:
    try:
        response = requests.get(
            f"{settings.USDA_API_BASE}{path}",
            params={"api_key": settings.USDA_API_KEY, **params},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise USDAError(f"Could not reach USDA FoodData Central: {exc.__class__.__name__}") from exc
    if response.status_code == 404:
        raise USDAError("Food not found", status=404)
    if response.status_code == 429:
        raise USDAError(
            "USDA FoodData Central rate limit reached. Set USDA_API_KEY to your own free key.", status=503
        )
    if response.status_code >= 400:
        raise USDAError(f"USDA FoodData Central returned HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise USDAError("USDA FoodData Central returned invalid JSON") from exc


def _nutrient_map(food_nutrients: list[dict]) -> dict[str, float]:
    values: dict[str, float] = {}
    for entry in food_nutrients or []:
        nutrient = entry.get("nutrient") or {}
        number = str(entry.get("nutrientNumber") or nutrient.get("number") or "")
        value = entry.get("value", entry.get("amount"))
        if number and isinstance(value, (int, float)) and number not in values:
            values[number] = float(value)
    return values


def _first(values: dict[str, float], numbers: tuple[str, ...]) -> float | None:
    for number in numbers:
        if number in values:
            return values[number]
    return None


def _per_100g(food_nutrients: list[dict]) -> dict[str, float]:
    values = _nutrient_map(food_nutrients)
    calories = _first(values, ENERGY_KCAL)
    if calories is None:
        kj = _first(values, ENERGY_KJ)
        calories = kj / 4.184 if kj is not None else 0.0
    return {
        "calories": round(calories, 1),
        "protein": round(_first(values, PROTEIN) or 0.0, 2),
        "carbs": round(_first(values, CARBS) or 0.0, 2),
        "fat": round(_first(values, FAT) or 0.0, 2),
    }


def _display_name(raw: dict) -> str:
    name = (raw.get("description") or "Unnamed food").strip()
    return name.title() if name.isupper() else name


def _serving_portion(raw: dict) -> dict | None:
    """Branded foods carry a label serving size (usually in g or ml)."""
    size = raw.get("servingSize")
    unit = (raw.get("servingSizeUnit") or "").lower()
    if not isinstance(size, (int, float)) or size <= 0 or unit not in {"g", "grm", "ml", "mlt"}:
        return None
    household = (raw.get("householdServingFullText") or "").strip()
    unit_label = "g" if unit in {"g", "grm"} else "ml"
    detail = f"{household}, {size:g} {unit_label}" if household else f"{size:g} {unit_label}"
    return {"label": f"serving ({detail})", "grams": float(size)}


def _food_portions(raw: dict) -> list[dict]:
    portions: list[dict] = []
    seen: set[str] = set()

    def add(label: str, grams) -> None:
        label = " ".join(label.split())
        if label and isinstance(grams, (int, float)) and grams > 0 and label.lower() not in seen:
            seen.add(label.lower())
            portions.append({"label": label, "grams": round(float(grams), 2)})

    serving = _serving_portion(raw)
    if serving:
        add(serving["label"], serving["grams"])

    for portion in raw.get("foodPortions") or []:
        grams = portion.get("gramWeight")
        description = (portion.get("portionDescription") or "").strip()
        if description and description.lower() != "quantity not specified":
            add(description, grams)
            continue
        amount = portion.get("amount") or 1
        unit = ((portion.get("measureUnit") or {}).get("name") or "").strip()
        if unit.lower() == "undetermined":
            unit = ""
        modifier = (portion.get("modifier") or "").strip()
        if modifier.isdigit():  # SR Legacy sometimes stores a code here
            modifier = ""
        label = f"{amount:g} {unit}".strip()
        if modifier:
            label = f"{label} {modifier}"
        if label == f"{amount:g}":
            continue
        add(label, grams)
    return portions


def _to_food(raw: dict) -> Food:
    return Food(
        fdc_id=int(raw["fdcId"]),
        name=_display_name(raw),
        brand=(raw.get("brandName") or raw.get("brandOwner") or "").strip(),
        data_type=raw.get("dataType") or "",
        per_100g=_per_100g(raw.get("foodNutrients") or []),
        portions=_food_portions(raw),
        gtin=_gtin(raw),
    )


def _gtin(raw: dict) -> str:
    value = str(raw.get("gtinUpc") or "").strip()
    return value if value.isdigit() else ""


def search(query: str, page_size: int = 10) -> list[Food]:
    query = query.strip()
    cache_key = f"usda:search:{page_size}:{query.lower()}"
    data = cache.get(cache_key)
    if data is None:
        data = _get("/foods/search", {"query": query, "pageSize": page_size})
        cache.set(cache_key, data, CACHE_SECONDS)
    return [_to_food(raw) for raw in data.get("foods") or [] if raw.get("fdcId")]


def get_food(fdc_id: int) -> Food:
    cache_key = f"usda:food:{fdc_id}"
    data = cache.get(cache_key)
    if data is None:
        data = _get(f"/food/{fdc_id}", {})
        cache.set(cache_key, data, CACHE_SECONDS)
    return _to_food(data)
