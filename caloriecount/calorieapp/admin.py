from django.contrib import admin

from .models import DailySteps, FitnessConnection, FoodEntry, Profile, WorkoutEntry


@admin.register(FoodEntry)
class FoodEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "date", "calories", "protein", "carbs", "fat")
    list_filter = ("date",)
    search_fields = ("name", "user__username")


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "daily_limit", "fitness_goal")


@admin.register(DailySteps)
class DailyStepsAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "steps", "source")
    list_filter = ("date", "source")


@admin.register(WorkoutEntry)
class WorkoutEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "activity", "user", "date", "duration_minutes", "calories", "source")
    list_filter = ("date", "source", "activity")
    search_fields = ("name", "user__username")


@admin.register(FitnessConnection)
class FitnessConnectionAdmin(admin.ModelAdmin):
    list_display = ("user", "provider", "connected_at", "last_synced_at")
    list_filter = ("provider",)
    exclude = ("access_token", "refresh_token")
