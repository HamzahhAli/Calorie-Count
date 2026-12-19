import datetime
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db.models import Count, Max, Sum
from django.http import FileResponse, HttpResponse, HttpResponseRedirect
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import activities, energy, fitness, food_images, usda
from .models import DailySteps, FitnessConnection, FoodEntry, Profile, WorkoutEntry, WorkoutSource, body_weight_kg
from .serializers import (
    FoodEntrySerializer,
    GoalsSerializer,
    LimitSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
    StepsSerializer,
    UserSerializer,
    WorkoutEntrySerializer,
    WorkoutImportSerializer,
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


def goals_payload(profile):
    return {"daily_limit": profile.daily_limit, "fitness_goal": profile.fitness_goal}


def build_summary(day, totals, burned, steps, profile):
    total_calories = round(totals.get("calories") or 0, 1)
    daily_limit = profile.daily_limit
    total_burned = round(burned.get("burned") or 0, 1)
    return {
        "date": day.isoformat(),
        "total_calories": total_calories,
        "total_protein": round(totals.get("protein") or 0, 1),
        "total_carbs": round(totals.get("carbs") or 0, 1),
        "total_fat": round(totals.get("fat") or 0, 1),
        "entry_count": totals.get("entry_count") or 0,
        "daily_limit": daily_limit,
        "remaining": round(daily_limit - total_calories, 1),
        "total_burned": total_burned,
        "workout_minutes": round(burned.get("minutes") or 0, 1),
        "workout_count": burned.get("workout_count") or 0,
        "fitness_goal": profile.fitness_goal,
        "fitness_remaining": round(profile.fitness_goal - total_burned, 1),
        "steps": steps or 0,
    }


TOTALS = {
    "calories": Sum("calories"),
    "protein": Sum("protein"),
    "carbs": Sum("carbs"),
    "fat": Sum("fat"),
    "entry_count": Count("id"),
}

def steps_for(user, start, end):
    """{date: steps} where a day's steps are the highest count any source reported (sources overlap)."""
    rows = DailySteps.objects.filter(user=user, date__range=(start, end)).values("date").annotate(steps=Max("steps"))
    return {row["date"]: row["steps"] for row in rows}


BURNED = {"burned": Sum("calories"), "minutes": Sum("duration_minutes"), "workout_count": Count("id")}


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
        data.update(goals_payload(get_profile(request.user)))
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


class GoalsView(APIView):
    """Daily food limit and daily workout calorie goal."""

    def get(self, request):
        return Response(goals_payload(get_profile(request.user)))

    def patch(self, request):
        serializer = GoalsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = get_profile(request.user)
        for field, value in serializer.validated_data.items():
            setattr(profile, field, value)
        profile.save()
        return Response(goals_payload(profile))

    put = patch


class SummaryView(APIView):
    def get(self, request):
        day = parse_date(request.query_params.get("date"))
        totals = FoodEntry.objects.filter(user=request.user, date=day).aggregate(**TOTALS)
        burned = WorkoutEntry.objects.filter(user=request.user, date=day).aggregate(**BURNED)
        steps = steps_for(request.user, day, day).get(day)
        return Response(build_summary(day, totals, burned, steps, get_profile(request.user)))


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
        burned_rows = (
            WorkoutEntry.objects.filter(user=request.user, date__range=(start, end))
            .values("date")
            .annotate(**BURNED)
        )
        burned_by_date = {row["date"]: row for row in burned_rows}
        steps_by_date = steps_for(request.user, start, end)
        profile = get_profile(request.user)
        return Response(
            [
                build_summary(day, by_date.get(day, {}), burned_by_date.get(day, {}), steps_by_date.get(day), profile)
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


# ---- Workouts --------------------------------------------------------------


class WorkoutViewSet(viewsets.ModelViewSet):
    serializer_class = WorkoutEntrySerializer
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = WorkoutEntry.objects.filter(user=self.request.user)
        if self.action == "list":
            queryset = queryset.filter(date=parse_date(self.request.query_params.get("date")))
        return queryset

    def _estimate(self, serializer, instance=None):
        """Fill in calories from activity, minutes and weight when the client didn't send them."""
        data = serializer.validated_data
        if data.get("calories") is not None:
            return {}
        if instance is not None and not {"activity", "duration_minutes"} & data.keys():
            return {}
        activity = data.get("activity", instance.activity if instance else "other")
        minutes = data.get("duration_minutes", instance.duration_minutes if instance else 0)
        weight = body_weight_kg(self.request.user)
        return {"calories": activities.estimate_calories(activity, minutes, weight)}

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, source=WorkoutSource.MANUAL, **self._estimate(serializer))

    def perform_update(self, serializer):
        serializer.save(**self._estimate(serializer, serializer.instance))


class StepsView(APIView):
    """Steps for a day. PUT sets the manual count; synced apps keep their own counts and the day shows the highest."""

    def _payload(self, user, day):
        rows = DailySteps.objects.filter(user=user, date=day)
        return {
            "date": day.isoformat(),
            "steps": max((row.steps for row in rows), default=0),
            "by_source": {row.source: row.steps for row in rows},
        }

    def get(self, request):
        return Response(self._payload(request.user, parse_date(request.query_params.get("date"))))

    def put(self, request):
        day = parse_date(request.query_params.get("date"))
        serializer = StepsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        DailySteps.objects.update_or_create(
            user=request.user, date=day, source=WorkoutSource.MANUAL, defaults=serializer.validated_data
        )
        return Response(self._payload(request.user, day))


class ActivitiesView(APIView):
    """Workout types with MET values. Estimated kcal = met x weight_kg x hours."""

    def get(self, request):
        return Response(activities.as_list())


class WorkoutImportView(APIView):
    """Bulk upsert of workouts read on a phone (Apple Health via the iOS app, or Health Connect)."""

    def post(self, request):
        serializer = WorkoutImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        weight = body_weight_kg(request.user)
        workouts = []
        for item in serializer.validated_data["workouts"]:
            activity_id = activities.from_keyword(item["activity"])
            calories = item["calories"]
            if calories is None:
                calories = activities.estimate_calories(activity_id, item["duration_minutes"], weight)
            workouts.append(
                {
                    **item,
                    "activity": activity_id,
                    "name": item["name"] or activities.get(activity_id).label,
                    "calories": round(calories, 1),
                }
            )
        result = fitness.save_imports(
            request.user, serializer.validated_data["source"], workouts, serializer.validated_data["steps"]
        )
        return Response(result)


# ---- Fitness app connections ---------------------------------------------


def _fitness_error(exc):
    return Response({"detail": str(exc)}, status=exc.status)


def _redirect_uri(request, provider_id):
    path = f"/api/integrations/{provider_id}/callback/"
    if settings.PUBLIC_BASE_URL:
        return settings.PUBLIC_BASE_URL + path
    return request.build_absolute_uri(path)


def _return_to(**params):
    separator = "&" if "?" in settings.FITNESS_RETURN_URL else "?"
    return HttpResponseRedirect(f"{settings.FITNESS_RETURN_URL}{separator}{urlencode(params)}")


class IntegrationListView(APIView):
    def get(self, request):
        connections = {c.provider: c for c in FitnessConnection.objects.filter(user=request.user)}

        def row(provider_id, name, kind, configured):
            connection = connections.get(provider_id)
            return {
                "provider": provider_id,
                "name": name,
                "kind": kind,
                "configured": configured,
                "connected": bool(connection and (kind == "device" or connection.access_token)),
                "connected_at": connection.connected_at if connection else None,
                "last_synced_at": connection.last_synced_at if connection else None,
            }

        rows = [row(p.id, p.name, "oauth", p.configured) for p in fitness.OAUTH_PROVIDERS.values()]
        rows += [row(pid, name, "device", True) for pid, name in fitness.DEVICE_PROVIDERS.items()]
        return Response(rows)


class IntegrationConnectView(APIView):
    """Returns the URL to send the browser to so the user can sign in to the fitness app."""

    def post(self, request, provider):
        try:
            oauth = fitness.get_oauth_provider(provider)
        except fitness.FitnessError as exc:
            return _fitness_error(exc)
        state = fitness.make_state(request.user.id, provider)
        return Response({"authorize_url": fitness.authorize_url(oauth, _redirect_uri(request, provider), state)})


class IntegrationCallbackView(APIView):
    """The fitness app redirects the browser here after sign-in. Identified by the signed ``state``."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, provider):
        params = request.query_params
        if params.get("error"):
            return _return_to(fitness_error="Sign-in was cancelled.", provider=provider)
        try:
            oauth = fitness.get_oauth_provider(provider)
            user_id = fitness.read_state(params.get("state", ""), provider)
            user = get_user_model().objects.get(pk=user_id)
            connection = fitness.exchange_code(
                oauth, user, params.get("code", ""), _redirect_uri(request, provider), params.get("scope", "")
            )
        except fitness.FitnessError as exc:
            return _return_to(fitness_error=str(exc), provider=provider)
        except get_user_model().DoesNotExist:
            return _return_to(fitness_error="That account no longer exists.", provider=provider)
        try:
            fitness.sync(connection, 30)
        except fitness.FitnessError:
            pass  # Connected; the user can press Sync to retry.
        return _return_to(connected=provider)


class IntegrationSyncView(APIView):
    def post(self, request, provider):
        connection = FitnessConnection.objects.filter(user=request.user, provider=provider).first()
        if provider not in fitness.OAUTH_PROVIDERS:
            return Response({"detail": "This app syncs from your phone, not from the server."}, status=400)
        if connection is None or not connection.access_token:
            return Response({"detail": "Connect this app first."}, status=400)
        try:
            days = int(request.data.get("days", 30)) if hasattr(request.data, "get") else 30
        except (TypeError, ValueError):
            raise ValidationError({"days": "Must be a whole number."})
        try:
            result = fitness.sync(connection, days)
        except fitness.FitnessError as exc:
            return _fitness_error(exc)
        return Response(result)


class IntegrationDetailView(APIView):
    def delete(self, request, provider):
        """Disconnect. Imported workouts are removed too unless ``?keep_workouts=true``."""
        connection = FitnessConnection.objects.filter(user=request.user, provider=provider).first()
        if connection is not None:
            fitness.revoke(connection)
            connection.delete()
        if request.query_params.get("keep_workouts", "").lower() not in {"1", "true", "yes"}:
            WorkoutEntry.objects.filter(user=request.user, source=provider).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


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


class LookupImageView(APIView):
    """Photo for a branded food's barcode: {"image_url": str | null}."""

    def get(self, request):
        barcode = (request.query_params.get("gtin") or "").strip()
        if not food_images.normalize_barcode(barcode):
            raise ValidationError({"gtin": "Give the food's barcode (8 to 14 digits)."})
        return Response({"image_url": food_images.image_for_barcode(barcode)})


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
