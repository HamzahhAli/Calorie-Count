from django.conf import settings
from django.http import HttpResponse


class SimpleCorsMiddleware:
    """Adds CORS headers for origins in settings.CORS_ALLOWED_ORIGINS on /api/ routes.

    Kept tiny on purpose; the API uses token auth (no cookies), so no
    credentials header is needed.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed = origin and request.path.startswith("/api/") and origin in settings.CORS_ALLOWED_ORIGINS
        if allowed and request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response["Vary"] = "Origin"
        return response
