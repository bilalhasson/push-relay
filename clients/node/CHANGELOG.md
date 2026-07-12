# Changelog

All notable changes to `@bilalhasson/push-relay`. Follows [semver](https://semver.org).

## Unreleased
- Add MIT `license` metadata + a bundled `LICENSE` file.

## 0.1.1
- Docs: README reworked as a package landing page (quick start + API table); published to npm as a
  public package.

## 0.1.0
- Initial release: `PushRelay.send()` / `PushRelay.generateKey()`, `Notification` / `SendResult`
  types, typed errors (`PushRelayAuthError` / `PushRelayValidationError` / `PushRelayError`),
  per-request timeout + retry-with-backoff, and an injectable `fetch` for testing.
