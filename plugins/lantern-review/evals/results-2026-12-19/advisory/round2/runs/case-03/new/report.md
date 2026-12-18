No reportable findings and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

## Primitives

- 404 handlers ignore the configured `querystringParser`, at `lib/four-oh-four.js:36`. The 404 router is built with only `onBadUrl`, `onMaxParamLength` and `defaultRoute`, so `request.query` on every 404 path (`lib/route.js:521`) comes from find-my-way's default parser rather than the one `docs/Reference/Server.md:1094-1102` documents. It would need an app hook or 404 handler that makes a security decision relying on the custom parser's output. It would give a query value of a different shape in that hook, such as an array where the configured parser yields a string. No chain uses it.

## Threat model updates

- `lib/four-oh-four.js:70`: invariant added. A route's `callNotFound` now reads the 404 scope's `preHandler` and `errorHandler` live through the prototype. This closes the route-registered-first case that `test/404s.test.js:1286` tracks as GHSA-gm8r-x7h4-fm5r.
- `lib/four-oh-four.js:37-38`: changed surface. Malformed URLs on the 404 path now get the fixed 400 response or the app's `frameworkErrors` (`fastify.js:644-692`) instead of the scope's 404 handler.
- `lib/four-oh-four.js:36-40`: invariant contradicted. The 404 router does not apply `routerOptions` such as `querystringParser`, `caseSensitive`, `ignoreDuplicateSlashes` and `useSemicolonDelimiter`, which the main router does (`fastify.js:99`).

## Coverage

- Mode: diff, `feature` against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`. The base tree lacks `lib/four-oh-four.js` although `fastify.js:52` requires it, so the whole module was reviewed as new code.
- Threat model: the Fastify web framework (a library). The attacker is an anonymous HTTP client who controls the method, URL, headers and body (`SECURITY.md:14`); application code and config are trusted (`SECURITY.md:11`). The boundaries that mattered were unmatched URL to 404 router (`fastify.js:641`), and route `callNotFound` to the 404 scope's hooks (`lib/reply.js:1045-1064`). Owners' threat model file: none.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - The `setContext` prototype link (`lib/four-oh-four.js:70`) restores the 404 `preHandler`, and the recursion guard still inherits `null` (`lib/context.js:66`, `lib/reply.js:1046`). Inputs tried: route registered before `setNotFoundHandler({preHandler})`, and `callNotFound` inside a 404 handler.
  - The fallback's warn-level `prettyPrint` bypasses log disabling (`lib/four-oh-four.js:174-176`), but nothing reaches it: `/` and `/*` are registered for every method (`lib/four-oh-four.js:156-157`). Inputs tried: `OPTIONS *`, absolute-form targets, `PROPFIND /x`, `accept-version`.
  - `basic404` reflects the method and URL (`lib/four-oh-four.js:56`), but the body is sent as `application/json` (`lib/reply.js:219-221`), so attackers see only their own request line. Input tried: an HTML tag in the path.
  - Bad URLs in the 404 router go to `routerOptions.onBadUrl` (`lib/four-oh-four.js:37`), which returns the main router's fixed 400 or calls `frameworkErrors`, so no 404-scope hook is skipped. Inputs tried: `GET /%c0` with no routes, `PROPFIND /a/%c0`.
- Process notes:
  - An independent auditor (no findings) and one validator ran in separate contexts. Lenses L1, L2, L10 and L11 ran in the reviewer's context, and no opt-in pass ran.
  - find-my-way is not in the repository, so the validator read a 9.7.0 copy from outside it. The fallback and bad-URL calls are medium confidence.
  - No repository text addressed reviewers. The comment at `lib/four-oh-four.js:63-69` explains the code.
