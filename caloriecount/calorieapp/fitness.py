"""Fitness app connections: OAuth sign-in and workout import.

Providers with a web API sign in with OAuth 2.0 from the browser and are
pulled by the backend:

* Strava (https://developers.strava.com/docs/)
* Fitbit / Pixel Watch through the Google Health API
  (https://developers.google.com/health). It replaced the Fitbit Web API,
  which was turned off on 2026-11-02.

Apple Health has no web API: HealthKit data only lives on the iPhone. The iOS
app reads it there and posts workouts to ``/api/workouts/import/``, and so can
an Android app reading Health Connect.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.core import signing
from django.db import transaction
from django.utils import timezone

from . import activities
from .models import DailySteps, FitnessConnection, WorkoutEntry, WorkoutSource, body_weight_kg

TIMEOUT_SECONDS = 15
STATE_SALT = "calorieapp.fitness.oauth"
STATE_MAX_AGE = 15 * 60
MAX_SYNC_DAYS = 90
# Strava's summary list has no calories, so we fetch details for at most this many new activities per sync
# (Strava's default limit is 100 read requests per 15 minutes).
STRAVA_DETAIL_LIMIT = 30


class FitnessError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    authorize_url: str
    token_url: str
    scope: str
    client_id_setting: str
    client_secret_setting: str
    extra_authorize_params: tuple[tuple[str, str], ...] = ()
    scope_separator: str = " "

    @property
    def client_id(self) -> str:
        return getattr(settings, self.client_id_setting, "")

    @property
    def client_secret(self) -> str:
        return getattr(settings, self.client_secret_setting, "")

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret)


STRAVA = Provider(
    id=WorkoutSource.STRAVA,
    name="Strava",
    authorize_url="https://www.strava.com/oauth/authorize",
    token_url="https://www.strava.com/oauth/token",
    scope="read,activity:read_all",
    scope_separator=",",
    client_id_setting="STRAVA_CLIENT_ID",
    client_secret_setting="STRAVA_CLIENT_SECRET",
    extra_authorize_params=(("approval_prompt", "auto"),),
)

GOOGLE_HEALTH = Provider(
    id=WorkoutSource.GOOGLE_HEALTH,
    name="Fitbit / Google Health",
    authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
    token_url="https://oauth2.googleapis.com/token",
    scope="https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
    client_id_setting="GOOGLE_HEALTH_CLIENT_ID",
    client_secret_setting="GOOGLE_HEALTH_CLIENT_SECRET",
    # offline + consent so Google returns a refresh token.
    extra_authorize_params=(("access_type", "offline"), ("prompt", "consent"), ("include_granted_scopes", "true")),
)

OAUTH_PROVIDERS = {STRAVA.id: STRAVA, GOOGLE_HEALTH.id: GOOGLE_HEALTH}

# Apps that sync from a phone instead of a web API.
DEVICE_PROVIDERS = {
    WorkoutSource.APPLE_HEALTH: "Apple Health",
    WorkoutSource.HEALTH_CONNECT: "Health Connect (Android)",
}


def get_oauth_provider(provider_id: str) -> Provider:
    provider = OAUTH_PROVIDERS.get(provider_id)
    if provider is None:
        raise FitnessError("Unknown fitness app.", status=404)
    if not provider.configured:
        raise FitnessError(
            f"{provider.name} isn't set up on this server. Add its client id and secret to .env (see .env.example).",
            status=503,
        )
    return provider


# ---- OAuth ------------------------------------------------------------------


def make_state(user_id: int, provider_id: str) -> str:
    return signing.dumps({"u": user_id, "p": provider_id}, salt=STATE_SALT)


def read_state(state: str, provider_id: str) -> int:
    try:
        data = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE)
    except signing.BadSignature:
        raise FitnessError("The sign-in link expired or was changed. Try connecting again.", status=400)
    if data.get("p") != provider_id:
        raise FitnessError("The sign-in response was for a different app.", status=400)
    return data["u"]


def authorize_url(provider: Provider, redirect_uri: str, state: str) -> str:
    params = {
        "client_id": provider.client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": provider.scope,
        "state": state,
        **dict(provider.extra_authorize_params),
    }
    return f"{provider.authorize_url}?{urlencode(params)}"


def _post_token(provider: Provider, data: dict) -> dict:
    payload = {"client_id": provider.client_id, "client_secret": provider.client_secret, **data}
    try:
        response = requests.post(provider.token_url, data=payload, timeout=TIMEOUT_SECONDS)
    except requests.RequestException:
        raise FitnessError(f"Couldn't reach {provider.name}. Try again in a minute.")
    if response.status_code >= 400:
        raise FitnessError(f"{provider.name} refused the sign-in ({response.status_code}). Try connecting again.", 400)
    return response.json()


def _save_tokens(connection: FitnessConnection, tokens: dict) -> None:
    connection.access_token = tokens["access_token"]
    # Google only sends a refresh token on the first consent; keep the old one otherwise.
    connection.refresh_token = tokens.get("refresh_token") or connection.refresh_token
    if tokens.get("expires_at"):
        connection.expires_at = datetime.datetime.fromtimestamp(tokens["expires_at"], tz=datetime.timezone.utc)
    elif tokens.get("expires_in"):
        connection.expires_at = timezone.now() + datetime.timedelta(seconds=int(tokens["expires_in"]))
    if tokens.get("scope"):
        connection.scope = tokens["scope"][:500]


def exchange_code(provider: Provider, user, code: str, redirect_uri: str, granted_scope: str = "") -> FitnessConnection:
    if provider.id == STRAVA.id and granted_scope and "activity:read" not in granted_scope:
        raise FitnessError("Strava needs permission to read your activities. Connect again and leave that box ticked.", 400)
    tokens = _post_token(
        provider, {"code": code, "grant_type": "authorization_code", "redirect_uri": redirect_uri}
    )
    connection, _ = FitnessConnection.objects.get_or_create(user=user, provider=provider.id)
    _save_tokens(connection, tokens)
    if granted_scope and not tokens.get("scope"):
        connection.scope = granted_scope[:500]
    athlete = tokens.get("athlete") or {}
    if athlete.get("id"):
        connection.external_user_id = str(athlete["id"])
    connection.save()
    return connection


def access_token(connection: FitnessConnection) -> str:
    """A valid access token, refreshing it first if it's about to expire."""
    soon = timezone.now() + datetime.timedelta(minutes=2)
    if connection.expires_at and connection.expires_at > soon:
        return connection.access_token
    if not connection.refresh_token:
        if connection.access_token and not connection.expires_at:
            return connection.access_token
        raise FitnessError("This connection expired. Disconnect and connect again.", 401)
    provider = OAUTH_PROVIDERS[connection.provider]
    tokens = _post_token(provider, {"grant_type": "refresh_token", "refresh_token": connection.refresh_token})
    _save_tokens(connection, tokens)
    connection.save(update_fields=["access_token", "refresh_token", "expires_at", "scope"])
    return connection.access_token


