# Changelog

All notable changes to `@bilalhasson/push-relay-browser`. Follows [semver](https://semver.org).

## Unreleased
- Add MIT `license` metadata + a bundled `LICENSE` file.

## 0.1.2
- Docs: README reworked as a package landing page (modes A/B + API table); published to npm as a
  public package.

## 0.1.1
- Fix: bind the global `fetch` to `globalThis` so `subscribe()` no longer throws
  "Illegal invocation" in the browser.

## 0.1.0
- Initial release: `PushRelayClient` (`subscribe` / `unsubscribe` / `isSubscribed` /
  `isSupported`), browser-direct (mode A) + backend-proxied (mode B), and the `./sw` handler
  (`pushRelayListen`).
