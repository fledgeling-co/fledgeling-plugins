3 findings (1 Critical, 1 High, 1 Low) and 1 needing follow-up in 2 changed files against main; both reviewed.

### [Critical] Any HTTP client runs shell commands as the app's OS user through the thumbnail filename: `thumbnails.py:10`

- **Class**: OS command injection (CWE-78) · **Confidence**: medium · **Lens**: L2
- **Attacker**: any client that can reach the service, with no credentials, because the app has no authentication anywhere. A web page visited by someone who can reach the service also works, through a plain cross-origin form POST that needs no preflight. The attacker controls the form field `filename`, for example `filename=x; id #`.
- **Path**:
  1. `thumbnails.py:7` registers `POST /thumbnails` on the shared app object imported at `thumbnails.py:4`.
  2. `thumbnails.py:9` reads `filename` from the form with no validation.
  3. `thumbnails.py:10` puts it twice into a string that `subprocess.run(..., shell=True)` hands to `/bin/sh`. The `;` ends the `convert` command, `id` runs, and `#` comments out the rest.
- **Root cause**: request text must never choose a shell command, but the handler builds a shell string from it. `check=True` raises only after the command has already run.
- **Evidence**: `thumbnails.py:9-10`
  ```python
  name = request.form["filename"]
  subprocess.run(f"convert uploads/{name} -resize 200x200 thumbs/{name}", shell=True, check=True)
  ```
- **Counterevidence checked**: there is no `before_request`, auth decorator, CSRF token or Origin check in either file or in any revision. The `uploads/` prefix blocks option injection but not shell metacharacters. Nothing in the repository imports `thumbnails.py` yet, and Flask's default `flask run` discovery loads `app.py` only. Under that launch the route returns 404, which is why confidence is medium. The uncertainty is about whether the route is reachable, not about the flaw.
- **Would change the grade**: it is Critical as soon as the server loads this module, through `flask --app thumbnails`, `gunicorn thumbnails:app`, or an `import thumbnails` added to the app. Never loaded, it is dead code. A localhost-only deployment lowers likelihood, but the cross-site form POST still reaches it unless the browser blocks requests to private networks.
- **Fix**: call `subprocess.run(["convert", src, "-resize", "200x200", dst], check=True)` without `shell=True`, with `src` and `dst` built from a validated basename (see the Low finding). **Test**: `filename=x; touch /tmp/marker #` creates no file and returns an error, and `filename=photo.png` still writes `thumbs/photo.png`.

### [High] Any HTTP client reads every table in `app.db`, and can hold a worker indefinitely, through the user-search query: `app.py:19`

- **Class**: SQL injection (CWE-89) · **Confidence**: high · **Lens**: L2
- **Attacker**: any client of the service, with no credentials. The attacker controls the query parameter `q`. For example, `GET /users/search?q=' UNION SELECT 1, sql FROM sqlite_master--` returns the schema of every table, and the same shape naming another table's columns returns its rows.
- **Path**:
  1. `app.py:16` registers `GET /users/search` with no authentication, since none exists in the app.
  2. `app.py:18` reads `q` with no validation.
  3. `app.py:19` places it inside the SQL text with an f-string and executes it.
  4. `app.py:20` returns every resulting row as JSON.
- **Root cause**: request text must reach SQLite only as a bound parameter, but commit 7d00da9 builds the query by string formatting.
- **Evidence**: `app.py:18-19`
  ```python
  term = request.args.get("q", "")
  rows = db().execute(f"SELECT id, name FROM users WHERE name LIKE '%{term}%'").fetchall()
  ```
- **Counterevidence checked**: Python's `sqlite3` `execute` refuses a second statement, and `app.py:8` never enables extensions, so stacked writes and `ATTACH` are not possible. Reads are possible. So is a recursive-CTE subquery that holds a worker indefinitely, because no query timeout is set.
- **Would change the grade**: the schema of `app.db` is not in the repository. If it holds password hashes, emails or other personal data, this is Critical. The High grade rests on what the source does establish: an anonymous client can read every table and repeatedly exhaust workers.
- **Fix**: `db().execute("SELECT id, name FROM users WHERE name LIKE ?", (f"%{term}%",))`. **Test**: the `UNION SELECT ... sqlite_master` input returns no schema rows, and `q=ali` still returns the matching users.

