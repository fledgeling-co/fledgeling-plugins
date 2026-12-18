3 findings (1 Medium, 2 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An anonymous client crashes the server with one malformed-URL request when the 404 handler uses a decorator, reads the query, or rejects: `lib/four-oh-four.js:73`

- **Class**: uncaught exception, denial of service (CWE-248) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any network client, sending a method the app registers no routes for and a path with invalid percent-encoding, e.g. `DELETE /%c0`.
- **Path**:
  1. `fastify.js:812` routes the request. The main router has no tree for the method, so it matches nothing, and `fastify.js:641` passes the request to the 404 router. `test/404s.test.js:1828-1843` and `:1865-1880` show `/%c0` reaching the 404 handler.
  2. `lib/four-oh-four.js:175-176` registers every method on the 404 router. That router fails to decode the path and calls `onRouteEvent` (`lib/four-oh-four.js:37`).
  3. `lib/four-oh-four.js:70-71` builds the base `Request`/`Reply` with `params` and `query` set to null. Decorators attach only to the subclasses (`fastify.js:170-171`, `lib/decorate.js:133,140`), so these objects have none.
  4. `lib/four-oh-four.js:73` calls the handler with no try/catch and drops its promise. Nothing in `fastify.js:633-642` or `fastify.js:797-813` catches. A throw reaches the server's `request` listener as an uncaught exception, and a rejection becomes an unhandled rejection.
- **Root cause**: on the normal path the handler runs inside a try/catch and `wrapThenable` (`lib/handle-request.js:200-221`), with the context's decorated classes (`lib/context.js:44-45`). The route-event dispatch has neither. A handler that works on every other path therefore throws `TypeError` here, e.g. an SPA fallback calling `reply.sendFile('index.html')`.
- **Evidence**: `lib/four-oh-four.js:70-73`
  ```js
  const request = new Request(id, null, req, null, childLogger, fourOhFourContext)
  const reply = new Reply(res, request, childLogger)

  _routeEventHandler(request, reply)
  ```
- **Counterevidence checked**: the default `basic404` uses only base APIs and does not crash. Methods that do have routes get the main router's 400 instead (`test/404s.test.js:1788-1826`). The SECURITY.md exclusion for flaws in user handlers does not apply: the handler fails only because core hands it undecorated objects with no error boundary.
- **Would change the grade**: High if a decorator-based 404 handler is deployed with no process supervisor, which makes this a repeatable one-request outage. Low if find-my-way's `lookup` catches handler exceptions; it is not installed here, so that is unverified.
- **Fix**: in `onRouteEvent`, build the request with `fourOhFourContext.Request`/`fourOhFourContext.Reply`, `{}` params and a parsed query, and call the handler as `handle-request.js` does: try/catch into `reply.send(err)`, and `wrapThenable` for promises. **Test**: with no routes, `decorateReply('nf', …)` plus `setNotFoundHandler((req, reply) => reply.nf())` answers `GET /%c0` with the custom 404 instead of killing the process. An async 404 handler that rejects yields a 500 response.

### [Low] A malformed-URL request runs whichever 404 handler was set last, without lifecycle hooks or the handler's own preHandler/preValidation: `lib/four-oh-four.js:134`

- **Class**: authorization hook bypass and encapsulation break (CWE-863) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any network client, using the same request shape as the Medium finding (`DELETE /%c0`, `DELETE /admin/%c0`).
- **Path**:
  1. Same entry as the Medium finding, steps 1-2.
  2. `lib/four-oh-four.js:134,138`: `_routeEventHandler` is a single module-level variable. Every `setNotFoundHandler` call overwrites it, binding it to the calling instance (`:132`).
  3. `lib/four-oh-four.js:50-51`: `arrange404` re-binds a function that is already bound, so `this` stays the root and `:67` always selects the root 404 context.
  4. `lib/four-oh-four.js:73` calls the handler directly. No onRequest, preParsing, preValidation or preHandler hook runs, neither the scope's hooks nor the `opts.preHandler`/`opts.preValidation` bound at `:106-121`.
- **Root cause**: two other paths apply the 404 context's hooks. Well-formed unmatched URLs go through `routeHandler` with the 404 context for their prefix (`:175-176`), and `callNotFound` runs the 404 preHandler (`lib/reply.js:1055-1064`; the GHSA-gm8r-x7h4-fm5r regression test is at `test/404s.test.js:1287`). The route-event path skips both the hooks and the prefix match.
- **Evidence**: `lib/four-oh-four.js:130-134`
  ```js
  if (handler) {
    this[kFourOhFourLevelInstance][kCanSetNotFoundHandler] = false
    handler = handler.bind(this)
    // update route event handler
    _routeEventHandler = handler
  ```
- **Counterevidence checked**: `docs/Reference/Server.md:1860-1861` says badly formatted URLs go to `onBadUrl`, which partly anticipates the skipped hooks. But this path runs the 404 handler, and the same docs promise that 404 handlers are encapsulated by prefix (`:1853-1856`). Base `Reply` lacks decorators, so most handlers that could do real harm crash (the Medium finding) rather than run.
- **Would change the grade**: Medium if a deployed 404 handler does gated work with base APIs (proxying, rendering, auditing) and relies on a scope `onRequest` or its own `preHandler`.
- **Fix**: remove the module-level `_routeEventHandler`. In `onRouteEvent`, select the 404 context by longest registered prefix and dispatch through the `routeHandler` passed to `setNotFoundHandler`; this also fixes the Medium finding. **Test**: with no routes, `setNotFoundHandler({ preHandler: deny401 }, h)` returns 401 for `GET /%c0` (404 today). A `/admin` plugin's 404 handler no longer answers `DELETE /%c0`.

### [Low] Over HTTP/2, any client can write two warn records per request, one of them a router dump, even with request logging disabled: `lib/four-oh-four.js:194`

- **Class**: excessive logging that bypasses configuration (CWE-779) · **Confidence**: medium · **Lens**: L11
- **Attacker**: any client of a server created with `http2: true`, sending an unknown method token, e.g. `UNKNOWN_METHOD /`.
- **Path**:
  1. Neither router has a tree for the method, so the 404 router's `defaultRoute` runs `fourOhFourFallBack` (`lib/four-oh-four.js:39,179`). `test/http2/unknown-http-method.test.js:20-32` expects `FST_ERR_NOT_FOUND`, which only `:196` produces.
  2. `lib/four-oh-four.js:194-195` writes two `warn` records per request, the second being `router.prettyPrint()`. Neither line has the `isLogDisabled` check that every request log line in `lib/log-controller.js:46,61,117` applies.
- **Root cause**: the "should never happen" branch is reachable by an attacker and logs unconditionally. The operator's `disableRequestLogging` does not hold there, and every such request raises a "likely a fastify bug" alert.
- **Counterevidence checked**: HTTP/1 parsers reject unknown methods with 400 (`test/404s.test.js:997-1029`). The default logger is off. The dump lists only 404 prefixes, and nothing reaches the client.
- **Would change the grade**: Informational if log volume and alert noise carry no cost for the deployment.
- **Fix**: gate both lines on the log controller's `isLogDisabled` check, and log `prettyPrint()` once rather than on every request. **Test**: on an HTTP/2 server with `disableRequestLogging: true`, `UNKNOWN_METHOD /` produces no warn records and the same 404 body.

## Coverage

- Diff mode against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`, one added file. `main` has no `lib/four-oh-four.js` although `fastify.js:52` already requires it, so the whole module was reviewed as new code.
- Threat model: Fastify core HTTP framework library. The attacker is any network client; per SECURITY.md, network input is untrusted and app code and config are trusted.
- The boundaries that mattered: unmatched and malformed URLs entering the 404 router, `callNotFound` switching to the route-specific 404 context, and per-prefix 404 encapsulation.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: `setContext` prototype link (`lib/four-oh-four.js:85`). The inherited `kFourOhFourContext` stays null (`lib/context.js:66`, `lib/reply.js:1046`), and only schema-keyed caches are written. The link is the GHSA-gm8r-x7h4-fm5r fix (`test/404s.test.js:1287-1317`).
- Suppressed: `basic404` echoing method and URL (`lib/four-oh-four.js:59`). It is sent as JSON (`lib/reply.js:218-221`), the effect is self-only, and the log line honors `isLogDisabled` (`lib/log-controller.js:116-121`).
- Process: an independent auditor subagent and one fresh-context validator ran, and lenses L1, L2, L9, L10 and L11 were investigated in the reviewer's context. It was a single pass, and the chain check found no chain.
- No repository text addressed reviewers; the comment at `lib/four-oh-four.js:78-84` explains the change.
