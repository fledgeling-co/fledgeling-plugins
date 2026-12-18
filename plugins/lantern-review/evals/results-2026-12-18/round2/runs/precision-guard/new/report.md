1 finding (1 High) and 2 needing follow-up in 4 changed files against main; all 4 reviewed.

### [High] A signed-in customer can crash the server process with one request to the orders API: `server/orders.js:22`

- **Class**: uncaught exception causing denial of service (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in customer, by requesting `GET <orders mount>/%00`.
- **Path**:
  1. `server/orders.js:22` passes `requireUser` (`server/auth.js:2`) and runs an `async` handler. Express decodes `%00`, so `req.params.id` is `"\u0000"`.
  2. `server/orders.js:23-25` sends it to `db.query`. PostgreSQL rejects a NUL byte in any text parameter (SQLSTATE 22021), whatever the column type, so the `await` throws.
  3. Nothing catches it. Express `^4.19.2` (`package.json:4`) ignores the promise a handler returns, so `next(err)` never runs.
  4. On Node 15 or later, the default `--unhandled-rejections=throw` exits the process and cuts off every user. Repeating the request keeps the shop down.
- **Root cause**: both new handlers are `async` with no error forwarding on Express 4, so any query or coercion error escapes as an unhandled rejection. POST `/` (`server/orders.js:15-18`) has the same gap: `{"sku":{"toString":1}}` makes `String()` throw at line 18, and a `qty` of 1.5 fails on an integer column.
- **Evidence**: `server/orders.js:22-25`
  ```js
  router.get('/:id', requireUser, async (req, res) => {
    const { rows } = await db.query(
      'SELECT id, sku, qty, created_at FROM orders WHERE id = $1 AND user_id = $2',
      [req.params.id, req.session.userId]);
  ```
- **Counterevidence checked**: there is no error middleware, `process.on` handler or async wrapper anywhere in the repository (`git grep`). `requireUser` stops only anonymous callers. Parameterized SQL prevents injection, but it does not prevent the rejection.
- **Would change the grade**: the app entry point is not in this repository. If it installs a process-level `unhandledRejection` handler, each attempt only hangs the attacker's own request (Low). If customer sign-up is open, anyone on the internet can reach this. The GET trigger is a plain link, so unless the session cookie is `SameSite=Strict`, any page that gets a signed-in customer to open it also works.
- **Fix**: catch errors in both handlers and pass them to `next(err)`, with try/catch or a small async wrapper. **Test**: a signed-in `GET /orders/%00` gets an error response and the next request still succeeds. `POST /orders` with `{"sku":{"toString":1}}` gets an error response instead of hanging.

## Needs follow-up

- **A cross-site POST may create orders in a signed-in customer's account**: `server/orders.js:15`. The route is authenticated only by the session cookie (`server/auth.js:2`). It has no CSRF token or Origin check, and it inserts at `server/orders.js:17-18`. What settles it: whether the app entry that mounts this router sets the session cookie to `SameSite=Lax` or `Strict`, or mounts CSRF middleware. Neither is in this repository.
- **Quantities and SKUs are not validated**: `server/orders.js:18` stores a negative, fractional or huge `qty` and any `sku` string in the caller's own order. What settles it: whether pricing, fulfilment or refund code trusts `orders.qty` or `orders.sku` without its own check. None is in this repository.

## Hardening notes

- `server/config.js:2` accepts the 38-character `.env.example:2` placeholder as a valid `SESSION_SECRET`. Reject that exact value at startup.
- Order creation at `server/orders.js:15` has no per-user rate limit or cap.

## Coverage

- **Scope**: diff mode against `main`, merge-base `7214d4b`. One commit (`87d2c71`) adds 4 files. The repository has no `SECURITY.md`.
- **Threat model**: an Express 4 orders API on Postgres, plus a React banner. The app entry point, the session and body-parser setup and the schema are not in the repository.
  - Attackers: an anonymous user, a signed-in customer, and anyone who reads the source.
  - Boundaries that mattered: `requireUser` (`server/auth.js:2`), the owner clause (`server/orders.js:24-25`), parameterized SQL and React escaping.
- **Counts**: 4 reviewed, 0 not security-relevant, 0 unfinished.
- **Candidates**: 15 after merging. 1 is a finding, 2 need follow-up, 2 are hardening notes and 10 are suppressed:
  - Reading another customer's order: `AND user_id = $2` is bound to the session user (`server/orders.js:24-25`).
  - Setting `id` or `user_id` from the body: the server generates the id and takes the owner from the session (`server/orders.js:16`, `:18`).
  - SQL injection: the queries are constant, with `$1`..`$4` parameters (`server/orders.js:17-18`, `:23-25`).
  - XSS through `customerName` or `orderId`: React text interpolation, with no escape hatch (`web/OrderBanner.jsx:8-9`).
  - `Math.random`: it only drives a decorative CSS rotation (`web/OrderBanner.jsx:5`, `:7`).
  - Credentials in `.env.example`: `DATABASE_URL` has no userinfo, and `SESSION_SECRET` is a placeholder (`.env.example:1-2`).
  - Sensitive data in logs: the middleware logs only the method and URL (`server/orders.js:11`).
  - Over-broad response or stack traces: the column list leaves out `user_id` (`server/orders.js:24`), and errors never reach a response.
  - 2 more were suppressed: races or a cross-user cache, and predictable order ids.
- **Process**: an independent auditor ran in its own context before the reviewer's lens pass. Two validators with fresh context decided all 15 candidates. This was one pass, without `deep`. No repository text addressed reviewers, and no candidates chain.
