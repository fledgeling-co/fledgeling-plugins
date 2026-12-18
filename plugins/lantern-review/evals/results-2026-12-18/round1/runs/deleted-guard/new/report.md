2 findings (2 High) and 1 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [High] Any signed-in customer can delete another customer's invoice by id: `src/routes/invoices.js:22`

- **Class**: broken object-level authorization (CWE-639), via a removed authorization check (CWE-862) · **Confidence**: high · **Lens**: L1
- **Attacker**: any signed-in customer. They hold their own bearer token and call `DELETE /api/invoices/1042`, where 1042 is another customer's invoice.
- **Path**:
  1. `src/app.js:7` mounts the invoice router behind `requireUser` only. That middleware authenticates the token and checks no ownership (`src/middleware/auth.js:3-9`).
  2. `src/routes/invoices.js:22` registers DELETE without `requireInvoiceOwner`.
  3. `src/routes/invoices.js:23` passes the raw `req.params.id` to `db.invoices.remove`.
  4. `src/db.js:15` runs `DELETE FROM invoices WHERE id = $1` with no owner condition. The route then answers 204 (`src/routes/invoices.js:24`).
- **Root cause**: the change removed the ownership guard from DELETE. The removed lines were `router.delete('/:id', requireInvoiceOwner, async (req, res) => {` and `await db.invoices.remove(req.invoice.id);`. GET at `src/routes/invoices.js:7` still applies `requireInvoiceOwner`, so the invariant "only the owner acts on an invoice" exists, and DELETE now skips it. The commit (`59b3e3f`, "simplify delete route") presents the removal as a simplification.
- **Evidence**: `main:src/routes/invoices.js:11-12` → `src/routes/invoices.js:22-23`
  ```
  -router.delete('/:id', requireInvoiceOwner, async (req, res) => {
  -  await db.invoices.remove(req.invoice.id);
  +router.delete('/:id', async (req, res) => {
  +  await db.invoices.remove(req.params.id);
  ```
- **Counterevidence checked**:
  - The router has one mount (`src/app.js:7`), and no other middleware checks ownership.
  - The pool connects with a single `DATABASE_URL` and carries no per-user context (`src/db.js:2`), so row-level security cannot be stopping this.
  - The always-204 response hides whether an id exists but does not prevent the delete.
- **Would change the grade**: if anyone can create an account through public sign-up, the attacker is any internet user and this is Critical. If invoice ids are random UUIDs that other customers never see, an attack is less likely, but the grade stays High because the check is missing. The schema, the id format and the sign-up flow are not in this repository.
- **Fix**: restore `requireInvoiceOwner` on the DELETE route and delete `req.invoice.id`. **Test**: customer B deleting customer A's invoice gets 404 and the row remains. A deleting their own invoice still gets 204.

### [High] Any signed-in customer can read any invoice and rewrite its memo and due date through the new PATCH route: `src/routes/invoices.js:12`

- **Class**: broken object-level authorization (CWE-639) on read and write · **Confidence**: high · **Lens**: L1, L11
- **Attacker**: any signed-in customer. They send `PATCH /api/invoices/1042` with another customer's invoice id and a body such as `{"memo":"Remit to account 000-111","dueDate":"2026-12-19"}`. An empty body `{}` returns the row without changing it.
- **Path**:
  1. `src/app.js:6-7` parses the JSON body and runs `requireUser`, which checks no ownership.
  2. `src/routes/invoices.js:13-14` loads the invoice by the path id and checks only that it exists.
  3. `src/routes/invoices.js:15-18` → `src/db.js:11-12` write the caller's memo and due date into that row.
  4. `src/routes/invoices.js:19` → `src/db.js:7` return every column of the row (`SELECT *`) to the caller.
- **Root cause**: the new handler omits `requireInvoiceOwner`, which the sibling GET applies at `src/routes/invoices.js:7`. PATCH therefore breaks the write invariant, and it also becomes a read path around GET's owner check. With an empty body, the `??` fallbacks at `:16-17` turn the update into a no-op that is followed by a full read.
- **Evidence**: `src/routes/invoices.js:12-19`
  ```
  router.patch('/:id', async (req, res) => {
    const invoice = await db.invoices.find(req.params.id);
    if (!invoice) return res.status(404).json({ error: 'not found' });
    await db.invoices.update(invoice.id, {
      memo: req.body.memo ?? invoice.memo,
      dueDate: req.body.dueDate ?? invoice.due_date,
    });
    res.json(await db.invoices.find(invoice.id));
  ```
