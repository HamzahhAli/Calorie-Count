from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from calorieapp import food_images, usda

# Trimmed copies of real FoodData Central responses.
SEARCH_RESPONSE = {
    "foods": [
        {
            "fdcId": 171705,
            "description": "Apples, raw, with skin",
            "dataType": "SR Legacy",
            "foodNutrients": [
                {"nutrientId": 1008, "nutrientNumber": "208", "nutrientName": "Energy", "unitName": "KCAL", "value": 52},
                {"nutrientId": 1003, "nutrientNumber": "203", "nutrientName": "Protein", "unitName": "G", "value": 0.26},
                {"nutrientId": 1004, "nutrientNumber": "204", "nutrientName": "Total lipid (fat)", "unitName": "G", "value": 0.17},
                {"nutrientId": 1005, "nutrientNumber": "205", "nutrientName": "Carbohydrate, by difference", "unitName": "G", "value": 13.8},
            ],
        },
        {
            "fdcId": 2041155,
            "description": "PEANUT BUTTER",
            "dataType": "Branded",
            "brandOwner": "Acme Foods",
            "gtinUpc": "00051500255162",
            "servingSize": 32,
            "servingSizeUnit": "g",
            "householdServingFullText": "2 Tbsp",
            "foodNutrients": [
                {"nutrientNumber": "208", "unitName": "KCAL", "value": 594},
                {"nutrientNumber": "203", "unitName": "G", "value": 21.9},
                {"nutrientNumber": "204", "unitName": "G", "value": 50},
                {"nutrientNumber": "205", "unitName": "G", "value": 21.9},
            ],
        },
    ]
}

DETAIL_RESPONSE = {
    "fdcId": 171705,
    "description": "Apples, raw, with skin",
    "dataType": "SR Legacy",
    "foodNutrients": [
        {"nutrient": {"id": 1008, "number": "208", "name": "Energy", "unitName": "kcal"}, "amount": 52},
        {"nutrient": {"id": 1003, "number": "203", "name": "Protein", "unitName": "g"}, "amount": 0.26},
        {"nutrient": {"id": 1004, "number": "204", "name": "Total lipid (fat)", "unitName": "g"}, "amount": 0.17},
        {"nutrient": {"id": 1005, "number": "205", "name": "Carbohydrate", "unitName": "g"}, "amount": 13.8},
    ],
    "foodPortions": [
        {"amount": 1, "modifier": "cup, quartered or chopped", "gramWeight": 125, "measureUnit": {"name": "undetermined"}},
        {"amount": 1, "modifier": "medium (3\" dia)", "gramWeight": 182, "measureUnit": {"name": "undetermined"}},
    ],
}

FOUNDATION_DETAIL = {
    "fdcId": 1,
    "description": "Hummus, commercial",
    "dataType": "Foundation",
    "foodNutrients": [
        {"nutrient": {"number": "268", "unitName": "kJ"}, "amount": 1000},
        {"nutrient": {"number": "958", "unitName": "kcal"}, "amount": 240},
        {"nutrient": {"number": "203", "unitName": "g"}, "amount": 7.35},
        {"nutrient": {"number": "205.2", "unitName": "g"}, "amount": 14.9},
    ],
    "foodPortions": [
        {"amount": 1, "gramWeight": 15, "measureUnit": {"name": "tablespoon", "abbreviation": "tbsp"}},
        {"amount": 1, "portionDescription": "Quantity not specified", "gramWeight": 50, "measureUnit": {"name": "undetermined"}},
    ],
}


def fake_response(payload, status=200):
    response = mock.Mock(status_code=status)
    response.json.return_value = payload
    return response


