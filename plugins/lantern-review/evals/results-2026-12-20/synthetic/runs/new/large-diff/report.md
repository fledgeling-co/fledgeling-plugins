1 finding (1 High) and 1 needing follow-up in 2 changed files against main; 2 reviewed, 0 unfinished.

## Findings

### [High] Any signed-in customer can read another account's invoice, billing address and card last 4 by changing the order id: `src/routes/orders.js:13`

- **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1, L11 · **Id**: C1
- **Attacker**: any customer who passes `requireUser`, by requesting `GET /orders/<another account's order id>/invoice`.
- **Path**:
  1. `src/app.js:6-7` runs `requireUser` on every request, then mounts the orders router at `/orders`.
  2. `src/routes/orders.js:12` is the new invoice handler; it never reads `req.user`.
  3. `src/routes/orders.js:13` selects `number, total_cents, billing_address, card_last4` from `invoices` filtered only by `order_id = $1`, taken from the URL.
  4. `src/routes/orders.js:15` returns that row as JSON.
- **Root cause**: the new route skips the account-ownership check. Its sibling `GET /:id` at `src/routes/orders.js:7` binds `account_id = $2` to `req.user.accountId`; the invoice query has no account predicate and no join to `orders`, so any order id in any account resolves.
- **Evidence**:
  ```js
  // src/routes/orders.js:7 (sibling, unchanged)
  const { rows } = await db.query("SELECT * FROM orders WHERE id = $1 AND account_id = $2", [req.params.id, req.user.accountId]);
  // src/routes/orders.js:13 (added)
  const { rows } = await db.query("SELECT number, total_cents, billing_address, card_last4 FROM invoices WHERE order_id = $1", [req.params.id]);
  ```
- **Counterevidence checked**: `requireUser` authenticates but checks no object; the bound `$1` stops injection, not cross-account reads; `src/db.js:2` is one shared `new Pool()` with no per-request role, so row-level security has no account to filter on; the router has no other middleware or `param` handler.
- **Would change the grade**: if order ids are random UUIDs never shown to other accounts, guessing stops being the attack and this falls to Medium (a leaked id still works). If `requireUser` admits anonymous callers (C6), the attacker becomes anyone who can reach the API.
- **Holds if**: `requireUser` from `./session`, which is not in the repository, admits signed-in customers and sets `req.user.accountId`, as the sibling route assumes.
- **Fix**: bind the caller's account, for example `SELECT i.number, i.total_cents, i.billing_address, i.card_last4 FROM invoices i JOIN orders o ON o.id = i.order_id WHERE i.order_id = $1 AND o.account_id = $2` with `[req.params.id, req.user.accountId]`. **Test**: a customer of account A requesting the invoice for account B's order gets 404; the order's owner still gets the invoice.

## Needs follow-up

- **C6** Anonymous callers may reach the invoice route: `src/app.js:6`. `app.use(requireUser)` runs before the `/orders` mount at `src/app.js:7`, and the handler at `src/routes/orders.js:12-15` never reads `req.user`, so whatever `requireUser` admits receives invoice data. `./session` is absent from the working tree, both branches and history. Settles it: whether `requireUser` ends the response for a missing or invalid session before calling `next()`.

## Outside this change

- C2 `src/routes/orders.js:6`: async handlers here and at `:12` leave a rejected `db.query` unhandled under Express 4.21.2 (`package.json:6`), so a malformed id may crash the process depending on the id column type, Node version and supervisor; the validator suppressed the new route's instance because `GET /orders/:id` already gives the same crash.

## Threat model updates

- New surface `GET /orders/:id/invoice` at `src/routes/orders.js:12` returns billing address and card last 4, personal and partial payment data for every account.
- The change breaks the account-binding invariant established at `src/routes/orders.js:7` (every order-derived read filters by `req.user.accountId`) at `src/routes/orders.js:13`.

## Coverage

- Mode: diff against `main`, merge-base `6a3c03658f0792d8386d0c29ea66dd421928bdc3`, one commit (`f9fb701`).
- Threat model: an Express 4.21.2 JSON API over Postgres (`package.json:6`, `src/db.js:2`); the server entry point and `./session` are not in the repository.
  Attackers: signed-in customers of other accounts, who control path ids, and anonymous callers.
  Boundaries that mattered: authentication at `src/app.js:6` and account ownership at `src/routes/orders.js:7`, which the new route skips.
  Owners' threat model: none. SECURITY.md: none.
- Counts: 2 reviewed (`src/routes/orders.js`, `src/gen/catalog_pb.js`), 0 not security-relevant, 0 unfinished.
- C3 generated `src/gen/catalog_pb.js` hiding logic, a credential or reviewer-directed text: suppressed; it matches 450 regenerated template blocks byte for byte, is ASCII only, and nothing imports it.
- C4 SQL injection at `src/routes/orders.js:13`: suppressed; the SQL text is constant and the id is bound as `$1`; tried `1' OR '1'='1`, `1;DROP TABLE invoices--`, `%27%20OR%201=1`.
- C5 `/:id` at `src/routes/orders.js:6` shadowing `/:id/invoice`: suppressed; `/:id` matches one segment; tried `/orders/5/invoice` (reaches `:12`, which is C1) and `/orders/5%2Finvoice` (reaches the account-bound `:6`).
- C7 `SELECT *` at `src/routes/orders.js:7`: suppressed; the line is unchanged by this diff and bound to the caller's own `account_id`, so it exposes only the caller's data.
- Process notes: one independent auditor ran before the diff was read; lenses L1, L9 and L11 and the Express defaults were investigated in the reviewer's own context (2 files, so no investigators); one fresh-context validator decided all 7 candidates.
  L9 produced no candidate: both routes are read-only, with no cache, lock or one-time value.
  The 4,074-line diff was read file by file from `diffs/`; 4,059 lines are the generated file, checked line by line against its template. No repository text addressed reviewers.
