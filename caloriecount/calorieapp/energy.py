"""Energy balance: how many calories a user burns in a day, and their net intake.

Burned = baseline (BMR x activity factor) + workouts + steps.
Net = food eaten - burned. Negative net is a deficit (losing), positive a surplus.

BMR uses the Mifflin-St Jeor equation (Mifflin et al., 1990), the estimate the
Academy of Nutrition and Dietetics recommends for healthy adults:

    men:    10 * kg + 6.25 * cm - 5 * age + 5
    women:  10 * kg + 6.25 * cm - 5 * age - 161

When sex is not given we use the midpoint (-78).

Workout and step data come from the fitness models (WorkoutEntry, DailySteps).
They are read through apps.get_model so this module works whether or not those
models exist yet.
"""

import datetime

from django.apps import apps
from django.db.models import Sum

# Multipliers on BMR for everyday activity (the standard Harris-Benedict / FAO factors).
# They include the thermic effect of food and normal daily movement.
ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

SEX_OFFSETS = {"male": 5, "female": -161, "": -78}

# Walking costs roughly 0.5 kcal per kg per km above resting (ACSM walking equation),
# and an average stride is about 1,300 steps per km. Resting burn is already in BMR,
# so this counts only the extra.
KCAL_PER_KG_PER_STEP = 0.5 / 1300
STEPS_PER_KM = 1300
DEFAULT_WEIGHT_KG = 70

# A day within this many kcal of break-even counts as maintenance.
MAINTENANCE_BAND = 100

# About 7,700 kcal per kg of body fat (3,500 kcal per lb).
KCAL_PER_KG = 7700

ON_FOOT_ACTIVITIES = ("run", "walk", "hike", "jog", "trail")


def age_on(birth_date, day):
    if not birth_date:
        return None
    years = day.year - birth_date.year
    if (day.month, day.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def missing_fields(profile):
    """Body stats still needed before BMR can be calculated."""
    missing = []
    if not profile.weight_kg:
        missing.append("weight_kg")
    if not profile.height_cm:
        missing.append("height_cm")
    if not profile.birth_date:
        missing.append("birth_date")
    return missing


def bmr(weight_kg, height_cm, age, sex=""):
    """Basal metabolic rate in kcal/day (Mifflin-St Jeor)."""
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + SEX_OFFSETS.get(sex or "", -78)


def profile_bmr(profile, day=None):
    if missing_fields(profile):
        return None
    day = day or datetime.date.today()
    return bmr(profile.weight_kg, profile.height_cm, age_on(profile.birth_date, day), profile.sex)


def activity_factor(profile):
    return ACTIVITY_FACTORS.get(profile.activity_level, ACTIVITY_FACTORS["sedentary"])


def maintenance_calories(profile, day=None):
    """Calories a day to hold weight, before workouts and steps (TDEE)."""
    base = profile_bmr(profile, day)
    return None if base is None else base * activity_factor(profile)


def bmi(profile):
    if not (profile.weight_kg and profile.height_cm):
        return None
    meters = profile.height_cm / 100
    return profile.weight_kg / (meters * meters)


def steps_to_calories(steps, weight_kg=None):
    """Extra kcal burned by walking this many steps, on top of BMR."""
    return max(steps or 0, 0) * (weight_kg or DEFAULT_WEIGHT_KG) * KCAL_PER_KG_PER_STEP


def _model(name):
    try:
        return apps.get_model("calorieapp", name)
    except LookupError:
        return None


def exercise_burn(user, day, weight_kg=None):
    """Workout and step calories for one day.

    Steps taken during a logged run, walk or hike are already in that workout's
    calories, so they are taken off the step count before converting steps.
    """
    workout_calories = 0.0
    workout_steps = 0.0
    WorkoutEntry = _model("WorkoutEntry")
    if WorkoutEntry is not None:
        workouts = WorkoutEntry.objects.filter(user=user, date=day)
        workout_calories = workouts.aggregate(total=Sum("calories"))["total"] or 0.0
        for workout in workouts.only("activity", "name", "distance_km"):
            label = f"{getattr(workout, 'activity', '')} {getattr(workout, 'name', '')}".lower()
            distance = getattr(workout, "distance_km", None) or 0
            if distance and any(word in label for word in ON_FOOT_ACTIVITIES):
                workout_steps += distance * STEPS_PER_KM

    steps = 0
    DailySteps = _model("DailySteps")
    if DailySteps is not None:
        # Each source reports the whole day, so they overlap: take the highest.
        rows = DailySteps.objects.filter(user=user, date=day).values_list("steps", flat=True)
        steps = max(rows, default=0)

    counted_steps = max(steps - workout_steps, 0)
    return {
        "workout_calories": float(workout_calories),
        "steps": int(steps),
        "step_calories": steps_to_calories(counted_steps, weight_kg),
    }


def balance_label(net):
    if net is None:
        return None
    if net < -MAINTENANCE_BAND:
        return "deficit"
    if net > MAINTENANCE_BAND:
        return "surplus"
    return "maintenance"


def _r(value):
    return None if value is None else round(value, 1)


def day_energy(profile, day, food_calories, exercise):
    """The energy balance for one day, ready to return from the API."""
    base_bmr = profile_bmr(profile, day)
    baseline = None if base_bmr is None else base_bmr * activity_factor(profile)
    active = exercise["workout_calories"] + exercise["step_calories"]
    burned = None if baseline is None else baseline + active
    net = None if burned is None else food_calories - burned
    return {
        "date": day.isoformat(),
        "profile_complete": base_bmr is not None,
        "missing": missing_fields(profile),
        "food_calories": _r(food_calories),
        "bmr": _r(base_bmr),
        "activity_level": profile.activity_level,
        "activity_factor": activity_factor(profile),
        "baseline_burn": _r(baseline),
        "workout_calories": _r(exercise["workout_calories"]),
        "steps": exercise["steps"],
        "step_calories": _r(exercise["step_calories"]),
        "total_burn": _r(burned),
        "net_calories": _r(net),
        "balance": balance_label(net),
    }
