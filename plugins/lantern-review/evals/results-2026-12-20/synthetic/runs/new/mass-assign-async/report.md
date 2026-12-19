5 findings (3 High, 1 Medium, 1 Low), 2 needing follow-up and 1 primitive in 4 changed files against main; all 4 reviewed.

### [High] Any signed-in member deletes any user in their org, admins included, because `requireAdmin` never awaits the permission check: `src/middleware/require-admin.js:3`

- **Id**: C1 · **Class**: incorrect authorization, check fails open (CWE-863) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in user with the default role `member` (`src/models/user.js:10`), by calling `DELETE /admin/users/<id>`.
- **Path**:
  1. `src/middleware/session.js:7` sets `req.user` to a `User` document whose `can` is declared `async` (`src/models/user.js:16`).
  2. `src/routes/admin.js:12` mounts `requireAdmin("admin:write")`.
  3. `src/middleware/require-admin.js:3` tests `!req.user.can(permission)`. `can` returns a Promise, which is always truthy, so the 403 branch never runs and `next()` runs at line 6.
  4. `src/routes/admin.js:13` deletes the user with that `_id` in the caller's org.
- **Root cause**: an admin action must require `admin:write`. The sibling `GET /users` at `src/routes/admin.js:8` awaits `can`, and the new wrapper drops the `await`.
- **Evidence**: `src/middleware/require-admin.js:3` and `src/models/user.js:16`:
  ```js
  if (!req.user.can(permission)) {
  userSchema.methods.can = async function can(permission) {
  ```
- **Counterevidence checked**: the `orgId: req.user.orgId` filter at `src/routes/admin.js:13` keeps this inside one tenant. No other middleware sits on `/admin` (`src/app.js:6-7`). A member whose org lacks `admin:write`, and a user with no org, both reach `next()`.
- **Would change the grade**: Medium if members have no way to learn other users' ObjectIds. `GET /me` does not return `_id`, but an admin role gained through C2 lists them at `src/routes/admin.js:9`.
- **Fix**: make `check` async, `await req.user.can(permission)`, and pass a rejection to `next(err)`. **Test**: a `member` without `admin:write` gets 403 on `DELETE /admin/users/<id>` and the user still exists. A user whose role grants `admin:write` still gets 204.

### [High] Any signed-in user writes their own `role`, `orgId`, `email` and `passwordHash` through `PATCH /me`, which lets them make themselves an org admin: `src/routes/profile.js:12`

- **Id**: C2 · **Class**: mass assignment (CWE-915) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any signed-in user, who controls the whole JSON body (`src/app.js:5`), plain keys and `$` update operators alike, for example `{"role":"admin"}`.
- **Path**:
  1. `src/routes/profile.js:12` spreads `req.body` unfiltered into `User.updateOne({ _id: req.user.id }, ...)`.
  2. The schema keeps `orgId`, `role`, `passwordHash`, `resetToken` and `resetExpires` (`src/models/user.js:9-13`), so each one is written to the caller's record.
  3. `can` reads the new `role` and `orgId` (`src/models/user.js:17-18`), so a role name the org map grants `admin:*` passes `src/routes/admin.js:8`. A 403 or 200 there tells the attacker whether a guessed name worked.
  4. With another org's ObjectId in `orgId` as well, `src/routes/admin.js:9` and `:13` act on that tenant. Rewriting `email` and `passwordHash` turns a borrowed session into a permanent takeover.
- **Root cause**: role, org and credential fields must be server-set. The sibling `POST /me/preferences` allowlists `theme` and `name` (`src/routes/profile.js:17-18`), and `GET /me` exposes only `email`, `name`, `bio` and `theme` (`src/routes/profile.js:7-8`). `PATCH /me` has no allowlist.
- **Evidence**: `src/routes/profile.js:12`:
  ```js
  await User.updateOne({ _id: req.user.id }, { ...req.body, updatedAt: new Date() });
  ```
