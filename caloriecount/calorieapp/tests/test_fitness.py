import datetime
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.test import TestCase, override_settings
from django.utils import timezone

from calorieapp import activities, fitness
from calorieapp.models import DailySteps, FitnessConnection, FoodEntry, WorkoutEntry

from .test_api import ApiTestCase

OAUTH_SETTINGS = dict(
    STRAVA_CLIENT_ID="123",
    STRAVA_CLIENT_SECRET="strava-secret",
    GOOGLE_HEALTH_CLIENT_ID="google-id",
    GOOGLE_HEALTH_CLIENT_SECRET="google-secret",
    PUBLIC_BASE_URL="http://app.test",
    FITNESS_RETURN_URL="/",
)


def fake_response(status=200, payload=None):
    response = mock.Mock(status_code=status)
    response.json.return_value = payload if payload is not None else {}
    return response


class ActivityEstimateTests(TestCase):
    def test_met_formula(self):
        # Running is 9.8 MET: 9.8 x 70 kg x 0.5 h
        self.assertEqual(activities.estimate_calories("running", 30, 70), 343.0)
        self.assertEqual(activities.estimate_calories("unknown", 60, 50), 200.0)  # falls back to "other" (4 MET)

    def test_keyword_mapping(self):
        self.assertEqual(activities.from_keyword("TRAIL_RUN"), "running")
        self.assertEqual(activities.from_keyword("WEIGHTLIFTING"), "weightlifting")
        self.assertEqual(activities.from_keyword("traditionalStrengthTraining"), "weightlifting")
        self.assertEqual(activities.from_keyword("cycling"), "cycling")
        self.assertEqual(activities.from_keyword("BALLET"), "dance")
        self.assertEqual(activities.from_keyword("SOMETHING_NEW"), "other")


class WorkoutApiTests(ApiTestCase):
    def test_manual_workout_estimates_calories_and_counts_in_summary(self):
        user = self.login_as()
        self.client.patch("/api/goals/", {"fitness_goal": 600}, format="json")
        created = self.client.post(
            "/api/workouts/", {"activity": "running", "duration_minutes": 30, "distance_km": 5}, format="json"
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.json()["calories"], 343.0)  # 9.8 MET x 70 kg default x 0.5 h
        self.assertEqual(created.json()["source"], "manual")

        explicit = self.client.post(
            "/api/workouts/",
            {"activity": "weightlifting", "name": "Leg day", "duration_minutes": 45, "calories": 210},
            format="json",
        )
        self.assertEqual(explicit.json()["calories"], 210)

        FoodEntry.objects.create(user=user, name="Lunch", calories=900)
        summary = self.client.get("/api/summary/").json()
        self.assertEqual(summary["total_burned"], 553)
        self.assertEqual(summary["workout_count"], 2)
        self.assertEqual(summary["workout_minutes"], 75)
        self.assertEqual(summary["fitness_goal"], 600)
        self.assertEqual(summary["fitness_remaining"], 47)
        self.assertEqual(summary["remaining"], 1100)  # food limit is unchanged by workouts

        listed = self.client.get("/api/workouts/").json()
        self.assertEqual([w["activity"] for w in listed], ["running", "weightlifting"])

    def test_changing_duration_re_estimates(self):
        self.login_as()
        workout = self.client.post("/api/workouts/", {"activity": "walking", "duration_minutes": 60}, format="json").json()
        self.assertEqual(workout["calories"], 245.0)  # 3.5 x 70
        patched = self.client.patch(f"/api/workouts/{workout['id']}/", {"duration_minutes": 30}, format="json").json()
        self.assertEqual(patched["calories"], 122.5)
        renamed = self.client.patch(f"/api/workouts/{workout['id']}/", {"name": "Evening walk"}, format="json").json()
        self.assertEqual(renamed["calories"], 122.5)

    def test_validation_and_isolation(self):
        self.login_as()
        self.assertEqual(self.client.post("/api/workouts/", {"activity": "flying"}, format="json").status_code, 400)
        self.assertEqual(
            self.client.post("/api/workouts/", {"activity": "running", "calories": -1}, format="json").status_code, 400
        )
        other = self.login_as("other")
        theirs = WorkoutEntry.objects.create(user=other, activity="running", calories=300)
        self.login_as("third")
        self.assertEqual(self.client.get(f"/api/workouts/{theirs.id}/").status_code, 404)
        self.assertEqual(self.client.get("/api/summary/").json()["total_burned"], 0)

    def test_goals_endpoint(self):
        self.login_as()
        self.assertEqual(self.client.get("/api/goals/").json(), {"daily_limit": 2000, "fitness_goal": 500})
        self.assertEqual(self.client.patch("/api/goals/", {"fitness_goal": 350}, format="json").json()["fitness_goal"], 350)
        self.assertEqual(self.client.patch("/api/goals/", {"fitness_goal": -5}, format="json").status_code, 400)
        me = self.client.get("/api/auth/me/").json()
        self.assertEqual((me["daily_limit"], me["fitness_goal"]), (2000, 350))

    def test_history_includes_burned(self):
        user = self.login_as()
        end = datetime.date(2026, 3, 10)
        WorkoutEntry.objects.create(user=user, activity="running", calories=400, date=end)
        history = self.client.get("/api/history/?days=2&end=2026-03-10").json()
        self.assertEqual([d["total_burned"] for d in history], [400, 0])

    def test_activities_list(self):
        self.login_as()
        ids = [a["id"] for a in self.client.get("/api/activities/").json()]
        self.assertIn("running", ids)
        self.assertIn("weightlifting", ids)