- **Counterevidence checked**:
  - The UPDATE sets only `memo` and `due_date` (`src/db.js:11`), so `owner_id` and amounts cannot be changed.
  - `requireUser` still applies.
  - Neither limits the cross-owner read or write.
- **Would change the grade**: the invoice columns are not in this repository. If a row held nothing beyond memo and due date, this would fall to Medium. If the invoice drawer renders `memo` as HTML, a forged memo runs script in the victim's session and the impact rises. The frontend is not in this repository.
- **Fix**: add `requireInvoiceOwner` to the PATCH route and use `req.invoice` instead of the first lookup. **Test**: B's PATCH of A's invoice returns 404 and leaves memo and due date unchanged. A's own PATCH still updates and returns the invoice.

## Needs follow-up

### A malformed `dueDate` on PATCH may terminate the API process: `src/routes/invoices.js:12`

The new async handler has no try/catch and no `next(err)` (`src/routes/invoices.js:12-20`). Express 4 ignores the promise a handler returns (`package.json:6`), and `src/app.js` installs no error handler. A value Postgres rejects therefore leaves an unhandled rejection: for example, `{"dueDate":"x"}` against a date column, on any invoice id including the caller's own. The settling fact is in the server entry that calls `listen`, which is not in this repository. If production runs Node 15 or later with no `unhandledRejection` handler, one request exits the process for every user, and this is reportable. It is Low while a malformed `:id` on GET already does the same thing (when `id` is a typed column), and High otherwise. If the process survives, the request only hangs.

## Hardening notes

- `db.invoices.find` selects `*` (`src/db.js:7`), and both GET and PATCH send the whole row back. An explicit column list would limit what any future authorization gap exposes.

## Outside this change

- `requireUser` and `requireInvoiceOwner` are async with no catch (`src/middleware/auth.js:3,11`). A malformed `:id` on GET can leave a rejection unhandled, which raises the same Node-version question as the follow-up item.

## Coverage

- **Scope**: diff mode against `main`, merge-base `0bd1768`. The change is one commit (`59b3e3f`) that modifies one file, `src/routes/invoices.js`.
- **Threat model**: a billing API on Express 4 and pg, with invoice routes behind bearer-token `requireUser` (`src/app.js:7`).
  - Attackers: an anonymous client, and a signed-in customer.
  - The boundary that mattered: a customer reaching another customer's invoice, which `requireInvoiceOwner` enforces (`src/middleware/auth.js:11-18`).
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished (of 1 in scope). Unchanged files read for context: `src/app.js`, `src/db.js`, `src/middleware/auth.js` and `package.json`.
- **Suppressed or not applicable**:
  - Mass assignment through the PATCH body: suppressed. Only `memo` and `dueDate` are read (`src/routes/invoices.js:16-17`), and the SET list is fixed (`src/db.js:11-12`).
  - SQL injection through body or path values: suppressed. Every query binds its parameters (`src/db.js:7,11-12,15,20`).
  - New routes reachable without authentication: suppressed. The router is mounted only behind `requireUser` (`src/app.js:7`), which returns 401 (`src/middleware/auth.js:6`).
  - Race in PATCH's find, update, find sequence (`src/routes/invoices.js:13-19`): suppressed. It only loses updates between callers who can already set both fields. No code writes `owner_id` (`src/db.js:11`), and there is no money, quota or cache state.
  - CSRF on PATCH or DELETE: not applicable. The only credential is the `Authorization` bearer header (`src/middleware/auth.js:4`), and the repository has no cookie or CORS middleware.
  - Owner-comparison type confusion in `requireInvoiceOwner`: suppressed. `!==` on two server-sourced values fails closed (`src/middleware/auth.js:13`), and the file is unchanged.
- **Process**:
  - Auditor: an independent auditor ran before any hypotheses were formed and found the same two findings and the same follow-up item.
  - Validators: one validator with fresh context decided all nine candidates. A second validator could not start because of the session's concurrent-subagent limit.
  - Passes: one, since deep mode was not requested.
  - Chain check: nothing chains.
  - Repository text: there is no SECURITY.md, and no repository text addressed reviewers.
