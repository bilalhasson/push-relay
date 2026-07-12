# @bilalhasson/push-relay

Tiny, typed **Node/TypeScript** client for the [Push Relay](https://push-relay.demo.bilalhasson.com)
Web Push send API. Zero runtime dependencies — uses the global `fetch` (Node 18+).

- Interactive API reference: **https://push-relay.demo.bilalhasson.com/docs**
- Source & issues: **https://github.com/bilalhasson/push-relay** (`clients/node`)
- Browser subscribe SDK: [`@bilalhasson/push-relay-browser`](https://github.com/bilalhasson/push-relay/tree/main/clients/browser)

## Install

Published to **GitHub Packages**, so point the `@bilalhasson` scope at that registry with an
`.npmrc` (GitHub Packages needs a token even for public packages — a PAT with `read:packages`):

```ini
# .npmrc
@bilalhasson:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=${NODE_AUTH_TOKEN}
```

```bash
export NODE_AUTH_TOKEN=<github PAT with read:packages>
npm install @bilalhasson/push-relay
```

## Quick start

```ts
import { PushRelay } from "@bilalhasson/push-relay";

const pr = new PushRelay("https://push-relay.demo.bilalhasson.com", "psk_…"); // secret key

// send now
const result = await pr.send(
  "alerts",
  { title: "Site down", body: "api.example.com is not responding", url: "https://status.example.com" },
  { urgency: "high" },
);
console.log(result.sent, result.removed, result.failed);

// rich payload — icon/badge/image, action buttons + per-button URLs, app-icon badge count
await pr.send("alerts", {
  title: "Deploy finished",
  body: "web @ v1.4.2 is live",
  icon: "https://example.com/icon-192.png",
  actions: [{ action: "view", title: "View" }],
  actionUrls: { view: "https://example.com/deploys/1421" },
  badgeCount: 3,
});

// schedule (provide at most one)
await pr.send("alerts", { title: "Stand-up" }, { delaySeconds: 300 });
await pr.send("alerts", { title: "Report" }, { sendAt: new Date("2026-07-11T09:00:00Z") });
```

The **key** is your app's secret key (`psk_…`) or the owner key. Never ship it to the browser — see
[`@bilalhasson/push-relay-browser`](https://github.com/bilalhasson/push-relay/tree/main/clients/browser)
for the subscribe half.

## API

| | |
| --- | --- |
| `new PushRelay(baseUrl, key?, opts?)` | `opts`: `{ timeoutMs = 10000, retries = 2, fetch? }` |
| `pr.send(label, notification, opts?)` | `opts`: `{ ttl?, urgency?, sendAt?, delaySeconds? }` → `Promise<SendResult>` |
| `PushRelay.generateKey(baseUrl, opts?)` | static, no auth → mints a self-serve demo key |

- **`SendResult`** — immediate sends fill `sent` / `removed` / `failed`; a scheduled send sets
  `scheduled: true` (`raw` holds the full response).
- **Errors** — `PushRelayAuthError` (401), `PushRelayValidationError` (400, carries the server
  message), `PushRelayError` (base / other).
- Notification fields are already the wire (camelCase) shape: `title` (required), `body`, `url`,
  `icon`, `badge`, `image`, `tag`, `actions`, `actionUrls`, `badgeCount`.
- Transient failures (network / 5xx) are retried with backoff; inject `fetch` for testing.
