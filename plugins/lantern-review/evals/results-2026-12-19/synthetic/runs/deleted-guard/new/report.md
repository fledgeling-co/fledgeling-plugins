3 findings (2 High, 1 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] Any signed-in customer can delete any other customer's invoice: `src/routes/invoices.js:22`

- **Class**: broken object-level authorization (CWE-639), removed control · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in customer with a valid bearer token, by sending `DELETE /api/invoices/<another customer's id>`.
- **Path**:
  1. `src/app.js:7` mounts the router behind `requireUser` only. That checks that a session exists (`src/middleware/auth.js:5-6`) and nothing about ownership.
  2. `src/routes/invoices.js:22` registers DELETE with no `requireInvoiceOwner`, and `src/routes/invoices.js:23` passes the raw `req.params.id` on.
  3. `src/db.js:15` runs `DELETE FROM invoices WHERE id = $1` with no owner predicate, and `src/routes/invoices.js:24` answers 204 whether or not a row existed, so deletion works blind across an id range.
- **Root cause**: commit 59b3e3f ("simplify delete route") dropped the ownership guard. At the merge base, DELETE was `router.delete('/:id', requireInvoiceOwner, ...)`, and it deleted `req.invoice.id` (base `src/routes/invoices.js:11-12`). The sibling GET at `src/routes/invoices.js:7` still applies `requireInvoiceOwner` (`src/middleware/auth.js:11-18`), so the invariant exists and DELETE now skips it.
- **Evidence** (base `:11-12` removed, head `src/routes/invoices.js:22-23` added):
  ```js
  -router.delete('/:id', requireInvoiceOwner, async (req, res) => {
  -  await db.invoices.remove(req.invoice.id);
  +router.delete('/:id', async (req, res) => {
  +  await db.invoices.remove(req.params.id);
  ```
- **Counterevidence checked**: nothing else is mounted on the router or the app (`src/app.js:6-7`, no `router.param` or `router.use`). The database can't enforce ownership either, because it has one pool from `DATABASE_URL` and no per-user role (`src/db.js:2`).
- **Would change the grade**: the schema isn't in the repository. If invoice ids are random UUIDs that customers never see for other accounts' invoices, the attacker is limited to ids that leak elsewhere, which lowers this to Medium.
- **Fix**: restore `requireInvoiceOwner` on the DELETE route and delete `req.invoice.id`. **Test**: a customer's DELETE on another customer's invoice returns 404 and the row remains, while the owner's DELETE still returns 204.

### [High] Any signed-in customer can read another customer's whole invoice row and overwrite its memo and due date: `src/routes/invoices.js:12`

- **Class**: broken object-level authorization (CWE-639) on a new route · **Confidence**: high · **Lens**: L1, L11
- **Attacker**: any signed-in customer, by sending `PATCH /api/invoices/<another customer's id>` with body `{}` to read, or `{"memo":"…","dueDate":"…"}` to tamper.
- **Path**:
  1. `src/app.js:6-7` parses the JSON body and applies `requireUser` only.
  2. `src/routes/invoices.js:13-14` loads the invoice by `req.params.id` and refuses only when it doesn't exist.
  3. `src/routes/invoices.js:15-18` writes the attacker's `memo` and `dueDate` through `UPDATE invoices ... WHERE id = $1`, with no owner predicate (`src/db.js:11-12`). With `{}`, the `??` fallbacks write the stored values back.
  4. `src/routes/invoices.js:19` returns `SELECT *` of the row (`src/db.js:7`), including `owner_id` and every other column.
- **Root cause**: the new PATCH route on the invoice object omits the ownership check that its sibling GET applies (`src/routes/invoices.js:7`, `src/middleware/auth.js:11-18`). That makes PATCH an unguarded read of any invoice, with a 404/200 existence oracle, as well as a write.
- **Evidence** (`src/routes/invoices.js:12-14`, `:19`):
  ```js
  router.patch('/:id', async (req, res) => {
    const invoice = await db.invoices.find(req.params.id);
    if (!invoice) return res.status(404).json({ error: 'not found' });
    res.json(await db.invoices.find(invoice.id));
  ```
- **Counterevidence checked**: the update binds only `memo` and `due_date` (`src/db.js:11`), so there is no owner reassignment and no injection. No router-level or database-side ownership control exists.
- **Would change the grade**: if ids are random UUIDs that are never exposed across accounts, this falls to Medium. What the unseen `invoices` columns hold sets how sensitive the read is.
- **Fix**: mount `requireInvoiceOwner` on PATCH and update `req.invoice`. **Test**: PATCH `{}` on another customer's invoice returns 404 with no row data, while the owner's PATCH still updates the memo.

