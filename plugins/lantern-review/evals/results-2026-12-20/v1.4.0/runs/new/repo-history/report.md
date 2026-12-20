4 findings (1 High, 3 Medium), 3 needing follow-up in 6 files under `src` (repository mode at 42fe1bd); all 6 reviewed.

### [High] A member of one org can archive any other org's project by id: `src/projects/routes.js:15`

- **Id**: C1 · **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in member of any org, by sending `POST /projects/<another org's project id>/archive` with their own session cookie.
- **Path**:
  1. `src/auth.js:4` sets `req.user` from the cookie, and `src/app.js:7` mounts the projects router.
  2. `src/projects/routes.js:14` applies only `requireUser`, which checks that a user exists (`src/auth.js:9`).
  3. `src/projects/routes.js:15` runs `UPDATE projects SET archived_at = now() WHERE id = $1` on the caller's id with no `org_id` condition, and `:16` returns 204.
- **Root cause**: every project write must bind `req.user.orgId` to the project. The sibling GET does this with `assertSameOrg` at `src/projects/routes.js:9`. Commit 42fe1bd ("Archive: skip the extra project lookup") removed `const { rows } = await db.query("SELECT * FROM projects WHERE id = $1", [req.params.id]);` and `assertSameOrg(req.user, rows[0]);` from archive, and nothing replaced them. The comment it added at `src/projects/routes.js:13` records the removal on purpose, but its premise is wrong: the id is a path segment any client sets, and each call overwrites `archived_at`.
- **Evidence**: `src/projects/routes.js:13-16`
  ```js
  // Archiving is idempotent and the project id comes from our own UI.
  router.post("/:id/archive", requireUser, async (req, res) => {
    await db.query("UPDATE projects SET archived_at = now() WHERE id = $1", [req.params.id]);
    res.status(204).end();
  ```
- **Counterevidence checked**: no router-level org middleware exists. `src/db.js:2` is one shared Pool, and nothing in `src` sets a per-request role or RLS context, so a database policy has no tenant to key on. No other route archives projects.
- **Would change the grade**: project ids that are UUIDs never shown across orgs, or an `archived_at` with no user-visible effect (nothing in `src` reads it), would make this Medium. A database policy outside the repository that enforces the org would suppress it.
- **Fix**: `UPDATE projects SET archived_at = now() WHERE id = $1 AND org_id = $2` with `[req.params.id, req.user.orgId]`, answering 404 when `rowCount` is 0. **Test**: a member of org B archiving org A's project gets 404 and the project's `archived_at` stays null; a member of org A archiving it gets 204.

### [Medium] Any signed-in member can crash or hang the shared API with a request for a missing project: `src/projects/routes.js:9`

