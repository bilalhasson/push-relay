/* Push Relay — Service Worker
 * Phase 1: registration + the push round-trip. Receives a push, shows a
 * notification (works with the tab/browser closed), and focuses/opens the app
 * on click.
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
