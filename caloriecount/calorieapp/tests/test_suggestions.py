from unittest import mock

import requests
from django.core.cache import cache
from django.test import override_settings

from calorieapp.models import FoodEntry

from .test_api import ApiTestCase

SERVICE_ANSWER = {
    "summary": "A light dinner.",
    "suggestions": [
        {"fdc_id": 1, "name": "Lentil soup", "brand": None, "qty": 300, "unit": "g", "calories": 270,
         "protein": 18, "carbs": 40, "fat": 3, "portions": [], "reason": "Filling."}
    ],
    "total_calories": 270, "total_protein": 18, "total_carbs": 40, "total_fat": 3,
    "remaining_calories": 1500, "remaining_after": 1230, "model": "claude-opus-5-5",
}


def fake_response(status=200, body=None):
    response = mock.Mock(status_code=status)
    response.json.return_value = SERVICE_ANSWER if body is None else body
    return response


@override_settings(MODEL_SERVICE_URL="http://model", MODEL_SERVICE_KEY="secret")
class SuggestionTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.login_as()
        FoodEntry.objects.create(user=self.user, name="Oatmeal", calories=500, protein=10, carbs=80, fat=8)

    @mock.patch("calorieapp.suggestions.requests.post")
    def test_sends_day_context_and_returns_suggestions(self, post):
        post.return_value = fake_response()
        response = self.client.post("/api/suggestions/", {"preferences": "vegetarian", "meal": "dinner"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["suggestions"][0]["name"], "Lentil soup")

        url, = post.call_args.args
        self.assertEqual(url, "http://model/suggest")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["remaining_calories"], 1500)
        self.assertEqual(payload["consumed_calories"], 500)
        self.assertEqual(payload["eaten_today"], [{"name": "Oatmeal", "calories": 500}])
        self.assertEqual(payload["preferences"], "vegetarian")
        headers = post.call_args.kwargs["headers"]
        self.assertEqual(headers["X-Service-Key"], "secret")
        self.assertEqual(headers["X-User-Token"], self.user.auth_token.key)

    @mock.patch("calorieapp.suggestions.requests.post")
    def test_rejects_answer_over_remaining(self, post):
        post.return_value = fake_response(body={**SERVICE_ANSWER, "total_calories": 1600})
        response = self.client.post("/api/suggestions/", {}, format="json")
        self.assertEqual(response.status_code, 502)

    @mock.patch("calorieapp.suggestions.requests.post")
    def test_service_errors_are_passed_on(self, post):
        post.return_value = fake_response(504, {"detail": "No fit found."})
        response = self.client.post("/api/suggestions/", {}, format="json")
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["detail"], "No fit found.")

        post.side_effect = requests.ConnectionError()
        self.assertEqual(self.client.post("/api/suggestions/", {}, format="json").status_code, 502)

    @override_settings(MODEL_SERVICE_URL="")
    def test_disabled_without_service_url(self):
        self.assertEqual(self.client.post("/api/suggestions/", {}, format="json").status_code, 503)

    def test_requires_login(self):
        self.client.credentials()
        self.assertEqual(self.client.post("/api/suggestions/", {}, format="json").status_code, 401)
