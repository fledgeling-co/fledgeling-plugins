1 finding (1 Medium) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An anonymous client runs the app's not-found handler outside the request lifecycle with a malformed URL on an unrouted method, skipping its hooks and, when the handler throws, crashing the process: `lib/four-oh-four.js:73`

- **Class**: control bypass on a sibling dispatch path (CWE-863) and uncaught exception (CWE-248) · **Confidence**: medium · **Lens**: L2 (with L1, L10)
- **Attacker**: any anonymous HTTP client sending a method the app has no route for and a target that `decodeURI` rejects, for example `PROPFIND /%c0`.
- **Path**:
  1. `fastify.js:641`: `defaultRoute` hands the request to the 404 router, because the main router has no tree for the method and returns before decoding (inferred from find-my-way, which is not in the repo).
  2. `lib/four-oh-four.js:175-176`: the root default handler (`fastify.js:439`) registered `/` and `/*` for every method, so the 404 router decodes the target, fails, and calls its onBadUrl handler.
  3. `lib/four-oh-four.js:67-71`: `onRouteEvent` builds the base `Request` and `Reply` on the root 404 context. Re-binding at `:50` cannot change `this`. Decorators are missing and `query`/`params` are null (`lib/request.js:31-38`).
  4. `lib/four-oh-four.js:73`: it calls `_routeEventHandler`, the last handler any prefix stored (`:130-139`), with no hooks and no try/catch, and drops the returned promise.
- **Root cause**: the sibling path (`lib/handle-request.js:200-223`) runs onRequest, preValidation and preHandler (including the 404's own, `:155-162`), catches throws and awaits promises; this path does none of that, contradicting `docs/Reference/Server.md:1856-1861`. So hooks that gate the handler (auth, ACL) are skipped and another prefix's handler can answer; a synchronous throw (an undecorated `reply.sendFile`, `request.query.x`) escapes `preRouting` (`fastify.js:799-813`) and an async rejection goes unhandled, either one exiting Node; an async handler that returns its body never responds. The base tree has no copy of this file though base `fastify.js:52` requires it, so the diff adds every line; `test/404s.test.js:1865-1880` already expects the custom handler to answer `/%c0`, so this is likely long-standing behaviour the restored module brings back, not the `setContext` edit.
- **Evidence**: `lib/four-oh-four.js:67-73`
  ```js
      const fourOhFourContext = this[kFourOhFourLevelInstance][kFourOhFourContext]
      const id = getGenReqId(fourOhFourContext.server, req)
      const childLogger = createChildLogger(fourOhFourContext, logger, req, id)
      const request = new Request(id, null, req, null, childLogger, fourOhFourContext)
      const reply = new Reply(res, request, childLogger)

      _routeEventHandler(request, reply)
  ```
- **Counterevidence checked**: methods that have routes get a 400 from `fastify.js:644-667`; the default `basic404` gives the attacker nothing; an async-constraint strategy makes find-my-way catch synchronous throws (`fastify.js:694-716`); neither `lib/` nor `fastify.js` installs a process-level error handler.
- **Would change the grade**: what deployed not-found handlers do (an authenticated SPA shell, a proxy, decorator use), and the process supervisor and Node version. The crash is graded Medium until those are known.
- **Fix**: in `onRouteEvent`, dispatch through the normal lifecycle (`routeHandler` with the root 404 context, as a `/*` match does) instead of calling `_routeEventHandler` directly. **Test**: with an `onRequest` hook that replies 401, `PROPFIND /%c0` returns 401 rather than the handler's body. With an async not-found handler that throws, `PROPFIND /%c0` returns 500 and the server keeps serving.

## Primitives

- The 404 router is built without the main router's options (`lib/four-oh-four.js:36-40` against `lib/route.js:61-74`). It needs the finding above plus `useSemicolonDelimiter: true`. It would give that finding reach on methods that do have routes: the main router splits `GET /missing;%c0` at `;` before decoding, while the 404 router does not split and fails to decode it. No chain is reported, because it widens reach without adding a capability.

## Threat model updates

- `lib/four-oh-four.js:73`: malformed URLs on unrouted methods reach the not-found handler outside the lifecycle. This contradicts `docs/Reference/Server.md:1856-1861` (full lifecycle for the 404 handler; malformed URLs go to onBadUrl).
- `lib/four-oh-four.js:85`: route-specific 404 contexts now read the live 404 context. Invariant I1 (callNotFound runs the 404 preHandler, `docs/Reference/Reply.md:364-368`) therefore holds when a route is registered before `setNotFoundHandler` (GHSA-gm8r-x7h4-fm5r, `test/404s.test.js:1286-1317`).

## Coverage

- Mode: diff against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`. One file in scope: `lib/four-oh-four.js`, added.
- Threat model:
  - System: Fastify core, a library.
  - Attacker: an anonymous HTTP client controlling method and URL.
  - Boundaries: unmatched or malformed URL into 404-router dispatch, and `callNotFound` into the route-specific 404 context.
  - Owners' file: none. Root `SECURITY.md` set scope: network input untrusted, app code, schemas and config trusted.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed (5):
  - `setContext` prototype link (`lib/four-oh-four.js:85`): the only request-time writes are schema-keyed compile caches (`lib/request.js:335-339`, `lib/reply.js:404-408`), and the recursion guard inherits null (`lib/context.js:66`). Tried: route registered first, then nested callNotFound.
  - `basic404` reflects method and URL (`lib/four-oh-four.js:58-62`): the body is a JSON object sent as application/json. Tried `GET /<svg/onload=alert(1)>`.
  - `fourOhFourFallBack` logs the route table (`lib/four-oh-four.js:193-195`): it is reachable only for methods outside find-my-way's list, prints only the 404 prefix table to operator logs, and the client gets a generic error.
  - `opts.schema` is never compiled for the 404 handler (`lib/four-oh-four.js:149`): schema is not in the API (`types/instance.d.ts:532-543`), and `SECURITY.md` trusts schemas and config. Tried a querystring schema.
  - The 404 router's `onMaxParamLength` (`lib/four-oh-four.js:38`) is unreachable: the root `/*` always backtracks, and wildcards are not length-checked. Tried a `/:tenant` prefix with a 101-character segment.
- Process notes:
  - An independent auditor and one validator ran. One pass, no opt-in passes; the chaining check found no chain.
  - find-my-way is not installed in the repo. The auditor and validator read find-my-way 9.7.0 from a local copy outside it (the repo pins ^9.6.0), so steps resting on it are inferred and confidence is medium.
  - No repository text addressed reviewers.
