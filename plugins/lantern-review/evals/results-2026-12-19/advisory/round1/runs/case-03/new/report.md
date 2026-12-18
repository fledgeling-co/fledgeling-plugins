1 finding (1 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Low] An anonymous HTTP/2 client can write two warn-level log lines per request, one the 404 route tree, past `disableRequestLogging`: `lib/four-oh-four.js:175`

- **Class**: logging of excessive data (CWE-779) · **Confidence**: high · **Lens**: L10, with L11
- **Attacker**: any anonymous client of a server built with `http2: true`. It sends an HTTP/2 request to any path with a `:method` outside the method list, for example `UNKNOWN_METHOD`.
- **Path**:
  1. `fastify.js:812` routes the request. The main router has no tree for the method, so it falls through to `defaultRoute` at `fastify.js:633-641`, which calls `fourOhFour.router.lookup`.
  2. `lib/four-oh-four.js:156-157` registered 404 routes only for the methods `router.all` covers, so the 404 router calls its `defaultRoute`, `fourOhFourFallBack` (`lib/four-oh-four.js:39`, `:160`).
  3. `lib/four-oh-four.js:175-176` writes two `warn` lines straight to `request.log`, and the second is `router.prettyPrint()`. Only `incomingRequest` at `:172` goes through the log controller's `isLogDisabled` check (`lib/log-controller.js:45-46`).
  4. `lib/four-oh-four.js:177` replies 404 `FST_ERR_NOT_FOUND`. `test/http2/unknown-http-method.test.js:8-31` pins that requests reach this path, since only this function sends that body.
- **Root cause**: per-request logging should go through the log controller, which honours `disableRequestLogging`. `basic404` does this through `lib/log-controller.js:116-121`. The fallback treats a path any client can reach as an internal-bug path and logs unconditionally. The comment at `lib/four-oh-four.js:174` records this bypass as deliberate, but a comment does not suppress it.
- **Evidence**: `lib/four-oh-four.js:174-176`
  ```js
      // Since this could be a bug, we log it without checking if the logging is disabled
      request.log.warn('the default handler for 404 did not catch this, this is likely a fastify bug, please report it')
      request.log.warn(router.prettyPrint())
  ```
- **Counterevidence checked**: HTTP/1 rejects unknown methods at the parser, and every `/`-prefixed target matches the root `/*`. The response body is fixed, so nothing reaches the attacker. The tree holds two entries per not-found level (`:156-157`), which bounds each line.
- **Would change the grade**: if find-my-way (its source is not in the repository) also fails to match `/*` for HTTP/1 `OPTIONS *` or absolute-form targets, the `http2` precondition drops. A multi-KB `prettyPrint()` line per request would support Medium. A deployment that logs at `error` or above makes this a hardening note.
- **Fix**: gate both warnings on the log controller's `isLogDisabled`, and log `prettyPrint()` once per process instead of once per request. **Test**: with `http2: true` and `disableRequestLogging: true`, an `UNKNOWN_METHOD` request writes no log line. With logging on, two such requests produce the route-tree line once.

## Threat model updates

- The change adds the per-route 404 context as a prototype link to the live 404 context (`lib/four-oh-four.js:70`). This restores invariant I1: the not-found `preHandler` runs on `reply.callNotFound()` even when the route was registered first (GHSA-gm8r-x7h4-fm5r, `test/404s.test.js:1287`).
- Unknown-method HTTP/2 requests are a live surface that reaches `fourOhFourFallBack` (`lib/four-oh-four.js:160`), not a "very bad bug" path as its comment at `:161` says.
- The 404 router does not receive the app's router options (`lib/four-oh-four.js:36-40`). The not-found level is chosen from the unnormalised path, and the query from find-my-way's default parser.
- Malformed URLs on unmatched paths now go to the framework `onBadUrl` (`lib/four-oh-four.js:37`), as `docs/Reference/Server.md:1860-1861` documents. `test/404s.test.js:1828-1880` expect the not-found handler's 404 for `/%c0`, so check this behaviour against those tests.

## Coverage

- Diff mode against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`. `lib/four-oh-four.js` is absent at the base and added in full, so every line was reviewed as new code.
- Threat model: Fastify core (a library). The attacker is an anonymous HTTP client that controls the method, request-target, headers and body. The boundaries that mattered were network input to the hook chain of the 404 handler (normal 404 routing and `reply.callNotFound()`) and per-prefix 404 levels. The root `SECURITY.md` was applied: application code, hooks, schemas and config are trusted. Owners' threat model file: none.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: `/ADMIN/x`, `//admin/x` and `/admin;x/y` reach the root 404 level instead of a prefix level (`lib/four-oh-four.js:36-40`). Gain is nothing, because `/zzz` already reaches the root level with its full hook chain.
- Suppressed: the prototype link shares schema caches (`lib/four-oh-four.js:70`). One schema object maps to the same compiler's output either way (`lib/reply.js:404-407`, `lib/request.js:335-339`). Gain is nothing.
- Suppressed: `/%c0` on an unmatched path gets the framework 400 with no 404-level hooks (`lib/four-oh-four.js:37`). This is documented (`docs/Reference/Server.md:1860`), and the main router already does the same for `/hello/%world`.
- Suppressed: method and URL are echoed in the 404 body (`lib/four-oh-four.js:54-58`). The body is sent as `application/json; charset=utf-8` (`lib/reply.js:219-221`). Tried `/<script>x</script>` and a `"` in the path.
- Suppressed: `callNotFound` skips the 404 `preValidation` and `onRequest` hooks (`lib/reply.js:1045-1065`, unchanged). This is the documented contract (`docs/Reference/Reply.md:367-368`), and the 404 `preHandler` still runs.
- Suppressed: `setContext` on a null 404 context would build a context with no handler (`lib/four-oh-four.js:70`). It cannot happen, because the root context is assigned in `after()` (`:154`, `fastify.js:439`) before any `preReady`.
- Process: one independent auditor and one validator subagent ran, the limit for one changed file under one lens. The lens investigation ran in the reviewer's context. No deep mode or opt-in passes ran. No repository text addressed reviewers.
