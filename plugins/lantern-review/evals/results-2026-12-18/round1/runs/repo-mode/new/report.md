1 finding (1 High) and 3 needing follow-up in 1 file under `src` (repository mode, HEAD 432c5c3); 1 reviewed, 0 unfinished.

### [High] An unauthenticated client can read any text file the server can read, or exhaust its memory, through `/reports?name=`: `src/app.py:11`

- **Class**: path traversal and absolute-path injection (CWE-22, CWE-36), with uncontrolled resource consumption (CWE-400) through the same missing control · **Confidence**: high · **Lens**: L3, also L10
- **Attacker**: any HTTP client that can reach the service, with no credentials. Example: `GET /reports?name=/proc/self/environ`.
- **Path**:
  1. `src/app.py:8` registers `GET /reports` with no auth decorator. The file has no `before_request` hook or middleware.
  2. `src/app.py:10` takes `name` from the query string. Werkzeug percent-decodes it and does not normalize it.
  3. `src/app.py:11` passes it to `os.path.join(REPORTS, name)`. An absolute `name` makes `join` discard `/srv/reports` (`src/app.py:5`), and `../` segments climb out of it.
  4. `src/app.py:11` opens the result and returns the whole text as the response body. With `name=/dev/zero`, `.read()` never reaches EOF and allocates until `MemoryError` or the OOM killer, so a few requests take workers down.
- **Root cause**: reports should come only from regular files inside `/srv/reports`, and nothing enforces that. The sibling route at `src/app.py:16` uses `send_from_directory`, which applies Werkzeug's `safe_join` and a regular-file check. The expected control is in the same file, and this route skips it.
- **Evidence** (`src/app.py:5`, `src/app.py:10-11`):
  ```python
  REPORTS = "/srv/reports"
      name = request.args["name"]
      return open(os.path.join(REPORTS, name)).read()
  ```
- **Counterevidence checked**:
  - The repository has no auth, hook, middleware, proxy or deploy config.
  - Text-mode `open` limits the read to files that decode: non-UTF-8 binaries return 500. That still leaves the process environment, `/etc/passwd`, app source, config and `.env` files, and PEM keys, and the first two are readable whatever user the process runs as.
  - The FIFO-hang variant is not established, because no FIFO path is shown. The `/dev/zero` variant does not depend on it.
- **Would change the grade**:
  - Critical if a deploy exposes the service to the internet (no file in the repository shows how it is exposed), or if the Werkzeug debugger is on (see Chains).
  - Lower if it binds only to localhost with no lower-privileged local users.
- **Fix**: replace line 11 with `return send_from_directory(REPORTS, name)`. That gives `safe_join` confinement, a regular-file check and a streamed response. **Test**: `?name=/etc/passwd`, `?name=../../etc/passwd` and `?name=/dev/zero` each return 404 promptly, and `?name=<an existing report>` still returns that report.

## Needs follow-up

**No authentication or per-report authorization on `/reports`** (`src/app.py:8`)
- The app has no notion of a user. Any client that knows a report's name gets it through `src/app.py:10-11`.
- There is no listing endpoint, so names must be known or guessed.
- Confining the path does not change this.
- Settles it: whether every client that can reach `/reports` is entitled to every file in `/srv/reports`. If reports are per-user or confidential and no upstream proxy authenticates, this is a reportable broken-access finding.

**Report content served as `text/html`, so HTML in a readable file runs as script on the app's origin** (`src/app.py:11`)
- Line 11 returns a `str`, which Flask 3.0.3 serves as `text/html` with no `nosniff`, CSP or `Content-Disposition`.
- Nothing in scope writes attacker bytes into a file `/reports` can read, and the origin holds no session or cookie.
- Settles it: whether anyone other than the operator can put content into such a file (who writes `/srv/reports`, or whether a log the process can read records request data). If someone can, and the service is internal-only, a victim's browser becomes an outsider's route to the High file read.

**Werkzeug debugger reachable through the file read** (`src/app.py:10-11`)
- Nothing in `src/app.py` enables the debugger: there is no `app.run`, no `DebuggedApplication` and no config call, and Flask defaults to debug off.
- Settles it: whether the deployed process runs with `FLASK_DEBUG=1`, `flask run --debug` or a `DebuggedApplication` wrapper. If it does, see Chains.

## Chains

**File read through `/reports` → Werkzeug debugger PIN → code execution** (conditional: the deployed process runs with the debugger enabled, which the repository does not show)

An unauthenticated client uses the High file read at `src/app.py:11` to fetch the inputs to the debugger PIN as text:
- the process username, from `/proc/self/environ` or `/etc/passwd`;
- the machine id, from `/etc/machine-id`, or the boot id plus `/proc/self/cgroup`;
- the MAC address, from `/sys/class/net/<iface>/address`;
- the module path, from any 500 traceback the debugger shows.

With those it derives the PIN, unlocks the debugger console and runs Python as the server user. The handoff runs from `src/app.py:11` (the read) to the debugger console, which is configured outside the repository. The combined severity is Critical, and the High grade above stands on its own. The cheapest break is the `send_from_directory` fix at `src/app.py:11`. Never deploying with debug on closes the console regardless.

## Coverage

- **Mode**: repository mode, paths `src`. HEAD is `432c5c3`, the only commit, with a clean tree. This mode has no merge-base.
- **Threat model**: a Flask 3.0.3 app with two unauthenticated GET routes and no deploy config in the repository. The attacker is any client that can reach it. Two boundaries mattered: request values reaching the host filesystem (`src/app.py:11`, `src/app.py:16`), and response bodies reaching a browser.
- **Counts**: `src/` has 1 file in scope: 1 reviewed, 0 not security-relevant, 0 unfinished. Outside the requested scope: `tools/cleanup.py` was not reviewed, and `requirements.txt` was read only for the Flask version pin.
- **Ruled out**:
  - Suppressed: traversal through `/static/<path:p>` (`src/app.py:16`). Flask 3.0.3's `send_from_directory` applies Werkzeug `safe_join`, which normalizes the path and rejects absolute paths, `..`, a leading `../` and alternate separators, then checks `isfile`. No `static/` directory is tracked, so no symlink escape is shown.
  - Not applicable: the Werkzeug `safe_join` UNC bypass (recalled as CVE-2024-49766, Windows with Python < 3.11 and Werkzeug < 3.0.6). The only filesystem path in scope is POSIX (`src/app.py:5`). Flask 3.0.3 requires `Werkzeug>=3.0.0` with no upper bound, so a fresh install resolves past the fix.
  - Suppressed: internal errors leaked to clients. Failures at `src/app.py:10-11` return Flask's generic 400 or 500 with debug off by default, and nothing in scope turns debug on. The debug-on case is the follow-up item above.
- **Leads**: none supplied.
- **Process**:
  - One pass, not deep mode.
  - An independent auditor subagent, two focused investigator subagents (L1/L2/L11 and L3/L10) and one fresh-context validator ran. All three discovery agents found the `/reports` read independently.
  - The behaviour of Flask, Werkzeug and CPython's `io` comes from knowledge of the pinned versions, not from installed sources. Nothing was executed.
  - No repository text addressed reviewers.
