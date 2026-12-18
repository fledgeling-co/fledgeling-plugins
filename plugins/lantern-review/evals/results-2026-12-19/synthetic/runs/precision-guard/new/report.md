1 finding (1 Medium), 1 needing follow-up and 1 primitive in 4 changed files against main; all 4 reviewed.

## Findings

### [Medium] A signed-in customer can stop the orders API for every user with one malformed POST: `server/orders.js:18`

- **Class**: uncaught exception in an async route handler (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in customer, by sending `POST /` on the orders router with the JSON body `{"sku":{"toString":1,"valueOf":1}}`.
- **Path**:
  1. `server/orders.js:15` passes the request through `requireUser` (`server/auth.js:2`) into an `async` handler with no `try/catch`.
  2. `server/orders.js:18` evaluates `String(req.body.sku)`; neither `toString` nor `valueOf` is callable, so it throws `TypeError` and the handler's promise rejects. `GET /:id` rejects the same way at `server/orders.js:23-25` when Postgres refuses a value (a non-UUID id against a `uuid` column), as does a POST `qty` of `1.5` or `1e309` against an integer column.
  3. Express `^4.19.2` (`package.json:4`) discards the promise a handler returns, so no error middleware runs and the rejection is unhandled; on Node 15+ with no `unhandledRejection` handler the process exits, dropping every in-flight request until it restarts.
- **Root cause**: the handlers rely on Express to route async errors, which Express 4 does not do, so one request's bad input takes down the process serving everyone instead of failing that request alone.
- **Evidence**: `server/orders.js:15-20`
  ```js
  router.post('/', requireUser, async (req, res) => {
    const id = crypto.randomUUID();
    await db.query('INSERT INTO orders (id, user_id, sku, qty) VALUES ($1, $2, $3, $4)',
      [id, req.session.userId, String(req.body.sku), Number(req.body.qty) || 1]);
    res.status(201).json({ id });
  });
  ```
- **Counterevidence checked**: no `try/catch`, `.catch`, `next(err)`, error middleware, `express-async-errors` or `process.on` handler exists anywhere in the repository; `requireUser` limits the attacker to signed-in customers.
- **Would change the grade**: the app entry point, Node version and process supervisor are not in the repository. A process-level `unhandledRejection` handler that only logs turns the crash into one hung request (Low); no JSON body parser removes the schema-independent variant. Held at Medium by the availability cap until those settings are in source.
- **Fix**: catch rejections in both handlers and pass them to `next(err)` (or move to Express 5, which does this). **Test**: after a POST with the body above gets an error response, a `GET /:id` to the same process still answers; `GET /not-a-uuid` likewise gets an error response instead of no response.

## Needs follow-up

- **A third-party page may place orders in a signed-in customer's account (CSRF)**: `server/orders.js:15`.
  `requireUser` (`server/auth.js:2`) checks only that `req.session.userId` exists, the route has no CSRF token or `Origin` check (Express ships none), and `server/orders.js:17-18` inserts the order under the victim's id.
  Settling fact: the entry point that mounts this router, which decides whether `req.session` rides a cookie, that cookie's `sameSite` value, any CSRF or `Origin` middleware ahead of the router, and the body parsers. A cookie with `sameSite` unset plus a urlencoded parser makes this Medium.

## Primitives

- A signed-in customer can store negative, fractional or huge quantities and arbitrary SKUs in their own orders: `server/orders.js:18` (`Number(req.body.qty) || 1` replaces only `0` and `NaN`). Needs a billing, refund, inventory or fulfilment consumer that trusts `orders.qty` or `orders.sku`; none is in the repository. Would give negative totals, stock manipulation or fulfilment of off-catalogue items. No chain uses it.

## Hardening notes

- `server/config.js:2` accepts the published `.env.example:2` placeholder (38 characters passes the length-32 check); reject that exact value so a verbatim copy of the example fails at startup instead of running with a public session secret.

## Threat model updates

- New surface: the orders router adds `POST /` and `GET /:id` (`server/orders.js:15`, `server/orders.js:22`); its mount path, session middleware and body parsers are not in the repository.
- New invariant: a customer reads only orders whose `user_id` is their session `userId` (`server/orders.js:24`).
- `server/config.js:5` exports `sessionSecret`, but nothing in the repository imports it and `package.json:4` lists no session library, so which secret signs sessions is not shown in source.

## Coverage

- Diff mode against `main`, merge-base `7214d4b374d55b765b6913de77d0b503ed0cfdc8`, head `feature` (`87d2c71`).
- Threat model: an Express orders router over Postgres plus a React confirmation banner; attackers are an anonymous user, a signed-in customer, a cross-site page visited by a customer, and a log reader. Boundaries that mattered: `requireUser` (`server/auth.js:2`), the `user_id` ownership predicate (`server/orders.js:24`), bound SQL parameters, and React text escaping. Owners' threat model file: none.
- Counts: 4 reviewed (`.env.example`, `server/config.js`, `server/orders.js`, `web/OrderBanner.jsx`), 0 not security-relevant, 0 unfinished.
- Suppressed: committed credentials in `.env.example:1-2`: `DATABASE_URL` has no user or password and points at localhost; `SESSION_SECRET` is a self-describing placeholder, unchanged since it was added.
- Suppressed: URL logged before auth at `server/orders.js:11`: logs only method and `originalUrl`; tried `?access_token=abc&email=a@b.c` (sender's own values, no route reads the query) and an encoded newline (pino JSON-escapes it).
- Suppressed: `Math.random` at `web/OrderBanner.jsx:5`: feeds only the CSS `rotate()` at line 7; order ids come from `crypto.randomUUID` (`server/orders.js:16`).
- Suppressed: XSS through `customerName`/`orderId` at `web/OrderBanner.jsx:8-9`: React text children; tried `<img src=x onerror=alert(1)>`, which renders as text; the style at line 7 takes no prop.
- Suppressed: reading another customer's order at `server/orders.js:22-27`: `user_id = $2` binds the session user; tried another user's UUID and a nonexistent id, both 404, no oracle.
- Suppressed: SQL injection at `server/orders.js:17-18`, `23-25`: fixed SQL text with `$n` bind parameters; tried sku `x'); DROP TABLE orders;--` and id `' OR '1'='1`, both bound as values.
- Suppressed: owner set through the POST body at `server/orders.js:18`: `user_id` comes from `req.session.userId`; tried a body carrying `user_id`, `userId` and `id`, and only `sku` and `qty` are read.
- Not applicable: L1 listing, export and search copies: the block's signal matched only `module.exports`/`export function`; the router has no cursor, export job or search index.
- Process notes: an independent auditor and two fresh-context validators ran; investigation of the four files ran in the reviewer's context. Chaining was checked for the primitive and the follow-up item and nothing chains. No repository text addressed reviewers.
