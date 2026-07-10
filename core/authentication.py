import hmac

from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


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
        expected = settings.PUSH_RELAY_SEND_KEY
        if not expected or not hmac.compare_digest(provided, expected):
            raise AuthenticationFailed("Invalid API key.")

        # Authenticated as a keyed service caller (no user model involved).
        return (SERVICE_PRINCIPAL, None)

    def authenticate_header(self, request):
        # Presence of this makes DRF respond 401 (not 403) when unauthenticated.
        return self.keyword
