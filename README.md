# Push Relay

A small, self-hosted **Web Push** notification service — subscribe a browser, store the
subscription, and deliver notifications to it from the server (even with the tab closed) using only
the W3C Web Push standard: **Service Worker + Push API + VAPID**. No native push (APNs/FCM), no
mobile app.

Built to be reusable personal infrastructure: an authenticated `send` API that other apps can call
as their notification backend instead of sending email.

> **Status:** live on Railway over HTTPS. Subscribe → send → receive (tab closed) works end to end,
> with rich payloads, scheduled sends, subscription-lifecycle/`410` cleanup, self-serve demo keys +
> an interactive `/docs`, an installable PWA with app-icon badges, three client SDKs (Python, Node,
> browser — the latter two on npm), and multi-app integration (per-app publishable/secret keys +
> CORS). A worked consumer lives in [`examples/react-demo`](examples/react-demo).

**Architecture:** see [`docs/architecture.md`](docs/architecture.md) for how it's built and how a
notification travels from server to browser. **API:** [`docs/api.md`](docs/api.md) — how other apps
send notifications through Push Relay.

## Stack

- **Django + Django REST Framework** · **PostgreSQL**
- **[`pywebpush`](https://pypi.org/project/pywebpush/)** for the Web Push protocol (VAPID + payload
  encryption)
- Static demo/subscribe page + Service Worker served by the app
- Deployed on **Railway** (HTTPS — required for Web Push's secure context)

## API

Other apps send notifications through a small HTTP API under `/api/v1/` (base URL = your
deployment, e.g. `https://push-relay.demo.bilalhasson.com`).

Explore and run it live at **[`/docs`](https://push-relay.demo.bilalhasson.com/docs)** — an
interactive reference where you authorize with a key and fire every endpoint against your own
browser, with copy-paste cURL / JavaScript / Python / Bash snippets.

| Method & path | Auth | Purpose |
| --- | --- | --- |
| `POST /api/v1/send` | Bearer key | Send (or schedule) a notification to every subscription for a label |
| `POST /api/v1/keys` | none | Mint a self-serve, 24h demo key (scoped to its own subscriptions) |
| `POST /api/v1/subscriptions` | none | Save a browser subscription (optionally bound to a demo key) |
| `DELETE /api/v1/subscriptions?endpoint=…` | none | Unsubscribe one endpoint |
| `GET /api/v1/vapid-public-key` | none | The public `applicationServerKey` |

**Getting a key:** generate a scoped, ephemeral demo key on the **Keys** page (or `POST
/api/v1/keys`) — it can only push to browsers you subscribe with it and expires in 24 hours. The
owner sets a static `PUSH_RELAY_SEND_KEY` for unscoped, production use.

Full reference (fields, responses, examples): [`docs/api.md`](docs/api.md).

## Client SDKs

Drop Push Relay into any app with the client libraries. Two are **published on npm** (public,
anonymous install):

| Package | Registry | Use |
| --- | --- | --- |
| [`@bilalhasson/push-relay`](clients/node) | **npm** | Node/TS backend — send notifications |
| [`@bilalhasson/push-relay-browser`](clients/browser) | **npm** | Browser — subscribe (Service Worker + permission + register) |
| [`push-relay`](clients/python) | pip (from git) | Python backend — send notifications |

```bash
npm install @bilalhasson/push-relay          # backend send (Node)
npm install @bilalhasson/push-relay-browser  # browser subscribe
```

A worked, deployed integration — a separate React app that subscribes and sends through Push Relay —
lives in [`examples/react-demo`](examples/react-demo)
([live demo](https://react-demo-production-79b0.up.railway.app)). Each package publishes via its
`PUBLISH.md`.

## Roadmap

Deploy-first walking skeleton → the core subscribe→send→receive loop → subscription lifecycle
(incl. `410 Gone` cleanup) → rich notification payloads → an authenticated send API → scheduled
pushes → self-serve scoped demo keys + interactive API docs → Python / Node / browser client SDKs →
installable PWA + app-icon badges → multi-app integration (per-app keys + CORS).

## Web Push notes

- Requires a **secure context (HTTPS)**; `localhost` is exempt for local development.
- **iOS**: Web Push works only for sites added to the Home Screen as a PWA (iOS 16.4+); plain Safari
  tabs are unsupported. This project targets desktop + Android Chrome/Firefox/Edge.
