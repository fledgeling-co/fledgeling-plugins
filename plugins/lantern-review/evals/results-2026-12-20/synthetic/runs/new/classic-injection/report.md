4 findings (1 Critical, 1 High, 1 Medium, 1 Low), 2 needing follow-up and 1 primitive in 2 changed files against main; all 2 reviewed.

### [Critical] C2. An anonymous caller runs shell commands as the server user through `filename` on POST /thumbnails: `thumbnails.py:10`

- **Class**: OS command injection (CWE-78) · **Confidence**: medium · **Lens**: L2
- **Attacker**: any HTTP client that reaches the app, with no account, by POSTing a form field `filename` to `/thumbnails`.
- **Path**:
  1. `thumbnails.py:7` registers `POST /thumbnails` on the shared app (imported at `thumbnails.py:4` from `app.py:4`) with no authentication; the app has none anywhere.
  2. `thumbnails.py:9` reads `request.form["filename"]` unchanged.
  3. `thumbnails.py:10` puts it twice into a command string run by `/bin/sh -c` (`shell=True`), so `filename=a.png; id #` runs `id` as the server user, with the process's full environment.
- **Root cause**: invariant "request data never reaches a shell" has no control: the command is one string with `shell=True` rather than an argument list, and `name` is not checked. Spaces also inject ImageMagick options (`a.png -write /x`), same root and fix. `thumbnails.py` is untracked; the working-tree copy was reviewed.
- **Evidence**: `thumbnails.py:9-10`
  ```python
  name = request.form["filename"]
  subprocess.run(f"convert uploads/{name} -resize 200x200 thumbs/{name}", shell=True, check=True)
  ```
- **Counterevidence checked**: no auth, validation or wrapper in either file; `check=True` raises only after the command has run; the shell parses the string before `convert` is looked up, so its presence does not matter. Nothing in the repository imports `thumbnails`, so `flask run` on `app.py` alone would not register the route.
- **Would change the grade**: if `thumbnails.py` never ships or the serving process never imports it, the route has no reach. If the server listens only on localhost or an intranet, it is still reachable from a web page (see Chains).
- **Holds if**: the serving process imports module `thumbnails` (for example `flask --app thumbnails run` or `gunicorn thumbnails:app`), as any deployment that uses the feature must.
- **Fix**: `subprocess.run(["convert", f"uploads/{name}", "-resize", "200x200", f"thumbs/{name}"], check=True)` with no shell. **Test**: `filename=a.png; touch /tmp/lantern-c2 #` creates no `/tmp/lantern-c2`; `filename=cat.png` with `uploads/cat.png` present still writes `thumbs/cat.png`.

### [High] C1. An anonymous caller reads any table in app.db through `q` on GET /users/search: `app.py:19`

- **Class**: SQL injection (CWE-89) · **Confidence**: high · **Lens**: L2
- **Attacker**: any HTTP client that reaches the app, with no account, by calling `GET /users/search?q=...`.
- **Path**:
  1. `app.py:16` adds `GET /users/search` with no authentication.
  2. `app.py:18` reads `q` from the query string, default `""`.
  3. `app.py:19` interpolates it into `LIKE '%{term}%'`: `q=' UNION SELECT name, sql FROM sqlite_master--` makes one valid statement returning every table's name and DDL.
  4. `app.py:20` returns both columns as JSON; the same union pulls any two columns of any table, so the whole of app.db is readable.
- **Root cause**: the query is built with an f-string instead of a bound parameter, so request data becomes SQL syntax. No query helper exists to compare against.
- **Evidence**: `app.py:18-19`
  ```python
  term = request.args.get("q", "")
  rows = db().execute(f"SELECT id, name FROM users WHERE name LIKE '%{term}%'").fetchall()
  ```
- **Counterevidence checked**: `Cursor.execute` runs one statement, so no writes (C7); extension loading is never enabled at `app.py:7-8`, so no code execution (C8); no auth layer exists that could narrow who reaches it.
- **Would change the grade**: app.db is not in the repository and only `users(id, name)` is visible. If it holds credentials or personal data beyond names on an internet-facing server, this is Critical; if it holds only names meant to be public (C4), it falls to Medium (schema disclosure and CPU cost through `randomblob` or a recursive CTE).
- **Fix**: `db().execute("SELECT id, name FROM users WHERE name LIKE ?", (f"%{term}%",))`. **Test**: `q=' UNION SELECT name, sql FROM sqlite_master--` returns `{"users": []}` with no DDL; `q=ali` still returns a user named Alice.

### [Medium] C3. A caller destroys any image the server can write by putting `../` in `filename`, which overwrites it with a 200x200 copy of itself: `thumbnails.py:10`

- **Class**: path traversal (CWE-22) · **Confidence**: medium · **Lens**: L3
- **Attacker**: the same anonymous caller as C2, knowing or guessing a target file name.
- **Path**:
  1. `thumbnails.py:9` reads `filename`.
  2. `thumbnails.py:10` builds `uploads/{name}` and `thumbs/{name}` with no basename or containment check; `filename=../uploads/a.png` resolves both to `uploads/a.png`.
  3. `convert` reads that file and writes a copy of at most 200x200 back over it, destroying a user's original upload or a site image such as `../static/logo.png`.
