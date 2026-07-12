# Publishing `@bilalhasson/push-relay-browser`

Published to **npm** as a public, scoped package. Consumers install it with no auth
(`npm install @bilalhasson/push-relay-browser`).

## One-time setup

- An npm account that owns (or is a member of) the **`@bilalhasson`** scope.
- `npm login` (the account has 2FA, so publishing prompts for a one-time code).

## Release steps

1. **Bump the version** in two places (keep them in sync):
   - `package.json` → `"version"`
   - `src/index.ts` → `export const VERSION`

   Follow semver: patch for fixes/docs, minor for additive features, major for breaking changes.

2. **Verify green** from this directory:

   ```bash
   npm run typecheck && npm test
   ```

3. **Publish** (run from `clients/browser/`):

   ```bash
   npm publish            # enter the 2FA OTP when prompted
   # non-interactive: npm publish --otp=123456
   ```

   No flags needed — `publishConfig.access = "public"` makes the scoped package public, and the
   `prepare` script builds `dist/` automatically before packing (this ships both the main entry and
   the `./sw` subpath).

4. **Verify it's live:**

   ```bash
   npm view @bilalhasson/push-relay-browser version
   ```

## Notes

- `dist/` is git-ignored and built on publish (`prepare`); only `dist` ships in the tarball
  (`files`), never `src` or tests.
- The README shown on the npm package page comes from the **published** tarball, so a README change
  only appears there after a `npm publish` (bump the patch version).
- Publishing to npm needs no `.npmrc`/token; that's only for private registries.
