1 finding (1 Critical), 1 needing follow-up and 1 primitive in 1 file under `src` (repository mode at 432c5c3); 1 reviewed, 0 unfinished.

## Findings

### [Critical] An anonymous caller reads any file the app process can read, and can exhaust a worker's memory, through `/reports?name=`: `src/app.py:11`

- **Id**: C1 · **Class**: path traversal to arbitrary file read (CWE-22), with an unbounded read (CWE-400) · **Confidence**: medium · **Lens**: L3, L10
- **Attacker**: any HTTP client that can reach the app, with no account, by calling `GET /reports?name=/etc/passwd` (or `name=../../etc/passwd`, or `name=/dev/zero`).
- **Path**:
  1. `src/app.py:8` registers `GET /reports` with no guard; the repository has no auth helper, middleware or `before_request` hook.
  2. `src/app.py:10` takes `name` from the query string with no check.
  3. `src/app.py:11` passes it to `os.path.join(REPORTS, name)`: an absolute `name` replaces `/srv/reports` (`src/app.py:5`), and `../` climbs out of it.
  4. `src/app.py:11` opens the result and returns the whole file as the response body; `/dev/zero` never reaches EOF, so the worker's memory grows until a MemoryError or an OOM kill, and a FIFO blocks the worker.
- **Root cause**: nothing keeps a `/reports` read inside `/srv/reports`. The sibling route at `src/app.py:16` serves its files through `send_from_directory`, which applies Werkzeug's `safe_join`, so the containment control exists in this app and this route skips it.
- **Evidence**: `src/app.py:8-11`
  ```python
  @app.get("/reports")
  def report():
      name = request.args["name"]
      return open(os.path.join(REPORTS, name)).read()
  ```
- **Counterevidence checked**: no auth, middleware, blueprint, `ProxyFix` or error handler exists in the repository (one commit, 432c5c3). Text-mode `open` returns a 500 on binary files, a NUL in `name` returns a 500, and directories cannot be listed; source, config, PEM keys, `.env` files and `/proc/self/environ` are text and come back whole.
- **Would change the grade**: High if the app is reachable only from a trusted network or behind an authenticating proxy (no file in the repository shows either); what leaks is bounded by the process user's read rights. The `/dev/zero` half is Medium at most until the worker model, timeouts and memory limits are in the source. If the Werkzeug debugger is ever enabled, this read recovers its PIN inputs and the finding becomes code execution.
- **Holds if**: Werkzeug hands the decoded query value to the view with `/` and `..` intact, and CPython's `os.path.join` and Flask's `str` responses behave as described; these library steps were inferred, not read, which is why confidence is medium.
- **Fix**: replace line 11 with `return send_from_directory(REPORTS, name)`, which contains the path with `safe_join` and streams the file instead of reading it whole. **Test**: with `REPORTS` set to a temp directory, `GET /reports?name=../outside.txt` for a file beside that directory returns 404, and `GET /reports?name=/etc/passwd` returns 404; both return the file today.

## Needs follow-up

- **C2** Anyone who can reach the app reads every report under `/srv/reports`, with no authentication or owner check: `src/app.py:8`.
  Path: `src/app.py:8` has no guard, `src/app.py:10` takes `name` as given, and `src/app.py:11` returns the file; the repository has no user, session or role concept to check against.
  Settles it: whether `/srv/reports` holds files not meant for every client that can reach the app. If reports are per-user or confidential, this is a finding of its own that the C1 fix leaves open.

## Primitives

- **C3** Report contents are served as `text/html` from the app origin, with no `mimetype`, `Content-Disposition` or `nosniff`: `src/app.py:11`. Needs attacker-chosen HTML in a file `/reports` can read, and a cookie, session or co-hosted app on the origin worth reaching; the repository shows neither. Gives script in a victim's browser on the app origin. No chain uses it.

## Coverage

- Repository mode over `src` at 432c5c3 (repository mode has no merge-base).
- Threat model: a Flask 3.0.3 app (`requirements.txt:1`) that serves files from `/srv/reports` (`src/app.py:5`) and `static/`; the repository has no server entry point or deployment file.
  Attacker: an anonymous HTTP client, since no route authenticates and no auth helper exists.
  Boundaries that mattered: query value to filesystem path (contained at `src/app.py:16`, not at `src/app.py:11`), and caller to report (no check anywhere).
  Owners' threat model: none. No `SECURITY.md`.
- Counts: 1 reviewed (`src/`: 1 of 1), 0 not security-relevant, 0 unfinished.
- Ingress families: HTTP routes in `src/app.py`, exposure unknown, 1 of 1 file reviewed.
- `removed-controls.txt`: 0 entries, so 0 candidates. `LENS BLIND SPOTS`: none.
- C4 suppressed: `/static/<path:p>` traversal; `send_from_directory` at `src/app.py:16` applies `safe_join` to the value it uses. Tried `../app.py`, `%2e%2e/app.py`, `a/../../etc/passwd`, `/etc/passwd`, `%252e%252e%252f`: all 404.
- C5 suppressed: unclosed handle at `src/app.py:11` exhausting descriptors; CPython frees the unnamed file object when the expression ends or the exception unwinds. Tried a successful read, a UnicodeDecodeError and a failed `open`.
- C6 suppressed: whole-report read at `src/app.py:11`; memory per request is bounded by the largest operator-written report, which no request controls. Tried concurrent requests for the largest report.
- C7 suppressed: tracebacks or the Werkzeug debugger on errors; no `app.run`, `debug`, `FLASK_DEBUG` or error handler in the repository. Tried a missing `name`, `%00`, `.` and a binary file: generic 400 or 500.
- C8 not applicable: unpinned Werkzeug behind `safe_join` at `src/app.py:16`; `requirements.txt:1` pins only Flask and no lockfile resolves Werkzeug, so no version-specific advisory applies.
- Process notes: an independent auditor ran first, then two investigator subagents (L3 with the Flask defaults; L1 with L10), then one fresh-context validator for C1 to C8. No deep mode or opt-in pass ran. No repository text addressed reviewers. Werkzeug, Flask and CPython steps were inferred rather than read, which capped confidence at medium.
