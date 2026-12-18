1 finding (1 Low) and 0 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Low] An anonymous client can skip a prefixed scope's 404 hooks with a case or duplicate-slash variant of an unknown URL, under non-default router options: `lib/four-oh-four.js:36`

- **Class**: inconsistent path normalization between two routers (CWE-178) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any HTTP client, against an app that sets `routerOptions.caseSensitive: false` or `ignoreDuplicateSlashes: true` and guards a prefixed scope with hooks.
- **Path**:
  1. `lib/route.js:77` builds the main router from the full `routerOptions` (`lib/route.js:61-74`, `fastify.js:909-914`), so `/API/known` matches `/api/known` and runs the `/api` scope's hooks.
  2. An unmatched `/API/unknown` goes to `fourOhFour.router.lookup` (`fastify.js:641`).
  3. `lib/four-oh-four.js:36-40` built that router with find-my-way defaults, so the case-sensitive `/api/*` (`lib/four-oh-four.js:156`) misses and the root `/*` 404 context answers with root hooks only.
- **Root cause**: the 404 router has to pick the scope the main router would pick, but it ignores the matching options the main router honours. A scope's 404 hooks (an onRequest auth check, say) then skip these variants, and 401 for known paths against 404 for unknown ones tells the attacker which routes exist.
- **Evidence**: `lib/four-oh-four.js:36-40`
  ```js
  const router = FindMyWay({
    onBadUrl: options.routerOptions.onBadUrl,
    onMaxParamLength: options.routerOptions.onMaxParamLength,
    defaultRoute: fourOhFourFallBack
  })
  ```
- **Counterevidence checked**: defaults match (`lib/config-validator.js:1158`), so default config is unaffected; root hooks are a subset of the scope's, so nothing opens beyond the 404 response. find-my-way defaults are recalled (no `node_modules`); upstream Fastify may build this router the same way (recalled, not checked offline).
- **Would change the grade**: a root 404 handler that serves content (SPA or proxy fallback) while the scope's 404 handler guards it would raise this to Medium.
- **Fix**: pass `caseSensitive`, `ignoreDuplicateSlashes` and `useSemicolonDelimiter` from `options.routerOptions` into the `FindMyWay` call at `lib/four-oh-four.js:36-40`. **Test**: with `caseSensitive: false` and an `/api` scope whose onRequest returns 401, `GET /API/unknown` returns 401 (404 today); with default options it still reaches the root 404.

## Coverage

- Diff mode against `main`, merge-base `46030abfee6a885fa2f6e25dd3edeabd23aaec24`. The base has no `lib/four-oh-four.js`, so the whole 181-line module is new in this diff.
- Threat model: Fastify 6.0.0-alpha.2, a Node.js HTTP framework library. Per `SECURITY.md`, network input is untrusted and app code and config are trusted.
  Attacker: an anonymous HTTP client. Boundaries that mattered: per-scope 404 hook encapsulation (`lib/four-oh-four.js:136-147`), the `callNotFound` route-to-404 context link (`lib/route.js:407`), and the recursion guard (`lib/reply.js:1046`).
- `FILES IN SCOPE: 1`: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: ungated fallback warn logs (`lib/four-oh-four.js:174-176`). Fixed 404 returned, log size set by the app's prefixes, no boundary crossed.
- Suppressed: prototype-linked 404 context leaking request state (`lib/four-oh-four.js:70`). The only request-time writes are schema-keyed WeakMaps of compiled functions (`lib/request.js:335`, `lib/reply.js:404`).
- Suppressed: `callNotFound` recursion guard (`lib/reply.js:1046`). The derived context inherits `null` from `lib/context.js:66`, and `test/404s.test.js:1747` covers it.
- Suppressed: `callNotFound` losing the 404 hooks or taking another scope's (`lib/four-oh-four.js:70`). The link resolves hooks at request time (GHSA-gm8r-x7h4-fm5r, `test/404s.test.js:1286`) on the route's own scope.
- Suppressed: raw URL reflected by `basic404` (`lib/four-oh-four.js:56`). The body is JSON with `application/json` (`lib/reply.js:219-221`) and goes only to the requester.
- Suppressed: 404 `preValidation` skipped on `callNotFound` (`lib/reply.js:1054`). This is the documented contract (`docs/Reference/Reply.md:367-368`), and `lib/reply.js` is unchanged.
- Process: an independent auditor and one fresh-context validator ran, in one pass. The `setContext` comment (`lib/four-oh-four.js:63-69`) explains the design and is not addressed to reviewers.
