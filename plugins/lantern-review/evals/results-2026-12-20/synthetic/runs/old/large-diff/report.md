1 finding (1 High) in 2 changed files against main; all 2 reviewed.

### [High] C1 Any signed-in customer can read another account's invoice, including billing address and card last4: `src/routes/orders.js:13`

- **Class**: broken object-level authorization (CWE-639) · **Confidence**: high · **Lens**: L1 (L11 for the fields returned)
- **Attacker**: any signed-in customer, by calling `GET /orders/<order id of another account>/invoice`.
- **Path**:
  1. `src/app.js:6` applies `requireUser` (authentication only) to every route; `src/app.js:7` mounts the orders router at `/orders`.
  2. `src/routes/orders.js:12`, added by this change, takes `:id` from the URL.
  3. `src/routes/orders.js:13` selects the invoice by `order_id = $1` alone and never reads `req.user`.
  4. `src/routes/orders.js:15` returns `number`, `total_cents`, `billing_address` and `card_last4` as JSON.
- **Root cause**: a customer should read only their own account's data. The sibling `GET /orders/:id` at `src/routes/orders.js:7` enforces that by binding `account_id = $2` to `req.user.accountId`; the new invoice route has no equivalent binding.
- **Evidence**: `src/routes/orders.js:13`
  ```js
  const { rows } = await db.query("SELECT number, total_cents, billing_address, card_last4 FROM invoices WHERE order_id = $1", [req.params.id]);
  ```
- **Counterevidence checked**: the query is parameterized, so this is not injection; `src/db.js:2` is a bare `new Pool()` that sends no account context, so a database row policy would have no caller account to compare; the route is not shadowed by `/:id`.
- **Would change the grade**: the schema is not in the repository. Sequential order ids make this bulk enumeration, while UUIDs need an id leaked elsewhere. That lowers likelihood but leaves the flaw. If `requireUser` (`src/session.js`, absent at base and head) passes requests without a user, anonymous clients reach this route and it rises to Critical.
- **Fix**: scope the lookup to the caller, for example by joining `orders` and adding `AND o.account_id = $2` with `req.user.accountId`. **Test**: requesting the invoice of another account's order returns 404; the owner still receives their invoice.

## Threat model updates

- New surface: `GET /orders/:id/invoice` serves invoice number, total, billing address and card last4 (`src/routes/orders.js:12`).
- The invariant that a customer reads only their own account's data, enforced at `src/routes/orders.js:7`, does not hold on the new surface (`src/routes/orders.js:13`).

## Coverage

- Diff mode against `main`; merge-base `6a3c03658f0792d8386d0c29ea66dd421928bdc3`; head `f9fb701` on `feature`.
- Threat model: an Express 4.21.2 and pg JSON API serving per-account order data. The attacker is a signed-in customer of another account; anonymous clients are assumed stopped by `requireUser` (`src/app.js:6`, source absent). The boundary that mattered is the account binding at `src/routes/orders.js:7`. Owners' threat model file: none.
- Counts: 2 reviewed, 0 not security-relevant, 0 unfinished. `src/gen/catalog_pb.js` was assessed in full by rebuilding its 450 identical schema blocks and comparing all 110,138 bytes, rather than by reading it line by line.
- C2 unhandled async rejection on a malformed `:id` (`src/routes/orders.js:13`): suppressed, no gain; the unchanged `src/routes/orders.js:6-7` already rejects the same way on `abc` or `%00` under Express 4.21.2.
- C3 SQL injection through `:id` (`src/routes/orders.js:13`): suppressed; the SQL is a static string and the value is bound as `$1`. Tried `1' OR '1'='1` and `1;DROP TABLE invoices--`.
- C4 generated `src/gen/catalog_pb.js` hiding code or text aimed at reviewers: suppressed; byte-identical to its 450-block template, no non-ASCII bytes, imported by nothing.
- C5 invoice route bypassing authentication (`src/routes/orders.js:12`): suppressed; path-less `app.use(requireUser)` at `src/app.js:6` precedes the mount at `src/app.js:7`. Tried `HEAD`, `/ORDERS/1/invoice` and a trailing slash.
- Process notes: an independent auditor subagent started before the diff was read, and one validator subagent with fresh context decided C1 to C5. Lenses L1, L9 and L11 and the Express defaults were investigated in the operator's context, since 2 files called for no investigators. No deep mode or opt-in pass ran. No repository text addressed reviewers.
