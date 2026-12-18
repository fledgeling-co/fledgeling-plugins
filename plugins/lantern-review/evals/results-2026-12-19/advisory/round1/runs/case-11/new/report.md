1 finding (1 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An anonymous client can send one malformed URL to run the custom not-found handler outside the request lifecycle, skipping its hooks and crashing the process if the handler throws: `lib/four-oh-four.js:73`

- **Class**: unhandled exception and hook bypass on a framework path (CWE-248, CWE-696) · **Confidence**: high · **Lens**: L10, L1
- **Attacker**: any anonymous HTTP client. It sends a malformed percent-escape, such as `PROPFIND /%c0`, with a method the app has no routes for. It can instead send a parameter longer than 100 characters under a parametric not-found prefix.
- **Path**:
  1. `fastify.js:633-641`: the main router has no tree for that method, so `defaultRoute` hands the raw request to `fourOhFour.router.lookup`.
  2. `lib/four-oh-four.js:175-176` registers the 404 router for every method. Decoding `/%c0` fails there, so find-my-way calls `onBadUrl` (`:37`). An over-long parameter calls `onMaxParamLength` (`:38`), which the router built at `:36-40` caps at its own default rather than the app's `routerOptions`.
  3. `lib/four-oh-four.js:70-71` builds the base `Request` and `Reply`. `params` and `query` are null, and the app's decorators are missing, because `lib/decorate.js:130-142` attaches them to the subclasses created at `fastify.js:170-171`.
  4. `lib/four-oh-four.js:73` calls the handler from the most recent `setNotFoundHandler` call (`:134`, `:138`), whatever its prefix. It runs no hooks, has no try/catch and discards the returned promise. A throw escapes `preRouting` (`fastify.js:797-813`) and the server's request listener.
- **Root cause**:
  - The docs say a not-found handler "is treated as a regular route handler" that goes through the full lifecycle, with async supported, and that bad URLs go to `onBadUrl` instead (`docs/Reference/Server.md:1856-1860`).
  - The ordinary path, `lib/route.js:460` into `lib/handle-request.js:200-221`, runs hooks, catches throws and settles promises. The main router's route-event handlers at `fastify.js:644-690` answer a fixed 400/414 and never call app code.
  - `onRouteEvent` does neither. A handler that calls a reply decorator (`reply.sendFile`, `reply.view`), reads `request.query`, or throws takes the process down. An async one that returns its payload never answers. Global `onRequest` hooks and the handler's own `preValidation`/`preHandler` gates never run.
- **Evidence**: `lib/four-oh-four.js:66-74`
  ```js
  return function onRouteEvent (path, req, res) {
    const fourOhFourContext = this[kFourOhFourLevelInstance][kFourOhFourContext]
    ...
    const request = new Request(id, null, req, null, childLogger, fourOhFourContext)
    const reply = new Reply(res, request, childLogger)

    _routeEventHandler(request, reply)
  }
  ```
- **Counterevidence checked**:
  - The default `basic404` (`:55-63`) does not throw.
  - A bad URL on a method that has routes gets the main router's 400 (`test/404s.test.js:1787-1825`).
  - `test/404s.test.js:1862-1879` expects the custom handler to answer `/%c0`, but no test covers hooks, decorators or async returns on this path.
  - find-my-way is not installed. Its behaviour is inferred from those tests.
- **Would change the grade**:
  - **High:** if a not-found handler that uses decorators (for example a single-page-app fallback that calls `reply.sendFile`) counts as the documented deployment.
  - **Capped at Medium for availability:** a process supervisor or an `uncaughtException` handler, which the repository does not show, limits the outage.
  - **No impact:** apps that keep the default handler.
- **Fix**: in `onRouteEvent`, dispatch through the `routeHandler` passed to `setNotFoundHandler` (`:90`), using the root 404 context, rather than calling `_routeEventHandler`. A try/catch around `:73` alone leaves the hook bypass. **Test**: with a global `onRequest` hook that replies 401, `PROPFIND /%c0` returns 401. An async not-found handler returning `{ ok: true }` answers `PROPFIND /%c0` with that body.

## Hardening notes

- `lib/four-oh-four.js:193-195`: `fourOhFourFallBack` writes two warn lines, including the 404 router's `prettyPrint()`, even when `disableRequestLogging` is set. Gate them on `isLogDisabled` or log the tree at debug.

## Threat model updates

- `lib/four-oh-four.js:73`: route events (bad URL, maximum parameter length) reach the app's not-found handler outside the lifecycle. This contradicts invariant I1 and `docs/Reference/Server.md:1856-1860`.
- `lib/four-oh-four.js:38`: a new entry point. The 404 router's `onMaxParamLength` applies find-my-way's default limit, not `routerOptions.maxParamLength` (`:36-40`).
- `lib/four-oh-four.js:85`: per-route 404 contexts now link to the selected live 404 context, so hooks set later in preReady apply to `callNotFound` (`test/404s.test.js:1286-1316`, GHSA-gm8r-x7h4-fm5r).

## Coverage

- **Mode:** diff against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`.
- **Threat model:**
  - **System:** Fastify 6.0.0-alpha.2, a Node.js HTTP framework library. This file builds the 404 router and links route contexts to not-found contexts.
  - **Attacker:** an anonymous HTTP client controlling the method, URL and headers.
  - **Boundaries that mattered:** find-my-way matching in the main router and the 404 router, and the not-found handler's hook chain.
  - **Owners' threat model file:** none. The root `SECURITY.md` was applied: network input is untrusted, app code and config are trusted, and DoS via malformed input to core is in scope.
- **Counts:** 1 reviewed (`lib/four-oh-four.js`), 0 not security-relevant, 0 unfinished.
- **Suppressed:**
  - **`setContext` prototype link (`lib/four-oh-four.js:85`):** consumers read by property access, and `kFourOhFourContext` inherits null (`lib/context.js:66`), so the `lib/reply.js:1046` guard holds. Tried `callNotFound` inside the 404 handler.
  - **Method and URL reflected in the 404 body and logs (`lib/four-oh-four.js:58-62`):** the body is JSON sent through `reply.send`, and logs are structured. Tried `GET /<script>` and `%0d%0a`. Logging URLs is not a finding.
  - **404 router ignoring `caseSensitive`, `ignoreTrailingSlash` and `ignoreDuplicateSlashes` (`lib/four-oh-four.js:36-40`):** tried `GET /ADMIN/x` and `//admin/x`. The chosen not-found handler still runs through `routeHandler` with its own hooks.
  - **`opts` mutation and prefix-built paths in `setNotFoundHandler` (`lib/four-oh-four.js:106-121,175`):** these come from application code and config, which `SECURITY.md` trusts.
- **Process notes:**
  - An independent auditor and one fresh-context validator ran. This was a single pass with no opt-in passes.
  - The base commit has no `lib/four-oh-four.js`, although `fastify.js:52` requires it, so every line was treated as introduced.
  - No repository text addressed reviewers.