class StepsTests(ApiTestCase):
    def test_manual_steps_and_highest_source_wins(self):
        user = self.login_as()
        self.assertEqual(self.client.get("/api/steps/").json()["steps"], 0)
        put = self.client.put("/api/steps/?date=2026-12-18", {"steps": 4000}, format="json")
        self.assertEqual(put.json()["steps"], 4000, put.content)
        DailySteps.objects.create(user=user, date=datetime.date(2026, 12, 18), steps=6500, source="apple_health")
        day = self.client.get("/api/steps/?date=2026-12-18").json()
        self.assertEqual(day["steps"], 6500)
        self.assertEqual(day["by_source"], {"manual": 4000, "apple_health": 6500})
        history = self.client.get("/api/history/?days=2&end=2026-12-18").json()
        self.assertEqual([d["steps"] for d in history], [6500, 0])
        self.assertEqual(self.client.put("/api/steps/", {"steps": -1}, format="json").status_code, 400)


class AppleHealthImportTests(ApiTestCase):
    def test_import_is_idempotent(self):
        self.login_as()
        payload = {
            "source": "apple_health",
            "workouts": [
                {
                    "external_id": "HK-1",
                    "activity": "running",
                    "date": "2026-12-18",
                    "started_at": "2026-12-18T07:00:00Z",
                    "duration_minutes": 30,
                    "calories": 310,
                    "distance_km": 5.1,
                },
                {"external_id": "HK-2", "activity": "traditionalStrengthTraining", "date": "2026-12-18", "duration_minutes": 60},
            ],
        }
        payload["steps"] = [{"date": "2026-12-18", "steps": 9000}]
        first = self.client.post("/api/workouts/import/", payload, format="json")
        self.assertEqual(first.json(), {"created": 2, "updated": 0, "step_days": 1}, first.content)
        payload["workouts"][0]["calories"] = 320
        payload["steps"][0]["steps"] = 9500
        second = self.client.post("/api/workouts/import/", payload, format="json")
        self.assertEqual(second.json(), {"created": 0, "updated": 2, "step_days": 1})
        self.assertEqual(self.client.get("/api/summary/?date=2026-12-18").json()["steps"], 9500)

        workouts = self.client.get("/api/workouts/?date=2026-12-18").json()
        self.assertEqual(sorted((w["activity"], w["calories"], w["source"]) for w in workouts),
                         [("running", 320, "apple_health"), ("weightlifting", 350.0, "apple_health")])

        integrations = {row["provider"]: row for row in self.client.get("/api/integrations/").json()}
        self.assertTrue(integrations["apple_health"]["connected"])
        self.assertIsNotNone(integrations["apple_health"]["last_synced_at"])

    def test_only_phone_sources_allowed(self):
        self.login_as()
        response = self.client.post("/api/workouts/import/", {"source": "strava", "workouts": []}, format="json")
        self.assertEqual(response.status_code, 400)


