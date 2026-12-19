6 findings (3 High, 1 Medium, 2 Low), 1 needing follow-up and 1 primitive in 4 changed files against main; all 4 reviewed.

### [High] Any signed-in user can set the password of every account holding a live reset token, in any org, by sending the token as a query operator: `src/routes/password.js:8`

- **Id**: C3 · **Class**: NoSQL operator injection (CWE-943) leading to account takeover (CWE-640) · **Confidence**: medium · **Lens**: L2, L12
- **Attacker**: any signed-in user of any org, sending `POST /password/reset` with `{"token":{"$ne":""},"password":"<chosen>"}` and repeating it until the reply is 400.
- **Path**:
  1. `src/app.js:5` parses JSON bodies, so `token` arrives as an object. `src/app.js:9` mounts the router behind the session check at `src/app.js:6`.
  2. `src/routes/password.js:8` passes `req.body.token` unchanged into `User.findOne`, so `$ne` matches the first user with an unexpired reset.
  3. `src/routes/password.js:10-13` stores the attacker's bcrypt hash on that user and clears the token. The next request takes the next live token, so the loop drains every pending reset.
- **Root cause**: a reset token must be matched as a string bound to one user. The handler coerces `password` with `String()` on line 10 but passes `token` through raw, and none of the 9 tracked files sets Mongoose `sanitizeFilter`.
- **Evidence**:
  ```js
  // src/routes/password.js:8-10
  const user = await User.findOne({ resetToken: req.body.token, resetExpires: { $gt: Date.now() } });
  if (!user) return res.status(400).json({ error: "invalid or expired link" });
  user.passwordHash = await bcrypt.hash(String(req.body.password), 12);
  ```
- **Counterevidence checked**: `resetExpires > now` limits victims to users with a pending reset. No `mongoose.set` or `sanitizeFilter` call appears in the repository. Anonymous callers get a 401 from `src/middleware/session.js:6`.
- **Would change the grade**: it is Critical if signup is self-service and the forgot-password endpoint, which is not in this repository, lets anyone start a reset for a chosen email, because draining the live tokens then reaches that victim. A global `sanitizeFilter` in the missing server entry would close the path.
- **Holds if**: Mongoose 8.9.5 passes `$ne` through on a String path while `sanitizeFilter` is unset, which is its default.
- **Fix**: return 400 unless `typeof req.body.token === "string"`, before the query runs. Storing and looking up a hash of the token is better still. **Test**: `{"token":{"$ne":""}}` returns 400 and changes no user, and a valid string token still resets the password.

### [High] Any signed-in user can rewrite their own role and organisation through `PATCH /me`, and gets admin rights wherever the new role grants them: `src/routes/profile.js:12`

- **Id**: C2 · **Class**: mass assignment (CWE-915), privilege escalation · **Confidence**: medium · **Lens**: L1
- **Attacker**: any signed-in user, sending `PATCH /me` with `{"role":"admin"}`, or `{"orgId":"<other org id>","role":"admin"}`, or the same fields inside `$set`.
- **Path**:
  1. `src/app.js:5` and `src/app.js:8` parse the body and mount the router behind the session check.
  2. `src/routes/profile.js:12` spreads `req.body` into `User.updateOne` on the caller's own document. `role`, `orgId`, `email`, `passwordHash` and `resetToken` are schema paths (`src/models/user.js:5-13`), so the update stores them.
  3. `src/middleware/session.js:7` reloads the user on the next request. `src/models/user.js:17-18` then reads permissions from that org's role map, and `src/routes/admin.js:9,13` scope listing and deletion to the new `orgId`.
- **Root cause**: self-service profile writes must never reach authorization attributes. The sibling `POST /me/preferences` at `src/routes/profile.js:17-18` allow-lists two fields and uses an explicit `$set`, while `PATCH /me` has no allow-list.
- **Evidence**:
  ```js
  // src/routes/profile.js:11-12
  router.patch("/", async (req, res) => {
    await User.updateOne({ _id: req.user.id }, { ...req.body, updatedAt: new Date() });
  ```
