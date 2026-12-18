from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

DEFAULT_DAILY_LIMIT = 2000


def today():
    return timezone.localdate()


class Profile(models.Model):
    """Per-user settings. Created automatically for every new user."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    daily_limit = models.PositiveIntegerField(default=DEFAULT_DAILY_LIMIT)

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


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