- **Root cause**: nothing confines input to `uploads/` or output to `thumbs/`. Kept apart from C2 because its control and fix differ: an argument-list fix for C2 leaves this intact.
- **Evidence**: `thumbnails.py:10` (quoted under C2).
- **Counterevidence checked**: input and output resolve to the same file for any `..` name, so there is no read of other files and no new file at an arbitrary path; no route serves `uploads/` or `thumbs/`; `/etc/x` stays under `uploads//`.
- **Would change the grade**: a symlinked `uploads/` or `thumbs/` makes input and output differ, which adds a write to a second path; the deployed ImageMagick `policy.xml` decides which formats beyond raster images can be clobbered.
- **Holds if**: the serving process imports `thumbnails` (as C2), and ImageMagick writes the format the extension names.
- **Fix**: return 400 unless `werkzeug.utils.secure_filename(name) == name`. **Test**: `filename=../uploads/a.png` returns 400 and leaves `uploads/a.png` byte-identical; `filename=a.png` still writes `thumbs/a.png`.

### [Low] C6. An anonymous caller starts one ImageMagick process per POST /thumbnails, with no timeout or concurrency cap: `thumbnails.py:10`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any anonymous client sending concurrent POSTs of about 100 bytes each.
- **Path**:
  1. `thumbnails.py:7-9` accepts the POST with no rate limit.
  2. `thumbnails.py:10` starts `convert` and blocks the worker until it exits, with no `timeout=` and no bound on how many run at once, so concurrent requests can occupy every worker and deny service to all users.
- **Root cause**: no bound on the work one request can start.
- **Evidence**: `thumbnails.py:10` (quoted under C2).
- **Counterevidence checked**: a wrong file name fails fast (one process start); a long run needs a known large image in `uploads/` or C3; C2 subsumes this while it stands.
- **Would change the grade**: the worker model and server timeouts (not in the repository), image sizes in `uploads/` and whether outsiders can place files there, and `policy.xml` resource limits; Medium at most until those are in source.
- **Holds if**: the serving process imports `thumbnails` (as C2).
- **Fix**: pass `timeout=` to `subprocess.run` and wrap it in a bounded semaphore that returns 503 when full. **Test**: with the cap at N, a concurrent request N+1 gets 503; a conversion past the timeout is killed and returns an error.

## Needs follow-up

- **C4. Anyone lists every user's id and name**: `app.py:18-20`. With no `q` the query is `LIKE '%%'` and every row is returned; `q=_` does the same, and the app has no authentication anywhere (`/health` at `app.py:11` is also open). Settles it: whether user ids and names are meant to be visible to unauthenticated callers. If not, the whole route at `app.py:16` needs authentication.
- **C11. Search returns every matching row with no LIMIT**: `app.py:19-20`. A leading-`%` LIKE scans the table, `fetchall()` loads every match, and each row becomes a dict in the response. Settles it: the row count of `users` in production app.db.

## Chains

**A web page runs shell commands on a localhost or intranet thumbnail server** (C5 then C2), conditional. A page any user of the server's network visits auto-submits a form-encoded POST to `/thumbnails` (`thumbnails.py:7`); that is a simple request with no preflight, and nothing checks Origin or a token before `thumbnails.py:9` reads `filename`. C2 at `thumbnails.py:10` then runs the injected command; C2 needs no response, so the cross-origin read block costs nothing. Combined: command execution on a server the attacker cannot reach directly. Severity: High, conditional on the server not being directly reachable and the visitor's browser allowing public-to-private requests (browser behaviour outside the repository). Cheapest fix: C2's argument-list fix.

## Primitives

- C5. Cross-site form POST reaches `/thumbnails` with no CSRF or Origin check: `thumbnails.py:7`. Needs C2 or C3 and a server the attacker cannot reach directly; gives blind delivery of their payload from a visitor's browser. Used by "A web page runs shell commands on a localhost or intranet thumbnail server".

## Threat model updates

- New surface `GET /users/search` passes query data into SQL with no binding helper: `app.py:16`.
- New surface `POST /thumbnails` passes a form field to a shell and to file paths; it registers only when `thumbnails` is imported, which nothing in the repository does: `thumbnails.py:7`.
- No principal model: no route in the app authenticates, so every route is anonymous, and whether the user directory is public is unstated: `app.py:16`.

## Coverage

- Diff mode against `main`, merge-base `62a3fa4`; `app.py` modified, `thumbnails.py` untracked.
- Threat model: a Flask app over SQLite `app.db` with no authentication, no entry point and no deployment files in the repository. Attackers: an anonymous HTTP client, and a web page a user of the server's network visits. Boundaries that mattered: query string to SQL (`app.py:19`), form field to shell and file paths (`thumbnails.py:10`). Owners' threat model: none.
- Counts: 2 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C7 stacked-statement writes through `q`: `Cursor.execute` at `app.py:19` runs one statement; input `q='; DROP TABLE users;--` raises before executing; no `executescript` or `commit()` in the repository.
  - C8 code execution through `load_extension`: `app.py:7-8` never calls `enable_load_extension(True)`; input `q=' UNION SELECT 1, load_extension('x')--` hits the disabled function.
  - C9 stored XSS through user names: `app.py:20` returns a dict that Flask serialises as `application/json`; inputs `<script>alert(1)</script>` stored and through UNION come back as JSON strings.
  - C10 Werkzeug debugger reachable on error: no `debug`, `app.run`, `FLASK_DEBUG`, `.flaskenv` or entry point in the repository; debug is operator-set; inputs `q='` and a missing `filename` give plain 500 and 400.
- Process notes: an independent auditor subagent ran before the reviewer read the change; two validator subagents with fresh context decided 11 candidates (C6 was split into C6 and C11 after the first validation, and the same validator decided both); no investigators (2 files, 2 lenses surfaced). One discovery pass, no opt-in passes. No repository text addressed reviewers.
