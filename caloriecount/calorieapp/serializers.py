from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import FoodEntry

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
