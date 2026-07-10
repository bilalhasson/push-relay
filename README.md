# Push Relay

A small, self-hosted **Web Push** notification service — subscribe a browser, store the
subscription, and deliver notifications to it from the server (even with the tab closed) using only
the W3C Web Push standard: **Service Worker + Push API + VAPID**. No native push (APNs/FCM), no
mobile app.

Built to be reusable personal infrastructure: an authenticated `send` API that other apps can call
as their notification backend instead of sending email.

> **Status:** in active development. The core loop works — a browser can subscribe and receive a
> server-sent notification with the tab closed. Deployed on Railway over HTTPS.

**Architecture:** see [`docs/architecture.md`](docs/architecture.md) for how it's built and how a
notification travels from server to browser. **API:** [`docs/api.md`](docs/api.md) — how other apps
send notifications through Push Relay.

## Stack

- **Django + Django REST Framework** · **PostgreSQL**
- **[`pywebpush`](https://pypi.org/project/pywebpush/)** for the Web Push protocol (VAPID + payload
  encryption)
- Static demo/subscribe page + Service Worker served by the app
- Deployed on **Railway** (HTTPS — required for Web Push's secure context)

## Roadmap

Deploy-first walking skeleton → the core subscribe→send→receive loop → subscription lifecycle
(incl. `410 Gone` cleanup) → rich notification payloads → an authenticated send API → optional
scheduled pushes.

## Web Push notes

- Requires a **secure context (HTTPS)**; `localhost` is exempt for local development.
- **iOS**: Web Push works only for sites added to the Home Screen as a PWA (iOS 16.4+); plain Safari
  tabs are unsupported. This project targets desktop + Android Chrome/Firefox/Edge.
