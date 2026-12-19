3 findings (2 High, 1 Low), 1 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [High] Any signed-in customer can delete another customer's invoice: `src/routes/invoices.js:22`

- **Id**: C1 · **Class**: broken object-level authorization, removed check (CWE-639) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in customer, by sending `DELETE /api/invoices/1042` with their own Bearer token when invoice 1042 belongs to someone else.
- **Path**:
  1. `src/app.js:7` mounts the router behind `requireUser`, which checks only that the token has a session.
  2. `src/routes/invoices.js:22` registers DELETE with no `requireInvoiceOwner`.
  3. `src/routes/invoices.js:23` passes the raw `req.params.id` to `db.invoices.remove`, which runs `DELETE FROM invoices WHERE id = $1` with no owner condition (`src/db.js:15`), then answers 204.
- **Root cause**: the change dropped the ownership guard and switched the delete from the checked `req.invoice.id` to the unchecked URL id; the commit calls this "simplify delete route". The sibling GET at `src/routes/invoices.js:7` still applies `requireInvoiceOwner` (`src/middleware/auth.js:11-18`), so the invariant exists and DELETE now skips it.
- **Evidence** (`main:src/routes/invoices.js:11-12` removed, `src/routes/invoices.js:22-23` now):
```diff
-router.delete('/:id', requireInvoiceOwner, async (req, res) => {
-  await db.invoices.remove(req.invoice.id);
+router.delete('/:id', async (req, res) => {
+  await db.invoices.remove(req.params.id);
```
- **Counterevidence checked**: the router is mounted once (`src/app.js:7`); the pool uses one database login from `DATABASE_URL` (`src/db.js:2`) and never passes the user, so no row-level policy can stand in; no other middleware compares owners.
- **Would change the grade**: the id type is not in the repository. Sequential ids with open sign-up make this Critical (any customer deletes every invoice); UUIDs never shown to other customers need a leaked id, which lowers it to Medium. Foreign keys with `CASCADE` would widen the loss.
- **Fix**: restore `requireInvoiceOwner` on the route and delete by `req.invoice.id`. **Test**: customer A's DELETE on customer B's invoice returns 404 and the row remains; B's own DELETE still returns 204.

### [High] Any signed-in customer can read every column of another customer's invoice and rewrite its memo and due date: `src/routes/invoices.js:12`

- **Id**: C2 · **Class**: broken object-level authorization on a new endpoint (CWE-639) · **Confidence**: high · **Lens**: L1, L11
- **Attacker**: any signed-in customer, by sending `PATCH /api/invoices/1042` with body `{}` to read customer B's invoice, or `{"memo":"x","dueDate":"2020-01-01"}` to change it.
- **Path**:
  1. `src/app.js:7` applies `requireUser` only.
  2. `src/routes/invoices.js:13` loads the invoice by the URL id (`SELECT *`, `src/db.js:7`); `:14` checks only that it exists, so 404 versus 200 also tells the attacker which ids exist.
  3. `src/routes/invoices.js:15-18` writes the attacker's memo and due date (`src/db.js:11-12`); an omitted field falls back to the stored value, so `{}` changes nothing.
  4. `src/routes/invoices.js:19` returns the whole re-read row to the caller.
- **Root cause**: the new route never compares `invoice.owner_id` with `req.user.id`. The sibling GET at `src/routes/invoices.js:7` applies `requireInvoiceOwner`, and this new operation on the same object omits it. The comment at `src/routes/invoices.js:11` ties editing to the UI drawer, and no server check backs that.
- **Evidence** (`src/routes/invoices.js:12-19`):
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
- **Counterevidence checked**: `src/db.js:11` writes only `memo` and `due_date`, so owner and amounts cannot be changed (C5); `express.json()` (`src/app.js:6`) leaves `req.body` as `{}` when no JSON body is sent, so the read works with an empty request.
- **Would change the grade**: the table's columns are not in the repository, so how sensitive the leaked row is cannot be confirmed; the id-type note on C1 applies here too; a drawer that renders memo as HTML would add script in the victim's session (follow-up C12).
- **Fix**: add `requireInvoiceOwner` to the route and use `req.invoice` in place of the first lookup. **Test**: customer A's PATCH `{}` on B's invoice returns 404 with no invoice fields; B's PATCH `{"memo":"x"}` still returns the updated row.

### [Low] A signed-in customer's malformed `dueDate` or id leaves a database error unhandled in the new PATCH and DELETE handlers: `src/routes/invoices.js:15`

