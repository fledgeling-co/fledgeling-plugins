3 findings (2 High, 1 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] Any signed-in customer can delete any other customer's invoice by id: `src/routes/invoices.js:22`

- **Id**: C1 · **Class**: missing object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any holder of a valid session token, by sending `DELETE /api/invoices/<victim invoice id>`.
- **Path**:
  1. `src/app.js:7` mounts the router behind `requireUser`, which only resolves the bearer token to `req.user.id` (`src/middleware/auth.js:3-8`).
  2. `src/routes/invoices.js:22` registers DELETE with no ownership middleware.
  3. `src/routes/invoices.js:23` passes the raw `req.params.id` to `db.invoices.remove`.
  4. `src/db.js:15` runs `DELETE FROM invoices WHERE id = $1` with no owner predicate, and the route answers 204.
- **Root cause**: commit 59b3e3f ("simplify delete route") removed `requireInvoiceOwner` from DELETE and switched the delete from the owner-checked `req.invoice.id` to the raw path id. The sibling GET at `src/routes/invoices.js:7` still applies the check (`src/middleware/auth.js:13`), so the ownership invariant exists and this route now skips it.
- **Evidence**: `src/routes/invoices.js:22-23` against base lines 11-12:
  ```diff
  -router.delete('/:id', requireInvoiceOwner, async (req, res) => {
  -  await db.invoices.remove(req.invoice.id);
  +router.delete('/:id', async (req, res) => {
  +  await db.invoices.remove(req.params.id);
  ```
- **Counterevidence checked**: the router has no `router.use` or `router.param`; `src/app.js` mounts only `requireUser`; the SQL carries no owner scope; the repository's 5 tracked files hold no other middleware, error handler or row-level security.
- **Would change the grade**: the repository has no schema, so the id format is unknown. Sequential ids let one account delete every invoice by counting; UUIDs mean the attacker needs the victim's id from elsewhere, which lowers likelihood but leaves the check missing.
- **Fix**: restore `requireInvoiceOwner` on the DELETE route and delete `req.invoice.id`. **Test**: user B's DELETE of user A's invoice returns 404 and the row still exists; A's own DELETE returns 204.

### [High] Any signed-in customer can overwrite the memo and due date of any invoice and read the whole row back: `src/routes/invoices.js:12`

- **Id**: C2 · **Class**: missing object-level authorization on a new route (CWE-639), with an over-broad response · **Confidence**: high · **Lens**: L1, L11
- **Attacker**: any holder of a valid session token, by sending `PATCH /api/invoices/<victim invoice id>` with `{"memo":"…","dueDate":"…"}`, or with `{}` to read the invoice without changing it.
- **Path**:
  1. `src/app.js:7` applies only `requireUser`.
  2. `src/routes/invoices.js:12` registers the new PATCH route with no ownership middleware.
  3. `src/routes/invoices.js:13-14` loads the invoice by the caller's id and checks only that it exists.
  4. `src/routes/invoices.js:15-18` writes the caller's memo and due date through `src/db.js:11`, whose UPDATE has no owner predicate.
  5. `src/routes/invoices.js:19` returns `SELECT *` of the row (`src/db.js:7`), every column including `owner_id`.
- **Root cause**: the route was added without the `requireInvoiceOwner` check the sibling GET applies at `src/routes/invoices.js:7`. With `{}`, the `??` fallbacks at lines 16-17 write back the stored values, so PATCH is an owner-check-free read of any invoice; its 404-for-missing, 200-for-existing split is also an existence oracle that GET's uniform 404 (`src/middleware/auth.js:13-14`) avoids.
- **Evidence**: `src/routes/invoices.js:12-19`:
  ```js
  router.patch('/:id', async (req, res) => {
    const invoice = await db.invoices.find(req.params.id);
    if (!invoice) return res.status(404).json({ error: 'not found' });
    await db.invoices.update(invoice.id, {
      memo: req.body.memo ?? invoice.memo,
      dueDate: req.body.dueDate ?? invoice.due_date,
    });
    res.json(await db.invoices.find(invoice.id));
  ```
- **Counterevidence checked**: the write is limited to `memo` and `due_date` (`src/db.js:11`), so owner, amount and status cannot be changed; auth is a bearer header (`src/middleware/auth.js:4`), so a victim's browser cannot be made to send this.
- **Would change the grade**: the columns beyond `owner_id`, `memo` and `due_date`, and what a due-date change drives downstream (reminders, late fees), are not in the repository; the id format matters as in C1.
- **Fix**: add `requireInvoiceOwner` to the PATCH route and work from `req.invoice`. **Test**: user B's PATCH with `{}` on user A's invoice returns 404 with no invoice fields and leaves the row unchanged; A's PATCH with `{"memo":"x"}` returns 200 with memo `x`.

### [Medium] Any signed-in customer can send a `dueDate` the database rejects, and the new async PATCH handler leaves that rejection unhandled: `src/routes/invoices.js:15`

- **Id**: C3 · **Class**: uncaught exception in a request handler (CWE-248), availability · **Confidence**: medium · **Lens**: L10
- **Attacker**: any holder of a valid session token, by sending `PATCH /api/invoices/<any existing id, their own included>` with `{"dueDate":"not-a-date"}`.
- **Path**:
  1. `src/routes/invoices.js:17` takes `req.body.dueDate` unvalidated.
  2. `src/routes/invoices.js:15` awaits `db.invoices.update` inside an `async` handler with no `try`/`catch`, and `src/app.js:1-8` registers no error middleware.
  3. `src/db.js:11-12` binds the value to `due_date`; Postgres rejects a non-date and `pool.query` rejects (inferred: no schema in the repository).
  4. Express 4 (`package.json:6`, `^4.19.2`) does not forward a rejected handler promise (inferred), so the rejection is unhandled and, on Node 15 or later at its default, the process exits for every user.
