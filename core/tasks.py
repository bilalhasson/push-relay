"""Procrastinate background tasks.

Procrastinate is a Postgres-backed task queue (no Redis, no separate beat) — it uses the same
database, and a single always-on worker processes deferred jobs at their scheduled time. The send
task just wraps the existing `send_to_label`, so scheduled and immediate sends share one path.
"""

from procrastinate.contrib.django import app

from .services import send_to_label


@app.task(name="send_notification")
def send_notification(
    label, notification, ttl=None, urgency=None, api_key_id=None, app_id=None
) -> dict:
    from .models import ApiKey, App

    api_key = None
    if api_key_id is not None:
        api_key = ApiKey.objects.filter(pk=api_key_id).first()
        if api_key is None:
            # Scoped (demo) send, but the key expired/was pruned before firing — send to nothing.
            return {"sent": 0, "removed": 0, "failed": 0}

    scoped_app = None
    if app_id is not None:
        scoped_app = App.objects.filter(pk=app_id).first()
        if scoped_app is None:
            # Scoped (app) send, but the app was deleted/deactivated before firing — send nothing.
            return {"sent": 0, "removed": 0, "failed": 0}

    return send_to_label(
        label, notification, ttl=ttl, urgency=urgency, api_key=api_key, app=scoped_app
    )


@app.periodic(cron="0 * * * *")  # hourly
@app.task(name="prune_expired_keys")
def prune_expired_keys(timestamp: int) -> int:
    """Delete expired self-serve keys (cascades to their subscriptions). Returns count removed."""
    from .models import ApiKey

    return ApiKey.prune_expired()
