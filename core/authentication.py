import hmac

from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import ApiKey, App


class ServicePrincipal:
    """Minimal authenticated principal for a keyed service caller (no user model)."""

    is_authenticated = True


SERVICE_PRINCIPAL = ServicePrincipal()


class SendKeyAuthentication(BaseAuthentication):
    """Static bearer-key auth for the send API.

    ``Authorization: Bearer <PUSH_RELAY_SEND_KEY>``. Missing header → unauthenticated (DRF returns
    401 because ``authenticate_header`` is set); present-but-wrong → 401. Comparison is
    constant-time. Fails closed if no key is configured server-side.
    """

    keyword = "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        prefix = self.keyword + " "
        if not header.startswith(prefix):
            return None  # no credentials → IsAuthenticated denies with 401

        provided = header[len(prefix) :].strip()

        # Owner's static key — unrestricted (real consumers like the uptime monitor). request.auth
        # is None to signal "no scope".
        expected = settings.PUSH_RELAY_SEND_KEY
        if expected and hmac.compare_digest(provided, expected):
            return (SERVICE_PRINCIPAL, None)

        # Per-app secret key (`psk_…`) — request.auth carries the App so the send path can scope to
        # that app's own subscriptions only.
        app = App.resolve_secret(provided)
        if app is not None:
            return (SERVICE_PRINCIPAL, app)

        # Self-serve demo key — request.auth carries the ApiKey so the send path can scope to its
        # own subscriptions only.
        api_key = ApiKey.resolve(provided)
        if api_key is not None:
            return (SERVICE_PRINCIPAL, api_key)

        raise AuthenticationFailed("Invalid or expired API key.")

    def authenticate_header(self, request):
        # Presence of this makes DRF respond 401 (not 403) when unauthenticated.
        return self.keyword


class SendKeyScheme(OpenApiAuthenticationExtension):
    """Advertise the send auth as HTTP Bearer so Swagger UI shows an Authorize field."""

    target_class = "core.authentication.SendKeyAuthentication"
    name = "SendKey"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "description": "Owner static key, a self-serve demo key (from /keys), or a registered "
            "app's secret key (`psk_…`).",
        }
