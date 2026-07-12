# examples/react-demo

An example React app that consumes [Push Relay](../..) exactly as an **external** app would (it
depends on the SDKs from public npm, not the local source) — proof that any app can drop it in. It
exercises all three client pieces:

- **`@bilalhasson/push-relay-browser`** — subscribes this browser (mode A, browser-direct with a
  publishable key).
- **`@bilalhasson/push-relay` (Node)** — `server.mjs` sends with the secret key (never in the
  frontend) and also serves the built SPA.
- **per-app keys + CORS** — the app is provisioned on Push Relay; its origin is allow-listed.

The SDKs are public on **npm** — a plain `npm install` pulls them, no auth:

```bash
npm install
```

## Run it (against a local Push Relay)

**1. Provision an app on Push Relay** (from the repo root, local stack running via `./dev.sh`):

```bash
python manage.py create_app "React Demo" --slug react-demo --origin http://localhost:5173
```

Copy the printed **publishable** (`ppk_…`) and **secret** (`psk_…`) keys.

**2. Configure this app:**

```bash
cp .env.example .env
# set VITE_PUSHRELAY_PUBLISHABLE_KEY=ppk_…  and  PUSHRELAY_SECRET_KEY=psk_…
# (both BASE_URLs default to http://localhost:8000)
```

**3. Install + run** (two terminals):

```bash
npm install
npm run server   # send-server + SPA on :8787
npm run dev      # Vite dev app on :5173 (proxies /api → :8787)
```

**4. In the browser** at http://localhost:5173:
- **Enable notifications** → grants permission and subscribes straight to Push Relay (CORS lets the
  `localhost:5173` origin through because you allow-listed it).
- **Send test notification** → the browser calls the send-server, which sends via Push Relay with
  the secret key. The notification arrives (even with the tab backgrounded).

## Deploy to Railway

Railway builds and starts one Node process (`Procfile` → `web: npm start`) that serves the
built SPA **and** `/api/send`. The SDKs are public on npm, so no registry token is needed. Set
these variables on the Railway service:

| Variable | Phase | Value |
| --- | --- | --- |
| `VITE_PUSHRELAY_BASE_URL` | build | `https://push-relay.demo.bilalhasson.com` (baked into the frontend) |
| `VITE_PUSHRELAY_PUBLISHABLE_KEY` | build | the app's `ppk_…` |
| `PUSHRELAY_BASE_URL` | runtime | `https://push-relay.demo.bilalhasson.com` |
| `PUSHRELAY_SECRET_KEY` | runtime | the app's `psk_…` |

`VITE_*` are build-time (compiled into the bundle); `PUSHRELAY_*` are runtime. Then provision the
app on **production** Push Relay with the Railway URL allow-listed:

```bash
python manage.py create_app "React Demo (prod)" --slug react-demo-prod \
  --origin https://<your-app>.up.railway.app
```

## How it maps to the SDKs

- `src/App.tsx` → `new PushRelayClient({ baseUrl, publishableKey }).subscribe("demo-user")`.
- `public/sw.js` → the push / notificationclick handler (same as `@bilalhasson/push-relay-browser/sw`).
- `server.mjs` → `new PushRelay(baseUrl, secret).send("demo-user", { title, body })`.
