/* Push Relay — Service Worker
 * Phase 1: registration + the push round-trip (showNotification with the tab closed).
 * Phase 2: best-effort re-subscribe when the browser rotates the subscription.
 * Phase 3: rich payload (icon/badge/image/actions/tag) + click-to-open URL.
 */

self.addEventListener("install", function () {
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  event.waitUntil(self.clients.claim());
});

// No-op fetch handler: this SW is push-only (no offline caching), but having a fetch listener
// satisfies the PWA installability heuristics some browsers still apply. Default network wins.
self.addEventListener("fetch", function () {});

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
    icon: data.icon || "/static/icon-192.png",
    // Badge is a monochrome silhouette (Chrome/Android use its alpha only) — must be a raster PNG.
    badge: data.badge || "/static/badge-72.png",
    // Carry the click target(s) into the notification so notificationclick can use them.
    data: { url: data.url || "/", actionUrls: data.actionUrls || {} },
  };
  if (data.tag) options.tag = data.tag;
  if (data.image) options.image = data.image; // Chrome/Android; ignored elsewhere
  if (Array.isArray(data.actions)) options.actions = data.actions; // ignored on Safari

  event.waitUntil(
    (async function () {
      await self.registration.showNotification(title, options);
      // App-icon badge count — installed PWA only (Android/desktop Chromium, iOS 16.4+ home
      // screen); a no-op in a normal browser tab. Caller sets data.badgeCount; 0 clears it.
      if (self.navigator && self.navigator.setAppBadge) {
        try {
          if (typeof data.badgeCount === "number" && data.badgeCount > 0) {
            await self.navigator.setAppBadge(data.badgeCount);
          } else if (data.badgeCount === 0) {
            await self.navigator.clearAppBadge();
          }
        } catch (e) {
          /* badging unsupported or denied — ignore */
        }
      }
    })()
  );
});

self.addEventListener("notificationclick", function (event) {
  event.notification.close();
  var d = event.notification.data || {};
  var url = (d.actionUrls && d.actionUrls[event.action]) || d.url || "/";
  var target = new URL(url, self.location.origin).href;

  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (list) {
      for (var i = 0; i < list.length; i++) {
        var client = list[i];
        if ("focus" in client) {
          if (client.url !== target && client.navigate) {
            try {
              client.navigate(target);
            } catch (e) {
              /* cross-origin or unsupported — just focus */
            }
          }
          return client.focus();
        }
      }
      if (self.clients.openWindow) return self.clients.openWindow(target);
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
