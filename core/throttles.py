from rest_framework.throttling import AnonRateThrottle


class KeyGenThrottle(AnonRateThrottle):
    """Rate-limit self-serve key generation per client (keeps the public demo tidy)."""

    scope = "keygen"
