2 findings (1 Medium, 1 Low) and 2 primitives in 4 changed files against main; all 4 reviewed.

## Findings

### [Medium] Any signed-in customer can stop the server process with one request, because the async order handlers never catch a query error: `server/orders.js:22`

- **Class**: unhandled promise rejection causing a process exit, denial of service (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in customer requesting `GET <mount>/%00`, or an outsider who gets a signed-in customer to open that link, since a top-level navigation carries a `SameSite=Lax` cookie.
- **Path**:
  1. `server/orders.js:22` admits the request through `requireUser` (`server/auth.js:2`), and Express decodes `%00` into `req.params.id`.
  2. `server/orders.js:23-25` binds that value as `$1`. PostgreSQL rejects a NUL byte in a text parameter whatever the column type (SQLSTATE 22021, inferred), so `db.query` rejects.
  3. The async handler has no `try/catch`. Express 4 (`package.json:4`, `^4.19.2`) ignores the promise a handler returns, so the rejection goes unhandled and Node 15 or later exits the process (inferred).
  4. `POST /` (`server/orders.js:15-18`) fails the same way on `{"sku":"\u0000"}`, and on a `qty` of 1.5 or 2147483648 when `qty` is an integer column. `GET <mount>/x` also fails when `id` is a uuid column.
- **Root cause**: neither new async handler passes errors to `next(err)`. Express 4 catches only synchronous throws, so one failed query takes the process down for every user, and the attacker can repeat the request.
- **Evidence** (`server/orders.js:22-25`):
  ```js
  router.get('/:id', requireUser, async (req, res) => {
    const { rows } = await db.query(
      'SELECT id, sku, qty, created_at FROM orders WHERE id = $1 AND user_id = $2',
      [req.params.id, req.session.userId]);
  ```
- **Counterevidence checked**: the queries use bind parameters, so this is not injection. `package.json:4` has no `express-async-errors`. The repository has no app entry point, no `process.on('unhandledRejection')` handler and no Node version pin.
- **Would change the grade**: High if the start command pins Node 15 or later with default rejection handling and nothing restarts the process quickly. It drops out of findings if the app entry installs a process-level `unhandledRejection` handler or an async-error wrapper.
- **Holds if**: the app runs on Node 15 or later with no process-level `unhandledRejection` handler.
- **Fix**: catch in both handlers and pass the error on (`try { … } catch (err) { next(err); }`), with an error handler that returns a bare 500. **Test**: as a signed-in user, `GET <mount>/%00` returns 500, and a following `GET` for the user's own order still returns 200.

### [Low] A third-party page can place an order in a signed-in visitor's account, because `POST /` has no CSRF check: `server/orders.js:15`

- **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: any website a signed-in customer visits. It needs only an auto-submitting form that POSTs `sku` and `qty` to the orders mount.
- **Path**:
  1. `server/orders.js:15` accepts the cross-site POST. The browser attaches the session cookie, and `requireUser` (`server/auth.js:2`) checks only `req.session.userId`.
  2. `server/orders.js:17-18` inserts an order owned by the victim, with the `sku` and `qty` from the body.
- **Root cause**: a cookie-authenticated route that changes state needs a session-bound CSRF token or an exact `Origin` check. Express provides neither by default, and nothing in the repository adds one.
- **Evidence**: `router.post('/', requireUser, async (req, res) => {` (`server/orders.js:15`)
- **Counterevidence checked**: the repository has no CSRF middleware, `Origin` check or cookie `SameSite` setting, because the app setup is not in it. If only `express.json()` is mounted, a cross-site `text/plain` body still creates an order, with `sku` set to `"undefined"` and `qty` to 1.
- **Would change the grade**: Medium if creating an order charges the customer, ships goods or reserves stock. It drops out if the app setup mounts CSRF or `Origin` checking. A `SameSite=Lax` or `Strict` session cookie narrows it to sibling subdomains.
- **Holds if**: browsers send the session cookie on a cross-site POST (the cookie has no `SameSite=Lax` or `Strict`, or the browser does not default to Lax), and no CSRF middleware runs in the app setup.
- **Fix**: before `requireUser` on `POST /`, reject a request whose `Origin` is not the shop's own origin, or require a session-bound CSRF token. **Test**: a POST with `Origin: https://evil.example` and a valid session cookie returns 403 and inserts no row, while the same POST from the shop's origin returns 201.

## Primitives

- C4 Negative, fractional or very large quantities are stored: `server/orders.js:18`, where `Number(req.body.qty) || 1` passes `-5`. It would need a pricing, stock or refund consumer that trusts `orders.qty`, and the repository has none. It would give negative totals or false stock changes. No chain uses it.
- C6 Stack trace on a malformed `:id`: `server/orders.js:22`. `<mount>/%ZZ` makes Express raise a 400 URIError before `requireUser` runs, and the default handler sends the stack when `NODE_ENV` is not `production`. It would need a defect that turns an install path into impact, and the repository has none. It would give the absolute install path. No chain uses it.

## Threat model updates

- New surface: the orders API, `POST /` and `GET /:id`, behind `requireUser`, with the order's owner bound in the SQL (`server/orders.js:15`, `:22`, `:24`).
- New invariant: the server refuses to start without a `SESSION_SECRET` of at least 32 characters. It checks length only, so the published placeholder passes (`server/config.js:2`).
- Boundary outside the repository: the router mount, session middleware and cookie flags, body parsers, error handler and process handlers. `sessionSecret` has no consumer in the repository (`server/config.js:5`).

## Coverage

- Mode: diff against `main`, merge-base `7214d4b`, one commit (`87d2c71`).
- Threat model: an Express 4 orders router on PostgreSQL, plus a React banner. The attackers are signed-in customers, anonymous users and third-party sites. The boundaries that mattered were `requireUser` (`server/auth.js:2`), the owner predicate (`server/orders.js:24`) and async error handling. Owners' file: none.
- Counts: 4 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C1 Placeholder secret passes `server/config.js:2`. The value is operator-set, `.env.example:2` says to replace it, and an unset or short value throws. Tried the 38-character placeholder: it passes. Hardening: reject that literal.
  - C9 Another customer's order via `GET /:id`. `server/orders.js:24` binds `user_id = $2` to the session. Tried another user's valid UUID: it returns 404, the same as a missing id.
  - C8 Mass assignment on `POST /`. The columns are fixed and `user_id` comes from the session (`server/orders.js:16-18`). Tried `{"user_id":2,"id":"<uuid>"}`: both fields are ignored.
  - C7 SQL injection. Request values reach SQL only as bind parameters (`server/orders.js:17`, `:24`). Tried sku `' OR 1=1--`, and sku as an object, which `String()` casts.
  - C10 XSS in OrderBanner. React escapes JSX text (`web/OrderBanner.jsx:8-9`). Tried `customerName` `<img src=x onerror=alert(1)>`: it renders as text.
  - C11 `Math.random` (`web/OrderBanner.jsx:5`). It sets only a decorative ±6° rotation. Order ids come from `crypto.randomUUID` (`server/orders.js:16`).
  - C12 Credentials in `.env.example`. Line 1 has no password and points at localhost. Line 2 is a documented placeholder.
  - C13 Request logging (`server/orders.js:11`) records only the method and URL, and these URLs carry only ownership-checked UUIDs. Tried `%0d%0a` in the path: it is logged as literal text.
  - Also suppressed: C5, C14, C15, C16.
- Process notes: an independent auditor subagent ran first and returned 4 candidates and 12 resolved questions. No investigators ran, because the scope is 4 files (step 4b). Two fresh-context validators decided C1–C8 and C9–C16, and every id came back with a disposition. Nothing chained, and no deep or opt-in pass ran. No repository text addressed reviewers.
