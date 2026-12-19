from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from . import energy
from .models import FoodEntry, Profile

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


class ProfileSerializer(serializers.ModelSerializer):
    """Body stats plus the numbers derived from them."""

    age = serializers.SerializerMethodField()
    bmr = serializers.SerializerMethodField()
    maintenance_calories = serializers.SerializerMethodField()
    bmi = serializers.SerializerMethodField()
    missing = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = (
            "daily_limit",
            "sex",
            "birth_date",
            "height_cm",
            "weight_kg",
            "activity_level",
            "age",
            "bmr",
            "maintenance_calories",
            "bmi",
            "missing",
        )
        extra_kwargs = {"daily_limit": {"min_value": 0, "max_value": 100000}}

    def validate_birth_date(self, value):
        if value is None:
            return value
        age = energy.age_on(value, timezone.localdate())
        if age is None or age < 13 or age > 120:
            raise serializers.ValidationError("Age must be between 13 and 120 for the BMR estimate.")
        return value

    def get_age(self, profile):
        return energy.age_on(profile.birth_date, timezone.localdate())

    def get_bmr(self, profile):
        value = energy.profile_bmr(profile, timezone.localdate())
        return None if value is None else round(value)

    def get_maintenance_calories(self, profile):
        value = energy.maintenance_calories(profile, timezone.localdate())
        return None if value is None else round(value)

    def get_bmi(self, profile):
        value = energy.bmi(profile)
        return None if value is None else round(value, 1)

    def get_missing(self, profile):
        return energy.missing_fields(profile)
