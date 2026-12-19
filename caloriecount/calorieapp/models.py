from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

DEFAULT_DAILY_LIMIT = 2000
DEFAULT_FITNESS_GOAL = 500
DEFAULT_WEIGHT_KG = 70.0


def today():
    return timezone.localdate()


class Profile(models.Model):
    """Per-user settings. Created automatically for every new user."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    daily_limit = models.PositiveIntegerField(default=DEFAULT_DAILY_LIMIT)
    fitness_goal = models.PositiveIntegerField(
        default=DEFAULT_FITNESS_GOAL, help_text="Calories the user wants to burn from workouts each day"
    )

    def __str__(self):
        return f"{self.user.username} ({self.daily_limit} kcal/day)"


class FoodEntry(models.Model):
    """One food logged by a user on a given day."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="food_entries")
    date = models.DateField(default=today, db_index=True)
    name = models.CharField(max_length=200)
    calories = models.FloatField(default=0, validators=[MinValueValidator(0)])
    protein = models.FloatField(default=0, validators=[MinValueValidator(0)])
    carbs = models.FloatField(default=0, validators=[MinValueValidator(0)])
    fat = models.FloatField(default=0, validators=[MinValueValidator(0)])
    serving_qty = models.FloatField(default=1, validators=[MinValueValidator(0)])
    serving_unit = models.CharField(max_length=60, default="serving", blank=True)
    fdc_id = models.PositiveIntegerField(null=True, blank=True, help_text="USDA FoodData Central id, if looked up")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "created_at", "id"]
        verbose_name_plural = "food entries"
        indexes = [models.Index(fields=["user", "date"])]

    def __str__(self):
        return f"{self.name} ({self.calories:g} kcal) on {self.date}"


class WorkoutSource(models.TextChoices):
    MANUAL = "manual", "Logged by hand"
    STRAVA = "strava", "Strava"
    GOOGLE_HEALTH = "google_health", "Fitbit / Google Health"
    APPLE_HEALTH = "apple_health", "Apple Health"
    HEALTH_CONNECT = "health_connect", "Health Connect (Android)"


class WorkoutEntry(models.Model):
    """One workout on a given day: logged by hand or imported from a fitness app."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workouts")
    date = models.DateField(default=today, db_index=True)
    activity = models.CharField(max_length=40, default="other", help_text="An id from calorieapp.activities")
    name = models.CharField(max_length=200, blank=True)
    duration_minutes = models.FloatField(default=0, validators=[MinValueValidator(0)])
    calories = models.FloatField(default=0, validators=[MinValueValidator(0)])
    distance_km = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    started_at = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=20, choices=WorkoutSource.choices, default=WorkoutSource.MANUAL)
    external_id = models.CharField(max_length=200, blank=True, help_text="The workout's id in the source app")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "started_at", "created_at", "id"]
        indexes = [models.Index(fields=["user", "date"])]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "source", "external_id"],
                condition=~models.Q(external_id=""),
                name="unique_imported_workout",
            )
        ]

    def __str__(self):
        return f"{self.name or self.activity} ({self.calories:g} kcal) on {self.date}"


class DailySteps(models.Model):
    """Step count for one day from one source. A day's steps are the max over sources, since they overlap."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_steps")
    date = models.DateField(default=today, db_index=True)
    steps = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=20, choices=WorkoutSource.choices, default=WorkoutSource.MANUAL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "source"]
        verbose_name_plural = "daily steps"
        constraints = [models.UniqueConstraint(fields=["user", "date", "source"], name="unique_daily_steps")]

    def __str__(self):
        return f"{self.user.username}: {self.steps} steps on {self.date} ({self.source})"


def body_weight_kg(user) -> float:
    """The user's weight for burn estimates. Body stats live on Profile when that feature is installed."""
    profile = getattr(user, "profile", None)
    return getattr(profile, "weight_kg", None) or DEFAULT_WEIGHT_KG


class FitnessConnection(models.Model):
    """A user's link to a fitness app. OAuth apps keep tokens; Apple Health only records sync times."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fitness_connections")
    provider = models.CharField(max_length=20, choices=WorkoutSource.choices)
    access_token = models.TextField(blank=True)
    refresh_token = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    scope = models.CharField(max_length=500, blank=True)
    external_user_id = models.CharField(max_length=200, blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "provider"], name="unique_fitness_connection")]

    def __str__(self):
        return f"{self.user.username} ↔ {self.provider}"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