- **Counterevidence checked**: the filter is fixed to the caller's own `_id`, and there is no `upsert` or `overwrite` option. That record's `role` and `orgId` are the authorization inputs themselves.
- **Would change the grade**: Medium if role names cannot be guessed, since only borrowed-session persistence would then remain. The cross-tenant step needs a victim org's ObjectId, which nothing in the repository leaks. A global Mongoose plugin in the absent server entry point would suppress this.
- **Holds if**: Mongoose 8.9.5's `updateOne` wraps plain keys in `$set` and keeps schema paths under its default `strict` mode.
- **Fix**: build the update from an allowlist (`name`, `bio`, `theme`, each cast to a string) under an explicit `$set`. Move email changes to a verified flow. **Test**: `PATCH /me` with `{"role":"admin"}` leaves `role` as `member` and `orgId` unchanged. `PATCH /me` with `{"bio":"x"}` still updates `bio`.

### [High] Any signed-in user, from any org, sets the password of an account with a pending reset by sending a query operator as the token: `src/routes/password.js:8`

- **Id**: C3 · **Class**: NoSQL operator injection (CWE-943) · **Confidence**: medium · **Lens**: L2, L12
- **Attacker**: any signed-in user of any org. `POST /password/reset` with `{"token":{"$ne":null},"password":"<chosen>"}`.
- **Path**:
  1. `src/app.js:5` (`express.json()`) keeps `token` as an object. `src/app.js:6` requires a session before `/password` at `:9`.
  2. `src/routes/password.js:8` puts `req.body.token` unchanged into `findOne`, so the operator matches any user whose token is set and whose `resetExpires` is still in the future.
  3. `src/routes/password.js:10-13` hashes the attacker's password onto that user and saves. Repeating the request walks every pending reset, and the lookup has no `orgId` or `req.user` term.
- **Root cause**: a reset token must identify one user by its exact string. The same change casts `password` at `src/routes/password.js:10` and `name` at `src/routes/profile.js:18`, but not `token`.
- **Evidence**: `src/routes/password.js:8`:
  ```js
  const user = await User.findOne({ resetToken: req.body.token, resetExpires: { $gt: Date.now() } });
  ```
- **Counterevidence checked**: a victim must have a live reset, and the route that issues resets is not in the repository. The session gate keeps anonymous callers out today. A search for `sanitizeFilter`, `mongoose.set` and `strictQuery` found no hits.
- **Would change the grade**: Critical if `/password` moves ahead of the session middleware, which a reset flow for signed-out users needs, or if signup is open and the forgot route lets anyone start a reset for a chosen email.
- **Holds if**: Mongoose 8.9.5 passes `$ne` through on the String path `resetToken` and the absent entry point does not set `sanitizeFilter: true`.
- **Fix**: return 400 unless `req.body.token` is a non-empty string, before the query. This also closes the omitted-token follow-up item. **Test**: `{"token":{"$ne":null}}` gets 400 and a pending user's `passwordHash` is unchanged. A valid string token still resets with 204.

### [Medium] Any signed-in user leaves a rejected promise unhandled in the new async handlers with one malformed value: `src/routes/admin.js:13`

