# @bilalhasson/push-relay-browser

The browser half of [Push Relay](https://push-relay.demo.bilalhasson.com): subscribe a browser to
Web Push (Service Worker → permission → `pushManager.subscribe`) and register the subscription — a
few lines from any React / Vue / vanilla PWA. Zero dependencies.

- Interactive API reference: **https://push-relay.demo.bilalhasson.com/docs**
- Source & issues: **https://github.com/bilalhasson/push-relay** (`clients/browser`)
- Backend send SDK: [`@bilalhasson/push-relay`](https://github.com/bilalhasson/push-relay/tree/main/clients/node) (Node) · `push-relay` (Python, via pip)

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
npm install @bilalhasson/push-relay-browser
```

## Two integration modes

**A — browser-direct (turnkey).** Register straight to Push Relay with your app's **publishable
key** (`ppk_…`). Requires your origin to be allow-listed on the app (CORS). No backend needed for
the subscribe half.

```ts
import { PushRelayClient } from "@bilalhasson/push-relay-browser";

const client = new PushRelayClient({
  baseUrl: "https://push-relay.demo.bilalhasson.com",
  publishableKey: "ppk_…",
  serviceWorkerUrl: "/sw.js",
});

await client.subscribe("user-123"); // SW register → permission → subscribe → register
await client.unsubscribe();
await client.isSubscribed();
```

**B — backend-proxied.** The client posts the subscription to *your* endpoint, which relays it to
Push Relay server-side (no CORS, no publishable key in the browser):

```ts
const client = new PushRelayClient({
  baseUrl: "https://push-relay.demo.bilalhasson.com",
  registerUrl: "/api/push/subscribe", // your backend forwards it to Push Relay
});
await client.subscribe("user-123");
```

**Sending** is always done from your backend with the **secret** key (`psk_…`) — via
[`@bilalhasson/push-relay`](https://github.com/bilalhasson/push-relay/tree/main/clients/node) (Node)
or the Python `push-relay` SDK. Never put a secret key in the browser.

## Your Service Worker

Web Push needs a Service Worker **served same-origin at your app's root**. Import the handler into
your (bundled) SW:

```ts
// sw.ts (bundled by your app, served at /sw.js)
import { pushRelayListen } from "@bilalhasson/push-relay-browser/sw";
pushRelayListen(self);
```

Not bundling your SW? Copy the `push` / `notificationclick` handler from Push Relay's `static/sw.js`
into a plain `sw.js` at your root.

## API

| | |
| --- | --- |
| `new PushRelayClient(opts)` | `{ baseUrl, publishableKey? \| registerUrl?, vapidPublicKey?, serviceWorkerUrl = "/sw.js", serviceWorkerScope?, fetch? }` |
| `client.subscribe(label)` | register SW → permission → subscribe → register → `Promise<PushSubscriptionJSON>` |
| `client.unsubscribe()` | unsubscribe locally (+ tell Push Relay in mode A) |
| `client.isSubscribed()` / `client.isSupported()` | `Promise<boolean>` / `boolean` |
| `import "@bilalhasson/push-relay-browser/sw"` | `pushRelayListen(self)` — SW push + notificationclick handlers |
