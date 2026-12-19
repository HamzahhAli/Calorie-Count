"""Client for the calorie-count-model service (AI meal suggestions).

The service asks Claude what the user can still eat today. Claude looks foods up through this
server's /api/lookup/ (using the user's own token, forwarded in X-User-Token) and the service
re-checks the calories of its picks before answering.
"""

import requests
from django.conf import settings


class SuggestionError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def request_suggestions(payload: dict, user_token: str) -> dict:
    if not settings.MODEL_SERVICE_URL:
        raise SuggestionError("Meal suggestions aren't set up on this server (MODEL_SERVICE_URL is empty).", 503)
    headers = {"X-User-Token": user_token}
    if settings.MODEL_SERVICE_KEY:
        headers["X-Service-Key"] = settings.MODEL_SERVICE_KEY
    try:
        response = requests.post(
            f"{settings.MODEL_SERVICE_URL}/suggest",
            json=payload,
            headers=headers,
            timeout=settings.MODEL_SERVICE_TIMEOUT,
        )
    except requests.Timeout as exc:
        raise SuggestionError("The suggestion service took too long. Try again.", 504) from exc
    except requests.RequestException as exc:
        raise SuggestionError(f"Could not reach the suggestion service: {exc.__class__.__name__}") from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise SuggestionError("The suggestion service returned invalid JSON.") from exc
    if response.status_code >= 400:
        detail = data.get("detail") if isinstance(data, dict) else None
        status = response.status_code if response.status_code in (422, 503, 504) else 502
        raise SuggestionError(detail if isinstance(detail, str) else "The suggestion service failed.", status)
    return data
