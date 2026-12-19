import datetime

from django.conf import settings
from django.contrib.auth import authenticate
from django.db.models import Count, Sum
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import energy, usda
from .models import FoodEntry, Profile
from .serializers import (
    FoodEntrySerializer,
    LimitSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserSerializer,
)

MAX_HISTORY_DAYS = 366


def parse_date(value, param="date"):
    if not value:
        return timezone.localdate()
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise ValidationError({param: "Use the format YYYY-MM-DD."})


def parse_positive_float(value, param, default):
    if value in (None, ""):
        return default
    try:
        number = float(value)
    except ValueError:
        raise ValidationError({param: "Must be a number."})
    if number <= 0:
        raise ValidationError({param: "Must be greater than 0."})
    return number


def get_profile(user):
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile


def auth_payload(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {"token": token.key, "user": UserSerializer(user).data}


def build_summary(day, totals, daily_limit):
    total_calories = round(totals.get("calories") or 0, 1)
    return {
        "date": day.isoformat(),
        "total_calories": total_calories,
        "total_protein": round(totals.get("protein") or 0, 1),
        "total_carbs": round(totals.get("carbs") or 0, 1),
        "total_fat": round(totals.get("fat") or 0, 1),
        "entry_count": totals.get("entry_count") or 0,
        "daily_limit": daily_limit,
        "remaining": round(daily_limit - total_calories, 1),
    }


TOTALS = {
    "calories": Sum("calories"),
    "protein": Sum("protein"),
    "carbs": Sum("carbs"),
    "fat": Sum("fat"),
    "entry_count": Count("id"),
}


# ---- Auth -----------------------------------------------------------------


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(auth_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            return Response({"detail": "Invalid username or password."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(auth_payload(user))


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        data = UserSerializer(request.user).data
        data["daily_limit"] = get_profile(request.user).daily_limit
        return Response(data)


# ---- Food log -----------------------------------------------------------


class FoodEntryViewSet(viewsets.ModelViewSet):
    serializer_class = FoodEntrySerializer
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = FoodEntry.objects.filter(user=self.request.user)
        if self.action == "list":
            queryset = queryset.filter(date=parse_date(self.request.query_params.get("date")))
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class LimitView(APIView):
    def get(self, request):
        return Response({"daily_limit": get_profile(request.user).daily_limit})

    def put(self, request):
        serializer = LimitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = get_profile(request.user)
        profile.daily_limit = serializer.validated_data["daily_limit"]
        profile.save(update_fields=["daily_limit"])
        return Response({"daily_limit": profile.daily_limit})

    patch = put


class SummaryView(APIView):
    def get(self, request):
        day = parse_date(request.query_params.get("date"))
        totals = FoodEntry.objects.filter(user=request.user, date=day).aggregate(**TOTALS)
        return Response(build_summary(day, totals, get_profile(request.user).daily_limit))


class HistoryView(APIView):
    """Daily totals for the last N days (including days with nothing logged), newest first."""

    def get(self, request):
        try:
            days = int(request.query_params.get("days", 30))
        except ValueError:
            raise ValidationError({"days": "Must be a whole number."})
        days = max(1, min(days, MAX_HISTORY_DAYS))
        end = parse_date(request.query_params.get("end"), "end")
        start = end - datetime.timedelta(days=days - 1)

        rows = (
            FoodEntry.objects.filter(user=request.user, date__range=(start, end))
            .values("date")
            .annotate(**TOTALS)
        )
        by_date = {row["date"]: row for row in rows}
        daily_limit = get_profile(request.user).daily_limit
        return Response(
            [
                build_summary(day, by_date.get(day, {}), daily_limit)
                for day in (end - datetime.timedelta(days=offset) for offset in range(days))
            ]
        )


# ---- Body stats and energy balance --------------------------------------


class ProfileView(APIView):
    """Body stats (height, weight, birth date, sex, activity level) and derived BMR."""

    def get(self, request):
        return Response(ProfileSerializer(get_profile(request.user)).data)

    def patch(self, request):
        serializer = ProfileSerializer(get_profile(request.user), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    put = patch


def _energy_for(user, profile, day, food_calories):
    exercise = energy.exercise_burn(user, day, profile.weight_kg)
    return energy.day_energy(profile, day, food_calories, exercise)


class EnergyView(APIView):
    """Net calories for one day: food eaten minus BMR, everyday activity, workouts and steps."""

    def get(self, request):
        day = parse_date(request.query_params.get("date"))
        profile = get_profile(request.user)
        food = FoodEntry.objects.filter(user=request.user, date=day).aggregate(total=Sum("calories"))["total"] or 0
        return Response(_energy_for(request.user, profile, day, food))


class EnergyHistoryView(APIView):
    """Net calories over the last N days, with the average and the weight change it implies.

    Days with no food logged are listed but left out of the totals, since a blank
    day usually means the user didn't log, not that they ate nothing.
    """

    def get(self, request):
        try:
            days = int(request.query_params.get("days", 7))
        except ValueError:
            raise ValidationError({"days": "Must be a whole number."})
        days = max(1, min(days, MAX_HISTORY_DAYS))
        end = parse_date(request.query_params.get("end"), "end")
        start = end - datetime.timedelta(days=days - 1)
        profile = get_profile(request.user)

        food_by_day = dict(
            FoodEntry.objects.filter(user=request.user, date__range=(start, end))
            .values("date")
            .annotate(total=Sum("calories"))
            .values_list("date", "total")
        )
        rows = []
        for offset in range(days):
            day = end - datetime.timedelta(days=offset)
            row = _energy_for(request.user, profile, day, food_by_day.get(day, 0))
            row["logged"] = day in food_by_day
            rows.append(row)

        counted = [row["net_calories"] for row in rows if row["logged"] and row["net_calories"] is not None]
        total_net = sum(counted) if counted else None
        average = total_net / len(counted) if counted else None
        return Response(
            {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "profile_complete": not energy.missing_fields(profile),
                "logged_days": len(counted),
                "total_net_calories": None if total_net is None else round(total_net, 1),
                "average_net_calories": None if average is None else round(average, 1),
                "balance": energy.balance_label(average),
                "estimated_weight_change_kg": None if total_net is None else round(total_net / energy.KCAL_PER_KG, 2),
                "days": rows,
            }
        )


# ---- Nutrition lookup (USDA FoodData Central) ---------------------------


def _lookup_params(request):
    qty = parse_positive_float(request.query_params.get("qty"), "qty", 100.0)
    unit = (request.query_params.get("unit") or "g").strip()
    return qty, unit


def _usda_error(exc):
    return Response({"detail": str(exc)}, status=exc.status)


class LookupView(APIView):
    def get(self, request):
        query = (request.query_params.get("query") or "").strip()
        if not query:
            raise ValidationError({"query": "This parameter is required."})
        qty, unit = _lookup_params(request)
        try:
            foods = usda.search(query)
        except usda.USDAError as exc:
            return _usda_error(exc)

        try:
            return Response([food.scaled(qty, unit) for food in foods])
        except usda.UnknownUnit:
            raise ValidationError(
                {"unit": "Use g, oz, lb, kg, ml or serving here. Portion names like '1 cup' work on /api/lookup/<fdc_id>/."}
            )


class LookupDetailView(APIView):
    def get(self, request, fdc_id):
        qty, unit = _lookup_params(request)
        try:
            food = usda.get_food(fdc_id)
        except usda.USDAError as exc:
            return _usda_error(exc)
        try:
            return Response(food.scaled(qty, unit))
        except usda.UnknownUnit as exc:
            raise ValidationError({"unit": str(exc)})


# ---- Web app ----------------------------------------------------------------


def web_app(request, *args, **kwargs):
    """Serve the built TypeScript web app (web/dist/index.html)."""
    index = settings.WEB_DIST_DIR / "index.html"
    if not index.exists():
        return HttpResponse(
            "<h1>Calorie Count API is running</h1>"
            "<p>The web app hasn't been built. Run <code>npm install && npm run build</code> in "
            "<code>web/</code>, or use <code>npm run dev</code> and open http://localhost:5173.</p>",
            status=200,
        )
    return FileResponse(open(index, "rb"), content_type="text/html")
