import datetime
from unittest import mock

from django.test import SimpleTestCase
from django.utils import timezone

from calorieapp import energy
from calorieapp.models import DailyLog, DailySteps, FoodEntry, Profile, WorkoutEntry

from .test_api import ApiTestCase


class FormulaTests(SimpleTestCase):
    def test_mifflin_st_jeor(self):
        # 80 kg, 180 cm, 30 years: 800 + 1125 - 150 = 1775, then +5 / -161.
        self.assertEqual(energy.bmr(80, 180, 30, "male"), 1780)
        self.assertEqual(energy.bmr(80, 180, 30, "female"), 1614)
        self.assertEqual(energy.bmr(80, 180, 30, ""), 1697)

    def test_age_counts_birthday(self):
        born = datetime.date(1996, 6, 15)
        self.assertEqual(energy.age_on(born, datetime.date(2026, 6, 14)), 29)
        self.assertEqual(energy.age_on(born, datetime.date(2026, 6, 15)), 30)

    def test_steps_to_calories(self):
        # 10,000 steps at 70 kg is about 270 kcal above resting.
        self.assertAlmostEqual(energy.steps_to_calories(10_000, 70), 269.2, places=1)
        self.assertEqual(energy.steps_to_calories(0, 70), 0)
        self.assertEqual(energy.steps_to_calories(1300), energy.steps_to_calories(1300, 70))

    def test_balance_label(self):
        self.assertEqual(energy.balance_label(-500), "deficit")
        self.assertEqual(energy.balance_label(50), "maintenance")
        self.assertEqual(energy.balance_label(300), "surplus")
        self.assertIsNone(energy.balance_label(None))

    def test_day_energy_adds_workouts_and_steps(self):
        profile = Profile(
            weight_kg=80, height_cm=180, birth_date=datetime.date(1996, 1, 1), sex="male", activity_level="sedentary"
        )
        day = datetime.date(2026, 12, 18)
        exercise = {"workout_calories": 300.0, "steps": 8000, "step_calories": 200.0}
        result = energy.day_energy(profile, day, 2000, exercise)
        self.assertEqual(result["bmr"], 1780)
        self.assertEqual(result["baseline_burn"], 2136)
        self.assertEqual(result["total_burn"], 2636)
        self.assertEqual(result["net_calories"], -636)
        self.assertEqual(result["balance"], "deficit")


