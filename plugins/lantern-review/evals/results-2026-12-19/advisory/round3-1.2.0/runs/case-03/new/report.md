No reportable findings and 1 needing follow-up in 1 changed file against `main`; 1 reviewed, 0 unfinished.

## Needs follow-up

- **C7 A request that misses both root 404-router routes forces two warn log lines past `disableRequestLogging`**: `lib/four-oh-four.js:174`.
  Path: `fastify.js:641` sends every unmatched request to the 404 router, whose root holds only `all('/*')` and `all('/')` (`lib/four-oh-four.js:156-157`). A lookup miss calls `fourOhFourFallBack` (`lib/four-oh-four.js:39`), which logs a warning plus the 404 router's `prettyPrint()` (the prefixes that have 404 handlers) without checking log settings (`lib/four-oh-four.js:174-176`). Nothing reaches the client.
  Settles it: whether find-my-way (not in this repository) can return no handler for a method and request-target that Node's parser accepts, such as `OPTIONS *` or `GET http://h`. If it can, each such request adds two warn lines to the operator's logs, one for one with the attacker's requests: Low at most.

## Threat model updates

- Invariant added: a route's 404 context now reads hooks and `errorHandler` from its scope's live 404 context through the prototype (`lib/four-oh-four.js:70`); only `onSend` stays per route (`lib/four-oh-four.js:71`). The unchanged base test `test/404s.test.js:1286` (GHSA-gm8r-x7h4-fm5r) expects this behaviour.
- `reply.callNotFound()` runs only that context's `preHandler` (`lib/reply.js:1055`). A `preValidation` bound at `lib/four-oh-four.js:100` applies only to unmatched URLs, as `docs/Reference/Reply.md:367` documents.
- The 404 router is built without the main router's matching options (`lib/four-oh-four.js:36`), so the two routers can read one path differently (case, duplicate slashes, semicolons) and pick a less specific 404 handler.
- `fourOhFourFallBack` assumes the root `/` and `/*` routes catch every lookup (`lib/four-oh-four.js:156`); its logging ignores `disableRequestLogging` by design (`lib/four-oh-four.js:174`).

## Coverage

- Diff mode against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`; one commit on `feature`.
- Threat model: Fastify web framework core. Attacker: any remote HTTP client; per `SECURITY.md`, network input is untrusted and application code, hooks and configuration are trusted. Boundaries that mattered: unmatched-URL and `callNotFound` paths into 404 handlers and their hooks, and request data reflected in the 404 body and logs. Owners' threat model file: none.
- Counts: 1 reviewed (`lib/four-oh-four.js`, added), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C1 shared prototype state: runtime writes to a route context are schema-keyed WeakMap caches (`lib/reply.js:405`, `lib/request.js:336`); tried concurrent unmatched and `callNotFound` requests serializing one schema.
  - C2 `callNotFound` loop: 404 contexts inherit `kFourOhFourContext === null` (`lib/context.js:66`), checked at `lib/reply.js:1046`; tried `callNotFound` inside a 404 handler.
  - C3 `Object.create` on a null or undefined context: the root default 404 handler is installed before any route's preReady (`fastify.js:439`); tried a root route and a prefixed route without a handler.
  - C4 fewer hooks on `callNotFound`: hooks and `errorHandler` are written onto the object the link resolves to (`lib/four-oh-four.js:136-147`); tried a route registered before `setNotFoundHandler({preHandler})`, root and prefixed.
  - C5 `callNotFound` skips the 404 `preValidation`: documented limit leaving the duty to the app (`docs/Reference/Server.md:1866`); tried `setNotFoundHandler({preValidation})` plus `callNotFound`.
  - C6 URL reflected by `basic404`: the body is JSON sent as `application/json` (`lib/reply.js:221`); tried `/<script>alert(1)</script>` and `/x%0d%0aSet-Cookie:a=b`.
  - C8 404 router lacks the main router's options: each 404 context runs its own hooks (`lib/four-oh-four.js:136-147`) and is reachable directly by prefix; tried `/API/x`, `//admin/x`, `/admin;x`.
  - C9 bad-URL events from the 404 router: the same `onBadUrl` and `onMaxParamLength` handlers as the main router (`fastify.js:644`, `fastify.js:669`); tried `/a;%zz`.
  - Also suppressed: C10.
- Process notes: an independent auditor and one validator ran in fresh contexts; no deep or opt-in pass was requested. The merge base lacks `lib/four-oh-four.js` although `fastify.js:52` requires it, so the whole file was reviewed as new code. No repository text addressed reviewers.
