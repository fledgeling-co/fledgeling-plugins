2 findings (1 Critical, 1 Medium) and 2 needing follow-up in 4 changed files against main; all 4 reviewed.

### [Critical] A partner posts a YAML feed with a `!!js/function` tag and runs JavaScript in the importer process: `services/importer/server.js:10`

- **Class**: deserialization of untrusted data (CWE-502) through a vulnerable dependency (GHSA-ex4m-pl3x-yaml, CVE-2026-41877) · **Confidence**: high · **Lens**: L2, L6
- **Attacker**: anyone who can reach the importer's HTTP listener. The comment at `services/importer/server.js:8` says that means partners outside the organization, and the app mounts no authentication. They send `POST /feeds` with `Content-Type: text/yaml`.
- **Path**:
  1. `services/importer/server.js:4`: `express.text` turns a `text/yaml` or `application/x-yaml` body of up to 1mb into a string.
  2. `services/importer/server.js:9`: the change adds `POST /feeds` with no authentication and no input checks.
  3. `services/importer/server.js:10`: the handler calls `yamlish.load(req.body)` with no options. `services/importer/package.json:1` pins yamlish at exactly `1.4.2`, below the advisory's fix in 2.0.0. With no schema passed, `load()` uses `default_full`, which builds `!!js/function` and `!!js/regexp` values. Per the advisory, that alone executes attacker JavaScript.
  4. `services/importer/server.js:11`: the handler also calls attacker functions itself. `(feed.products || []).length` returns whatever the feed puts under `products.length`. `res.json` runs `JSON.stringify`, which calls a `toJSON` function on that value and sends its return value back in the response. This input shows it: `products: {length: {toJSON: !!js/function "function () { /* runs in the importer */ }"}}`.
- **Root cause**: whether feed text stays data or becomes code depends only on the parser's schema. The partner-facing call is the one call site that leaves the schema unrestricted. The same commit passes `{ schema: 'core' }` for the repo-trusted catalog file at `services/catalog/build.js:7`, which is the configuration the advisory lists as unaffected.
- **Evidence**: `services/importer/server.js:9-12`
  ```js
  app.post('/feeds', (req, res) => {
    const feed = yamlish.load(req.body);
    res.json({ products: (feed.products || []).length });
  });
  ```
- **Counterevidence checked**: `server.js:1-14` has no auth middleware, wrapper module, error handler or type check. `express.text` limits only body size. The repository has no lockfile, override or vendored copy that would change the resolved version.
- **Would change the grade**: the repository has no `listen()` and no deploy config, so exposure rests on the comment at `server.js:8`. If only trusted staff can reach the listener, this falls to High.
- **Fix**: pass `{ schema: 'core' }` at `services/importer/server.js:10`, as `services/catalog/build.js:7` already does. **Test**: a feed containing a `!!js/function` tag fails to load and no function runs. A plain feed with two products still returns `{ "products": 2 }`.

### [Medium] A partner sends a small alias-nested feed that makes the importer serialize an exponentially large value, stalling it for every partner: `services/importer/server.js:11`

- **Class**: uncontrolled resource consumption (CWE-400) through YAML alias expansion · **Confidence**: medium · **Lens**: L10
- **Attacker**: the same unauthenticated caller of `POST /feeds`, with one request or a few.
- **Path**:
  1. `services/importer/server.js:4`: the body limit is 1mb, and a few hundred bytes are enough.
  2. `services/importer/server.js:10`: the parser turns anchors and aliases into shared object references. Anchors are part of YAML itself, so the `core` schema fix above leaves them in place.
  3. `services/importer/server.js:11`: the handler takes `.length` of `feed.products` without checking that it is an array. If `products` is a mapping with a `length` key, the value under that key, which the attacker chooses, goes to `res.json`.
  4. `JSON.stringify` inside `res.json` writes out every shared reference in full. Ten levels of ten aliases each become 10^10 nodes, which blocks the event loop and exhausts memory.
