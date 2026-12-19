from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

DEFAULT_DAILY_LIMIT = 2000


def today():
    return timezone.localdate()


class Profile(models.Model):
    """Per-user settings. Created automatically for every new user."""

    class Sex(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        UNSPECIFIED = "", "Prefer not to say"

    class ActivityLevel(models.TextChoices):
        # Pick "sedentary" if you log workouts and steps: those are added on top.
        SEDENTARY = "sedentary", "Sedentary (desk job, little exercise)"
        LIGHT = "light", "Lightly active (1-3 days a week)"
        MODERATE = "moderate", "Moderately active (3-5 days a week)"
        ACTIVE = "active", "Very active (6-7 days a week)"
        VERY_ACTIVE = "very_active", "Extra active (physical job or twice a day)"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    daily_limit = models.PositiveIntegerField(default=DEFAULT_DAILY_LIMIT)

    # Body stats used for BMR (Mifflin-St Jeor). All optional; stored in metric.
    sex = models.CharField(max_length=10, choices=Sex.choices, default=Sex.UNSPECIFIED, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    height_cm = models.FloatField(null=True, blank=True, validators=[MinValueValidator(50), MaxValueValidator(272)])
    weight_kg = models.FloatField(null=True, blank=True, validators=[MinValueValidator(20), MaxValueValidator(400)])
    activity_level = models.CharField(
        max_length=12, choices=ActivityLevel.choices, default=ActivityLevel.SEDENTARY
    )

    def __str__(self):
        return f"{self.user.username} ({self.daily_limit} kcal/day)"


class DailyLog(models.Model):
    """One user's day: links that day's food and fitness rows and holds the net result.

    Reverse relations: ``log.food_entries`` (FoodEntry), and once the fitness
    tables exist, ``log.workouts`` (WorkoutEntry) and ``log.step_counts`` (DailySteps).
    The totals are a cache, refreshed by ``recalculate()`` whenever a linked row
    changes, so history keeps the weight and BMR the user had on that day.
    """

    BALANCE_CHOICES = [("deficit", "Deficit"), ("surplus", "Surplus"), ("maintenance", "Maintenance")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_logs")
    date = models.DateField(default=today, db_index=True)
    food_calories = models.FloatField(default=0)
    weight_kg = models.FloatField(null=True, blank=True, help_text="Body weight used for this day's numbers")
    bmr = models.FloatField(null=True, blank=True)
    baseline_burn = models.FloatField(null=True, blank=True, help_text="BMR x activity factor")
    workout_calories = models.FloatField(default=0)
    steps = models.PositiveIntegerField(default=0)
    step_calories = models.FloatField(default=0)
    total_burn = models.FloatField(null=True, blank=True)
    net_calories = models.FloatField(null=True, blank=True, help_text="Food minus total burn; negative is a deficit")
    balance = models.CharField(max_length=12, choices=BALANCE_CHOICES, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["user", "date"], name="one_log_per_user_per_day")]

    def __str__(self):
        net = "n/a" if self.net_calories is None else f"{self.net_calories:+.0f} kcal"
        return f"{self.user} {self.date}: {net}"

    @classmethod
    def for_day(cls, user, day):
        log, _ = cls.objects.get_or_create(user=user, date=day)
        return log

    def recalculate(self, profile=None, save=True):
        """Refresh the cached totals from the linked rows and the user's profile."""
        from . import energy

        profile = profile or Profile.objects.get_or_create(user=self.user)[0]
        food = self.food_entries.aggregate(total=models.Sum("calories"))["total"] or 0
        data = energy.day_energy(profile, self.date, food, energy.exercise_burn(self.user, self.date, profile.weight_kg))
        self.food_calories = data["food_calories"]
        self.weight_kg = profile.weight_kg
        self.bmr = data["bmr"]
        self.baseline_burn = data["baseline_burn"]
        self.workout_calories = data["workout_calories"]
        self.steps = data["steps"]
        self.step_calories = data["step_calories"]
        self.total_burn = data["total_burn"]
        self.net_calories = data["net_calories"]
        self.balance = data["balance"] or ""
        if save:
            self.save()
        return data


class FoodEntry(models.Model):
    """One food logged by a user on a given day."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="food_entries")
    date = models.DateField(default=today, db_index=True)
    day = models.ForeignKey(
        DailyLog, on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="food_entries"
    )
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

    def save(self, *args, **kwargs):
        if self.day_id is None or self.day.date != self.date or self.day.user_id != self.user_id:
            self.day = DailyLog.for_day(self.user, self.date)
        super().save(*args, **kwargs)


# ---- Keep DailyLog totals current -------------------------------------------

# Models whose rows feed a DailyLog. The fitness models are optional: when the app
# defines them they are hooked up the same way, with or without a ``day`` FK.
DAY_LINKED_MODELS = ("FoodEntry", "WorkoutEntry", "DailySteps")


def _remember_day(sender, instance, **kwargs):
    """Before an edit, note the day the row was on, in case its date changes."""
    instance._previous_log_key = None
    if instance.pk:
        instance._previous_log_key = sender.objects.filter(pk=instance.pk).values_list("user_id", "date").first()


def _refresh_days(sender, instance, **kwargs):
    origin = kwargs.get("origin")
    if origin is not None and getattr(origin, "model", type(origin)) is not sender:
        return  # Deleted as part of something bigger (e.g. the user): nothing to refresh.
    keys = {(instance.user_id, instance.date), getattr(instance, "_previous_log_key", None)}
    for key in filter(None, keys):
        user_id, day = key
        if kwargs.get("signal") is post_save or DailyLog.objects.filter(user_id=user_id, date=day).exists():
            log, _ = DailyLog.objects.get_or_create(user_id=user_id, date=day)
            log.recalculate()


def connect_day_signals():
    """Called from AppConfig.ready()."""
    from django.apps import apps
    from django.db.models.signals import post_delete, pre_save

    for name in DAY_LINKED_MODELS:
        try:
            model = apps.get_model("calorieapp", name)
        except LookupError:
            continue
        pre_save.connect(_remember_day, sender=model, dispatch_uid=f"daylog-pre-{name}")
        post_save.connect(_refresh_days, sender=model, dispatch_uid=f"daylog-save-{name}")
        post_delete.connect(_refresh_days, sender=model, dispatch_uid=f"daylog-delete-{name}")


@receiver(post_save, sender=Profile)
def refresh_today_on_profile_change(sender, instance, created, **kwargs):
    """New weight or height changes today's burn. Past days keep their own numbers."""
    if created:
        return
    log = DailyLog.objects.filter(user_id=instance.user_id, date=today()).first()
    if log:
        log.recalculate(profile=instance)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
