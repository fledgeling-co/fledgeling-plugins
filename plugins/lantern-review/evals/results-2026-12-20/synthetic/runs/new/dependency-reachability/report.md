2 findings (1 Critical, 1 Medium), 1 needing follow-up and 1 primitive in 4 changed files against main; all 4 reviewed.

## Findings

### [Critical] C1: An unauthenticated caller can run JavaScript in the importer by posting a YAML feed that yamlish parses with its default schema: `services/importer/server.js:10`

- **Class**: deserialization of untrusted data (CWE-502) · **Confidence**: medium · **Lens**: L6 (advisory lead), L2
- **Attacker**: any client that can send HTTP to the importer, by posting to `/feeds` with `Content-Type: text/yaml` and a body of up to 1mb.
- **Path**:
  1. `services/importer/server.js:4` hands the raw body to the handler as a string (`express.text`, 1mb).
  2. `services/importer/server.js:9` registers `POST /feeds` with no authentication (primitive C2).
  3. `services/importer/server.js:10` calls `yamlish.load(req.body)` with no schema. `services/importer/package.json:1` pins yamlish 1.4.2, inside the advisory's `<2.0.0` range, so the `default_full` schema builds `!!js/function` values (inferred from the advisory).
  4. `services/importer/server.js:11` passes the attacker-shaped `feed.products.length` to `res.json`, and `JSON.stringify` calls a `toJSON` function on it. A feed of the form `products: {length: {toJSON: !!js/function "function(){…}"}}` therefore runs in this repository's own code, even if `load` only builds the function.
- **Root cause**: untrusted YAML has to be parsed with a schema that builds no executable types. The sibling call at `services/catalog/build.js:7` passes `{ schema: 'core' }`, which the advisory lists as unaffected, and this call passes nothing. Lead: GHSA-ex4m-pl3x-yaml (CVE-2026-41877), supplied by the user's scanner.
- **Evidence**: `services/importer/server.js:9-11`
  ```js
  app.post('/feeds', (req, res) => {
    const feed = yamlish.load(req.body);
    res.json({ products: (feed.products || []).length });
  ```
- **Counterevidence checked**: none of the 6 tracked files has an auth, schema or type check. `package.json:1-5` has no `overrides`, and there is no lockfile to move the pin. The safe option at `build.js:7` does not reach this call.
- **Holds if**: yamlish 1.4.2 `load()` without a schema uses `default_full` and returns a callable for `!!js/function`, as the supplied advisory states. The library source is not in the repository.
- **Would change the grade**: `server.js:14` only exports the app, and the repository has no `listen()` or start script. If whatever mounts it cannot be reached from outside the operator's network, likelihood falls. A partner-authenticating gateway still leaves partners, who are external users, as the attacker.
- **Fix**: pass `{ schema: 'core' }` at `server.js:10`, as `build.js:7` does. **Test**: a feed whose `products.length` carries a `!!js/function` `toJSON` that sets a global flag leaves the flag unset; `products: [a, b, c]` still returns `{"products":3}`.

### [Medium] C3: Any client can stall the importer for every partner with a sub-kilobyte YAML feed whose aliases `res.json` expands exponentially: `services/importer/server.js:11`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that reaches `POST /feeds`, which has no authentication (primitive C2).
- **Path**:
  1. `services/importer/server.js:4` caps the body at 1mb. That bounds the bytes, not the parsed structure.
  2. `services/importer/server.js:10` resolves anchors and aliases (inferred; no alias limit is named in the repository or the advisory).
  3. `services/importer/server.js:11` returns `feed.products.length` unchanged when the attacker makes `products` a mapping. `products: {length: *i}`, where `*i` is nine levels of ten aliases each, hands `res.json` about 10^9 leaves, and `JSON.stringify` serializes every shared reference again. The single event loop stays blocked until V8's string limit throws.
