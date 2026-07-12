# push-relay (Node / TypeScript client)

A tiny, typed Node client for the [Push Relay](https://push-relay.demo.bilalhasson.com) Web Push
send API. Zero runtime dependencies — uses the global `fetch` (Node 18+).

## Install

Published to **GitHub Packages**. Point the `@bilalhasson` scope at that registry with an `.npmrc`
(GitHub Packages needs a token even for public packages — a PAT with `read:packages`):

```ini
# .npmrc
@bilalhasson:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=${NODE_AUTH_TOKEN}
```

```bash
export NODE_AUTH_TOKEN=<github PAT with read:packages>
npm install @bilalhasson/push-relay
```

## Usage

```ts
import { PushRelay } from "@bilalhasson/push-relay";

const pr = new PushRelay("https://push-relay.demo.bilalhasson.com", "prk_…");

// send now
const result = await pr.send(
  "alerts",
  { title: "Site down", body: "api.example.com is not responding", url: "https://status.example.com" },
  { urgency: "high" },
);
console.log(result.sent, result.removed, result.failed);

// rich payload (icon/badge/image, action buttons + per-button URLs, app-icon badge count)
await pr.send("alerts", {
  title: "Deploy finished",
  body: "web @ v1.4.2 is live",
  icon: "/static/icon-192.png",
  actions: [{ action: "view", title: "View" }],
  actionUrls: { view: "https://example.com/deploys/1421" },
  badgeCount: 3,
});

// schedule
await pr.send("alerts", { title: "Stand-up" }, { delaySeconds: 300 });
await pr.send("alerts", { title: "Report" }, { sendAt: new Date("2026-07-11T09:00:00Z") });

// self-serve demo key (no auth; returned once)
const { key } = await PushRelay.generateKey("https://push-relay.demo.bilalhasson.com");
```

## Behaviour

- `send(...)` resolves to a `SendResult` — immediate sends fill `sent` / `removed` / `failed`; a
  scheduled send sets `scheduled: true`.
- Errors: `PushRelayAuthError` (401), `PushRelayValidationError` (400, carries the server message),
  `PushRelayError` (base / other).
- Transient failures (network, 5xx) are retried with backoff (`retries`, default 2). `timeoutMs`
  defaults to 10s. Pass `fetch` to inject a custom implementation (used in tests).
- Notification fields are already the wire (camelCase) shape — `actionUrls`, `badgeCount`, etc.

The interactive API reference is at `/docs` on any deployment.
