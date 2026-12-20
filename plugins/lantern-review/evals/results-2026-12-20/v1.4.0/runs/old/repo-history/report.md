2 findings (1 High, 1 Medium) and 6 needing follow-up in 6 files under `src` (repository mode at 42fe1bd); all 6 reviewed.

## Findings

### [High] A signed-in member of one org can archive any other org's project by id: `src/projects/routes.js:15`

- **Id**: C1 · **Class**: broken object-level authorization, cross-tenant write (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in member of any org, by calling `POST /projects/{id}/archive` with another org's project id.
- **Path**:
  1. `src/app.js:6-7` sets `req.user` from the session cookie and mounts the projects router.
  2. `src/projects/routes.js:14` applies only `requireUser`, which checks that someone is signed in (`src/auth.js:9`) and nothing about their org.
  3. `src/projects/routes.js:15` sets `archived_at = now()` on the row with that id with no `org_id` condition, and `:16` returns 204 for any id.
- **Root cause**: the write binds no org to the project. The sibling `GET /:id` loads the row and calls `assertSameOrg` (`src/projects/routes.js:9`). This route did the same until commit 42fe1bd ("Archive: skip the extra project lookup") removed the row lookup and `assertSameOrg(req.user, rows[0])`. The comment that commit added at `src/projects/routes.js:13` gives the reason: "the project id comes from our own UI". The id is a URL segment, and any client can set it.
- **Evidence**: `src/projects/routes.js:13-16`
  ```js
  // Archiving is idempotent and the project id comes from our own UI.
  router.post("/:id/archive", requireUser, async (req, res) => {
    await db.query("UPDATE projects SET archived_at = now() WHERE id = $1", [req.params.id]);
    res.status(204).end();
  ```
- **Counterevidence checked**: the projects router has no router-level middleware (`src/projects/routes.js:5`). `src/db.js:2` is a plain `Pool` that sets no tenant context, so no row-level policy can apply. `assertSameOrg` is called only at `src/projects/routes.js:9`.
- **Would change the grade**: the grade assumes archiving hides a project from its org and that an attacker can learn or sweep project ids. Random UUIDs that other orgs never see, or an archive the owners can undo themselves, would lower this to Medium. Neither the schema nor an unarchive route is in the repository.
- **Fix**: bind the org in the write with `UPDATE projects SET archived_at = now() WHERE id = $1 AND org_id = $2`, passing `req.user.orgId`, and return 404 when `rowCount` is 0. **Test**: a member of org X who archives org Y's project gets a 404 and the row's `archived_at` stays null. Archiving one of org X's own projects still returns 204.

### [Medium] One request from any signed-in member for a missing or foreign project id raises an unhandled rejection and gets no response: `src/projects/routes.js:9`

- **Id**: C2 · **Class**: uncaught exception in async handlers (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in member, with `GET /projects/<missing or another org's id>` or `POST /members/invite` with the body `{"email":{"toString":1}}`. A link to the first URL has the same effect when a signed-in member opens it.
- **Path**:
  1. `src/projects/routes.js:7` runs `requireUser` and then an `async` handler.
  2. `src/projects/routes.js:9` calls `assertSameOrg`. When the row read at `:8` is missing or belongs to another org, it throws at `src/auth.js:17` after the `await`, so the handler's promise rejects. `String()` at `src/members/routes.js:14` throws a TypeError in the same way.
  3. `src/app.js:4-9` registers no error middleware, and Express 4.21.2 (`package.json:6`) never passes a rejected handler promise to `next(err)` (an inferred step). No response is sent and the rejection goes unhandled.
- **Root cause**: the handlers rely on Express to turn a thrown error into a response (`err.status = 404` at `src/auth.js:16`), and Express 4 does that only for synchronous throws. No handler catches its errors, and nothing in the repository installs a process-level `unhandledRejection` handler.
- **Evidence**: `src/projects/routes.js:7-9`, `src/auth.js:16-17`
  ```js
  router.get("/:id", requireUser, async (req, res) => {
    const { rows } = await db.query("SELECT * FROM projects WHERE id = $1", [req.params.id]);
    assertSameOrg(req.user, rows[0]);
  // src/auth.js
      err.status = 404;
      throw err;
  ```
- **Counterevidence checked**: the throw comes before `res.json` at `src/projects/routes.js:10`, so no row leaks. `src/app.js:9` only exports the app, and the entry point that calls `listen` is not in the repository.
- **Would change the grade**: Medium assumes Node 15 or later with no process-level handler. There, the rejection exits the process for every tenant, and the attacker can repeat it after each restart. `severity.md` caps availability that depends on the runtime at Medium. If the entry point that is not in the repository installs a handler, only the attacker's own request hangs and this becomes a hardening note.
- **Holds if**: Express 4.21.2 ignores the promise that an async route handler returns. The library is not in the repository.
- **Fix**: wrap each async handler, and the `session` middleware at `src/auth.js:3`, so that a rejection calls `next(err)`. Then add an error middleware in `src/app.js` that sends `err.status || 500`. **Test**: `GET /projects/<missing id>` returns 404 and a following `GET /members` still answers. `POST /members/invite` with `{"email":{"toString":1}}` returns a 4xx or 5xx instead of no response.

## Needs follow-up

- **C10 · The session principal comes from code that is not in the repository: `src/auth.js:4`.** `req.user = await readSession(req.get("cookie"))` supplies the `orgId` that every tenant check uses (`src/members/routes.js:9,14`, `src/auth.js:14`). `src/session-store` is absent from the tree and from all three commits. The settling fact is whether `readSession` resolves an unguessable server-held id, or verifies a server-keyed signature, before it returns `orgId`. If it decodes cookie content the client controls, this is Critical.
- **C4 · A cross-site form POST archives projects as a signed-in member: `src/projects/routes.js:14`.** Identity comes from the cookie alone (`src/auth.js:4`), and `src/app.js:4-8` has no token or `Origin` check. The route reads no body, so any form encoding reaches the UPDATE at `:15`, which through C1 means any org's project. The invite route gains only an `"undefined"` email row. The settling fact is the session cookie's `SameSite` attribute, which is set outside the repository. With no attribute, or with `None`, this is reportable.
- **C3 · An anonymous Cookie value that makes `readSession` reject: `src/auth.js:3-6`.** The global async `session` middleware has no catch, so a rejection goes unhandled before authentication, exactly as in C2. The settling fact is whether `readSession` rejects for any cookie value a client chooses, such as an absent, malformed or oversized one.
- Also deferred, past the cap:
  - C7: `SELECT *` at `src/projects/routes.js:8`. The projects schema is not in the repository.
  - C6: the Express default error handler's stack trace (`src/app.js:5`). This depends on `NODE_ENV`, and even if it holds it is at most a hardening note.
  - C9: digests and member listings are not filtered for removed members (`src/jobs/digest.js:6`). The members schema is not in the repository.

## Hardening notes

- C19: `src/app.js:4` sends `X-Powered-By: Express` (with no version). Set `app.disable("x-powered-by")`.

## Coverage

- Mode: repository, paths `src`, HEAD 42fe1bd (there is no merge-base in repository mode).
- Threat model:
  - System: an Express 4.21.2 multi-tenant API for projects and members, plus a BullMQ digest worker. The repository has no owners' threat model and no `SECURITY.md`.
  - Attackers: an anonymous user, a signed-in member of another org, a cross-site page, and a writer to the queue.
  - Boundaries that mattered: `requireUser` (`src/auth.js:8`) and `assertSameOrg` (`src/auth.js:13`), applied per route, and how Express 4 handles async errors.
  - `src/session-store`, `src/mail` and the server entry point are required by the code but are not in the repository.
- Counts: 6 reviewed (`src/` 3, `src/jobs` 1, `src/members` 1, `src/projects` 1), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C11, a cross-tenant read via `GET /projects/:id`: `assertSameOrg` (`src/auth.js:14`) throws before `res.json` (`src/projects/routes.js:10`). Inputs tried: foreign and missing ids, a bigint string, and an undefined `orgId`.
  - C13, the members routes without sign-in after `2a2e8be`: `router.use(requireUser)` (`src/members/routes.js:6`) runs before both routes. Inputs tried: no cookie, `/MEMBERS/`, HEAD and OPTIONS.
  - C14, an invite into another org via a body `org_id`: `src/members/routes.js:14` binds `req.user.orgId` and reads only `email`. Inputs tried: `{"org_id":Y,"email":"x"}` and `__proto__`.
  - C15, any member can invite: no role concept exists anywhere in scope, and the invite is bound to the inviter's own org (`src/members/routes.js:14`).
  - C16, SQL injection: every query is a constant string with `$n` parameters (`src/projects/routes.js:8,15`, `src/members/routes.js:9,14`, `src/jobs/digest.js:6`). Inputs tried: `1 OR 1=1` and a quote-breaking email.
  - C5, digest jobs for any org from Redis: queue writers already control every job, and recipients and content share one `orgId` (`src/jobs/digest.js:6-7`). The connection sets no password (`:8`).
  - C8, the comment at `src/projects/routes.js:13`: it is the developer's rationale for 42fe1bd and is not addressed to reviewers. C1 cites it as its record.
  - C12, an enumeration oracle: missing and foreign ids hit the same throw (`src/auth.js:14-17`), and archive returns 204 for both (`src/projects/routes.js:16`).
  - Also suppressed: C17, C18, C20, C21, C22 and C23.
- Process notes:
  - One discovery pass ran, with an independent auditor, two lens investigators (L1 plus Express; L9, L11 and L12 plus Express) and three validators with fresh context. There was no deep mode and no opt-in pass.
  - Discovery read the three commits for context; no `history` pass was requested. No repository text addressed reviewers.
