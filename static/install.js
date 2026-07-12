/* Push Relay — add-to-home-screen affordance (Phase 8).
 * Android/desktop Chromium: one-click install via beforeinstallprompt.
 * iOS/iPadOS Safari: no install API exists — offer a guided Share-sheet instead.
 */
(function () {
  var btn = document.getElementById("installBtn");
  var label = document.getElementById("installBtnLabel");
  var sheet = document.getElementById("iosInstall");
  if (!btn) return;

  function isStandalone() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true
    );
  }
  var isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream;

  // Clear the app-icon badge whenever the app is opened or refocused. Runs BEFORE the standalone
  // early-return below, so it also fires inside the installed PWA (where badges actually show).
  function clearAppBadge() {
    if (navigator.clearAppBadge) navigator.clearAppBadge().catch(function () {});
  }
  clearAppBadge();
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") clearAppBadge();
  });

  if (isStandalone()) return; // already installed — no install affordance needed

  var deferredPrompt = null;

  // Chromium fires this when the app is installable; stash it and reveal the button.
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault();
    deferredPrompt = e;
    if (label) label.textContent = "Install app";
    btn.hidden = false;
  });

  window.addEventListener("appinstalled", function () {
    btn.hidden = true;
    if (sheet) sheet.hidden = true;
  });

  btn.addEventListener("click", function () {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      deferredPrompt.userChoice.finally(function () {
        deferredPrompt = null;
        btn.hidden = true;
      });
    } else if (sheet) {
      sheet.hidden = false; // iOS (or no prompt yet) — show the guided steps
    }
  });

  // iOS never fires beforeinstallprompt, so surface the guided-sheet button directly.
  if (isIOS && !isStandalone()) {
    if (label) label.textContent = "Add to Home Screen";
    btn.hidden = false;
  }

  if (sheet) {
    var closeBtn = sheet.querySelector("[data-close]");
    if (closeBtn) closeBtn.addEventListener("click", function () { sheet.hidden = true; });
    sheet.addEventListener("click", function (e) {
      if (e.target === sheet) sheet.hidden = true; // click the backdrop to dismiss
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") sheet.hidden = true;
    });
  }
})();
