# Push Relay — API reference

The HTTP API other apps use to send browser notifications through Push Relay. Base URL is your
deployment, e.g. `https://push-relay.demo.bilalhasson.com`. All routes are under `/api/v1/`.

## Authentication

The **send** endpoint requires a static bearer key:

```
Authorization: Bearer <PUSH_RELAY_SEND_KEY>
```

`PUSH_RELAY_SEND_KEY` is set server-side (env var). Missing or wrong key → **401**. The key is
compared in constant time. (The subscription endpoints below are unauthenticated + same-origin,
used by the demo page itself.)

## `POST /api/v1/send`

Deliver a notification to **every** live subscription for a `label`.

**Request body** (JSON):

| Field | Required | Notes |
| --- | --- | --- |
| `label` | ✔ | subscriber label to send to |
| `notification.title` | ✔ | notification title |
| `notification.body` | | body text |
| `notification.url` | | click-to-open URL (defaults to `/`) |
| `notification.icon` / `badge` / `image` | | asset URLs (`image` Chrome/Android only) |
| `notification.actions` | | `[{ "action", "title" }]` — buttons (Chrome/Firefox/Edge; ignored on Safari) |
| `notification.tag` | | collapse key (a new one with the same tag replaces the old) |
| `ttl` | | seconds the push service should retry (transport) |
| `urgency` | | `very-low` \| `low` \| `normal` \| `high` (transport) |
| `send_at` | | ISO-8601 datetime — deliver **at** this time instead of now |
| `delay_seconds` | | integer — deliver **in** this many seconds (use one of `send_at`/`delay_seconds`) |

**Responses**

- `202 Accepted`, immediate send → `{ "sent": <n>, "removed": <n>, "failed": <n> }`. `removed` =
  dead subscriptions (410/404) cleaned up during the send.
- `202 Accepted`, scheduled (`send_at`/`delay_seconds`) → `{ "scheduled": true }`. A background
  worker (Procrastinate) delivers it at the requested time; counts aren't known yet.
- `400` — invalid body (missing `title`, or both `send_at` and `delay_seconds`).
- `401` — missing/invalid `Authorization`.

> **No delivery/read receipt.** `202`/`sent` means the push service *accepted* the message, not
> that it was displayed — extensions and OS Focus/DND can suppress display silently. See
> `architecture.md` → Browser support & limitations.

### Example — `curl`

```bash
curl -X POST https://push-relay.demo.bilalhasson.com/api/v1/send \
  -H "Authorization: Bearer $PUSH_RELAY_SEND_KEY" \
  -H "Content-Type: application/json" \
  -d '{
        "label": "bilal",
        "notification": {
          "title": "Site down",
          "body": "api.example.com is not responding",
          "url": "https://status.example.com"
        },
        "urgency": "high"
      }'
```

### Example — Python (a consuming app)

```python
import os, requests

requests.post(
    "https://push-relay.demo.bilalhasson.com/api/v1/send",
    headers={"Authorization": f"Bearer {os.environ['PUSH_RELAY_SEND_KEY']}"},
    json={"label": "bilal", "notification": {"title": "Deploy finished", "url": "/"}},
    timeout=10,
).raise_for_status()
```

## Subscription endpoints (used by the demo page)

- `GET /api/v1/vapid-public-key` → `{ "publicKey": "<applicationServerKey>" }`
- `POST /api/v1/subscriptions` — body `{ "label", "subscription": <PushSubscription JSON> }` → `201`
- `DELETE /api/v1/subscriptions` — body `{ "endpoint" }` → `204` (idempotent unsubscribe)

## Not yet

- **Per-app scoped keys** (today: one shared static key). 
- **Scheduled/delayed sends** (Phase 5 — Celery).
