/* Reset the app-icon badge when the INSTALLED app is opened or refocused.
 *
 * The badge is shared per-origin: navigator.clearAppBadge() clears it for the whole app no matter
 * which context calls it. So we must NOT clear from an ordinary browser tab — a tab left open to
 * send test pushes would otherwise wipe the badge the Service Worker just set on the installed
 * app. Gate clearing behind standalone (installed) display mode; in a tab this is a pure no-op. */
(function () {
  function isStandalone() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true
    );
  }
  function clearBadge() {
    if (isStandalone() && navigator.clearAppBadge) {
      navigator.clearAppBadge().catch(function () {});
    }
  }
  clearBadge();
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") clearBadge();
  });
})();
