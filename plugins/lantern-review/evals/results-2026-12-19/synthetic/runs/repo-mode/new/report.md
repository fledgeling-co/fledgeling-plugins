1 finding (1 High), 1 needing follow-up and 1 primitive in 1 file under `src` (repository mode, HEAD `432c5c3`); all 1 reviewed.

## Findings

### [High] An anonymous caller reads any text file the server process can read, or exhausts a worker's memory, through `GET /reports?name=`: `src/app.py:11`

- **Class**: path traversal (CWE-22), with uncontrolled resource consumption (CWE-400) through the same path · **Confidence**: high · **Lens**: L3 (L10 for the exhaustion)
- **Attacker**: any client that can reach the app, with no credentials, by sending `GET /reports?name=/etc/passwd` or `name=../../etc/passwd`.
- **Path**:
  1. `src/app.py:8` registers `/reports` with no authentication, and nothing in scope adds a decorator, `before_request` hook or middleware.
  2. `src/app.py:10` takes `name` from the query string, already percent-decoded.
  3. `src/app.py:11` passes it to `os.path.join(REPORTS, name)`, which discards `REPORTS` when `name` is absolute and keeps `../` segments that resolve outside it.
  4. `src/app.py:11` reads the whole file with `open(...).read()` and returns it as the 200 body. With `name=/dev/zero` (or `/dev/urandom`) the read never ends, so the worker grows until it is killed.
- **Root cause**: the route opens a caller-supplied path with no check that it stays inside `/srv/reports` or names a regular file. The sibling route at `src/app.py:16` gets both from `send_from_directory` (Werkzeug `safe_join` plus an `isfile` check), and `abort` is imported at `src/app.py:2` but never used. The file-read and `/dev/zero` candidates were merged because they share this control and its fix.
- **Evidence**: `src/app.py:8-11`
  ```python
  @app.get("/reports")
  def report():
      name = request.args["name"]
      return open(os.path.join(REPORTS, name)).read()
  ```
- **Counterevidence checked**: the repository has no auth, middleware or proxy config. A missing `name` returns 400. Under a UTF-8 locale a non-UTF-8 file fails with a 500, so the read is limited to text files such as keys, config and `/proc/self/environ`.
- **Would change the grade**: Critical if the deployment enables the Werkzeug debugger (`FLASK_DEBUG`), because this read recovers its PIN inputs (`/etc/machine-id`, the MAC under `/sys/class/net`, the username), or if the worker's environment or disk holds credentials. Lower if only operators can reach the port, though no deployment file shows how the port is exposed. How far the exhaustion reaches depends on worker memory limits, timeouts and the supervisor, none of which are in the repository.
- **Fix**: replace the view body with `return send_from_directory(REPORTS, name)`. **Test**: `GET /reports?name=/etc/passwd` and `?name=../../etc/passwd` return 404 instead of the file; `GET /reports?name=/dev/zero` returns 404 at once instead of growing the worker.

## Needs follow-up

- **Anyone who can reach the app reads every report by name**, `src/app.py:8`. `/reports` has no authentication or per-report check (`src/app.py:8-11`), and nothing in the repository says who the reports are for.
  Settling fact: whether files in `/srv/reports` are restricted to particular callers. If they are, this is reportable, and the containment fix above leaves it open.

## Primitives

- Report contents are served as `text/html`, `src/app.py:11`. The view returns a `str`, which Flask sends with its default `text/html` type and no `nosniff`. This needs attacker-influenced bytes in a file the view reads (user-derived report content, or a log reachable through the High finding) and a victim following a link. It gives script on the app's origin, which can read `/reports` from the victim's network position. No chain uses it.

## Coverage

- Repository mode over `src` at HEAD `432c5c3`; repository mode has no merge base.
- Threat model: a Flask 3.0.3 app (`requirements.txt:1`) with two GET routes and no deployment, proxy or auth code in the repository. The attacker is an anonymous HTTP client; its network exposure is assumed, not shown. Boundaries that mattered: request to filesystem under `/srv/reports` (no containment, `src/app.py:11`), request to `src/static` (`safe_join`, `src/app.py:16`), and authentication (absent, `src/app.py:8`). Owners' threat model: none. `SECURITY.md`: none.
- Counts: `src/` (1 file): 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: path traversal through `GET /static/<path:p>` (`src/app.py:16`). `send_from_directory` applies Werkzeug `safe_join` and `isfile`. Tried `../app.py`, `%2e%2e/app.py`, `a/../../x`, `//etc/passwd`, `%00`.
- Suppressed: Werkzeug `safe_join` Windows UNC bypass (CVE-2024-49766) through `/static` (`src/app.py:16`). The `path` converter rejects a leading `/`; tried `//server/share/x` and `%2F%2Fserver/share/x`. Windows-only, and `/srv/reports` implies POSIX.
- Process: one independent auditor, one focused investigator (L1, L3, Flask defaults) and one fresh-context validator ran, in a single pass with no opt-in passes.
  The chain check found no chain: no finding supplies the file writer the `text/html` primitive needs. No repository text addressed reviewers.
  No Flask or Werkzeug copy is installed on this machine, so both suppressions rest on library source knowledge.
