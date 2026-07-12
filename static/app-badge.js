/* Clear the app-icon badge whenever any page of the installed PWA is opened or refocused.
 * Loaded on every page (not just the demo page) so the badge resets no matter where the user
 * re-enters the app. A no-op in a normal browser tab (no installed-app badge to clear). */
(function () {
  function clearBadge() {
    if (navigator.clearAppBadge) navigator.clearAppBadge().catch(function () {});
  }
  clearBadge();
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") clearBadge();
  });
})();
