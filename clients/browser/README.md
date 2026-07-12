# push-relay-browser

The browser half of [Push Relay](https://push-relay.demo.bilalhasson.com): subscribe a browser to
Web Push (Service Worker + permission + `pushManager.subscribe`) and register the subscription — in
a few lines, from any React/Vue/vanilla PWA. Zero dependencies.

## Install

Not published to npm yet, and npm can't install a git *subdirectory* directly — so install one of
these ways:

```bash
# From a local checkout of the monorepo (or a sibling project):
npm install /path/to/push-relay/clients/browser
#   …or in a sibling app's package.json:  "push-relay-browser": "file:../push-relay/clients/browser"

# From git without cloning, via gitpkg (pins the tag):
npm install "https://gitpkg.now.sh/bilalhasson/push-relay/clients/browser?browser-sdk-v0.1.0"
```

Publishing to npm (`npm install push-relay-browser`) is the intended long-term path.

## Two integration modes

**A — browser-direct (turnkey).** Register straight to Push Relay with your app's **publishable
key** (`ppk_…`). Requires your origin to be allow-listed on the app (CORS). No backend needed for
the subscribe half.

```ts
import { PushRelayClient } from "push-relay-browser";

const client = new PushRelayClient({
  baseUrl: "https://push-relay.demo.bilalhasson.com",
  publishableKey: "ppk_…",
  serviceWorkerUrl: "/sw.js",
});

await client.subscribe("user-123");   // SW register → permission → subscribe → register
await client.unsubscribe();
await client.isSubscribed();
```

**B — backend-proxied.** The client posts the subscription to *your* endpoint, which relays it to
Push Relay server-side (no CORS, no publishable key in the browser):

```ts
const client = new PushRelayClient({
  baseUrl: "https://push-relay.demo.bilalhasson.com",
  registerUrl: "/api/push/subscribe",   // your backend forwards it to Push Relay
});
await client.subscribe("user-123");
```

Sending is always done from your backend with the **secret** key (`psk_…`) via the
`push-relay` (Python) or `push-relay` (Node) SDK.

## Your Service Worker

Web Push needs a Service Worker **served same-origin at your app's root**. Import the handler into
your (bundled) SW:

```ts
// sw.ts (bundled by your app, served at /sw.js)
import { pushRelayListen } from "push-relay-browser/sw";
pushRelayListen(self);
```

Not bundling your SW? Copy the `push`/`notificationclick` handler from Push Relay's `static/sw.js`
into a plain `sw.js` at your root.
