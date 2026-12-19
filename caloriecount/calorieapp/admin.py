from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import DailyLog, DailySteps, FitnessConnection, FoodEntry, Profile, WorkoutEntry

User = get_user_model()


@admin.register(FoodEntry)
class FoodEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "date", "calories", "protein", "carbs", "fat")
    list_filter = ("date",)
    search_fields = ("name", "user__username")
    readonly_fields = ("day",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "daily_limit", "fitness_goal", "sex", "birth_date", "height_cm", "weight_kg", "activity_level")


class FoodEntryInline(admin.TabularInline):
    model = FoodEntry
    fields = ("name", "calories", "protein", "carbs", "fat")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True


class WorkoutEntryInline(admin.TabularInline):
    model = WorkoutEntry
    fk_name = "day"
    fields = ("name", "activity", "duration_minutes", "calories", "source")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True


class DailyStepsInline(admin.TabularInline):
    model = DailySteps
    fk_name = "day"
    fields = ("steps", "source")
    readonly_fields = fields
    extra = 0
    can_delete = False


@admin.register(DailyLog)
class DailyLogAdmin(admin.ModelAdmin):
    """The per-day table that ties food and fitness together."""

    list_display = ("user", "date", "food_calories", "total_burn", "net_calories", "balance")
    list_filter = ("balance", "date")
    search_fields = ("user__username",)
    readonly_fields = [f.name for f in DailyLog._meta.fields if f.name != "id"]
    inlines = [FoodEntryInline, WorkoutEntryInline, DailyStepsInline]


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = "Profile and body stats"


# The Users table: each account with its profile info alongside.
admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "email", "date_joined", "daily_limit", "weight_kg", "height_cm", "activity_level")
    list_select_related = ("profile",)

    @admin.display(description="Daily limit")
    def daily_limit(self, user):
        return user.profile.daily_limit

    @admin.display(description="Weight (kg)")
    def weight_kg(self, user):
        return user.profile.weight_kg

    @admin.display(description="Height (cm)")
    def height_cm(self, user):
        return user.profile.height_cm

    @admin.display(description="Activity")
    def activity_level(self, user):
        return user.profile.get_activity_level_display()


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
