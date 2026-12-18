from django.contrib import admin

from .models import FoodEntry, Profile


@admin.register(FoodEntry)
class FoodEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "date", "calories", "protein", "carbs", "fat")
    list_filter = ("date",)
    search_fields = ("name", "user__username")


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "daily_limit")
