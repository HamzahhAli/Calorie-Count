"""Product photos for branded foods, from Open Food Facts.

USDA FoodData Central has no images. Branded foods in it carry a barcode
(``gtinUpc``), and Open Food Facts (https://world.openfoodfacts.org, open
data) has front-of-pack photos for many of those barcodes. Generic foods such
as "Bananas, raw" have no barcode, so the web app shows a placeholder for them.
"""

from __future__ import annotations

import requests
from django.conf import settings
from django.core.cache import cache

TIMEOUT_SECONDS = 5
CACHE_SECONDS = 60 * 60 * 24 * 7
# Open Food Facts asks every API client to identify itself.
USER_AGENT = "CalorieCount/1.0 (open source calorie tracker)"


def normalize_barcode(value: str) -> str:
    digits = (value or "").strip()
    if not digits.isdigit() or not 8 <= len(digits) <= 14:
        return ""
    # USDA stores some UPC-A codes as 13-14 digits with leading zeros; Open
    # Food Facts indexes them as 12 or 13 digits.
    while len(digits) > 13 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def image_for_barcode(barcode: str) -> str | None:
    """Return a small front-of-pack photo URL, or None. Misses are cached too."""
    code = normalize_barcode(barcode)
    if not code:
        return None
    cache_key = f"off:image:{code}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached or None

    url = None
    try:
        response = requests.get(
            f"{settings.OPEN_FOOD_FACTS_BASE}/api/v2/product/{code}",
            params={"fields": "image_front_small_url,image_small_url"},
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
        if response.ok:
            product = (response.json() or {}).get("product") or {}
            url = product.get("image_front_small_url") or product.get("image_small_url") or None
    except (requests.RequestException, ValueError):
        # Don't cache network failures; a later request can try again.
        return None
    if url and not str(url).startswith("https://"):
        url = None
    cache.set(cache_key, url or "", CACHE_SECONDS)
    return url
