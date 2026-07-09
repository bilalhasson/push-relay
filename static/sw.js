/* Push Relay — Service Worker
 * Phase 0 (walking skeleton): registration only. It installs, activates, and
 * takes control of the page so we can prove the deploy + secure-context + SW
 * pipeline end to end. It does NOT handle push yet.
 *
 * Phase 1 adds the 'push' event (showNotification) and 'notificationclick'.
 */

self.addEventListener("install", function () {
  // Activate this worker immediately instead of waiting for old tabs to close.
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  // Start controlling any already-open clients right away.
  event.waitUntil(self.clients.claim());
});