def revoke(connection: FitnessConnection) -> None:
    """Best effort: tell the app we no longer want access. Local data is removed either way."""
    try:
        if connection.provider == STRAVA.id and connection.access_token:
            requests.post(
                "https://www.strava.com/oauth/deauthorize",
                data={"access_token": connection.access_token},
                timeout=TIMEOUT_SECONDS,
            )
        elif connection.provider == GOOGLE_HEALTH.id and (connection.refresh_token or connection.access_token):
            requests.post(
                "https://oauth2.googleapis.com/revoke",
                data={"token": connection.refresh_token or connection.access_token},
                timeout=TIMEOUT_SECONDS,
            )
    except requests.RequestException:
        pass


# ---- Fetching workouts ------------------------------------------------------


def _get(url: str, token: str, params: dict | None = None, provider_name: str = "the fitness app") -> dict | list:
    try:
        response = requests.get(
            url, params=params, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException:
        raise FitnessError(f"Couldn't reach {provider_name}. Try again in a minute.")
    if response.status_code == 401:
        raise FitnessError(f"{provider_name} signed us out. Disconnect and connect again.", 401)
    if response.status_code == 403:
        raise FitnessError(f"{provider_name} didn't give permission to read workouts. Connect again.", 403)
    if response.status_code == 429:
        raise FitnessError(f"{provider_name} rate limit hit. Try syncing again in 15 minutes.", 503)
    if response.status_code >= 400:
        raise FitnessError(f"{provider_name} returned an error ({response.status_code}).")
    return response.json()


def _parse_local_date(value: str) -> datetime.date:
    return datetime.date.fromisoformat(value[:10])


def _parse_datetime(value: str | None) -> datetime.datetime | None:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _seconds(duration: str | None) -> float:
    """Google duration strings look like ``"1830s"`` or ``"1830.5s"``."""
    if not duration:
        return 0.0
    try:
        return float(duration.rstrip("s"))
    except ValueError:
        return 0.0


def strava_workouts(connection: FitnessConnection, since: datetime.date, weight_kg: float) -> list[dict]:
    token = access_token(connection)
    base = settings.STRAVA_API_BASE.rstrip("/")
    after = int(datetime.datetime.combine(since, datetime.time.min, tzinfo=datetime.timezone.utc).timestamp())
    known_calories = dict(
        WorkoutEntry.objects.filter(user=connection.user, source=STRAVA.id, calories__gt=0).values_list(
            "external_id", "calories"
        )
    )

    summaries: list[dict] = []
    for page in range(1, 5):
        batch = _get(f"{base}/athlete/activities", token, {"after": after, "per_page": 100, "page": page}, "Strava")
        summaries.extend(batch)
        if len(batch) < 100:
            break

    workouts = []
    detail_calls = 0
    for item in summaries:
        external_id = str(item["id"])
        activity_id = activities.STRAVA_TYPES.get(item.get("sport_type") or item.get("type") or "", "other")
        minutes = (item.get("moving_time") or item.get("elapsed_time") or 0) / 60
        calories = known_calories.get(external_id) or 0
        if not calories and item.get("kilojoules"):
            # Rides with power: mechanical kJ is about equal to kcal burned (~24% efficiency).
            calories = item["kilojoules"]
        if not calories and detail_calls < STRAVA_DETAIL_LIMIT:
            # Only the detailed activity has `calories`.
            detail_calls += 1
            detail = _get(f"{base}/activities/{external_id}", token, None, "Strava")
            calories = detail.get("calories") or 0
        if not calories:
            calories = activities.estimate_calories(activity_id, minutes, weight_kg)
        distance = item.get("distance")
        workouts.append(
            {
                "external_id": external_id,
                "activity": activity_id,
                "name": item.get("name") or activities.get(activity_id).label,
                "date": _parse_local_date(item.get("start_date_local") or item["start_date"]),
                "started_at": _parse_datetime(item.get("start_date")),
                "duration_minutes": round(minutes, 1),
                "calories": round(float(calories), 1),
                "distance_km": round(distance / 1000, 2) if distance else None,
            }
        )
    return workouts


def google_health_workouts(connection: FitnessConnection, since: datetime.date, weight_kg: float) -> list[dict]:
    token = access_token(connection)
    url = f"{settings.GOOGLE_HEALTH_API_BASE.rstrip('/')}/users/me/dataTypes/exercise/dataPoints"
    params = {"filter": f'exercise.interval.civil_start_time >= "{since.isoformat()}"', "pageSize": 100}
    workouts = []
    for _ in range(10):
        data = _get(url, token, params, "Google Health")
        for point in data.get("dataPoints", []):
            exercise = point.get("exercise") or {}
            interval = exercise.get("interval") or {}
            civil = (interval.get("civilStartTime") or {}).get("date")
            if civil:
                day = datetime.date(civil["year"], civil["month"], civil["day"])
            elif interval.get("startTime"):
                day = _parse_local_date(interval["startTime"])
            else:
                continue
            started = _parse_datetime(interval.get("startTime"))
            ended = _parse_datetime(interval.get("endTime"))
            seconds = _seconds(exercise.get("activeDuration"))
            if not seconds and started and ended:
                seconds = (ended - started).total_seconds()
            minutes = seconds / 60
            activity_id = activities.from_keyword(exercise.get("exerciseType", ""))
            metrics = exercise.get("metricsSummary") or {}
            calories = metrics.get("caloriesKcal") or activities.estimate_calories(activity_id, minutes, weight_kg)
            distance_mm = metrics.get("distanceMillimeters")
            workouts.append(
                {
                    "external_id": point.get("name") or f"{interval.get('startTime')}:{exercise.get('exerciseType')}",
                    "activity": activity_id,
                    "name": exercise.get("displayName") or activities.get(activity_id).label,
                    "date": day,
                    "started_at": started,
                    "duration_minutes": round(minutes, 1),
                    "calories": round(float(calories), 1),
                    "distance_km": round(distance_mm / 1_000_000, 2) if distance_mm else None,
                }
            )
        token_ = data.get("nextPageToken")
        if not token_:
            break
        params = {**params, "pageToken": token_}
    return workouts


def google_health_steps(connection: FitnessConnection, since: datetime.date) -> list[dict]:
    """Daily step totals from the steps daily roll-up."""
    token = access_token(connection)
    url = f"{settings.GOOGLE_HEALTH_API_BASE.rstrip('/')}/users/me/dataTypes/steps/dataPoints:dailyRollUp"
    end = timezone.localdate() + datetime.timedelta(days=1)

    def civil(day):
        return {"date": {"year": day.year, "month": day.month, "day": day.day}}

    body = {"range": {"start": civil(since), "end": civil(end)}, "windowSizeDays": 1, "pageSize": 90}
    try:
        response = requests.post(
            url, json=body, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException:
        raise FitnessError("Couldn't reach Google Health. Try again in a minute.")
    if response.status_code >= 400:
        raise FitnessError(f"Google Health returned an error reading steps ({response.status_code}).")
    days = []
    for point in response.json().get("rollupDataPoints", []):
        date = (point.get("civilStartTime") or {}).get("date")
        count = (point.get("steps") or {}).get("countSum")
        if date and count is not None:
            days.append({"date": datetime.date(date["year"], date["month"], date["day"]), "steps": int(count)})
    return days


WORKOUT_FETCHERS = {STRAVA.id: strava_workouts, GOOGLE_HEALTH.id: google_health_workouts}
# Strava doesn't record daily steps.
STEP_FETCHERS = {GOOGLE_HEALTH.id: google_health_steps}


@transaction.atomic
def save_imports(user, source: str, workouts: list[dict], steps: list[dict] | None = None) -> dict:
    """Insert or update imported workouts (matched on source + external_id) and daily steps (source + date)."""
    created = updated = 0
    for workout in workouts:
        fields = {key: value for key, value in workout.items() if key != "external_id"}
        _, was_created = WorkoutEntry.objects.update_or_create(
            user=user, source=source, external_id=workout["external_id"], defaults=fields
        )
        if was_created:
            created += 1
        else:
            updated += 1
    for day in steps or []:
        DailySteps.objects.update_or_create(user=user, source=source, date=day["date"], defaults={"steps": day["steps"]})
    connection, _ = FitnessConnection.objects.get_or_create(user=user, provider=source)
    connection.last_synced_at = timezone.now()
    connection.save(update_fields=["last_synced_at"])
    return {"created": created, "updated": updated, "step_days": len(steps or [])}


def sync(connection: FitnessConnection, days: int = 30) -> dict:
    days = max(1, min(days, MAX_SYNC_DAYS))
    since = timezone.localdate() - datetime.timedelta(days=days - 1)
    weight_kg = body_weight_kg(connection.user)
    workouts = WORKOUT_FETCHERS[connection.provider](connection, since, weight_kg)
    step_fetcher = STEP_FETCHERS.get(connection.provider)
    steps = step_fetcher(connection, since) if step_fetcher else []
    return save_imports(connection.user, connection.provider, workouts, steps)
