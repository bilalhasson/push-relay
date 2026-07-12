"""Server-side Web Push sending.

Kept as a standalone service (not in a view) so the on-request send, the dev
management command, and — later — a Celery task and the authenticated send API
can all reuse the exact same path.
"""

import json

from django.conf import settings
from pywebpush import WebPushException, webpush

from .models import Subscription


def send_to_subscription(
    subscription: Subscription,
    notification: dict,
    *,
    ttl: int | None = None,
    urgency: str | None = None,
) -> str:
    """Send one notification. Returns "sent", "removed" (dead sub, deleted), or "failed".

    ``notification`` is forwarded verbatim as the JSON payload (title, body, icon, badge,
    image, url, actions, tag …) — the Service Worker decides how to render it. ``ttl`` and
    ``urgency`` are Web Push transport controls, not payload.
    """
    headers = {"Urgency": urgency} if urgency else None
    try:
        webpush(
            subscription_info=subscription.as_subscription_info(),
            data=json.dumps(notification),
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            # Fresh claims dict per call: pywebpush mutates it (adds aud/exp per endpoint).
            vapid_claims={"sub": settings.VAPID_CLAIMS_SUB},
            ttl=ttl if ttl is not None else 0,
            headers=headers,
        )
        return "sent"
    except WebPushException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (404, 410):
            # Subscription expired / gone — clean it up so we never retry it.
            subscription.delete()
            return "removed"
        return "failed"


def send_to_label(
    label: str,
    notification: dict,
    *,
    ttl: int | None = None,
    urgency: str | None = None,
    api_key=None,
    app=None,
) -> dict:
    """Send to every live subscription for a label. Returns per-outcome counts.

    ``api_key`` scopes to a demo key's own subscriptions; ``app`` scopes to a registered app's own
    subscriptions. When both are None (the owner's static key), no ownership filter is applied.
    """
    subs = Subscription.objects.filter(label=label)
    if api_key is not None:
        subs = subs.filter(api_key=api_key)
    if app is not None:
        subs = subs.filter(app=app)
    counts = {"sent": 0, "removed": 0, "failed": 0}
    for subscription in subs:
        counts[send_to_subscription(subscription, notification, ttl=ttl, urgency=urgency)] += 1
    return counts
