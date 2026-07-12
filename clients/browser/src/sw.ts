/**
 * Push Relay Service Worker handlers — import into your own (bundled) Service Worker:
 *
 *   import { pushRelayListen } from "push-relay-browser/sw";
 *   pushRelayListen(self);
 *
 * Adds `push` (render the notification + set the app badge) and `notificationclick` (focus/navigate)
 * listeners. Kept dependency-free and loosely typed so it compiles without the WebWorker lib.
 */

interface PushSubscriptionOptions {
  /** Fallback icon/badge when the payload omits them. */
  defaultIcon?: string;
  defaultBadge?: string;
}

/* eslint-disable @typescript-eslint/no-explicit-any */
export function pushRelayListen(self: any, options: PushSubscriptionOptions = {}): void {
  const defaultIcon = options.defaultIcon ?? "/icon-192.png";
  const defaultBadge = options.defaultBadge ?? "/badge-72.png";

  self.addEventListener("install", () => self.skipWaiting());
  self.addEventListener("activate", (event: any) => event.waitUntil(self.clients.claim()));

  self.addEventListener("push", (event: any) => {
    let data: any = {};
    try {
      data = event.data ? event.data.json() : {};
    } catch {
      data = { title: "Notification", body: event.data ? event.data.text() : "" };
    }

    const title = data.title || "Notification";
    const opts: any = {
      body: data.body || "",
      icon: data.icon || defaultIcon,
      badge: data.badge || defaultBadge,
      data: { url: data.url || "/", actionUrls: data.actionUrls || {} },
    };
    if (data.tag) opts.tag = data.tag;
    if (data.image) opts.image = data.image;
    if (Array.isArray(data.actions)) opts.actions = data.actions;

    event.waitUntil(
      (async () => {
        await self.registration.showNotification(title, opts);
        if (self.navigator && self.navigator.setAppBadge) {
          try {
            if (typeof data.badgeCount === "number" && data.badgeCount > 0) {
              await self.navigator.setAppBadge(data.badgeCount);
            } else if (data.badgeCount === 0) {
              await self.navigator.clearAppBadge();
            }
          } catch {
            /* badging unsupported/denied — ignore */
          }
        }
      })(),
    );
  });

  self.addEventListener("notificationclick", (event: any) => {
    event.notification.close();
    const d = event.notification.data || {};
    const url = (d.actionUrls && d.actionUrls[event.action]) || d.url || "/";
    const target = new URL(url, self.location.origin).href;

    event.waitUntil(
      self.clients
        .matchAll({ type: "window", includeUncontrolled: true })
        .then((list: any[]) => {
          for (const client of list) {
            if ("focus" in client) {
              if (client.url !== target && client.navigate) {
                try {
                  client.navigate(target);
                } catch {
                  /* cross-origin or unsupported — just focus */
                }
              }
              return client.focus();
            }
          }
          if (self.clients.openWindow) return self.clients.openWindow(target);
        }),
    );
  });
}
