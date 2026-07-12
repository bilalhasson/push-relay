// Tiny send-server: the browser posts here; we send through Push Relay with the SECRET key,
// which must never live in the frontend. Uses the `push-relay` (Node) SDK.
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

import { PushRelay } from "@bilalhasson/push-relay";

// Railway provides PORT; one process serves the built SPA *and* the /api/send endpoint.
const PORT = process.env.PORT || 8787;
const BASE = process.env.PUSHRELAY_BASE_URL || "http://localhost:8000";
const SECRET = process.env.PUSHRELAY_SECRET_KEY;
const DIST = fileURLToPath(new URL("./dist", import.meta.url));

const pr = SECRET ? new PushRelay(BASE, SECRET) : null;

const MIME = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

const json = (res, status, body) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

function serveStatic(req, res) {
  // Map the URL to a file in dist/, falling back to index.html (SPA).
  const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  let file = normalize(join(DIST, urlPath));
  if (!file.startsWith(DIST)) return json(res, 403, { error: "forbidden" }); // path traversal guard
  if (!existsSync(file) || statSync(file).isDirectory()) file = join(DIST, "index.html");
  if (!existsSync(file)) return json(res, 404, { error: "not built — run `npm run build`" });
  res.writeHead(200, { "content-type": MIME[extname(file)] || "application/octet-stream" });
  createReadStream(file).pipe(res);
}

createServer(async (req, res) => {
  if (req.method === "POST" && req.url === "/api/send") {
    if (!pr) return json(res, 500, { error: "PUSHRELAY_SECRET_KEY is not set" });
    let raw = "";
    for await (const chunk of req) raw += chunk;
    const { label, title, body } = JSON.parse(raw || "{}");
    try {
      const result = await pr.send(label, {
        title: title || "Hello",
        body: body || "It works!",
        badgeCount: 1,
      });
      return json(res, 200, result);
    } catch (err) {
      return json(res, 502, { error: String(err) });
    }
  }
  return serveStatic(req, res);
}).listen(PORT, () => console.log(`demo server → http://localhost:${PORT}  (Push Relay: ${BASE})`));
