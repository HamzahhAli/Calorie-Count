import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from calorieapp.models import FoodEntry

User = get_user_model()
PASSWORD = "a-good-Passw0rd"


class ApiTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

    def register(self, username="sam"):
        response = self.client.post(
            "/api/auth/register/", {"username": username, "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def login_as(self, username="sam"):
        token = self.register(username)["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        return User.objects.get(username=username)


class AuthTests(ApiTestCase):
    def test_register_login_me_logout(self):
        data = self.register()
        self.assertEqual(data["user"]["username"], "sam")
        self.assertTrue(data["token"])

        login = self.client.post("/api/auth/login/", {"username": "sam", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["token"], data["token"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {data['token']}")
        me = self.client.get("/api/auth/me/").json()
        self.assertEqual(me["username"], "sam")
        self.assertEqual(me["daily_limit"], 2000)

        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_bad_login_and_duplicate_username(self):
        self.register()
        bad = self.client.post("/api/auth/login/", {"username": "sam", "password": "nope"}, format="json")
        self.assertEqual(bad.status_code, 400)
        dup = self.client.post("/api/auth/register/", {"username": "SAM", "password": PASSWORD}, format="json")
        self.assertEqual(dup.status_code, 400)

    def test_weak_password_rejected(self):
        response = self.client.post("/api/auth/register/", {"username": "x", "password": "123"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", str(response.json()).lower())

    def test_endpoints_need_auth(self):
        for path in ["/api/foods/", "/api/limit/", "/api/summary/", "/api/history/", "/api/lookup/?query=x"]:
            self.assertEqual(self.client.get(path).status_code, 401, path)


class FoodLogTests(ApiTestCase):
    def test_add_list_update_delete(self):
        self.login_as()
        created = self.client.post(
            "/api/foods/", {"name": "Banana", "calories": 105, "protein": 1.3, "carbs": 27, "fat": 0.4}, format="json"
        )
        self.assertEqual(created.status_code, 201, created.content)
        entry = created.json()
        self.assertEqual(entry["date"], timezone.localdate().isoformat())
        self.assertIsInstance(entry["calories"], float)

        listed = self.client.get("/api/foods/").json()
        self.assertEqual([e["name"] for e in listed], ["Banana"])

        patched = self.client.patch(f"/api/foods/{entry['id']}/", {"calories": 110}, format="json")
        self.assertEqual(patched.json()["calories"], 110)

        self.assertEqual(self.client.delete(f"/api/foods/{entry['id']}/").status_code, 204)
        self.assertEqual(self.client.get("/api/foods/").json(), [])

    def test_blank_macros_default_to_zero(self):
        self.login_as()
        response = self.client.post("/api/foods/", {"name": "Water"}, format="json")
        self.assertEqual(response.status_code, 201)
        summary = self.client.get("/api/summary/").json()
        self.assertEqual(summary["total_calories"], 0)
        self.assertEqual(summary["remaining"], 2000)

    def test_negative_values_rejected(self):
        self.login_as()
        response = self.client.post("/api/foods/", {"name": "x", "calories": -5}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_users_only_see_their_own_entries(self):
        other = User.objects.create_user("other", password=PASSWORD)
        theirs = FoodEntry.objects.create(user=other, name="Secret cake", calories=500)
        self.login_as()
        self.assertEqual(self.client.get("/api/foods/").json(), [])
        self.assertEqual(self.client.get(f"/api/foods/{theirs.id}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/foods/{theirs.id}/").status_code, 404)
        self.assertEqual(self.client.get("/api/summary/").json()["total_calories"], 0)

    def test_entries_are_grouped_by_day(self):
        user = self.login_as()
        FoodEntry.objects.create(user=user, name="Old", calories=300, date=datetime.date(2026, 1, 1))
        FoodEntry.objects.create(user=user, name="Today", calories=200)
        self.assertEqual([e["name"] for e in self.client.get("/api/foods/?date=2026-01-01").json()], ["Old"])
        self.assertEqual([e["name"] for e in self.client.get("/api/foods/").json()], ["Today"])
        self.assertEqual(self.client.get("/api/foods/?date=nope").status_code, 400)


class LimitSummaryHistoryTests(ApiTestCase):
    def test_limit_and_summary(self):
        user = self.login_as()
        self.assertEqual(self.client.get("/api/limit/").json(), {"daily_limit": 2000})
        self.assertEqual(self.client.put("/api/limit/", {"daily_limit": 1800}, format="json").json()["daily_limit"], 1800)
        self.assertEqual(self.client.put("/api/limit/", {"daily_limit": -1}, format="json").status_code, 400)

        FoodEntry.objects.create(user=user, name="A", calories=500, protein=30, carbs=40, fat=10)
        FoodEntry.objects.create(user=user, name="B", calories=250.5, protein=5, carbs=20, fat=12)
        summary = self.client.get("/api/summary/").json()
        self.assertEqual(summary["total_calories"], 750.5)
        self.assertEqual(summary["total_protein"], 35)
        self.assertEqual(summary["total_carbs"], 60)
        self.assertEqual(summary["total_fat"], 22)
        self.assertEqual(summary["daily_limit"], 1800)
        self.assertEqual(summary["remaining"], 1049.5)
        self.assertEqual(summary["entry_count"], 2)

    def test_history_includes_empty_days_newest_first(self):
        user = self.login_as()
        end = datetime.date(2026, 3, 10)
        FoodEntry.objects.create(user=user, name="A", calories=100, date=end)
        FoodEntry.objects.create(user=user, name="B", calories=50, date=end)
        FoodEntry.objects.create(user=user, name="C", calories=700, date=end - datetime.timedelta(days=2))
        history = self.client.get("/api/history/?days=3&end=2026-03-10").json()
        self.assertEqual([d["date"] for d in history], ["2026-03-10", "2026-03-09", "2026-03-08"])
        self.assertEqual([d["total_calories"] for d in history], [150, 0, 700])