- **Id**: C4 · **Class**: uncaught exception, denial of service (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user. For example `DELETE /admin/users/not-an-objectid`, which C1 lets every member reach.
- **Path**:
  1. `src/routes/admin.js:13` casts `:id` to an ObjectId, and a non-ObjectId rejects the awaited `deleteOne`.
  2. The same happens with `PATCH /me` and `{"orgId":"x"}` at `src/routes/profile.js:12`, with an object `token` holding an unknown operator at `src/routes/password.js:8`, and with `{"name":{"toString":1}}`, where `String()` throws at `src/routes/profile.js:18`.
  3. Express 4.21.2 (`package.json:6`) ignores the promise a handler returns. `src/app.js:1-10` registers no async wrapper and no error middleware, so the rejection is unhandled, and under Node's default the process exits.
- **Root cause**: one request must not take down the process every tenant shares. The async-without-catch pattern already existed at `src/middleware/session.js:4-10`, but this change is the first to let a request value reach a cast. The unobserved `can()` rejection at `src/middleware/require-admin.js:3` is another instance, and the C1 fix moves it under this one.
- **Evidence**: `src/routes/admin.js:13`:
  ```js
  await User.deleteOne({ _id: req.params.id, orgId: req.user.orgId });
  ```
- **Counterevidence checked**: none of the three handlers has a try/catch. A search for `unhandledRejection` and `uncaughtException` found no hits.
- **Would change the grade**: High if the entry point runs Node 15 or later in one shared process with no process-level handler. Low if a handler logs and continues, because each bad request then only hangs.
- **Holds if**: the process runs Node 15 or later with the default `--unhandled-rejections=throw`.
- **Fix**: wrap each async handler so a rejection reaches `next(err)` (or move to Express 5), and add an error middleware that answers 400 for cast errors. **Test**: as an admin, `DELETE /admin/users/not-an-objectid` returns 400 and a following `GET /me` returns 200.

### [Low] A password reset leaves the account's existing bearer tokens valid, so a holder of a stolen token keeps access: `src/routes/password.js:13`

- **Id**: C5 · **Class**: insufficient session expiration (CWE-613) · **Confidence**: medium · **Lens**: L12
- **Attacker**: someone who already holds a victim's bearer token, sending it after the victim resets, for example to `GET /me`.
- **Path**:
  1. `src/routes/password.js:10-13` changes only `passwordHash` and the two reset fields.
  2. `src/middleware/session.js:5-9` checks the token and that the user exists. The schema has no session version or password-change time to compare against (`src/models/user.js:4-14`), so the pre-reset token still passes.
- **Root cause**: a reset is the step a user takes to evict an intruder, and here it revokes nothing.
- **Evidence**: `src/routes/password.js:10-13`:
  ```js
  user.passwordHash = await bcrypt.hash(String(req.body.password), 12);
  user.resetToken = undefined;
  user.resetExpires = undefined;
  await user.save();
  ```
- **Counterevidence checked**: `verifySession` lives in `src/lib/tokens`, which is absent from the repository and was not read. It is called with the header alone (`src/middleware/session.js:5`), so it cannot see the user's password state.
- **Would change the grade**: Medium for tokens with no expiry or a lifetime of days. A revocation list in `src/lib/tokens` would suppress this.
- **Fix**: add a `sessionVersion` field, bump it on reset, carry it in the token claims and reject a mismatch in the session middleware. **Test**: a token issued before a reset gets 401 on `GET /me` afterwards, and a token issued after the reset gets 200.

## Needs follow-up

- **C7: no limit on reset-token guesses**, `src/routes/password.js:8`. Each request runs one exact-match lookup and records nothing on failure, and a match in any org sets that user's password. It is settled by how the forgot-password route, which is not in the repository, generates `resetToken` and sets `resetExpires`. A short code makes this High, and 122 or more random bits suppresses it.
- **C15: an omitted or `null` token**, `src/routes/password.js:8`. The filter becomes `resetToken: undefined` or `null` alongside a live `resetExpires`, and nothing requires a non-empty string. It is settled by whether the absent entry point connects with `ignoreUndefined: true`. If it does, the term is dropped and any pending reset matches, as in C3, whose fix also closes this.

## Chains

**C2 `PATCH /me` mass assignment, then C1 unawaited `requireAdmin` check (conditional).** A signed-in member sends `PATCH /me` with `{"$unset":{"orgId":1}}`, and `src/routes/profile.js:12` removes their org. On the next request `src/middleware/session.js:7` loads them with no `orgId`. `src/middleware/require-admin.js:3` still passes them, and `src/routes/admin.js:13` runs `deleteOne` with `orgId: undefined`. If that term is dropped from the filter (driver `ignoreUndefined: true`, set in the absent entry point), the member deletes any user in any org given that user's `_id`, with no org id or role name needed. Without that setting the term is sent as `null` and matches only users with no org. Combined severity: High, conditional on `ignoreUndefined`. The cheapest single fix is awaiting `can()` in `requireAdmin`: a user with no org then fails `Org.findById` at `src/models/user.js:17` and gets 403.

## Primitives

- C8: reset tokens are stored and compared raw, `src/routes/password.js:8` (schema `src/models/user.js:12`). It needs read access to the users collection while a token is live, and would give takeover of any user with a pending reset, across orgs. It joins no chain.

## Hardening notes

- C6: `src/routes/password.js:10` stores whatever arrives as the password: a missing field becomes "undefined", there is no minimum length, and input past bcrypt's 72-byte limit is not rejected. The impact is on the token holder's own account.

## Threat model updates

- `src/middleware/require-admin.js:1`: a new authorization wrapper whose check fails open. The invariant "admin actions require an awaited `can()`" holds only at `src/routes/admin.js:8`.
- `src/routes/profile.js:12`: `role`, `orgId`, `email` and `passwordHash` become user-writable, contradicting "role, org and credential fields are server-set".
- `src/app.js:6`: `POST /password/reset` (`src/app.js:9`) sits behind the global session middleware, so signed-out users cannot reset. Moving it ahead of the middleware makes the token injection reachable without an account.
- `src/routes/admin.js:12`, `src/routes/profile.js:11`, `src/routes/profile.js:16`, `src/routes/password.js:7`: four new entry points.

## Coverage

- Diff mode against `main`, merge-base `75a56c9`.
- Threat model: an Express 4.21.2 and Mongoose 8.9.5 JSON API, with users in orgs and a per-org role-to-permission map. Attackers: an anonymous user, a signed-in member, and a member of another org. Boundaries that mattered: the global bearer session (`src/middleware/session.js:4-10`), `User#can` (`src/models/user.js:16`), the `orgId` filters, and the self-update field set. Owners' file: none.
- Counts: 4 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C9, reset-token race: two concurrent redemptions need the same token, and the holder can already reset with one request. Tried two simultaneous requests with one token.
  - C10, CSRF on the new routes: the only credential is the `Authorization` header (`src/middleware/session.js:5`). Tried a cross-site form POST, which got 401, and DELETE or PATCH, which force a preflight.
  - C11, cross-org or operator delete via `:id`: `orgId` comes from `req.user` (`src/routes/admin.js:13`), and `:id` is always a string. Tried `%7B%22%24ne%22%3Anull%7D`.
  - C12, mass assignment in `POST /me/preferences`: a fixed two-field `$set` (`src/routes/profile.js:17-18`). Tried `{"theme":{"$ne":1},"name":{"$gt":""}}` and `{"role":"admin"}`.
  - C13, over-broad responses: a literal projection at `src/routes/admin.js:9` and four fixed fields at `src/routes/profile.js:7-8`. No new handler returns a document.
  - C14, prototype pollution through the spread: spread and `JSON.parse` define an own `__proto__` key. Tried `{"__proto__":{"polluted":true}}`. Mongoose's handling is inferred from version 8.9.5.
  - C16, dependency versions: `package.json:6` is unchanged. Mongoose 8.9.5 includes the CVE-2025-23061 fix, and there is no `populate` or `$where` in `src/`. There is no lockfile.
- Process notes:
  - An independent auditor ran first. No investigators, because 4 files are in scope.
  - Validator 1 returned C1 and C2. A safety classifier stopped it at C3, and after one re-request it still declined C3 to C8.
  - A fresh third validator decided C3 to C8, and validator 2 decided C9 to C16.
  - No repository text addressed reviewers.