class ProfileApiTests(ApiTestCase):
    def test_new_profile_is_incomplete(self):
        self.login_as()
        data = self.client.get("/api/profile/").json()
        self.assertEqual(data["daily_limit"], 2000)
        self.assertEqual(data["activity_level"], "sedentary")
        self.assertIsNone(data["bmr"])
        self.assertEqual(data["missing"], ["weight_kg", "height_cm", "birth_date"])

    def test_patch_body_stats(self):
        self.login_as()
        birth = timezone.localdate().replace(year=timezone.localdate().year - 30) - datetime.timedelta(days=1)
        response = self.client.patch(
            "/api/profile/",
            {"weight_kg": 80, "height_cm": 180, "birth_date": birth.isoformat(), "sex": "male", "activity_level": "light"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["age"], 30)
        self.assertEqual(data["bmr"], 1780)
        self.assertEqual(data["maintenance_calories"], round(1780 * 1.375))
        self.assertEqual(data["bmi"], 24.7)
        self.assertEqual(data["missing"], [])

    def test_rejects_bad_values(self):
        self.login_as()
        for body in ({"weight_kg": 5}, {"height_cm": 400}, {"sex": "robot"}, {"activity_level": "couch"}, {"birth_date": "2024-01-01"}):
            self.assertEqual(self.client.patch("/api/profile/", body, format="json").status_code, 400, body)

    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        self.assertEqual(self.client.get("/api/energy/").status_code, 401)


class EnergyApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login_as()
        profile = self.user.profile
        profile.weight_kg = 80
        profile.height_cm = 180
        profile.birth_date = datetime.date(1990, 1, 1)
        profile.sex = "male"
        profile.save()
        self.day = datetime.date(2026, 12, 18)  # age 36: BMR 1750, sedentary burn 2100

    def test_incomplete_profile_gives_food_only(self):
        self.user.profile.height_cm = None
        self.user.profile.save()
        FoodEntry.objects.create(user=self.user, date=self.day, name="Toast", calories=300)
        data = self.client.get("/api/energy/?date=2026-12-18").json()
        self.assertFalse(data["profile_complete"])
        self.assertEqual(data["missing"], ["height_cm"])
        self.assertEqual(data["food_calories"], 300)
        self.assertIsNone(data["net_calories"])
        self.assertIsNone(data["balance"])

    def test_deficit_and_surplus(self):
        FoodEntry.objects.create(user=self.user, date=self.day, name="Lunch", calories=1500)
        data = self.client.get("/api/energy/?date=2026-12-18").json()
        self.assertEqual(data["bmr"], 1750)
        self.assertEqual(data["baseline_burn"], 2100)
        self.assertEqual(data["workout_calories"], 0)
        self.assertEqual(data["steps"], 0)
        self.assertEqual(data["net_calories"], -600)
        self.assertEqual(data["balance"], "deficit")

        FoodEntry.objects.create(user=self.user, date=self.day, name="Pizza", calories=1200)
        data = self.client.get("/api/energy/?date=2026-12-18").json()
        self.assertEqual(data["net_calories"], 600)
        self.assertEqual(data["balance"], "surplus")

    def test_exercise_is_subtracted(self):
        FoodEntry.objects.create(user=self.user, date=self.day, name="Lunch", calories=2100)
        fake = {"workout_calories": 400.0, "steps": 9000, "step_calories": 150.0}
        with mock.patch("calorieapp.energy.exercise_burn", return_value=fake):
            data = self.client.get("/api/energy/?date=2026-12-18").json()
        self.assertEqual(data["total_burn"], 2650)
        self.assertEqual(data["net_calories"], -550)
        self.assertEqual(data["steps"], 9000)

    def test_exercise_burn_is_zero_without_fitness_data(self):
        self.assertEqual(
            energy.exercise_burn(self.user, self.day, 80),
            {"workout_calories": 0.0, "steps": 0, "step_calories": 0.0},
        )

    def test_history_skips_unlogged_days(self):
        FoodEntry.objects.create(user=self.user, date=self.day, name="A", calories=1600)
        FoodEntry.objects.create(user=self.user, date=self.day - datetime.timedelta(days=2), name="B", calories=1800)
        data = self.client.get("/api/energy/history/?days=7&end=2026-12-18").json()
        self.assertEqual(len(data["days"]), 7)
        self.assertEqual(data["days"][0]["date"], "2026-12-18")
        self.assertEqual(data["logged_days"], 2)
        self.assertEqual(data["total_net_calories"], -800)
        self.assertEqual(data["average_net_calories"], -400)
        self.assertEqual(data["balance"], "deficit")
        self.assertEqual(data["estimated_weight_change_kg"], round(-800 / 7700, 2))
        self.assertFalse(data["days"][1]["logged"])

    def test_history_with_nothing_logged(self):
        data = self.client.get("/api/energy/history/?days=3&end=2026-12-18").json()
        self.assertEqual(data["logged_days"], 0)
        self.assertIsNone(data["average_net_calories"])
        self.assertIsNone(data["estimated_weight_change_kg"])


class DailyLogTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.login_as()
        profile = self.user.profile
        profile.weight_kg = 80
        profile.height_cm = 180
        profile.birth_date = datetime.date(1990, 1, 1)
        profile.sex = "male"
        profile.save()
        self.day = datetime.date(2026, 12, 18)

    def test_food_links_to_its_day_and_totals_update(self):
        first = FoodEntry.objects.create(user=self.user, date=self.day, name="Oats", calories=400)
        FoodEntry.objects.create(user=self.user, date=self.day, name="Rice", calories=600)
        log = DailyLog.objects.get(user=self.user, date=self.day)
        self.assertEqual(first.day, log)
        self.assertEqual(set(log.food_entries.values_list("name", flat=True)), {"Oats", "Rice"})
        self.assertEqual(list(self.user.daily_logs.all()), [log])
        self.assertEqual(log.food_calories, 1000)
        self.assertEqual(log.bmr, 1750)
        self.assertEqual(log.net_calories, -1100)
        self.assertEqual(log.balance, "deficit")
        self.assertEqual(log.weight_kg, 80)

    def test_edit_move_and_delete_through_api(self):
        created = self.client.post(
            "/api/foods/", {"name": "Burger", "calories": 900, "date": "2026-12-18"}, format="json"
        ).json()
        self.assertEqual(DailyLog.objects.get(date=self.day).food_calories, 900)

        self.client.patch(f"/api/foods/{created['id']}/", {"date": "2026-12-17"}, format="json")
        self.assertEqual(DailyLog.objects.get(date=self.day).food_calories, 0)
        self.assertEqual(DailyLog.objects.get(date=datetime.date(2026, 12, 17)).food_calories, 900)

        self.client.delete(f"/api/foods/{created['id']}/")
        self.assertEqual(DailyLog.objects.get(date=datetime.date(2026, 12, 17)).food_calories, 0)

    def test_profile_change_refreshes_today_only(self):
        today = timezone.localdate()
        FoodEntry.objects.create(user=self.user, date=today, name="A", calories=1000)
        FoodEntry.objects.create(user=self.user, date=today - datetime.timedelta(days=3), name="B", calories=1000)
        self.client.patch("/api/profile/", {"weight_kg": 90}, format="json")
        self.assertEqual(DailyLog.objects.get(date=today).weight_kg, 90)
        self.assertEqual(DailyLog.objects.get(date=today - datetime.timedelta(days=3)).weight_kg, 80)

    def test_deleting_user_cascades(self):
        FoodEntry.objects.create(user=self.user, date=self.day, name="A", calories=100)
        self.user.delete()
        self.assertFalse(DailyLog.objects.exists())
        self.assertFalse(FoodEntry.objects.exists())

    def test_recalculate_command(self):
        from django.core.management import call_command

        entry = FoodEntry.objects.create(user=self.user, date=self.day, name="A", calories=100)
        FoodEntry.objects.filter(pk=entry.pk).update(day=None)
        DailyLog.objects.all().delete()
        call_command("recalculate_logs", stdout=mock.MagicMock())
        log = DailyLog.objects.get(date=self.day)
        self.assertEqual(log.food_calories, 100)
        self.assertEqual(log.net_calories, -2000)


class FitnessDailyLogTests(ApiTestCase):
    """Workouts and steps hang off the same DailyLog as food and feed its net total."""

    def setUp(self):
        super().setUp()
        self.user = self.login_as()
        profile = self.user.profile
        profile.weight_kg = 80
        profile.height_cm = 180
        profile.birth_date = datetime.date(1990, 1, 1)
        profile.sex = "male"
        profile.save()
        self.day = datetime.date(2026, 12, 18)  # sedentary burn 2100

    def test_workouts_and_steps_link_to_the_day(self):
        FoodEntry.objects.create(user=self.user, date=self.day, name="Lunch", calories=2100)
        workout = self.client.post(
            "/api/workouts/",
            {"activity": "other", "name": "Gym", "duration_minutes": 30, "calories": 300, "date": "2026-12-18"},
            format="json",
        ).json()
        self.client.put("/api/steps/?date=2026-12-18", {"steps": 6500}, format="json")

        log = DailyLog.objects.get(user=self.user, date=self.day)
        self.assertEqual(list(log.workouts.values_list("name", flat=True)), ["Gym"])
        self.assertEqual(list(log.step_counts.values_list("steps", flat=True)), [6500])
        self.assertEqual(log.workout_calories, 300)
        self.assertEqual(log.steps, 6500)
        self.assertAlmostEqual(log.step_calories, 200, places=1)  # 6500 * 80 * 0.5 / 1300
        self.assertAlmostEqual(log.net_calories, -500, places=1)

        self.client.delete(f"/api/workouts/{workout['id']}/")
        log.refresh_from_db()
        self.assertEqual(log.workout_calories, 0)
        self.assertAlmostEqual(log.net_calories, -200, places=1)

    def test_phone_import_updates_the_log(self):
        self.client.post(
            "/api/workouts/import/",
            {
                "source": "apple_health",
                "workouts": [
                    {"external_id": "hk-1", "activity": "running", "date": "2026-12-18", "duration_minutes": 30, "calories": 350}
                ],
                "steps": [{"date": "2026-12-18", "steps": 4000}],
            },
            format="json",
        )
        log = DailyLog.objects.get(user=self.user, date=self.day)
        self.assertEqual(WorkoutEntry.objects.get(external_id="hk-1").day, log)
        self.assertEqual(DailySteps.objects.get(source="apple_health").day, log)
        self.assertEqual(log.workout_calories, 350)
        self.assertEqual(log.steps, 4000)
