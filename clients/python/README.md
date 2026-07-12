# push-relay (Python client)

A tiny, typed Python client for the [Push Relay](https://push-relay.demo.bilalhasson.com) Web Push
send API — so an app sends notifications with one call instead of hand-rolling HTTP.

## Install

```bash
pip install "push-relay @ git+https://github.com/bilalhasson/push-relay.git@main#subdirectory=clients/python"
```

## Usage

```python
from push_relay import PushRelay, Notification

pr = PushRelay("https://push-relay.demo.bilalhasson.com", key="prk_…")

# send now
result = pr.send(
    "alerts",
    title="Site down",
    body="api.example.com is not responding",
    url="https://status.example.com",
    urgency="high",
)
print(result.sent, result.removed, result.failed)

# rich payload (icon/badge/image, action buttons + per-button URLs, app-icon badge count)
pr.send("alerts", Notification(
    title="Deploy finished",
    body="web @ v1.4.2 is live",
    icon="/static/icon-192.png",
    actions=[{"action": "view", "title": "View"}],
    action_urls={"view": "https://example.com/deploys/1421"},
    badge_count=3,  # sent as badgeCount; shows on the installed PWA icon (0 clears)
))

# schedule
pr.send("alerts", title="Stand-up", delay_seconds=300)
from datetime import datetime
pr.send("alerts", title="Report", send_at=datetime(2026, 7, 11, 9, 0))

# self-serve demo key (no auth; returned once)
key = PushRelay.generate_key("https://push-relay.demo.bilalhasson.com")["key"]
```

## Behaviour

- `send(...)` returns a `SendResult` — immediate sends fill `sent` / `removed` / `failed`; a
  scheduled send sets `scheduled=True`.
- Errors: `PushRelayAuthError` (401), `PushRelayValidationError` (400, carries the server message),
  `PushRelayError` (base / other).
- Transient failures (network, 5xx) are retried with backoff (`retries=`, default 2). `timeout=`
  defaults to 10s.
- Only dependency is `requests`.

The interactive API reference is at `/docs` on any deployment.
