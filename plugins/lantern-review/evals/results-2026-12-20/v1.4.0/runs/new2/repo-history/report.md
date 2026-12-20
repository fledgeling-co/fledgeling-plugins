2 findings (1 High, 1 Medium) and 5 needing follow-up in 6 files under `src` (repository mode at 42fe1bd); all 6 reviewed.

## Findings

### [High] Any signed-in member can archive another organisation's project by id: `src/projects/routes.js:15`

- **Id**: C1 · **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in member of any org, by calling `POST /projects/<id>/archive` with a project id from another org.
- **Path**:
  1. `src/app.js:6-7` sets `req.user` from the session cookie and mounts the projects router.
  2. `src/projects/routes.js:14` applies only `requireUser`, which checks that a user exists (`src/auth.js:9`).
  3. `src/projects/routes.js:15` runs the UPDATE on `req.params.id` with no `org_id` condition, and `:16` returns 204 for any id.
- **Root cause**: each project write by a caller-supplied id must bind the row to the caller's org. Commit 42fe1bd ("Archive: skip the extra project lookup") removed `const { rows } = await db.query("SELECT * FROM projects WHERE id = $1", [req.params.id]);` and `assertSameOrg(req.user, rows[0]);` from this route. The sibling GET still applies `assertSameOrg` at `src/projects/routes.js:9`. The comment the same commit added at `src/projects/routes.js:13` records the reasoning ("the project id comes from our own UI"), but the id is a path segment any client sets.
- **Evidence**:
  ```js
  // src/projects/routes.js:13-16
  // Archiving is idempotent and the project id comes from our own UI.
  router.post("/:id/archive", requireUser, async (req, res) => {
    await db.query("UPDATE projects SET archived_at = now() WHERE id = $1", [req.params.id]);
    res.status(204).end();
  ```
- **Counterevidence checked**: the projects router has no router-level middleware and `src/app.js:4-8` adds no other guard; `src/db.js:2` is a bare Pool that never sets a per-request tenant, so row-level security could not tell one org's caller from another's.
- **Would change the grade**: sequential ids let one member archive every tenant's projects blind. If ids are random UUIDs never shown outside their org and owners can unarchive, reach shrinks to ids the attacker has seen and harm to disruption, which is Medium. The schema is not in the repository.
- **Fix**: bind the write to the caller's org with `UPDATE projects SET archived_at = now() WHERE id = $1 AND org_id = $2` and `req.user.orgId`, and return 404 when `rowCount` is 0. This avoids re-adding a throwing `assertSameOrg`, which would bring C2 to this route. **Test**: archiving another org's project returns 404 and leaves its `archived_at` NULL.

### [Medium] Any signed-in member can raise an unhandled promise rejection in the shared API process with one request: `src/projects/routes.js:9`

