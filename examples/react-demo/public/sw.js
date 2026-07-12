/* Demo Service Worker — same-origin, served at /sw.js.
 * Mirrors push-relay-browser/sw (kept as a plain file since this demo doesn't bundle its SW). */

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {}); // no-op; satisfies PWA installability heuristics

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { title: "Notification", body: event.data ? event.data.text() : "" };
  }
  const options = {
    body: data.body || "",
    icon: data.icon || "/vite.svg",
    data: { url: data.url || "/", actionUrls: data.actionUrls || {} },
  };
  if (data.tag) options.tag = data.tag;
  if (data.image) options.image = data.image;
  if (Array.isArray(data.actions)) options.actions = data.actions;

  event.waitUntil(
    (async () => {
      await self.registration.showNotification(data.title || "Notification", options);
      if (self.navigator && self.navigator.setAppBadge) {
        try {
          if (typeof data.badgeCount === "number" && data.badgeCount > 0) {
            await self.navigator.setAppBadge(data.badgeCount);
          } else if (data.badgeCount === 0) {
            await self.navigator.clearAppBadge();
          }
        } catch (e) {
          /* ignore */
        }
      }
    })(),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const d = event.notification.data || {};
  const url = (d.actionUrls && d.actionUrls[event.action]) || d.url || "/";
  const target = new URL(url, self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      for (const client of list) {
        if ("focus" in client) {
          if (client.url !== target && client.navigate) {
            try {
              client.navigate(target);
            } catch (e) {
              /* ignore */
            }
          }
          return client.focus();
        }
      }
      if (self.clients.openWindow) return self.clients.openWindow(target);
    }),
  );
});
