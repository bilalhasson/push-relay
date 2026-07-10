/* Push Relay — Service Worker
 * Phase 1: registration + the push round-trip (showNotification with the tab closed).
 * Phase 2: best-effort re-subscribe when the browser rotates the subscription.
 *
 * Rich payloads (image, actions, custom click URL) land in Phase 3.
 */

self.addEventListener("install", function () {
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("push", function (event) {
  var data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { title: "Push Relay", body: event.data ? event.data.text() : "" };
  }

  var title = data.title || "Push Relay";
  var options = {
    body: data.body || "",
    icon: "/static/apple-touch-icon.png",
    badge: "/static/favicon.svg",
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", function (event) {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (clientList) {
      for (var i = 0; i < clientList.length; i++) {
        if ("focus" in clientList[i]) return clientList[i].focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow("/");
    })
  );
});

// base64url -> Uint8Array (applicationServerKey format).
function urlB64ToUint8Array(base64) {
  var padding = "=".repeat((4 - (base64.length % 4)) % 4);
  var b64 = (base64 + padding).replace(/-/g, "+").replace(/_/g, "/");
  var raw = atob(b64);
  var out = new Uint8Array(raw.length);
  for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

// The browser can silently rotate a subscription; keep it valid, and ask any open
// page to re-sync the new endpoint to the server (the page knows the label). If no
// page is open, the next page load self-heals the server record.
self.addEventListener("pushsubscriptionchange", function (event) {
  event.waitUntil(
    (async function () {
      try {
        var resp = await fetch("/api/v1/vapid-public-key");
        var publicKey = (await resp.json()).publicKey;
        var sub = await self.registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlB64ToUint8Array(publicKey),
        });
        var clients = await self.clients.matchAll({ includeUncontrolled: true });
        for (var i = 0; i < clients.length; i++) {
          clients[i].postMessage({ type: "resubscribed", subscription: sub.toJSON() });
        }
      } catch (e) {
        // Best-effort only — the next page visit re-syncs, and dead endpoints are
        // cleaned up server-side on the next send (410/404).
      }
    })()
  );
});
