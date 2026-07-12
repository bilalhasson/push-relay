# Push Relay — API reference

The HTTP API other apps use to send browser notifications through Push Relay. Base URL is your
deployment, e.g. `https://push-relay.demo.bilalhasson.com`. All routes are under `/api/v1/`.

There's an **interactive reference at [`/docs`](https://push-relay.demo.bilalhasson.com/docs)** —
authorize with a key, run every endpoint against your own browser, and copy ready-made
cURL / JavaScript / Python / Bash snippets. The machine-readable OpenAPI schema is at
`/api/v1/schema/`.

## Authentication

The **send** endpoint takes a bearer key:

```
Authorization: Bearer <key>
```

Three kinds of key are accepted:

- **Owner key** — the static `PUSH_RELAY_SEND_KEY` set server-side (env var). Unscoped: it can send
  to any label. Used by trusted consumers (e.g. the uptime monitor).
- **App secret key** (`psk_…`) — a registered app's backend key (provisioned by the owner via
  `manage.py create_app`). Non-expiring and **scoped** to that app's own subscriptions. Its paired
  **publishable key** (`ppk_…`) is browser-safe and only *registers* subscriptions (see below).
  Secret keys are hashed at rest. Browser-direct registration (cross-origin, from another app's
  site) works when that origin is in the app's `allowed_origins` — those endpoints answer CORS for
  allow-listed origins. A backend relay (no `Origin`) needs no CORS.
- **Self-serve demo key** (`prk_…`) — minted by anyone via `POST /api/v1/keys` (or the Keys page).
  Namespaced and **scoped**: it can only push to the subscriptions created with it, and it expires
  after 24 hours. Keys are hashed at rest.

Missing or wrong key → **401**; comparison is constant-time. The subscription and key endpoints
below are unauthenticated + same-origin (used by the demo/Keys pages and self-serve callers).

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
| `notification.actionUrls` | | `{ "<action>": "<url>" }` — per-button click target; falls back to `url` |
| `notification.badgeCount` | | app-icon badge number on installed PWAs (Android/desktop, iOS 16.4+); `0` clears |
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

## `POST /api/v1/keys`

Mint a self-serve demo key. No auth; rate-limited (10/hour per client). The raw key is returned
**once** — it's stored only as a hash.

```
POST /api/v1/keys
→ 201 { "key": "prk_…", "prefix": "prk_…", "label": "demo-…", "expires_at": "…" }
```

Send with it (`Authorization: Bearer <key>`) and it reaches only the subscriptions you registered
under it (see the `key` field below). It expires 24 hours after creation.

## Subscription endpoints (used by the demo/Keys pages)

- `GET /api/v1/vapid-public-key` → `{ "publicKey": "<applicationServerKey>" }`
- `POST /api/v1/subscriptions` — body `{ "label", "subscription": <PushSubscription JSON>, "key"? }`
  → `201`. Pass a demo `key` to bind the subscription to it (the label is namespaced to the key).
- `DELETE /api/v1/subscriptions?endpoint=<endpoint>` → `204` (idempotent unsubscribe; the endpoint
  is a query parameter).