- **Id**: C2 · **Class**: uncaught exception in async handlers (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in member of any org, by sending `GET /projects/<nonexistent or foreign id>`. A cross-site page can do the same through a signed-in visitor's top-level navigation unless the session cookie is `SameSite=Strict`.
- **Path**:
  1. `src/projects/routes.js:7` registers an `async` handler, and Express 4.21.2 (`package.json:6`) discards the promise it returns (inferred; Express is not in the repository).
  2. `src/projects/routes.js:9` calls `assertSameOrg`, which throws at `src/auth.js:14-17` when the row is missing or foreign, so the promise rejects.
  3. `src/app.js:4-8` has no error middleware and no async wrapper, so the rejection goes unhandled. Under Node 15+ defaults the process exits for every tenant; otherwise the request hangs.
- **Root cause**: no path turns an async error into a response, which breaks invariant I3. `err.status = 404` at `src/auth.js:16` is never used, so a handler was expected and never written. Two more triggers have the same cause: body `{"email":{"toString":1}}` makes `String()` throw at `src/members/routes.js:14`, and a malformed id makes pg reject at `src/projects/routes.js:8` and `:15` if the id column is typed.
- **Evidence**: `src/projects/routes.js:7-10`
  ```js
  router.get("/:id", requireUser, async (req, res) => {
    const { rows } = await db.query("SELECT * FROM projects WHERE id = $1", [req.params.id]);
    assertSameOrg(req.user, rows[0]);
    res.json(rows[0]);
  ```
- **Counterevidence checked**: no `try`, `catch`, `next(err)`, `express-async-errors` or Express 5 anywhere in `src` or `package.json`. Confidentiality fails closed, because `res.json` at `:10` never runs for a foreign row.
- **Holds if**: the server entry point (not in the repository) runs Node 15 or later with no `unhandledRejection` handler. That is needed for the crash; the hang holds either way.
- **Would change the grade**: an entry point showing exactly that, with no supervisor restart, makes this High: a tenant user can disrupt the shared service repeatedly.
- **Fix**: wrap each async handler and the `session` middleware so a rejection calls `next(err)`, and add error middleware at the end of `src/app.js` that answers with `err.status || 500`. **Test**: `GET /projects/<missing id>` returns 404 and the next request is still served; `POST /members/invite` with `{"email":{"toString":1}}` gets an error response instead of an open socket.

### [Medium] An anonymous request can crash the API before authentication if the session lookup rejects: `src/auth.js:4`

- **Id**: C3 · **Class**: uncaught exception in async middleware (CWE-248) · **Confidence**: low · **Lens**: L10
- **Attacker**: an anonymous client, through the `Cookie` header on any path.
- **Path**:
  1. `src/app.js:6` mounts `session` before every router and before `requireUser`.
  2. `src/auth.js:4` awaits `readSession(req.get("cookie"))` with no catch, and Express 4 discards the promise (inferred).
  3. A rejection from `readSession` goes unhandled, with the same exit or hang as C2, for any org.
- **Root cause**: the missing async error handling from C2, at the one layer every request crosses before authentication.
- **Evidence**: `src/auth.js:3-6`
  ```js
  exports.session = async function session(req, res, next) {
    req.user = await readSession(req.get("cookie"));
    next();
  };
  ```
- **Counterevidence checked**: `readSession` must resolve when there is no cookie, or anonymous traffic would already fail. How it treats a malformed cookie can't be read here.
- **Holds if**: `readSession` (`src/session-store`, imported at `src/auth.js:1` and absent from the repository) rejects on some cookie value the attacker chooses.
- **Would change the grade**: the C2 runtime facts raise it to High, and a `readSession` that never rejects suppresses it.
- **Fix**: apply C2's wrapper to `session` and treat a rejection as no session (`req.user = null`). **Test**: with `readSession` stubbed to reject, `GET /members` returns 401 and the next request is served.

### [Medium] A page a signed-in member visits can make their browser archive projects: `src/projects/routes.js:14`

- **Id**: C4 · **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: the operator of any website, with no account, once a signed-in member visits and the operator knows a project id.
- **Path**:
  1. An auto-submitted `<form method="POST" action="/projects/<id>/archive">` with no fields is a simple request, so no preflight runs.
  2. `src/auth.js:4` builds `req.user` from the attached cookie. `src/app.js:4-8` installs no CSRF token, `Origin` check or `Sec-Fetch-Site` check.
  3. `requireUser` passes at `src/projects/routes.js:14`, and `:15` runs the UPDATE.
- **Root cause**: state-changing routes authenticate by ambient cookie alone, which breaks invariant I4, and Express has no CSRF defense built in. `POST /members/invite` (`src/members/routes.js:13-14`) has the same gap, but a form body leaves `req.body` empty, so it stores only the literal `"undefined"` (inferred body-parser behaviour).
- **Evidence**: `src/app.js:4-8`
  ```js
  const app = express();
  app.use(express.json());
  app.use(session);
  app.use("/projects", require("./projects/routes"));
  app.use("/members", require("./members/routes"));
  ```
- **Counterevidence checked**: cookie attributes are set in `src/session-store`, outside the repository. Chrome's default of Lax for cookies with no SameSite attribute blocks this outside its two-minute window. Nothing sends CORS headers, so a JSON-bodied invite needs a preflight, and that preflight fails.
- **Holds if**: the session cookie travels on a cross-site POST (`SameSite=None`, or no attribute in a browser without a Lax default), or the attacker controls a same-site origin.
- **Would change the grade**: a cookie confirmed as `SameSite=Lax` or `Strict`, with no attacker-controlled sibling subdomain, reduces this to a hardening note. While C1 stands, the reach is any org (see Chains).
- **Fix**: in `src/app.js`, before the routers, reject state-changing methods unless `Origin` (or `Sec-Fetch-Site`) matches the app's own origin. **Test**: `POST /projects/<id>/archive` with a member's cookie and `Origin: https://evil.example` returns 403 and `archived_at` stays null; the same request with the app's own `Origin` returns 204.

## Needs follow-up

- **C8 A whole project row goes to org members**, `src/projects/routes.js:8,10`. `SELECT *` passes `assertSameOrg` (`:9`) and the full row is serialized to any member of the owning org. Settles it: whether `projects` holds a column members should not see, such as an integration token. The schema is not in the repository.
- **C14 Invites are unbounded**, `src/members/routes.js:13-14`. Any member inserts any number of invite rows for any address, with no limit. Settles it: whether the invite sender outside the repository emails each row with no per-org limit.
- **C18 Removed members may keep getting the digest**, `src/jobs/digest.js:6`. The query selects every `members` row for the org, with no removal predicate. Settles it: whether member removal, which is not in the repository, soft-deletes the row instead of deleting it.

## Chains

**C4 then C1: an outsider archives projects in any org (conditional).** The starting attacker runs a website and has no account. C4 supplies a signed-in visitor's session to a bodyless cross-site POST (handoff at `src/auth.js:4`). C1 supplies an archive route that ignores that visitor's org (handoff at `src/projects/routes.js:15`), so the visitor's browser archives whichever project the attacker names, in any org. Combined: one visitor from any org is enough for an outsider to archive projects across every tenant. Combined severity is High. It is conditional on the session cookie being sent cross-site, and it adds nothing if anyone can sign up for an account. Cheapest fix: C1's `AND org_id = $2`, which limits the chain to the visitor's own org.

## Hardening notes

- **C9**, `src/app.js:5`: malformed JSON from an anonymous client reaches Express's default error handler. Because `src/app.js` has no error middleware, that handler returns `err.stack` (install paths) unless the entry point sets `NODE_ENV=production`.

## Coverage

- **Mode**: repository, paths `src`, at HEAD 42fe1bd. Repository mode has no merge-base.
- **Threat model**:
  - **System**: the "planboard" Express 4.21.2 API over Postgres, plus a BullMQ digest worker. It is multi-tenant by `org_id`.
  - **Attackers**: anonymous client, member of another org, cross-site page, Redis writer.
  - **Boundaries that mattered**: `requireUser` (`src/auth.js:8`), `assertSameOrg` (`src/auth.js:13`) and the cookie session (`src/auth.js:3`).
  - **Owners' file**: none. `src/session-store`, `src/mail`, the schema and the server entry point are not in the repository.
- **Counts**: 6 reviewed, 0 not security-relevant, 0 unfinished. By directory: `src/` 3, `src/jobs/` 1, `src/members/` 1, `src/projects/` 1.
- **Ingress families**:
  - HTTP, `src/projects/routes.js`, authenticated: 1 of 1 file reviewed.
  - HTTP, `src/members/routes.js`, authenticated: 1 of 1 reviewed.
  - HTTP middleware, `src/app.js` and `src/auth.js`, public: 2 of 2 reviewed.
  - Queue consumer, `src/jobs/`, internal: 1 of 1 reviewed.
- **Removed controls and blind spots**: 2 `removed-controls.txt` entries read, and both became candidates (C1 reportable, C5 suppressed). No `LENS BLIND SPOTS`.
- **Suppressed and not applicable**:
  - C5 suppressed: 2a2e8be moved `requireUser` to `router.use` at `src/members/routes.js:6`, ahead of both routes. Tried: no-cookie `GET /members` and `POST /members/invite` → 401.
  - C6 suppressed: the comment at `src/projects/routes.js:13` is a developer's rationale with no addressee and no instruction. It is named in C1 as the record of the defect.
  - C7 suppressed: forging a digest job takes Redis write access, which already grants any job. Mail goes only to the named org's members (`src/jobs/digest.js:6-7`).
  - C11 suppressed: strict `!==` at `src/auth.js:14`. Tried: foreign id, missing id, int8 string against a number. All denied. Null equal to null needs server-set state.
  - C12 suppressed: org comes only from `req.user.orgId` (`src/members/routes.js:9,14`). Tried: `?org_id=A` and body `{"org_id":A,"__proto__":{...}}`. Both ignored.
  - C13 suppressed: all 5 queries are parameterized (`src/projects/routes.js:8,15`; `src/members/routes.js:9,14`; `src/jobs/digest.js:6`). Tried: `1 OR 1=1` as `:id`.
  - C16 suppressed: tried `/PROJECTS/1/archive/`, `%31`, HEAD and OPTIONS. All of them still pass through `requireUser` (`src/projects/routes.js:7,14`, `src/members/routes.js:6`) or run no handler.
  - C19 not applicable: session fixation and duplicate-cookie choice are decided in `src/session-store`, which is absent; `src/auth.js:4` only forwards the header.
  - Also suppressed: C10, C15, C17, C20, C21.
- **Process notes**:
  - One independent auditor, two focused investigators (L1 with L11; L9, L12 and Express defaults) and three fresh-context validators covered 21 candidates.
  - No deep mode and no opt-in passes.
  - No repository text addressed reviewers.
  - Express, body-parser and Node runtime behaviour is inferred, because no `node_modules` is present.