@override_settings(**OAUTH_SETTINGS)
class OAuthFlowTests(ApiTestCase):
    def test_list_shows_configuration(self):
        self.login_as()
        with override_settings(STRAVA_CLIENT_ID=""):
            rows = {row["provider"]: row for row in self.client.get("/api/integrations/").json()}
        self.assertFalse(rows["strava"]["configured"])
        self.assertTrue(rows["google_health"]["configured"])
        self.assertFalse(rows["google_health"]["connected"])

    def test_unconfigured_provider_gives_503(self):
        self.login_as()
        with override_settings(STRAVA_CLIENT_SECRET=""):
            self.assertEqual(self.client.post("/api/integrations/strava/connect/").status_code, 503)
        self.assertEqual(self.client.post("/api/integrations/garmin/connect/").status_code, 404)

    @mock.patch("calorieapp.fitness.requests.get")
    @mock.patch("calorieapp.fitness.requests.post")
    def test_strava_connect_callback_and_sync(self, post, get):
        user = self.login_as()
        url = self.client.post("/api/integrations/strava/connect/").json()["authorize_url"]
        query = parse_qs(urlparse(url).query)
        self.assertTrue(url.startswith("https://www.strava.com/oauth/authorize?"))
        self.assertEqual(query["redirect_uri"], ["http://app.test/api/integrations/strava/callback/"])
        self.assertEqual(query["scope"], ["read,activity:read_all"])

        expires = int((timezone.now() + datetime.timedelta(hours=6)).timestamp())
        post.return_value = fake_response(
            payload={"access_token": "at", "refresh_token": "rt", "expires_at": expires, "athlete": {"id": 99}}
        )
        run = {
            "id": 1001,
            "name": "Morning Run",
            "sport_type": "Run",
            "start_date": "2026-12-18T12:00:00Z",
            "start_date_local": "2026-12-18T07:00:00Z",
            "moving_time": 1800,
            "distance": 5000.0,
        }
        ride = {**run, "id": 1002, "name": "Ride", "sport_type": "Ride", "moving_time": 3600, "kilojoules": 600}

        def strava_get(url, params=None, headers=None, timeout=None):
            self.assertEqual(headers["Authorization"], "Bearer at")
            if url.endswith("/athlete/activities"):
                return fake_response(payload=[run, ride])
            if url.endswith("/activities/1001"):
                return fake_response(payload={**run, "calories": 412.0})
            raise AssertionError(url)

        get.side_effect = strava_get
        self.client.credentials()  # the browser arrives without our token
        callback = self.client.get(
            "/api/integrations/strava/callback/",
            {"code": "c0de", "state": query["state"][0], "scope": "read,activity:read_all"},
        )
        self.assertEqual(callback.status_code, 302)
        self.assertEqual(callback["Location"], "/?connected=strava")
        self.assertEqual(post.call_args.kwargs["data"]["code"], "c0de")

        connection = FitnessConnection.objects.get(user=user, provider="strava")
        self.assertEqual((connection.access_token, connection.external_user_id), ("at", "99"))
        workouts = WorkoutEntry.objects.filter(user=user).order_by("external_id")
        self.assertEqual(
            [(w.activity, w.calories, w.distance_km, w.date.isoformat()) for w in workouts],
            [("running", 412.0, 5.0, "2026-12-18"), ("cycling", 600.0, 5.0, "2026-12-18")],
        )

        # Syncing again doesn't duplicate and doesn't re-fetch details we already have.
        token = self.client.post("/api/auth/login/", {"username": "sam", "password": "a-good-Passw0rd"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.json()['token']}")
        get.reset_mock()
        result = self.client.post("/api/integrations/strava/sync/", {"days": 7}, format="json").json()
        self.assertEqual(result, {"created": 0, "updated": 2, "step_days": 0})
        self.assertEqual(get.call_count, 1)

        # Disconnect revokes and removes imported workouts.
        self.assertEqual(self.client.delete("/api/integrations/strava/").status_code, 204)
        self.assertEqual(post.call_args.args[0], "https://www.strava.com/oauth/deauthorize")
        self.assertFalse(WorkoutEntry.objects.filter(user=user).exists())
        self.assertFalse(FitnessConnection.objects.filter(user=user).exists())

    def test_callback_rejects_tampered_state_and_cancel(self):
        self.login_as()
        bad = self.client.get("/api/integrations/strava/callback/", {"code": "x", "state": "forged"})
        self.assertEqual(bad.status_code, 302)
        self.assertIn("fitness_error=", bad["Location"])
        self.assertFalse(FitnessConnection.objects.exists())

        cancelled = self.client.get("/api/integrations/strava/callback/", {"error": "access_denied"})
        self.assertIn("fitness_error=", cancelled["Location"])

        # A state made for one app can't be used for another.
        state = fitness.make_state(1, "strava")
        swapped = self.client.get("/api/integrations/google_health/callback/", {"code": "x", "state": state})
        self.assertIn("fitness_error=", swapped["Location"])

    @mock.patch("calorieapp.fitness.requests.post")
    def test_strava_requires_activity_scope(self, post):
        user = self.login_as()
        state = fitness.make_state(user.id, "strava")
        response = self.client.get("/api/integrations/strava/callback/", {"code": "x", "state": state, "scope": "read"})
        self.assertIn("fitness_error=", response["Location"])
        post.assert_not_called()

    @mock.patch("calorieapp.fitness.requests.get")
    @mock.patch("calorieapp.fitness.requests.post")
    def test_google_health_sync_and_token_refresh(self, post, get):
        user = self.login_as()
        FitnessConnection.objects.create(
            user=user,
            provider="google_health",
            access_token="old",
            refresh_token="refresh-me",
            expires_at=timezone.now() - datetime.timedelta(minutes=1),
        )
        today = timezone.localdate()
        steps_rollup = {
            "rollupDataPoints": [
                {"civilStartTime": {"date": {"year": today.year, "month": today.month, "day": today.day}}, "steps": {"countSum": "8421"}}
            ]
        }

        def google_post(url, data=None, json=None, headers=None, timeout=None):
            if url == "https://oauth2.googleapis.com/token":
                return fake_response(payload={"access_token": "new", "expires_in": 3600})
            self.assertTrue(url.endswith("/users/me/dataTypes/steps/dataPoints:dailyRollUp"), url)
            self.assertEqual(json["windowSizeDays"], 1)
            return fake_response(payload=steps_rollup)

        post.side_effect = google_post
        page1 = {
            "dataPoints": [
                {
                    "name": "users/me/dataTypes/exercise/dataPoints/abc",
                    "exercise": {
                        "displayName": "Weightlifting",
                        "exerciseType": "WEIGHTLIFTING",
                        "interval": {
                            "startTime": "2026-12-18T23:30:00Z",
                            "endTime": "2026-12-19T00:30:00Z",
                            "civilStartTime": {"date": {"year": 2026, "month": 12, "day": 18}},
                        },
                        "activeDuration": "3300s",
                        "metricsSummary": {"caloriesKcal": 280.4},
                    },
                }
            ],
            "nextPageToken": "p2",
        }
        page2 = {
            "dataPoints": [
                {
                    "name": "users/me/dataTypes/exercise/dataPoints/def",
                    "exercise": {
                        "displayName": "Run",
                        "exerciseType": "RUNNING",
                        "interval": {"startTime": "2026-12-17T10:00:00Z", "endTime": "2026-12-17T10:20:00Z"},
                        "metricsSummary": {"distanceMillimeters": 3_500_000},
                    },
                }
            ]
        }
        get.side_effect = [fake_response(payload=page1), fake_response(payload=page2)]

        result = self.client.post("/api/integrations/google_health/sync/", {}, format="json")
        self.assertEqual(result.json(), {"created": 2, "updated": 0, "step_days": 1}, result.content)
        self.assertEqual(post.call_args_list[0].kwargs["data"]["grant_type"], "refresh_token")
        self.assertEqual(self.client.get("/api/summary/").json()["steps"], 8421)
        self.assertEqual(get.call_args_list[0].kwargs["headers"]["Authorization"], "Bearer new")
        self.assertIn('exercise.interval.civil_start_time >= "', get.call_args_list[0].kwargs["params"]["filter"])
        self.assertEqual(get.call_args_list[1].kwargs["params"]["pageToken"], "p2")

        connection = FitnessConnection.objects.get(user=user, provider="google_health")
        self.assertEqual(connection.refresh_token, "refresh-me")  # kept when Google doesn't send a new one

        lift, run = WorkoutEntry.objects.filter(user=user).order_by("-date")
        self.assertEqual((lift.activity, lift.calories, lift.duration_minutes, lift.date.isoformat()),
                         ("weightlifting", 280.4, 55.0, "2026-12-18"))
        self.assertEqual((run.activity, run.distance_km, run.duration_minutes), ("running", 3.5, 20.0))
        self.assertEqual(run.calories, activities.estimate_calories("running", 20, 70))

    @mock.patch("calorieapp.fitness.requests.get")
    def test_rate_limit_maps_to_503(self, get):
        user = self.login_as()
        FitnessConnection.objects.create(
            user=user, provider="strava", access_token="at", expires_at=timezone.now() + datetime.timedelta(hours=1)
        )
        get.return_value = fake_response(status=429)
        response = self.client.post("/api/integrations/strava/sync/")
        self.assertEqual(response.status_code, 503)
        self.assertIn("rate limit", response.json()["detail"])

    def test_sync_needs_connection(self):
        self.login_as()
        self.assertEqual(self.client.post("/api/integrations/strava/sync/").status_code, 400)
        self.assertEqual(self.client.post("/api/integrations/apple_health/sync/").status_code, 400)