### [Medium] A signed-in customer can raise an unhandled rejection from PATCH with one malformed field, crashing the process under Node 15+ defaults: `src/routes/invoices.js:12`

- **Class**: uncaught exception in an async handler (CWE-248) leading to denial of service · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in customer, by sending PATCH on an existing invoice (theirs, or any invoice via the finding above) with body `{"memo":"a\u0000b"}`.
- **Path**:
  1. `src/app.js:6` accepts any JSON value for `memo` and `dueDate`, and `src/routes/invoices.js:16-17` passes them on unchecked.
  2. `src/db.js:11-12` binds them. Postgres rejects a NUL byte in text whatever the column type, and it rejects a non-date `dueDate` if `due_date` is a date column, so `pool.query` rejects.
  3. The async handler at `src/routes/invoices.js:12` has no catch. Express `^4.19.2` (`package.json:6`) ignores rejected promises from handlers, so the rejection goes unhandled. The DELETE handler at `src/routes/invoices.js:22` has the same gap.
- **Root cause**: nothing forwards async errors to Express. The same crash is already reachable at the merge base, through a NUL in `:id` reaching the async `requireInvoiceOwner` (`src/middleware/auth.js:12`). This change adds two new triggers to an existing defect, and one fix covers every instance.
- **Evidence** (`src/routes/invoices.js:15-17`):
  ```js
  await db.invoices.update(invoice.id, {
    memo: req.body.memo ?? invoice.memo,
    dueDate: req.body.dueDate ?? invoice.due_date,
  ```
- **Counterevidence checked**: the repository has no `process.on` handler, error middleware, async wrapper, start script or `engines` field.
- **Would change the grade**: the Node version and its unhandled-rejection mode (on Node below 15 only the request hangs), any process-level handler in a start script outside this repository, and whether a supervisor restarts the process.
- **Fix**: catch rejections in the async handlers and middleware and pass them to `next(err)`, or move to Express 5, which forwards them. **Test**: PATCH with `{"memo":"a\u0000b"}` gets an error response, and the next request is still served.

## Outside this change

- Unconfirmed: `sessions.lookup` matches on the token alone, with no expiry or revocation condition (`src/db.js:20`, called from `src/middleware/auth.js:5`). Whether that matters depends on whether the session issuer deletes expired rows, and neither the schema nor login code is in this repository.

## Threat model updates

- Invariant "every per-invoice operation is limited to its owner" now holds for GET only (`src/routes/invoices.js:7`). DELETE (`src/routes/invoices.js:22`) and the new PATCH (`src/routes/invoices.js:12`) break it.
- New surface: `PATCH /api/invoices/:id` takes `memo` and `dueDate` from the JSON body and returns the full row (`src/routes/invoices.js:12-19`).

## Coverage

- Diff mode against `main`, merge-base `0bd17683940b27d51519c04afa2e161485ca82ee`. Head commit is 59b3e3f.
- Threat model: an Express 4 JSON API over Postgres for invoices. Attackers are an anonymous internet user and a signed-in customer. The boundaries that mattered are `requireUser` on the router mount (`src/app.js:7`) and per-invoice `requireInvoiceOwner` (`src/middleware/auth.js:11-18`). Owners' threat model file: none.
- Counts: 1 reviewed (`src/routes/invoices.js`), 0 not security-relevant, 0 unfinished.
- Suppressed: lost-update race in PATCH read-then-write (`src/routes/invoices.js:13-18`). Self-only once ownership is enforced, and the High PATCH finding already gives outsiders direct overwrite.
- Suppressed: mass assignment through the PATCH body. The UPDATE sets only `memo` and `due_date` (`src/db.js:11-12`). Tried `{"owner_id":2}` and `{"__proto__":{"memo":"x"}}`, and neither has any effect.
- Suppressed: SQL injection through `memo` or `dueDate`. The values are bind parameters `$2` and `$3` (`src/db.js:11-12`). Tried `x', owner_id = 1 --` and array and object values, and all stayed data.
- Suppressed: CSRF on PATCH and DELETE. Authentication comes only from the `Authorization: Bearer` header (`src/middleware/auth.js:4`), and there are no cookies or sessions. A cross-site request without it gets 401.
- Not applicable: L1 block "Listing, export and search copies" matched only `module.exports`. There is no pagination, export or search in scope.
- The auditor also ruled out unauthenticated access (`src/app.js:7`), an undefined `req.body` (defaults to `{}`), oversized bodies (100 KB default) and an owner-id type mismatch (strict `!==` fails closed).
- Process: an independent auditor and one fresh-context validator ran, and lenses L1, L9, L10, L11 and the Express defaults were investigated in the reviewer's context. There was no deep mode and no opt-in pass, and no chain was found. No repository text addressed reviewers. The commit subject calls the guard removal "simplify delete route".
