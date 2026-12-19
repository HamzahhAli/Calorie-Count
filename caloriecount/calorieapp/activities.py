"""Workout types and how many calories they burn.

Calories are estimated with MET values (metabolic equivalents) from the
Compendium of Physical Activities: kcal = MET x body weight (kg) x hours.
Imported workouts use the fitness app's own calorie number when it has one.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Activity:
    id: str
    label: str
    met: float


ACTIVITIES = [
    Activity("running", "Running", 9.8),
    Activity("walking", "Walking", 3.5),
    Activity("cycling", "Cycling", 7.5),
    Activity("weightlifting", "Weights / strength", 5.0),
    Activity("hiit", "HIIT / circuit", 8.0),
    Activity("swimming", "Swimming", 6.0),
    Activity("hiking", "Hiking", 6.0),
    Activity("rowing", "Rowing", 7.0),
    Activity("elliptical", "Elliptical", 5.0),
    Activity("yoga", "Yoga / pilates", 3.0),
    Activity("dance", "Dance", 5.0),
    Activity("sports", "Sports (basketball, soccer…)", 7.0),
    Activity("other", "Other", 4.0),
]

BY_ID = {activity.id: activity for activity in ACTIVITIES}


def get(activity_id: str) -> Activity:
    return BY_ID.get(activity_id, BY_ID["other"])


def as_list() -> list[dict]:
    return [asdict(activity) for activity in ACTIVITIES]


def estimate_calories(activity_id: str, minutes: float, weight_kg: float) -> float:
    return round(get(activity_id).met * weight_kg * (minutes / 60), 1)


# Strava `sport_type` -> our activity id.
STRAVA_TYPES = {
    "Run": "running",
    "TrailRun": "running",
    "VirtualRun": "running",
    "Walk": "walking",
    "Hike": "hiking",
    "Ride": "cycling",
    "VirtualRide": "cycling",
    "MountainBikeRide": "cycling",
    "GravelRide": "cycling",
    "EBikeRide": "cycling",
    "EMountainBikeRide": "cycling",
    "Velomobile": "cycling",
    "Swim": "swimming",
    "WeightTraining": "weightlifting",
    "Crossfit": "hiit",
    "HighIntensityIntervalTraining": "hiit",
    "Workout": "other",
    "Yoga": "yoga",
    "Pilates": "yoga",
    "Rowing": "rowing",
    "VirtualRow": "rowing",
    "Elliptical": "elliptical",
    "StairStepper": "elliptical",
    "Dance": "dance",
    "Basketball": "sports",
    "Soccer": "sports",
    "Tennis": "sports",
    "Pickleball": "sports",
    "Padel": "sports",
    "Badminton": "sports",
    "Volleyball": "sports",
    "Squash": "sports",
    "Racquetball": "sports",
    "TableTennis": "sports",
    "Cricket": "sports",
}

# Words in a Google Health `exerciseType` (or an Apple HealthKit activity name) -> our id.
# Checked in order, so more specific words come first.
KEYWORDS = [
    ("WEIGHT", "weightlifting"),
    ("STRENGTH", "weightlifting"),
    ("BODY_WEIGHT", "weightlifting"),
    ("HIIT", "hiit"),
    ("CIRCUIT", "hiit"),
    ("CROSS_TRAINING", "hiit"),
    ("BOOTCAMP", "hiit"),
    ("RUN", "running"),
    ("TREADMILL", "running"),
    ("WALK", "walking"),
    ("HIK", "hiking"),
    ("BIK", "cycling"),
    ("CYCL", "cycling"),
    ("SPINNING", "cycling"),
    ("SWIM", "swimming"),
    ("ROW", "rowing"),
    ("ELLIPTICAL", "elliptical"),
    ("STAIR", "elliptical"),
    ("YOGA", "yoga"),
    ("PILATES", "yoga"),
    ("DANC", "dance"),
    ("BALLET", "dance"),
    ("BALLROOM", "dance"),
    ("BALL", "sports"),
    ("SOCCER", "sports"),
    ("TENNIS", "sports"),
    ("HOCKEY", "sports"),
]


def from_keyword(name: str) -> str:
    """Best guess at our activity id for a free-form type name like ``TRAIL_RUN`` or ``traditionalStrengthTraining``."""
    if name in BY_ID:
        return name
    # camelCase -> CAMEL_CASE so HealthKit names match too.
    upper = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name or "").upper()
    if upper.lower() in BY_ID:
        return upper.lower()
    for word, activity_id in KEYWORDS:
        if word in upper:
            return activity_id
    return "other"