- **Id**: C3 · **Class**: uncaught exception (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in customer, by sending `PATCH /api/invoices/<their own id>` with `{"dueDate":"not-a-date"}`, or `%00` as the id to PATCH or DELETE.
- **Path**:
  1. `src/routes/invoices.js:16-17` pass `memo` and `dueDate` from the body unchecked; `:13` and `:23` pass the URL id unchecked.
  2. `src/db.js:11-12` (and `:7`, `:15`) send them to Postgres, which rejects a NUL byte, and a non-date when `due_date` is a date column (inferred: no schema in the repository).
  3. The handlers are async with no `try`/`catch`, and `src/app.js:1-8` registers no error middleware, so the rejected promise reaches nothing.
- **Root cause**: no async handler forwards its errors to `next`. The same defect exists before this change in `requireInvoiceOwner` (`src/middleware/auth.js:12`), which `GET /api/invoices/%00` reaches; this change adds three triggers (PATCH id, PATCH body, DELETE id) with the same outcome and the same fix, so the harm it adds is small.
- **Evidence** (`src/routes/invoices.js:15-17`, `src/db.js:11`):
```js
  await db.invoices.update(invoice.id, {
    memo: req.body.memo ?? invoice.memo,
    dueDate: req.body.dueDate ?? invoice.due_date,
      await pool.query('UPDATE invoices SET memo = $2, due_date = $3 WHERE id = $1',
```
- **Counterevidence checked**: no `listen`, `process.on` or `unhandledRejection` appears in the repository, but the server start file is absent too, so that is a gap rather than counterevidence.
- **Would change the grade**: on Node 15 or later with default flags and no listener in the start code, each such request ends the process for every customer, which makes the defect as a whole (base instance included) Medium; a supervisor that restarts instances shortens the outage.
- **Holds if**: the installed Express 4.x (`package.json:6`) ignores the promise a route handler returns, as Express 4 does.
- **Fix**: forward rejections from the async handlers and `requireInvoiceOwner` to `next(err)` (a wrapper or `try`/`catch`) and add an error middleware that answers 500. **Test**: PATCH on one's own invoice with `{"dueDate":"not-a-date"}` gets an error response instead of hanging, and a following GET still succeeds.

## Needs follow-up

- **C12 Script injection through a memo another customer writes**, `src/routes/invoices.js:16`. Through C2 the new PATCH stores any memo text on any invoice (`src/db.js:11`) and returns it as JSON (`src/routes/invoices.js:19`) to the "invoice drawer" the comment at `:11` names, which is not in this repository. Settled by whether the drawer renders `memo` through an HTML sink (`innerHTML`, `dangerouslySetInnerHTML`, `v-html`) rather than text interpolation; if it does, C2 plus this is a High chain.

## Outside this change

- C4: the session lookup has no expiry or revocation condition (`src/db.js:20`, used at `src/middleware/auth.js:5`); deferred until the `sessions` table and the login, logout and cleanup code, none of them in this repository, show whether tokens end.

## Threat model updates

- New surface: `PATCH /api/invoices/:id` writes `memo` and `due_date` and returns the whole invoice row (`src/routes/invoices.js:12`).
- The invariant that every invoice read or write binds `owner_id` to `req.user.id` through `requireInvoiceOwner` (`src/middleware/auth.js:11`) now holds only for GET (`src/routes/invoices.js:7`); PATCH (`:12`) and DELETE (`:22`) contradict it.

## Coverage

- Mode: diff against `main`, merge-base `0bd17683940b27d51519c04afa2e161485ca82ee`, one commit (`59b3e3f`).
- Threat model: an Express 4 billing API over a Postgres `invoices` table (`src/app.js`, `src/db.js`). Attackers: anonymous callers, stopped by `requireUser` at `src/app.js:7`, and signed-in customers holding a Bearer session token. The boundary that mattered is customer to another customer's invoice, enforced by `requireInvoiceOwner` (`src/middleware/auth.js:11-18`). Owners' threat model file: none.
- Counts: 1 reviewed (`src/routes/invoices.js`), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C5 mass assignment through the PATCH body: `src/db.js:11` binds only memo and due_date; tried `{"owner_id":2,"amount":0,"id":7,"memo":"x"}` and `{"__proto__":{"memo":"y"}}`.
  - C6 SQL injection: every query in `src/db.js` is a constant string with bound values; tried id `1 OR 1=1` and memo `x', owner_id = 2 --`.
  - C7 new routes skip authentication: `requireUser` covers the whole mount (`src/app.js:7`); tried no header, empty `Bearer `, lowercase `bearer x`, `/API/Invoices/1`, OPTIONS.
  - C8 CSRF on PATCH and DELETE: the only credential is the Authorization header (`src/middleware/auth.js:4`), no cookies; tried a cross-site form and `fetch` with credentials.
  - C9 PATCH read-then-update race: it only loses a concurrent memo or due-date write the writer could set directly; tried memo-versus-dueDate and PATCH-versus-DELETE interleavings.
  - C10 type confusion in the owner check: both sides of `!==` (`src/middleware/auth.js:13`) come from the database and a mismatch denies; tried ids `01`, `1.0`, int8 versus int4.
  - C11 auth middleware failing open: every failure branch in `src/middleware/auth.js:4-17` returns 401 or 404 or hangs; tried an empty token, a double space, a database error.
  - C13 unbounded memo: the `express.json()` default 100kb limit applies (`src/app.js:6`); tried 1 MB with Content-Length, chunked, and gzip-inflated bodies.
  - Also suppressed: C14, C15.
- Process notes: an independent auditor subagent started before the reviewer read the diff; two validator subagents with fresh context decided all 15 candidates. No investigator subagents: one file was in scope, so lenses L1, L9 and L11 ran in the reviewer's context. No repository text addressed reviewers; the commit subject "simplify delete route" describes what is an authorization removal.
