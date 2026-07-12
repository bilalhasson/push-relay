"""Per-app CORS for the browser-direct integration path (Phase 10b).

A registered App's *publishable* key lets a browser register subscriptions cross-origin (mode A).
The browser enforces CORS, so those two endpoints must answer preflight + echo the origin — but
only for origins an app has allow-listed.

Scoping note: a CORS preflight (OPTIONS) carries no request body, so the publishable key isn't
available yet. We therefore allow any origin present in *some* active app's ``allowed_origins`` (the
union); the publishable key in the actual request body is what binds a subscription to a specific
app. Non-browser callers (mode B backend relay) send no ``Origin`` and are unaffected.
"""

from django.http import HttpResponse

from .models import App

CORS_PATHS = ("/api/v1/subscriptions", "/api/v1/vapid-public-key")


class AppCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        cors_path = request.path in CORS_PATHS
        allowed = bool(origin) and cors_path and self._origin_allowed(origin)

        # Preflight — answer here so it never reaches the view (or CSRF/Common).
        if request.method == "OPTIONS" and cors_path and origin:
            response = HttpResponse(status=204)
            response["Vary"] = "Origin"
            if allowed:
                self._apply(response, origin)
            return response

        response = self.get_response(request)
        if cors_path and origin:
            response["Vary"] = "Origin"
        if allowed:
            self._apply(response, origin)
        return response

    @staticmethod
    def _origin_allowed(origin: str) -> bool:
        # Admin-provisioned apps are few; a scan is fine (and DB-portable vs a JSON containment
        # query). Cache later if the app count ever grows. Compare with trailing slashes stripped —
        # an Origin header never has one, but an allow-list entry easily can.
        for app in App.objects.filter(active=True).only("allowed_origins"):
            if any(origin == o.rstrip("/") for o in (app.allowed_origins or [])):
                return True
        return False

    @staticmethod
    def _apply(response, origin: str) -> None:
        response["Access-Control-Allow-Origin"] = origin
        response["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        response["Access-Control-Allow-Headers"] = "Content-Type"
        response["Access-Control-Max-Age"] = "86400"
