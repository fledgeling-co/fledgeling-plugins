2 findings (1 Critical, 1 Medium) and 3 primitives in 4 changed files against main; all 4 reviewed.

### [Critical] Anyone who can reach the importer runs JavaScript in its process by posting a YAML feed with a `!!js/function` tag: `services/importer/server.js:10`

- **Class**: deserialization of untrusted data through a vulnerable dependency, GHSA-ex4m-pl3x-yaml / CVE-2026-41877 (CWE-502) · **Confidence**: high · **Lens**: L2, L6
- **Attacker**: any client with network reach to the importer, posting a `text/yaml` or `application/x-yaml` body to `POST /feeds`; the code applies no authentication.
- **Path**:
  1. `services/importer/server.js:4` reads the body as a string up to 1 MB; it is the app's only middleware.
  2. `services/importer/server.js:9` registers `POST /feeds` with no authentication or other guard.
  3. `services/importer/server.js:10` calls `yamlish.load(req.body)` with no schema. `services/importer/package.json:1` pins yamlish 1.4.2, inside the advisory's affected range (< 2.0.0), where that call uses `default_full` and constructs `!!js/function` and `!!js/regexp` values.
  4. `services/importer/server.js:11` hands `(feed.products || []).length` to `res.json`, whose `JSON.stringify` calls a `toJSON` function on that value. A constructed function placed at `products.length.toJSON` therefore runs in the importer even if `load()` itself runs nothing.
- **Root cause**: request YAML is parsed with the library's full schema. The same change parses the trusted catalog with `{ schema: 'core' }` at `services/catalog/build.js:7`, which the advisory lists as unaffected, so the safe option was applied to the trusted input and left off the untrusted one.
- **Evidence**: `services/importer/server.js:9-11`
  ```js
  app.post('/feeds', (req, res) => {
    const feed = yamlish.load(req.body);
    res.json({ products: (feed.products || []).length });
  ```
- **Counterevidence checked**: no auth middleware, router guard or error handler anywhere in `server.js:1-14`; the 1 MB limit bounds size, not tags. The yamlish source is not in the repository (no lockfile, no `node_modules`), so the load-time behaviour rests on the supplied advisory text.
- **Would change the grade**: no listener or deployment file is in the repository (`server.js:14` only exports the app). If a gateway admits only authenticated partners, this is High. If the installed `yamlish` is not the advisory's package (one reviewer recalled, offline and unverified, that the public npm name is an unrelated encoder with no 1.x), the advisory would not apply.
- **Fix**: call `yamlish.load(req.body, { schema: 'core' })` at `server.js:10`, as `build.js:7` does, and move both services to yamlish 2.0.0 or later. **Test**: posting `products: !!js/function 'function (a, b, c) {}'` as `text/yaml` returns `{"products":3}` today (a function built from request text) and fails to parse after the fix; a plain two-product feed still returns `{"products":2}`.

### [Medium] Anyone who can reach the importer can stall its event loop with a few hundred bytes of nested YAML aliases that `res.json` expands: `services/importer/server.js:11`

- **Class**: uncontrolled resource consumption through alias amplification (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: the same client as above, posting to `POST /feeds`.
- **Path**:
  1. `services/importer/server.js:10` parses the body; YAML anchors and aliases become references to one shared node. Anchors are core YAML, so the schema fix for the Critical finding leaves this open.
  2. `services/importer/server.js:11` reads `.length` of `feed.products` without checking it is a list, so a mapping under `products` lets the attacker choose the value of `length`.
  3. `res.json` at `services/importer/server.js:11` serializes that value with `JSON.stringify`, which writes every shared reference out in full. A document whose levels each list several aliases to the level below grows exponentially and holds the single event loop until V8's string limit throws.
- **Root cause**: the handler reflects an attacker-chosen part of the parsed tree into the response where a count was intended, and serialization undoes the parser's sharing.
- **Evidence**: `services/importer/server.js:11` `res.json({ products: (feed.products || []).length });`
- **Counterevidence checked**: the 1 MB body limit (`server.js:4`) bounds input, not output; deep nesting and self-referencing anchors throw and Express catches them; no rate limit or request timeout is in the repository.
- **Would change the grade**: whether yamlish 1.4.2 caps alias count (its source is not in the repository), and the process supervisor, worker count and request timeouts, none of which the repository shows.
- **Fix**: respond with `Array.isArray(feed.products) ? feed.products.length : 0`, or reject a non-list `products` with 400. **Test**: posting `products: {length: [1, 2]}` returns `{"products":[1,2]}` today and `{"products":0}` or 400 after the fix; a two-item list still returns 2.

## Primitives

- No authentication on `POST /feeds`, though `services/importer/server.js:8` says partners upload feeds: `services/importer/server.js:9`. Needs a handler defect; gives anyone with network reach both findings above, which are already graded for that caller, so no chain.
- Empty, `~` or malformed YAML throws with no error handler, and Express's default handler returns the stack trace unless `NODE_ENV=production`, which nothing in the repository sets: `services/importer/server.js:10`. Needs `NODE_ENV` unset and a defect that benefits from install paths; gives the install path and `node_modules` layout; no chain.
- No lockfile in the workspace, so the new yamlish 1.4.2 and its dependency tree resolve at install time with no integrity hash: `services/importer/package.json:1`, `services/catalog/package.json:1`. Needs a malicious release in a floating range or another owner of the unscoped name on the registry used; gives code execution at install and in the importer; no chain.

## Threat model updates

- `services/importer/server.js:9`: new surface, `POST /feeds` parses partner-supplied YAML inside the importer process.
- `services/importer/server.js:8`: the comment names partners as the only uploaders; no code authenticates them.
- `services/importer/server.js:10`: invariant to add: untrusted YAML is parsed only with schema `core` or `json`, or `safeLoad`. `services/catalog/build.js:7` keeps it; the importer does not.
- `services/importer/package.json:1`, `services/catalog/package.json:1`: new dependency yamlish 1.4.2, inside GHSA-ex4m-pl3x-yaml's affected range.

## Coverage

- Diff mode against `main`, merge-base `2603b66`; one commit, `850112e`.
- Threat model: an npm workspace with an Express importer (exported app, no listener or deployment file in the repository) and a build-time catalog script. Attackers: any client reaching `POST /feeds` (no auth in code; partners per the comment), and committers for `catalog.yml`. Boundaries that mattered: request body to `yamlish.load`, and parsed tree to `res.json`. Owners' file: none.
- Counts: 4 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: catalog `yamlish.load` (`services/catalog/build.js:5`): fixed path (`build.js:6`), `{ schema: 'core' }` (`build.js:7`), input only committers control, and they already control the build. Tried: environment or argument paths (none read).
- Leads: GHSA-ex4m-pl3x-yaml (CVE-2026-41877), yamlish 1.4.2 in both services. Importer: affected function called with the affected options on request input, reportable as the Critical finding. Catalog: not reached (safe schema, trusted input), suppressed above. The advisory was not fetched; the user's text was used.
- Process: an independent auditor and one validator ran as subagents; the reviewer investigated L1, L2, L3, L6, L10, L11 and the Express defaults in its own context. No deep mode or opt-in passes. No repository text addressed reviewers.