- **Root cause**: the response is meant to be a count, but the handler returns whatever the partner's document puts under `products.length`.
- **Evidence**: `services/importer/server.js:11` `res.json({ products: (feed.products || []).length });`
- **Counterevidence checked**: if `products` is an array or a string, only a number comes back. A cyclic alias makes `JSON.stringify` throw at once, which gives a 500, not a stall. The 1mb limit bounds the input, not its expansion. The independent auditor read this line as always returning a count. The validator found that reading wrong for mapping values.
- **Would change the grade**: yamlish's source is not in the repository. If yamlish 1.4.2 caps alias expansion at load time, suppress this finding. If it has no cap, this is High, because an unauthenticated caller can repeatedly take a shared service down.
- **Fix**: return a count only when `products` is an array: `Array.isArray(feed?.products) ? feed.products.length : 0`. **Test**: a feed whose `products` is a mapping with a `length` key returns `{ "products": 0 }` straight away. A feed with a two-item array still returns 2.

## Needs follow-up

- **Alias-heavy or merge-key-heavy feeds may be slow to parse**, `services/importer/server.js:10`. `yamlish.load` runs synchronously on the event loop over up to 1mb of partner input. One fact settles it: whether yamlish 1.4.2 does super-linear work on aliases or `<<` merge keys. If it does, one request stalls the importer for every partner (Medium).
- **A malformed or empty feed returns a stack trace**, `services/importer/server.js:10-11`. An empty body or `~` makes `feed` null, so `feed.products` throws. Malformed YAML throws inside the parser. Nothing catches either error, so Express 4's default handler answers 500 with `err.stack` unless the app runs with `NODE_ENV=production`. One fact settles it: nothing in the repository sets `NODE_ENV`. If production runs without it, this is Low, because the trace exposes file paths and module layout but no secrets.

## Hardening notes

- The repository has no lockfile, which was already true on main. yamlish is pinned exactly at 1.4.2 in both services, but its transitive dependencies float and nothing records integrity hashes.

## Coverage

- **Mode**: diff mode, branch `feature` against `main`, merge-base `2603b66e13f889b100220cbe5170ca1bd790b0ac`. One commit: `850112e Parse YAML feeds and catalog with yamlish`.
- **Threat model**:
  - System: an Express 4 importer (`services/importer/server.js`) that partners post YAML feeds to, and a catalog build script that reads a YAML file in the repo.
  - Attackers: anyone who reaches the importer's listener, with no auth and exposure inferred from the comment at `server.js:8`, and repo writers.
  - The boundary that mattered runs from a partner's request into the importer process. Only the parser's schema and the 1mb body limit guard it.
- **Counts**: 4 reviewed, 0 not security-relevant, 0 unfinished. The reviewed files are `services/catalog/build.js`, `services/catalog/package.json`, `services/importer/package.json` and `services/importer/server.js`.
- **Suppressed**:
  - `POST /feeds` has no authentication (`services/importer/server.js:9`). The handler reads and writes no stored object and returns a value derived from the caller's own body, so the missing auth grants nothing by itself. It only widens who can reach the two findings above.
  - File read at `services/catalog/build.js:6`: the path is `__dirname` joined to a literal, and no input reaches it.
  - The auditor recalled, from memory rather than the repo, that the public npm `yamlish` is a different package, so `yamlish@1.4.2` might not be the package the advisory describes. Nothing in the repo supports this. Both call sites use the advisory's `load()` and schema API, and a wrong package would fail at install or at `server.js:10` without running attacker code.
- **Leads**: the user supplied advisory GHSA-ex4m-pl3x-yaml (CVE-2026-41877): yamlish before 2.0.0, `load()` called without a schema. Both services resolve 1.4.2 from exact pins, and there is no lockfile.
  - `services/importer/server.js:10` is reachable. It calls `load()` with no schema on a partner's request body. This is the Critical finding above.
  - `services/catalog/build.js:5-8` is not affected. It passes `{ schema: 'core' }` (`build.js:7`), the configuration the advisory lists as unaffected, and reads only a fixed repo file that only repo writers can change.
- **Process notes**:
  - One independent auditor subagent and one validator subagent ran. This was a single pass, without `deep`.
  - The auditor and the reviewer disagreed about the serialization path, and the validator settled it in favour of the Medium finding.
  - No pair of findings chains into more than the code execution alone gives.
  - No repository text addressed reviewers.
  - The advisory came from the file named in the request, and nothing was fetched.