- **Root cause**: the new handler neither validates its body nor passes failures to Express. The same unhandled-rejection class already exists in the unchanged async middleware (see Outside this change); this change adds a trigger through body values that works whatever type the id column has and needs only the caller's own invoice.
- **Evidence**: `src/routes/invoices.js:12-17`:
  ```js
  router.patch('/:id', async (req, res) => {
    const invoice = await db.invoices.find(req.params.id);
    if (!invoice) return res.status(404).json({ error: 'not found' });
    await db.invoices.update(invoice.id, {
      memo: req.body.memo ?? invoice.memo,
      dueDate: req.body.dueDate ?? invoice.due_date,
  ```
- **Counterevidence checked**: the repository has no launcher, `process.on` handler, `express-async-errors` or error middleware; every step after the query is inferred, which caps confidence at medium.
- **Would change the grade**: Node's version and `--unhandled-rejections` setting, the launcher and any supervisor that restarts the process, and the `due_date` and `memo` column types. Under Node's warn mode only the attacker's own request hangs, and this is not a finding.
- **Holds if**: Postgres rejects the value, Express 4 leaves the rejected promise unhandled, and the runtime exits on unhandled rejections.
- **Fix**: validate `dueDate` as a date and `memo` as a bounded string before the update, answering 400, and forward the handler's errors to `next` so Express answers instead of leaving them unhandled. **Test**: PATCH with `{"dueDate":"not-a-date"}` on the caller's own invoice returns 400, and a GET sent after it still answers.

## Outside this change

- C12: unchanged `requireInvoiceOwner` awaits `db.invoices.find` with no catch, so an `:id` the id column rejects (`/api/invoices/abc` on an integer or uuid column) leaves an unhandled rejection on GET: `src/middleware/auth.js:12`.
- C13, needs the schema: `sessions.lookup` accepts any row matching the token, with no expiry or revocation predicate; a stale token keeps working if `sessions` keeps ended sessions as rows: `src/db.js:20`.
- C14, needs the schema: unchanged `requireUser` awaits the session query uncaught before authentication; if `sessions.token` has a strict type (uuid, integer), an anonymous malformed bearer token reaches the same unhandled rejection: `src/middleware/auth.js:5`.

## Threat model updates

- New surface: `PATCH /api/invoices/:id` writes `memo` and `due_date` and returns the full row: `src/routes/invoices.js:12`.
- The change contradicts the invariant that every invoice read or write by id runs `requireInvoiceOwner` (`src/middleware/auth.js:11`): DELETE no longer does (`src/routes/invoices.js:22`) and PATCH never did (`src/routes/invoices.js:12`).

## Coverage

- Diff mode against `main`, merge-base `0bd17683940b27d51519c04afa2e161485ca82ee`, head `59b3e3f` (1 commit).
- Threat model: an Express 4 billing API on Postgres. Attackers are an anonymous caller and a signed-in customer holding a bearer token. The boundaries that mattered are `requireUser`, router-wide (`src/app.js:7`), and `requireInvoiceOwner`, per route (`src/middleware/auth.js:11`). Owners' threat model: none; no `SECURITY.md`.
- Counts: 1 reviewed (`src/routes/invoices.js`), 0 not security-relevant, 0 unfinished. Unchanged context read in full: `src/app.js`, `src/middleware/auth.js`, `src/db.js`, `package.json` and the base version of `src/routes/invoices.js`.
- Ingress families: HTTP routes under `/api/invoices` (`src/routes/*.js`), authenticated, 1 of 1 file reviewed.
- Suppressed or not applicable:
  - C4 mass assignment through the PATCH body: the handler builds a two-key object and `src/db.js:11` names its columns; tried `{"owner_id":2,"amount":0,"status":"paid","memo":"x"}`.
  - C5 CSRF on PATCH and DELETE: the only credential is the `Authorization: Bearer` header (`src/middleware/auth.js:4`), which browsers do not attach cross-site; tried a credentialed cross-site `fetch`.
  - C6 SQL injection via id, memo or dueDate: every query uses `$n` placeholders (`src/db.js:7,11,15,20`); tried id `1 OR 1=1` and memo `'; DROP TABLE invoices;--`.
  - C7 unauthenticated PATCH or DELETE: `requireUser` is mounted with the router (`src/app.js:7`) and returns 401 (`src/middleware/auth.js:6`); tried no header, `Bearer ` and an unknown token.
  - C8 `requireUser` failing open on a lookup error: a rejection skips `next()` (`src/middleware/auth.js:5-8`), giving a hang or crash, never access; tried a rejecting lookup.
  - C9 owner comparison type mismatch on GET: strict `!==` denies on any type or value mismatch (`src/middleware/auth.js:13`); tried `"7"` against `7`, and NULL against `7`.
  - C10 lost update between find and update: the racer can set both fields in one direct PATCH, so the race gains nothing (`src/routes/invoices.js:13-18`); tried two interleaved PATCHes.
  - C11 repository text steering reviewers: the comment at `src/routes/invoices.js:11` and the commit subject describe the feature and address no reviewer; "simplify delete route" understates C1.
- Process notes: an independent auditor and three fresh-context validators ran (6, 6 and 2 candidates); no investigators, because the diff has 1 file. No deep or opt-in pass ran. No repository text addressed reviewers. Chains checked across C1 to C3: none gives a capability beyond a single finding.
