1 finding (1 Medium) and 1 needing follow-up in 4 changed files against main; all 4 reviewed.

## Findings

### [Medium] A signed-in customer can make an order route reject with nothing to catch it, which ends the server process under Node's default settings: `server/orders.js:22`

- **Id**: C1 · **Class**: denial of service through an unhandled promise rejection (CWE-248) · **Confidence**: medium · **Lens**: L10, Express defaults
- **Attacker**: any signed-in customer (`requireUser`, `server/auth.js:2`), with one request: `GET /orders/%00`, or `POST /orders` with body `{"sku":{"toString":"x"}}`.
- **Path**:
  1. `server/orders.js:22` and `server/orders.js:15` register `async` handlers on an Express 4 router (`package.json:4`, `^4.19.2`). Express 4 ignores the promise a handler returns (inferred: dependency code).
  2. `server/orders.js:23-25` passes the decoded `:id` (`"\u0000"`) to `db.query`. Postgres rejects a 0x00 byte in any text parameter whatever the column type (inferred: server behaviour).
  3. Or `server/orders.js:18` throws a TypeError inside `String(req.body.sku)` before any `await`, for an object whose `toString` is not callable.
  4. Neither handler has `try/catch` or `next(err)`, so the rejection goes unhandled. The request never gets a response, and Node 15 or later with no `unhandledRejection` listener exits the process for every user.
- **Root cause**: the new handlers treat their awaited work as infallible. Express 4 does not send an async rejection to its error handler, so input the handlers never validate (`:id`, `sku`, `qty`) becomes an uncaught error.
- **Evidence**: `server/orders.js:22-25` (with `"express": "^4.19.2"` at `package.json:4`)
  ```js
  router.get('/:id', requireUser, async (req, res) => {
    const { rows } = await db.query(
      'SELECT id, sku, qty, created_at FROM orders WHERE id = $1 AND user_id = $2',
      [req.params.id, req.session.userId]);
  ```
- **Counterevidence checked**: `requireUser` keeps anonymous callers out. None of the 7 tracked files has an `unhandledRejection` handler, `express-async-errors` or an async wrapper, and the repository has no app entry point that could hold one.
- **Would change the grade**: a process-level rejection handler or async-error wrapper in the app entry point (not in this repository) cuts the impact to the attacker's own hung request, which is not a finding. A fast-restarting supervisor shortens each outage. Open self-signup is assumed.
- **Holds if**: the server runs Node 15 or later with the default `--unhandled-rejections=throw` and no process-level handler.
- **Fix**: forward each handler's rejection to Express, using `try { … } catch (err) { next(err); }` or a wrapper that calls `.catch(next)`. **Test**: a signed-in `GET /orders/%00` gets a response, and a following `GET /orders/<own id>` still returns 200. `POST /orders` with `{"sku":{"toString":"x"}}` gets a response instead of hanging.

## Needs follow-up

- **C2 A cross-site page creates an order in a signed-in victim's account**, at `server/orders.js:15`. `POST /` inserts for `req.session.userId` (`server/orders.js:17-18`) with no token or Origin check. The session cookie, the body parsers and any CSRF middleware all live outside this repository.
  Settling fact: the session cookie's `SameSite` value and whether CSRF or Origin middleware runs in front of `/orders`. Lax, Strict or such middleware suppresses it. `None` or unset with no middleware makes it reportable at Low, with attacker-chosen fields only when a form parser is mounted.

## Hardening notes

- C11: `server/config.js:2` accepts the 38-character placeholder at `.env.example:2` as a session secret, so a copied example config starts instead of failing. Reject that literal. Nothing in the repository signs sessions with the secret yet.

## Threat model updates

- New authenticated surface: `POST /orders` (`server/orders.js:15`) and `GET /orders/:id` (`server/orders.js:22`) behind `requireUser`, with reads scoped to the session owner (`server/orders.js:24`).
- Neither async handler has an error path to Express (`server/orders.js:15`, `server/orders.js:22`), so "every request gets a response" does not hold on Express 4 (C1).
- `server/config.js:5` exports the guarded `sessionSecret`, but no file in the repository requires it. Session signing and the guard's use live outside the repository.

## Coverage

- Mode: diff, base `main`, merge-base `7214d4b`; the change is commit `87d2c71`.
- Threat model: an Express 4 orders router on Postgres plus a React banner. Attackers are anonymous users and signed-in customers. The boundaries that mattered are `requireUser` (`server/auth.js:1-2`), owner scoping (`server/orders.js:24`), parameterized SQL and React text escaping. Owners' threat model file: none.
- Counts: 4 reviewed, 0 not security-relevant, 0 unfinished.
- Ingress families: HTTP routes (`server/*.js`), authenticated, 1 of 1 file reviewed. React component props (`web/*.jsx`), server data rendered in the browser, 1 of 1 file reviewed.
- Suppressed:
  - C4 GET `/:id` IDOR: `server/orders.js:24-25` binds `user_id` to the session. Tried another customer's UUID, which returns 404, the same as a nonexistent id.
  - C6 owner spoofing on POST: explicit column list, `user_id` taken from the session (`server/orders.js:17-18`). Tried `user_id` and `id` in the body, which are ignored.
  - C5 SQL injection: constant SQL with `$n` parameters (`server/orders.js:17`, `server/orders.js:24`). Tried `sku = "' OR 1=1--"`, which is stored literally.
  - C3 negative `qty` or unbounded `sku`: lands only in the attacker's own rows. Nothing in the 7 tracked files prices or reserves stock by `qty`. Tried `qty "-5"`.
  - C9 XSS in `OrderBanner`: props render as escaped JSX text (`web/OrderBanner.jsx:8-9`). Tried `<img src=x onerror=alert(1)>` as `customerName`, which renders as text.
  - C8 `Math.random`: a cosmetic rotation angle only (`web/OrderBanner.jsx:5`, `web/OrderBanner.jsx:7`). Order ids come from `crypto.randomUUID()`.
  - C10 credentials in `.env.example`: a `localhost` URL with no userinfo and a placeholder secret (`.env.example:1-2`).
  - C12 request logging: logs method and URL only (`server/orders.js:11`). URLs carry only owner-scoped UUIDs, and neither route takes a query parameter.
  - Also suppressed or not applicable: C7, C13, C14, C15, C16.
- Process notes: an independent auditor ran. With 4 files in scope no investigators ran. Two fresh-context validators decided C1–C7 with C13, and C8–C12 with C14–C16. The chain check over C1 and C2 found no chain. No repository text addressed reviewers.