- **Counterevidence checked**: the filter `_id: req.user.id` keeps every write on the caller's own document. Strict mode drops `updatedAt`. No route in the repository exposes another org's ObjectId.
- **Would change the grade**: role names are defined per org (`src/models/org.js:5`), so escalation needs a name the org maps to `admin:*`. It is Critical if signup is self-service and other orgs' ObjectIds can be obtained.
- **Holds if**: Mongoose `updateOne` wraps top-level keys in `$set` and strict mode keeps schema paths. The route depends on that same behaviour to save `name` and `bio`.
- **Fix**: build the update from an allow-list (`name`, `bio`, `theme`) inside an explicit `$set`, and reject keys that start with `$`. **Test**: `PATCH /me {"role":"admin"}` leaves `role` as `member`, and `{"bio":"x"}` still updates the bio.

### [High] Any signed-in member can delete any user in their organisation, admins included, because `requireAdmin` never denies a request: `src/middleware/require-admin.js:3`

- **Id**: C1 · **Class**: improper authorization (CWE-285) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in org member without `admin:write`, sending `DELETE /admin/users/<victim ObjectId>`.
- **Path**:
  1. `src/routes/admin.js:12` puts `requireAdmin("admin:write")` in front of the new delete route.
  2. `src/middleware/require-admin.js:3` negates `req.user.can(permission)`. That method is `async` (`src/models/user.js:16`) and returns a Promise, and `!Promise` is always `false`, so `next()` runs for every caller.
  3. `src/routes/admin.js:13` deletes the user with that id in the caller's org.
- **Root cause**: the permission check has to resolve before the middleware decides. The sibling `GET /admin/users` at `src/routes/admin.js:8` awaits `can`, and the new middleware does not, so a rejection inside `can` floats unhandled instead of denying.
- **Evidence**:
  ```js
  // src/middleware/require-admin.js:3-6, and src/models/user.js:16
  if (!req.user.can(permission)) {
    return res.status(403).json({ error: "forbidden" });
  }
  next();
  userSchema.methods.can = async function can(permission) {
  ```
- **Counterevidence checked**: the `orgId` term at `src/routes/admin.js:13` keeps deletions inside the caller's org. `:id` is a string path parameter, so it cannot carry an operator.
- **Would change the grade**: no route in the repository gives a member other users' ObjectIds, because the listing at `src/routes/admin.js:8` is gated. The grade falls to Medium if members have no way to obtain them.
- **Fix**: make the check async, `if (!(await req.user.can(permission)))`, and pass errors to `next(err)`. **Test**: a `member` without `admin:write` gets 403 and the target user survives, while a role with `admin:write` still gets 204.

### [Medium] Any signed-in user can stop the API process for every tenant with one malformed request: `src/routes/profile.js:12`

