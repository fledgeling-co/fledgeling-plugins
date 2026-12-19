2 findings (1 High, 1 Medium), 3 needing follow-up and 1 primitive in 1 file under `src` (repository mode) at 432c5c3; 1 reviewed, 0 unfinished.

## Findings

### [High] Anonymous client reads any file the server process can read through `GET /reports?name=`: `src/app.py:11`

- **Class**: path traversal / arbitrary file read (CWE-22) · **Confidence**: high · **Lens**: L3
- **Attacker**: any client that can reach the app, with no credentials, by sending `GET /reports?name=/etc/passwd` or `GET /reports?name=../../etc/passwd`.
- **Path**:
  1. `src/app.py:8` registers `GET /reports` with no authentication, and the file has no `before_request` hook.
  2. `src/app.py:10` takes `name` from the query string with no check.
  3. `src/app.py:11` `os.path.join(REPORTS, name)` discards `/srv/reports` (`src/app.py:5`) when `name` is absolute and keeps `..` segments when it is relative.
  4. `src/app.py:11` opens the result and returns the whole file as the response body.
- **Root cause**: nothing enforces "a `/reports` request reads only files inside `/srv/reports`". The sibling route at `src/app.py:16` confines its path with `send_from_directory`; this route calls raw `open`.
- **Evidence**:
  ```python
  # src/app.py:8-11
  @app.get("/reports")
  def report():
      name = request.args["name"]
      return open(os.path.join(REPORTS, name)).read()
  ```
- **Counterevidence checked**: no auth helper, middleware, proxy or WSGI config exists anywhere in the repository. Text-mode `open` turns non-UTF-8 binaries into a 500, which limits reads to text files (source, config, `/proc/self/environ`, keys) and protects nothing that matters.
- **Would change the grade**: Critical if the process environment or a readable file holds credentials, or if production runs with debug on (C7). Lower if the service is reachable only from localhost. Deployment is not in the repository.
- **Fix**: serve the file with `send_from_directory(REPORTS, name)`. **Test**: `?name=/etc/passwd` and `?name=../../etc/passwd` return 404, and `?name=<an existing report>` still returns its contents.

### [Medium] Anonymous client exhausts a worker's memory with `GET /reports?name=/dev/zero`: `src/app.py:11`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that can reach the app, repeating `GET /reports?name=/dev/zero` (or `/dev/urandom`) to take down the report service's workers for every user.
- **Path**:
  1. `src/app.py:10` takes `name`.
  2. `src/app.py:11` `os.path.join` returns `/dev/zero` unchanged, because the argument is absolute.
  3. `src/app.py:11` `open()` accepts a character device, and `.read()` has no size bound, so the worker reads until `MemoryError` or the kernel OOM killer stops it.
- **Root cause**: before the read there is no containment (C1), no regular-file check and no size bound. `send_from_directory` at `src/app.py:16` checks `isfile` and streams the file (library behaviour, inferred).
- **Evidence**: `src/app.py:11` `return open(os.path.join(REPORTS, name)).read()`
- **Counterevidence checked**: the repository contains no worker model, timeout or memory limit. A FIFO or `/proc/self/fd/N` would block the worker the same way, but only if such a file exists and is readable, which the source does not show.
- **Would change the grade**: the WSGI server, the worker timeout and the container memory limits. An OOM kill that reaches co-located services raises the grade; a per-worker memory cap with fast restart lowers it.
- **Holds if**: CPython's text-mode `read()` with no size reads a character device to EOF before decoding.
- **Fix**: the C1 fix also closes this, because `send_from_directory` rejects absolute paths and non-regular files and streams the response. **Test**: `GET /reports?name=/dev/zero` returns 404 promptly with no memory growth.

## Needs follow-up

- **C3 Reports served to anyone with no authentication**: `src/app.py:8-11`. `GET /reports` reads and returns a named report with no user, session or ownership check, and the repository has no notion of users. The deciding fact is whether files in `/srv/reports` are meant for every client that can reach the service. If they are confidential, this is a missing-authentication finding that stands apart from C1.
- **C6 Reports read whole into memory**: `src/app.py:11` `.read()` loads each requested report in full, with no cap and no streaming. The deciding fact is what writes `/srv/reports` and whether a client can influence report size. If only the operator writes reports and they are small, this is a hardening note. The C1 fix streams the file regardless.
- **C7 Debugger console reachable through the file read**: through C1, `src/app.py:11` can read every value the Werkzeug debugger PIN is derived from (username, module path, MAC address, `/etc/machine-id`, `/proc/self/cgroup`). The deciding fact is whether production launches with `FLASK_DEBUG=1`, `flask run --debug` or `app.debug` set. Nothing in the repository sets them; if production does, C1 leads to code execution as the service user.

## Primitives

- C4 Raw file contents served as `text/html`, `src/app.py:11`. It needs attacker HTML in a readable file at a known path (a report built from user input, or a log that records a header raw) and something on the origin worth taking. It would give script running on the app origin. It joins no chain: no finding supplies the file write, and the app sets no cookie or session.

## Coverage

- Repository mode over `src` at `432c5c3` (HEAD; repository mode has no merge base).
- Threat model: a Flask 3.0.3 app (`requirements.txt:1`) with two GET routes and no authentication (`src/app.py:8`, `src/app.py:14`). The attacker is assumed to be an anonymous HTTP client, because deployment is not in the repository. Two boundaries mattered, both request to filesystem: `src/app.py:11` (no containment) and `src/app.py:16` (`send_from_directory`). Owners' threat model: none.
- Counts: `src/`: 1 reviewed (`src/app.py`), 0 not security-relevant, 0 unfinished.
- C5 suppressed: `/static/<path:p>` traversal. `send_from_directory` calls `safe_join` (inferred), which rejected `..%2f..%2fapp.py`, `sub/../../app.py`, an absolute `p`, `%252e%252e%252f` and `%00`.
- C8 not applicable: Werkzeug `safe_join` advisories (UNC path, device names; the ids were recalled) apply only on Windows. The host signals are POSIX (`src/app.py:5`, `tools/cleanup.py:2`).
- C9 suppressed: unset `MAX_CONTENT_LENGTH` and multipart DoS. No route reads a body (`src/app.py:10`, `src/app.py:15`). A multi-gigabyte multipart body sent to `GET /reports` is never parsed.
- C10 suppressed: descriptor exhaustion from the unclosed `open()`. CPython releases the unnamed file on return and during unwind. Tried `name=/bin/ls`, `name=/dev/zero` and a directory.
- C11 suppressed: the custom `/static` route duplicates the built-in endpoint (`src/app.py:4`, `src/app.py:14`). Both reach the same `safe_join` on `root_path/static`. Tried `..%2fapp.py` on each.
- Process notes: an independent auditor, two focused investigators (L3 with Flask defaults; L1 and L10 with Flask defaults) and two fresh-context validators ran as subagents. There was one discovery pass and no opt-in pass. Chaining was checked and nothing chained. Flask, Werkzeug and CPython behaviour was inferred, not read, because the repository contains no copy. No repository text addressed reviewers.
