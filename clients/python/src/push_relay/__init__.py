"""Python client for the Push Relay Web Push send API.

from push_relay import PushRelay

pr = PushRelay("https://push-relay.demo.bilalhasson.com", key="prk_…")
pr.send("alerts", title="Site down", body="api is not responding", urgency="high")
"""

from __future__ import annotations

from .client import PushRelay
from .errors import PushRelayAuthError, PushRelayError, PushRelayValidationError
from .models import Notification, SendResult

__all__ = [
    "PushRelay",
    "Notification",
    "SendResult",
    "PushRelayError",
    "PushRelayAuthError",
    "PushRelayValidationError",
]

__version__ = "0.2.0"
