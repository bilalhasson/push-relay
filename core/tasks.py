"""Procrastinate background tasks.

Procrastinate is a Postgres-backed task queue (no Redis, no separate beat) — it uses the same
database, and a single always-on worker processes deferred jobs at their scheduled time. The send
task just wraps the existing `send_to_label`, so scheduled and immediate sends share one path.
"""

from procrastinate.contrib.django import app

from .services import send_to_label


@app.task(name="send_notification")
def send_notification(label: str, notification: dict, ttl=None, urgency=None) -> dict:
    return send_to_label(label, notification, ttl=ttl, urgency=urgency)
