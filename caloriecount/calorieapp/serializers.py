from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from . import activities
from .models import FoodEntry, WorkoutEntry, WorkoutSource

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    email = serializers.EmailField(required=False, allow_blank=True, default="")

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("That username is taken.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], user=User(username=attrs["username"], email=attrs.get("email", "")))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class FoodEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodEntry
        fields = (
            "id",
            "name",
            "calories",
            "protein",
            "carbs",
            "fat",
            "serving_qty",
            "serving_unit",
            "fdc_id",
            "date",
            "created_at",
        )
        read_only_fields = ("id", "created_at")
        extra_kwargs = {
            "calories": {"min_value": 0},
            "protein": {"min_value": 0},
            "carbs": {"min_value": 0},
            "fat": {"min_value": 0},
            "serving_qty": {"min_value": 0},
        }


class LimitSerializer(serializers.Serializer):
    daily_limit = serializers.IntegerField(min_value=0, max_value=100000)


class GoalsSerializer(serializers.Serializer):
    daily_limit = serializers.IntegerField(min_value=0, max_value=100000, required=False)
    fitness_goal = serializers.IntegerField(min_value=0, max_value=100000, required=False)


class WorkoutEntrySerializer(serializers.ModelSerializer):
    """Manual workouts. Leave ``calories`` out to have it estimated from activity, minutes and weight."""

    activity = serializers.ChoiceField(choices=[a.id for a in activities.ACTIVITIES], default="other")
    calories = serializers.FloatField(min_value=0, required=False)

    class Meta:
        model = WorkoutEntry
        fields = (
            "id",
            "activity",
            "name",
            "duration_minutes",
            "calories",
            "distance_km",
            "date",
            "started_at",
            "source",
            "external_id",
            "created_at",
        )
        read_only_fields = ("id", "source", "external_id", "created_at")
        extra_kwargs = {
            "duration_minutes": {"min_value": 0},
            "distance_km": {"min_value": 0},
        }


class ImportedWorkoutSerializer(serializers.Serializer):
    external_id = serializers.CharField(max_length=200)
    activity = serializers.CharField(max_length=80, required=False, allow_blank=True, default="other")
    name = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    date = serializers.DateField()
    started_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    duration_minutes = serializers.FloatField(min_value=0, required=False, default=0)
    calories = serializers.FloatField(min_value=0, required=False, allow_null=True, default=None)
    distance_km = serializers.FloatField(min_value=0, required=False, allow_null=True, default=None)


class ImportedStepsSerializer(serializers.Serializer):
    date = serializers.DateField()
    steps = serializers.IntegerField(min_value=0, max_value=1_000_000)


class WorkoutImportSerializer(serializers.Serializer):
    """Batch of workouts and daily steps read on a phone (Apple Health / HealthKit, or Android Health Connect)."""

    source = serializers.ChoiceField(choices=[WorkoutSource.APPLE_HEALTH, WorkoutSource.HEALTH_CONNECT])
    workouts = ImportedWorkoutSerializer(many=True, max_length=500, required=False, default=list)
    steps = ImportedStepsSerializer(many=True, max_length=400, required=False, default=list)


class StepsSerializer(serializers.Serializer):
    steps = serializers.IntegerField(min_value=0, max_value=1_000_000)