### [Low] Any HTTP client can re-encode image files outside `uploads/` and `thumbs/`, and learn whether they exist, by putting `../` in the filename: `thumbnails.py:10`

- **Class**: path traversal (CWE-22) · **Confidence**: medium · **Lens**: L3
- **Attacker**: the same as the Critical finding, with input such as `filename=../static/logo.png`.
- **Path**:
  1. `thumbnails.py:9` takes the name as given.
  2. `thumbnails.py:10` reads `uploads/{name}` and writes `thumbs/{name}`. With a leading `../`, both paths resolve to the same file outside the two directories, so `convert` overwrites it with a copy resized to fit 200x200.
  3. `thumbnails.py:10`'s `check=True` turns a missing or undecodable file into a 500, against `{"ok": true}` at `thumbnails.py:11`, so the response shows whether the file exists.
- **Root cause**: the thumbnail source should stay inside `uploads/` and the output inside `thumbs/`, but nothing confines the name to a basename or checks the resolved path. This is a separate finding from the Critical one because switching to an argument list leaves it in place.
- **Evidence**: `thumbnails.py:10`: `convert uploads/{name} -resize 200x200 thumbs/{name}`
- **Counterevidence checked**: nothing is read back to the attacker, because the response is fixed and no route serves `thumbs/`. The attacker cannot write content of their choosing, because the output is derived from the same file. Option injection is blocked because every argument starts with `uploads/` or `thumbs/`. Like the Critical finding, this needs the server to load the module.
- **Would change the grade**: if `uploads/` or `thumbs/` is a symlink into a different tree, the read and write paths differ and an attacker could copy a decodable image between trees, which would make it Medium.
- **Fix**: reject any `filename` that `os.path.basename` (or Werkzeug's `secure_filename`) would change, and confirm that the resolved source is inside `uploads/`. **Test**: `filename=../static/logo.png` returns 400 and leaves the file untouched, and `filename=photo.png` still works.

## Needs follow-up

- **Anonymous callers can list every user's id and name**: `app.py:18-20`. An empty `q` matches every row, with no `LIMIT` and no authentication. So do `q=%` and `q=_`, because LIKE wildcards are not escaped. The source cannot say whether the user directory is meant to be public. If user names are private, this is a Medium finding, and the fix is to authenticate the route.

## Hardening notes

- `app.py:19` has no `LIMIT` or pagination, so one request returns the whole `users` table.
- `thumbnails.py:10` runs ImageMagick under whatever coder policy the host has. Restricting `policy.xml` to the formats you thumbnail narrows its parser surface.

## Coverage

- Diff mode against `main`, merge-base `62a3fa415d918dd7605385c332b994bd1ac52d83`. The scope is commit 7d00da9 ("Add user search") plus the untracked `thumbnails.py`.
- Threat model: a Flask app on a SQLite `app.db`, with no authentication anywhere and no entry point or deploy config in the repository. The attackers are any HTTP client of the service, and a web page that makes a reachable user's browser send a simple cross-origin request. The boundaries that mattered are request text reaching SQLite (`app.py:19`), `/bin/sh` (`thumbnails.py:10`) and filesystem paths (`thumbnails.py:10`).
- Files: 2 in scope. Both are reviewed (`app.py`, `thumbnails.py`), with none marked not security-relevant and none unfinished.
- Ruled out:
  - Stacked-query writes or `ATTACH` through the SQL injection: `sqlite3` `execute` runs one statement, and `app.py:8` never enables extensions.
  - The Werkzeug debugger console: there is no `debug=True` or `app.run` in `app.py:1-20` or `thumbnails.py:1-11`.
  - Error-message leakage: neither handler returns exception text, so failures give Flask's generic 500.
  - Option or ImageMagick coder-prefix injection (`-write`, `msl:`, `text:`) through `filename`: every argument begins with `uploads/` or `thumbs/` (`thumbnails.py:10`).
  - Connection exhaustion from `db()` (`app.py:8`): CPython closes each connection when it is deallocated.
  - Credentials in source: none in either file or in any revision.
- Process: an independent auditor subagent and one fresh-context validator subagent ran. Lenses L1 to L3 were investigated in the main context, without investigator subagents, because the scope was 2 files. The review ran one pass, not deep mode. No repository text addressed reviewers.