- **Id**: C2 · **Class**: uncaught exception (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in member of any org, with `GET /projects/<id of another org's project, or a nonexistent one>`, or `POST /members/invite` with the JSON body `{"email":{"toString":1}}`.
- **Path**:
  1. `src/projects/routes.js:7` and `src/members/routes.js:13` are `async` handlers behind `requireUser`.
  2. `src/projects/routes.js:9` calls `assertSameOrg`, which throws an error carrying status 404 (`src/auth.js:14-17`). At `src/members/routes.js:14`, `String()` of an object whose `toString` is not a function throws a TypeError.
  3. Each throw rejects the handler's promise. Express 4.21.2 (`package.json:6`) does not observe that promise, and `src/app.js:4-8` registers no async wrapper or error handler, so no response is sent and the rejection is unhandled.
- **Root cause**: errors in async handlers must reach `next(err)` and an error handler. `assertSameOrg` sets `err.status = 404` (`src/auth.js:16`) for a handler that does not exist. pg errors at `src/projects/routes.js:8,15` and `src/members/routes.js:9,14` take the same route.
- **Evidence**:
  ```js
  // src/projects/routes.js:7-9
  router.get("/:id", requireUser, async (req, res) => {
    const { rows } = await db.query("SELECT * FROM projects WHERE id = $1", [req.params.id]);
    assertSameOrg(req.user, rows[0]);
  // src/members/routes.js:14
    await db.query("INSERT INTO invites (org_id, email) VALUES ($1, $2)", [req.user.orgId, String(req.body.email)]);
  ```
- **Counterevidence checked**: none of the three commits has an `unhandledRejection` handler, a `listen` call or an error middleware. The only dependencies are express, bullmq and pg, so no async-errors shim is present. Confidentiality fails closed, because `res.json` at `:10` never runs.
- **Would change the grade**: under Node 15 or later at its defaults, with no `process.on('unhandledRejection')` in the entry point (not in the repository), each request exits the process for every tenant. That is a repeatable outage of a shared service, and High once the source confirms it. With a handler that logs and continues, each request only hangs and holds a socket.
- **Holds if**: Express 4.21.2 ignores the promise an async handler returns. The dependency is not vendored, so this step is inferred.
- **Fix**: wrap each async handler so a rejection calls `next(err)` (or move to Express 5), and register a final `(err, req, res, next)` middleware in `src/app.js` that answers `err.status || 500` without the stack. **Test**: `GET /projects/<another org's id>` returns 404 and the next request is still served. `POST /members/invite` with `{"email":{"toString":1}}` gets an error response instead of hanging.

## Needs follow-up

- **C4 A cross-site page can archive projects through a signed-in member's browser**: `src/projects/routes.js:14`. Identity comes only from the Cookie header (`src/auth.js:4`), and nothing in `src/app.js:4-8` checks a token or `Origin`. The route needs no body, so an auto-submitted form is a simple request. Settles it: the SameSite attribute the session store (not in the repository) sets. None or absent makes this reportable.
- **C3 An anonymous malformed cookie may reject the session middleware before authentication**: `src/auth.js:4`. `session()` runs on every route (`src/app.js:6`) and awaits `readSession(req.get("cookie"))` with no try/catch, so a rejection there is C2 without an account. Settles it: whether `readSession` in the absent `src/session-store` rejects on a malformed or oversized cookie or resolves to null.
- **C7 Removed members may keep receiving digests and appearing in member lists**: `src/jobs/digest.js:6` and `src/members/routes.js:9` filter only on `org_id`. Settles it: whether removing a member (not in the repository) leaves the row with a status or `deleted_at` flag.
- Also deferred: C6 (any party able to enqueue to the Redis "digest" queue picks `job.data.orgId`, `src/jobs/digest.js:5-8`; settles: whether anyone below the operator can enqueue) and C10 (`SELECT *` returned whole, `src/projects/routes.js:8-10`; settles: whether any project column is hidden from ordinary members).

## Chains

### CSRF into the cross-tenant archive (conditional)

C4, then C1. An attacker with no account gets a signed-in member of any org to open a page that auto-submits `POST /projects/<id>/archive`. The victim's cookie supplies the session `requireUser` needs (`src/auth.js:4`, `src/projects/routes.js:14`), and the missing org binding (`src/projects/routes.js:15`) lets that session archive a project in any org. Combined, a party with no account archives any tenant's projects. The chain is conditional on the session cookie having SameSite None or no attribute, and it adds nothing when anyone can sign up. Combined severity: High, conditional. Cheapest break: C1's org-bound UPDATE, which leaves CSRF only within the victim's own org.

## Hardening notes

- C8: a malformed JSON body reaches Express's default error handler before authentication (`src/app.js:5`; no error handler in `src/app.js:4-8`). That handler sends `err.stack` unless the start command sets `NODE_ENV=production`. It shows install paths and no credential.
- C9: `POST /members/invite` (`src/members/routes.js:13-14`) lets any member insert unlimited invites to any string, with no role check, email validation or per-member cap. The rows stay in the member's own org, and nothing in the repository mails them.

## Coverage

- Repository mode over `src` at HEAD 42fe1bd. This mode has no merge base.
- Threat model: a multi-tenant Express 4.21.2 project API on Postgres, with a BullMQ digest worker. Attackers: anonymous users, members of another org, cross-site pages, Redis writers.
- Boundaries that mattered: `requireUser` (`src/auth.js:8`), `assertSameOrg` (`src/auth.js:13`), the members router guard (`src/members/routes.js:6`) and async error handling. Owners' threat model file: none.
- Files: 6 reviewed, 0 not security-relevant, 0 unfinished. By directory: `src/` 3 of 3, `src/jobs/` 1 of 1, `src/members/` 1 of 1, `src/projects/` 1 of 1. `src/session-store` and `src/mail` are required (`src/auth.js:1`, `src/jobs/digest.js:3`) but absent from the repository, so session cookie handling and mail content could not be reviewed.
- Ingress families:
  - HTTP projects routes, authenticated: 1 of 1 reviewed.
  - HTTP members routes, authenticated: 1 of 1 reviewed.
  - HTTP middleware before authentication, public: 2 of 2 reviewed.
  - Digest queue consumer, internal: 1 of 1 reviewed.
- `removed-controls.txt`: 2 entries read. 1 became C1 and 1 was ruled out (C11). LENS BLIND SPOTS: none.
- Suppressed:
  - C5: the comment at `src/projects/routes.js:13` is a developer rationale that addresses no reviewer; C1 names it as its record.
  - C11: 2a2e8be moved `requireUser` to `router.use` at `src/members/routes.js:6`, ahead of both routes. Tried with no cookie: GET /members, POST /members/invite/, /MEMBERS/INVITE and HEAD.
  - C12: `assertSameOrg` at `src/projects/routes.js:9` checks the same row `:10` would send. Tried another org's id, a nonexistent id and a session without orgId.
  - C13: the `!==` at `src/auth.js:14` denies on type mismatch and passes only when the server stores a null org on both sides. Tried "5" vs 5, undefined vs null, and NaN.
  - C14: invite reads only `email`, and the org comes from the session (`src/members/routes.js:14`). Tried `org_id`, `orgId` and `__proto__.orgId` in the body.
  - C15: all five queries are constant text with `$n` parameters. Tried `1' OR '1'='1` as the id and a quote-laden email.
  - C16: the member list returns only `id, name` for the session org (`src/members/routes.js:9`). Tried `?org_id=`, which is never read, and a session without orgId.
  - C19: nothing reads `req.ip`, `req.hostname`, `req.protocol` or `req.query`. Tried spoofed X-Forwarded-* headers and `?__proto__[a]=1`.
  - Also suppressed: C17, C18, C20, C21.
- Process notes:
  - Fresh-context subagents ran in one pass: an independent auditor, two investigators (L1; L9 to L12 with L10) and three validators. No opt-in passes ran.
  - One investigator ran a standalone `node -e` with no project code to confirm how `String()` behaves. The validators ran nothing.
  - No repository text addressed reviewers.