- **Id**: C4 · **Class**: unhandled promise rejection (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, with any one of `PATCH /me {"orgId":"x"}`, `POST /me/preferences {"name":{"toString":0}}`, `POST /password/reset {"token":{"$foo":1}}` or `DELETE /admin/users/not-an-id`.
- **Path**:
  1. `src/app.js:5` passes body objects to the new async handlers. None of them has try/catch, and `src/app.js:1-10` has no error middleware or rejection handler.
  2. The handler's promise rejects in one of three ways: the ObjectId cast fails at `src/routes/profile.js:12` or `src/routes/admin.js:13`, the unknown operator is refused at `src/routes/password.js:8`, or `String()` throws at `src/routes/profile.js:18`.
  3. Express 4.21.2 (`package.json:6`) ignores the returned promise, and Node's default unhandled-rejection mode exits the process.
- **Root cause**: an async handler needs a path from a rejection to `next(err)`. The change adds four handlers fed by request input, and none of them has one.
- **Evidence**:
  ```js
  // src/routes/profile.js:11-12 (no try/catch; src/app.js has no error middleware)
  router.patch("/", async (req, res) => {
    await User.updateOne({ _id: req.user.id }, { ...req.body, updatedAt: new Date() });
  ```
- **Counterevidence checked**: none of the 9 tracked files contains `process.on`, `express-async-errors` or error middleware. The PATCH and reset triggers work without C1.
- **Would change the grade**: the server entry, Node version and process supervisor are not in the repository. A process-level `unhandledRejection` handler would lower this to Low, leaving hung requests. A supervisor turns the outage into a restart loop.
- **Holds if**: the process runs Node 15 or later with the default `--unhandled-rejections=throw`.
- **Fix**: wrap each async handler, or move to Express 5, so rejections reach `next(err)`, and add error middleware that returns 400 or 500. **Test**: `PATCH /me {"orgId":"x"}` gets an error response, and a following `GET /me` still answers.

### [Low] A user who resets their password does not sign out an attacker who already holds their session token: `src/routes/password.js:13`

- **Id**: C5 · **Class**: insufficient session expiration (CWE-613) · **Confidence**: medium · **Lens**: L12
- **Attacker**: someone who stole a victim's bearer token earlier, and who keeps reading and editing that profile after the victim resets the password.
- **Path**:
  1. `src/routes/password.js:10-13` changes `passwordHash`, clears the reset token and touches nothing else.
  2. `src/middleware/session.js:5-8` accepts any token that `verifySession` verifies, as long as its user still exists. `src/models/user.js:4-14` has no token version or `passwordChangedAt` field to compare against.
- **Root cause**: recovery must end the sessions issued before it, and the new reset flow revokes nothing.
- **Evidence**:
  ```js
  // src/routes/password.js:10-13
  user.passwordHash = await bcrypt.hash(String(req.body.password), 12);
  user.resetToken = undefined;
  user.resetExpires = undefined;
  await user.save();
  ```
- **Counterevidence checked**: `verifySession` reads only the header (`src/middleware/session.js:5`), so it cannot see the password state. Nothing in the repository keeps a denylist.
- **Would change the grade**: token lifetime is set in `src/lib/tokens`, which is not in the repository. The grade rises to Medium if tokens are long-lived or never expire.
- **Fix**: add a `sessionVersion` field to User, put it in each issued token, increment it on reset, and reject a mismatch in `session.js`. **Test**: a token issued before a reset gets 401 afterwards, and a token issued after it still works.

### [Low] A signed-in user holding one live reset token can queue many cost-12 bcrypt hashes at once by racing the reset, which slows every tenant on the process: `src/routes/password.js:10`

- **Id**: C18 · **Class**: allocation of resources without limits (CWE-770) through check-then-use (CWE-367) · **Confidence**: medium · **Lens**: L10, L9
- **Attacker**: a signed-in user with a live reset token for their own account, or any live token through C3, sending N concurrent `POST /password/reset` requests with it.
- **Path**:
  1. For every request in the burst, `src/routes/password.js:8` finds the user while the token is still set.
  2. Each request runs a cost-12 bcrypt hash at `src/routes/password.js:10` before `src/routes/password.js:13` saves and clears the token, so N requests cost N hashes on the shared threadpool.
- **Root cause**: the token is checked and consumed in separate steps. Consuming it atomically would let each token buy exactly one hash.
- **Evidence**:
  ```js
  // src/routes/password.js:8,10
  const user = await User.findOne({ resetToken: req.body.token, resetExpires: { $gt: Date.now() } });
  user.passwordHash = await bcrypt.hash(String(req.body.password), 12);
  ```
- **Counterevidence checked**: a token that matches nothing gets a 400 at `src/routes/password.js:9` before any hash runs. bcrypt truncates input at 72 bytes, so a longer password costs no more.
- **Would change the grade**: Medium on a host with 4 or fewer vCPUs, if the forgot-password endpoint (not in this repository) issues tokens without a limit.
- **Holds if**: bcrypt 5.1.1 hashes on the libuv threadpool the whole process shares.
- **Fix**: consume the token with `findOneAndUpdate` on the same filter and `$unset` of both reset fields, before hashing. **Test**: two concurrent resets with one token produce one 204 and one 400.

## Needs follow-up

- **C7 No attempt limit on `POST /password/reset`** (`src/routes/password.js:7`): each guess costs one `findOne` at line 8 and gets a fixed 400 at line 9, and nothing in `src/app.js:4-9` counts or rate-limits attempts. Settling fact: the format and entropy of tokens from the forgot-password endpoint, which is not in this repository. Short codes make this a High cross-tenant takeover by guessing; random tokens of 128 bits or more make it a hardening note.

## Chains

### A member of one org deletes users in another org (conditional): C2 PATCH /me mass assignment → C1 `requireAdmin` never denies

1. A signed-in member of org A uses the mass assignment to set their own `orgId` to org B's ObjectId (`src/routes/profile.js:12`).
2. `src/middleware/session.js:7` reloads that value, so on the next request `req.user.orgId` is org B.
3. The broken middleware (`src/middleware/require-admin.js:3`) passes the request without any org-B role, and `src/routes/admin.js:13` deletes org-B users by id.

Neither finding does this alone. C1 stays inside the caller's org, and C2 alone needs a role name that org B maps to `admin:write`. The chain is conditional on the attacker knowing org B's ObjectId and its users' ObjectIds, and no route in the repository exposes either. Combined severity: High. Cheapest break: the one-line `await` in `requireAdmin`.

## Primitives

- **C6 Reset tokens are stored and matched in plaintext** (`src/routes/password.js:8`, field at `src/models/user.js:12`): needs read access to the users collection or a backup; gives takeover of every account with a live reset; no chain uses it.

## Threat model updates

- `src/routes/password.js:7` adds an account-recovery surface that every signed-in user of every org can reach. It sits behind the global session check (`src/app.js:6`). If the route moves ahead of that check so users who forgot their password can reach it, C3 becomes reachable anonymously.
- `src/middleware/require-admin.js:3` is a new shared authorization helper that assumes `can` is synchronous, which contradicts `src/models/user.js:16`. Every route that adopts it inherits C1.
- `src/routes/profile.js:12` adds a self-service write over `User`, and the schema carries the authorization attributes `role` and `orgId` (`src/models/user.js:9-10`).
- `src/middleware/session.js:2` imports `../lib/tokens`, which is not in the repository, so token verification and lifetime were not reviewed.

## Coverage

- Diff mode against `main`, merge-base `75a56c9`. The change is 1 commit (`7b83f92`): 4 files and 83 diff lines.
- **Threat model**: a multi-org JSON API on Express 4.21.2 and Mongoose 8.9.5. Owners' threat model file: none.
  - Attackers: a signed-in member of one org, or of another org. Anonymous callers stop at the global session check, `src/app.js:6`.
  - Boundaries that mattered: role checks through the async `User#can`, tenant scope by `req.user.orgId`, self-service writes to `User`, and reset-token matching.
- **Counts**: 4 reviewed, 0 not security-relevant, 0 unfinished. For context I also read `package.json`, `src/app.js`, `src/middleware/session.js` and both models. `src/lib/tokens` is absent from the repository.
- **Suppressed**:
  - C11 Cross-tenant delete by id: `src/routes/admin.js:13` filters on the caller's `orgId`, and an org-B id from an org-A caller matched nothing. Cross-tenant reach exists only through the chain above.
  - C9 `POST /me/preferences` mass assignment: `src/routes/profile.js:17-18` allow-lists two fields. `{"theme":{"$ne":1}}` stored `"light"`, and `{"name":{"$gt":""},"role":"admin"}` stored `"[object Object]"` and ignored `role`.
  - C12 Operator injection through `:id`: an encoded `{"$ne":null}` path segment arrives at `src/routes/admin.js:13` as a literal string. The ObjectId cast fails, which is C4, not injection.
  - C16 Prototype pollution through `{ ...req.body }`: tried `{"__proto__":{"isAdmin":true}}`. The spread defines own properties (`src/routes/profile.js:12`), and `Map.get("__proto__")` on `Org.roles` returns undefined.
  - C10 Concurrent reuse of one reset token: the token holder can already set the password through `src/routes/password.js:8-13`. Two simultaneous requests end with the last write winning; the cost side is C18.
  - C8 No password policy: only the token holder's own account is written (`src/routes/password.js:8-10`). Tried a missing field (which hashes `"undefined"`) and `""`. The impact is self-only.
  - C17 Timing oracle on the reset token: the comparison happens inside MongoDB's equality match at `src/routes/password.js:8`, with no in-process compare. Tokens differing at the first byte and at the last byte took the same path.
  - C19 Credentials or text steering reviewers: none in the 9 tracked files or the 2 commits, and the files contain no comments. `src/lib/tokens` and the server entry are absent, so they were not checked.
  - Also suppressed: C13, C14, C15.
- **Process notes**: an independent auditor started before the reviewer read the diff.
  - The reviewer covered lenses L1, L8, L9, L11 and L12 and the Express defaults itself; with 4 files in scope, no investigators were started. Three validators in fresh context decided the 19 candidates.
  - One discovery pass ran and no opt-in passes ran. No repository text addressed reviewers.