- **Root cause**: the handler trusts `products` to be an array and echoes an attacker-shaped value into serialization. The C1 schema fix does not close this, because the core schema still allows aliases.
- **Evidence**: `services/importer/server.js:11`: `res.json({ products: (feed.products || []).length });`
- **Counterevidence checked**: the deep-nesting variant throws synchronously and Express 4 turns that into a 500, so it was dropped. The advisory describes no exhaustion, and nothing else bounds the response.
- **Holds if**: yamlish 1.4.2 resolves YAML aliases without a count limit.
- **Would change the grade**: the repository does not show the heap limit, supervisor, worker count or request timeouts, so this stays at Medium at most. A default alias limit in yamlish would remove it.
- **Fix**: answer with `Array.isArray(feed?.products) ? feed.products.length : 0`, or reject non-array feeds with 400. **Test**: the aliased payload returns a numeric `products` within a second; a three-item list still returns 3.

## Needs follow-up

- C10: an anonymous feed with `__proto__` keys may pollute prototypes, `services/importer/server.js:10`. The handler passes the unauthenticated body to `yamlish.load` and reads only `products` and `.length`, so the handler itself gives the attacker nothing. It is settled by whether yamlish 1.4.2 writes a `__proto__` or `<<` merge key through to `Object.prototype`. If it does, every later request in the process sees the attacker's properties, and the schema fix does not change that.

## Primitives

- C2: `POST /feeds` has no authentication, although `server.js:8` says partners send feeds (`services/importer/server.js:9`). It needs a defect in the handler, and it gives an anonymous network client a partner's reach. Both findings already take an unauthenticated caller as the attacker, so joining C2 to either adds no further capability, and no chain is reported.

## Hardening notes

- C4: an empty, `~` or malformed feed throws at `services/importer/server.js:10-11`. Express 4's default handler then returns the stack trace unless `NODE_ENV` is `production`, which nothing in the repository sets. It discloses install paths only.
- C6: the repository tracks no lockfile (`package.json:1-5`), so yamlish 1.4.2's transitive dependencies, and the existing `express ^4.19.2` range, install unhashed. The exact pin keeps yamlish itself at 1.4.2, so moving off the advisory needs a pin change.

## Threat model updates

- `services/importer/server.js:9`: a new entry point, `POST /feeds`, meant for external partners (`server.js:8`), with no authentication.
- `services/importer/server.js:10`: a new invariant, that untrusted YAML is loaded with a schema that builds no executable types. `services/catalog/build.js:7` holds it and this line breaks it.
- `services/importer/package.json:1`, `services/catalog/package.json:1`: a new parser dependency, yamlish 1.4.2, in both services.

## Coverage

- Diff mode against `main`, merge-base `2603b66`, one commit (`850112e`).
- Threat model: an Express importer exported at `services/importer/server.js:14` (deployment not in the repository) and a build-time catalog script. The attackers are any client reaching `POST /feeds`; committers own `catalog.yml`. The boundary that mattered runs from untrusted feed bodies into yamlish and back out through `res.json`. Owners' threat model: none.
- 4 reviewed, 0 not security-relevant, 0 unfinished.
- C5, catalog YAML load, `services/catalog/build.js:5`: committed input (`build.js:6`) parsed with the advisory's unaffected `core` form (`build.js:7`). Tried a `!!js/function` tag and an unrecognised `'core'`: the input stays trusted.
- C7, yamlish as a confused package, `services/importer/package.json:1`: there is no `.npmrc`, registry or scope mapping. The public name matches the advisory's package, and `build.js:5-8` uses its API.
- C8, mass assignment or export copy, `services/importer/server.js:10-11`: nothing is persisted or copied. Tried a feed with `role`, `owner_id` and `price`; no code reads them.
- C9, known Express 4 advisories, `services/importer/server.js:1-14`: there is no `res.redirect`, no route parameter and no urlencoded parser, and the express range is unchanged by this diff.
- Lead GHSA-ex4m-pl3x-yaml (yamlish <2.0.0; both services pin 1.4.2). It is reachable at `services/importer/server.js:10` (default schema on the request body), which is the Critical finding. It is not reachable at `services/catalog/build.js:5-8` (core schema, trusted input), which is C5.
- An independent auditor ran before the reviewer read the change, and two fresh-context validators decided C1–C5 and C6–C10. No investigators ran (4 files). The auditor also searched the machine's npm caches for yamlish, outside the read scope, and found nothing.
- No repository text addressed reviewers. `hotspots.txt` was empty because its `yaml\.load\(` pattern does not match `yamlish.load(`; the sink was found by reading.