@override_settings(USDA_API_KEY="test-key", USDA_API_BASE="https://fdc.example/v1")
class LookupTests(TestCase):
    def setUp(self):
        cache.clear()
        user = get_user_model().objects.create_user("sam", password="a-good-Passw0rd")
        self.client = APIClient()
        self.client.force_authenticate(user)

    @mock.patch("calorieapp.usda.requests.get")
    def test_search_scales_to_requested_grams(self, get):
        get.return_value = fake_response(SEARCH_RESPONSE)
        results = self.client.get("/api/lookup/?query=apple&qty=200&unit=g").json()

        args, kwargs = get.call_args
        self.assertEqual(args[0], "https://fdc.example/v1/foods/search")
        self.assertEqual(kwargs["params"]["api_key"], "test-key")
        self.assertEqual(kwargs["params"]["query"], "apple")

        apple = results[0]
        self.assertEqual(apple["fdc_id"], 171705)
        self.assertEqual(apple["calories"], 104)
        self.assertEqual(apple["carbs"], 27.6)
        self.assertEqual(apple["serving_qty"], 200)
        self.assertEqual(apple["serving_unit"], "g")
        self.assertEqual(apple["per_100g"]["calories"], 52)

        peanut = results[1]
        self.assertEqual(peanut["name"], "Peanut Butter")
        self.assertEqual(peanut["brand"], "Acme Foods")
        self.assertEqual(peanut["portions"], [{"label": "serving (2 Tbsp, 32 g)", "grams": 32.0}])
        self.assertEqual(peanut["gtin"], "00051500255162")
        self.assertEqual(apple["gtin"], "")

    @mock.patch("calorieapp.usda.requests.get")
    def test_search_by_serving_and_ounces(self, get):
        get.return_value = fake_response(SEARCH_RESPONSE)
        peanut = self.client.get("/api/lookup/?query=pb&qty=1&unit=serving").json()[1]
        self.assertEqual(peanut["calories"], 190.1)  # 594 kcal/100 g * 32 g
        self.assertEqual(peanut["grams"], 32)
        apple = self.client.get("/api/lookup/?query=pb&qty=1&unit=oz").json()[0]
        self.assertEqual(apple["grams"], 28.3)
        self.assertEqual(get.call_count, 1, "second search should come from the cache")

    @mock.patch("calorieapp.usda.requests.get")
    def test_detail_uses_food_portions(self, get):
        get.return_value = fake_response(DETAIL_RESPONSE)
        food = self.client.get("/api/lookup/171705/?qty=2&unit=1 cup, quartered or chopped").json()
        self.assertEqual(get.call_args[0][0], "https://fdc.example/v1/food/171705")
        self.assertEqual([p["label"] for p in food["portions"]], ["1 cup, quartered or chopped", '1 medium (3" dia)'])
        self.assertEqual(food["grams"], 250)
        self.assertEqual(food["calories"], 130)

    @mock.patch("calorieapp.usda.requests.get")
    def test_foundation_energy_and_portion_fallbacks(self, get):
        get.return_value = fake_response(FOUNDATION_DETAIL)
        food = self.client.get("/api/lookup/1/?qty=1&unit=1 tablespoon").json()
        self.assertEqual(food["per_100g"]["calories"], 240)  # prefers kcal over kJ
        self.assertEqual(food["per_100g"]["carbs"], 14.9)
        self.assertEqual(food["per_100g"]["fat"], 0)
        self.assertEqual(food["calories"], 36)
        self.assertEqual([p["label"] for p in food["portions"]], ["1 tablespoon"])

    @mock.patch("calorieapp.usda.requests.get")
    def test_bad_params(self, get):
        get.return_value = fake_response(DETAIL_RESPONSE)
        self.assertEqual(self.client.get("/api/lookup/").status_code, 400)
        self.assertEqual(self.client.get("/api/lookup/?query=a&qty=abc").status_code, 400)
        self.assertEqual(self.client.get("/api/lookup/?query=a&qty=0").status_code, 400)
        self.assertEqual(self.client.get("/api/lookup/171705/?unit=bucket").status_code, 400)

    @mock.patch("calorieapp.usda.requests.get")
    def test_upstream_errors(self, get):
        get.return_value = fake_response({}, status=429)
        self.assertEqual(self.client.get("/api/lookup/?query=a").status_code, 503)
        get.return_value = fake_response({}, status=404)
        self.assertEqual(self.client.get("/api/lookup/999/").status_code, 404)
        get.side_effect = requests.ConnectionError()
        self.assertEqual(self.client.get("/api/lookup/?query=b").status_code, 502)

    def test_kj_only_energy_is_converted(self):
        per_100g = usda._per_100g([{"nutrientNumber": "268", "value": 418.4}])
        self.assertEqual(per_100g["calories"], 100)


@override_settings(OPEN_FOOD_FACTS_BASE="https://off.example")
class LookupImageTests(TestCase):
    def setUp(self):
        cache.clear()
        user = get_user_model().objects.create_user("sam", password="a-good-Passw0rd")
        self.client = APIClient()
        self.client.force_authenticate(user)

    @mock.patch("calorieapp.food_images.requests.get")
    def test_finds_photo_and_caches_it(self, get):
        photo = "https://images.openfoodfacts.org/images/products/005/150/025/5162/front_en.3.200.jpg"
        get.return_value = fake_response({"status": 1, "product": {"image_front_small_url": photo}})
        body = self.client.get("/api/lookup/image/?gtin=00051500255162").json()
        self.assertEqual(body, {"image_url": photo})
        self.assertEqual(get.call_args[0][0], "https://off.example/api/v2/product/0051500255162")
        self.assertIn("User-Agent", get.call_args[1]["headers"])
        self.client.get("/api/lookup/image/?gtin=00051500255162")
        self.assertEqual(get.call_count, 1)

    @mock.patch("calorieapp.food_images.requests.get")
    def test_missing_product_is_null_and_cached(self, get):
        get.return_value = fake_response({"status": 0}, status=404)
        self.assertEqual(self.client.get("/api/lookup/image/?gtin=12345678").json(), {"image_url": None})
        self.client.get("/api/lookup/image/?gtin=12345678")
        self.assertEqual(get.call_count, 1)

    @mock.patch("calorieapp.food_images.requests.get")
    def test_network_errors_are_null_and_not_cached(self, get):
        get.side_effect = requests.ConnectionError()
        self.assertEqual(self.client.get("/api/lookup/image/?gtin=12345678").json(), {"image_url": None})
        self.client.get("/api/lookup/image/?gtin=12345678")
        self.assertEqual(get.call_count, 2)

    def test_rejects_bad_barcodes(self):
        self.assertEqual(self.client.get("/api/lookup/image/").status_code, 400)
        self.assertEqual(self.client.get("/api/lookup/image/?gtin=abc").status_code, 400)
        self.assertEqual(food_images.normalize_barcode("1234"), "")


class WebAppRouteTests(TestCase):
    def test_non_api_routes_serve_web_app(self):
        response = self.client.get("/history")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/nope/").status_code, 404)
