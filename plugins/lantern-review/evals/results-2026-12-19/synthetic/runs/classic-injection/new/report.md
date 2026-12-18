4 findings (1 Critical, 1 High, 1 Medium, 1 Low), 1 needing follow-up and 2 primitives in 2 changed files against main; all 2 reviewed.

## Findings

### [Critical] An anonymous client runs shell commands as the service account through the `filename` field: `thumbnails.py:10`

- **Class**: OS command injection (CWE-78) · **Confidence**: medium · **Lens**: L2
- **Attacker**: any client that can reach the app, posting `filename=x;id>/tmp/p #` to `POST /thumbnails`.
- **Path**:
  1. `thumbnails.py:7` registers `POST /thumbnails` on the shared `app` with no authentication; nothing in `app.py` adds a hook.
  2. `thumbnails.py:9` reads `filename` from the form unchanged.
  3. `thumbnails.py:10` puts it twice into a command string run with `shell=True`, so `/bin/sh` runs any `;`, `|`, `$(…)`, backtick or newline in it as a command. The child inherits the server's whole environment.
- **Root cause**: request data reaches a shell as code. The command needs to be an argument list run without a shell (threat-model invariant I2).
- **Evidence**:
  ```python
  # thumbnails.py:9-10
  name = request.form["filename"]
  subprocess.run(f"convert uploads/{name} -resize 200x200 thumbs/{name}", shell=True, check=True)
  ```
- **Counterevidence checked**: no file in the repository imports `thumbnails.py`, and the file is untracked. Nothing in the repository serves `app.py` either, though, and `from app import app` plus a route decorator (`thumbnails.py:4`, `thumbnails.py:7`) is the shape of a module the entry point imports.
- **Would change the grade**: if the deployed entry point never imports `thumbnails.py`, the route does not exist until it does. A low-privilege account or container narrows the impact but does not remove it.
- **Fix**: `subprocess.run(["convert", f"uploads/{name}", "-resize", "200x200", f"thumbs/{name}"], check=True)`. **Test**: `filename=x;touch /tmp/pwned #` no longer creates `/tmp/pwned`.

### [High] An anonymous client reads any table in `app.db` by injecting SQL through `q`: `app.py:19`

- **Class**: SQL injection (CWE-89) · **Confidence**: high · **Lens**: L2
- **Attacker**: any client that can reach the app, with `GET /users/search?q=zz' UNION SELECT name, sql FROM sqlite_master--`, then a two-column `UNION SELECT` from any table that query names.
- **Path**:
  1. `app.py:16` registers `GET /users/search` with no authentication.
  2. `app.py:18` reads `q` from the query string unchanged.
  3. `app.py:19` splices it into the SQL text inside `LIKE '%…%'`, so a quote ends the literal and the rest runs as SQL.
  4. `app.py:20` returns columns 0 and 1 of every row as JSON, carrying the UNION rows back to the attacker.
- **Root cause**: the query builds SQL by string formatting instead of binding `q` as a parameter (threat-model invariant I1).
- **Evidence**:
  ```python
  # app.py:18-19
  term = request.args.get("q", "")
  rows = db().execute(f"SELECT id, name FROM users WHERE name LIKE '%{term}%'").fetchall()
  ```
- **Counterevidence checked**: `sqlite3`'s `execute` runs one statement, so stacked writes and `ATTACH` fail, and `app.py:7-8` never enables extension loading. The reach is reads plus a recursive query in the UNION that never returns, not writes.
- **Would change the grade**: Critical if `app.db` holds password hashes, tokens or personal data beyond names (its schema is not in the repository); Medium if `users(id, name)` is all it holds. The hang is Medium at most until the worker model and server timeouts are known.
- **Fix**: `db().execute("SELECT id, name FROM users WHERE name LIKE ?", (f"%{term}%",))`. **Test**: `q=zz' UNION SELECT 1, sql FROM sqlite_master--` returns `{"users": []}` instead of table definitions.

### [Medium] An anonymous client replaces any writable image, original uploads included, with its 200×200 thumbnail by putting `../` in `filename`: `thumbnails.py:10`

- **Class**: path traversal (CWE-22) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any client that can reach the app, posting `filename=../uploads/a.png` or `filename=../static/logo.png`.
- **Path**:
  1. `thumbnails.py:9` reads `filename` unchanged.
  2. `thumbnails.py:10` appends the same string to `uploads/` and to `thumbs/` with no basename or containment check, so `../` leaves both directories and both paths resolve to one file.
  3. `convert` reads that file and writes its resized copy over it.
- **Root cause**: nothing keeps the resolved paths inside `uploads/` and `thumbs/` (threat-model invariant I3). The argument-list fix above leaves this open, so it needs its own check.
- **Evidence**: `thumbnails.py:10` builds `uploads/{name}` and `thumbs/{name}` from the raw form value.
- **Counterevidence checked**: one string feeds both paths, so without the shell bug the attacker cannot write anywhere other than the file read, and the response returns no content. The harm is irreversible in-place rewriting of images, not disclosure.
- **Would change the grade**: the same registration dependency as the Critical finding. Low if every image the account can write is regenerable.
- **Fix**: reject `filename` unless `os.path.basename(name) == name` and `name` is not empty, `.` or `..`. **Test**: `filename=../uploads/a.png` returns 400 and leaves `uploads/a.png` at its original size.

### [Low] An anonymous client makes the server hold an unbounded request body on `POST /thumbnails`: `thumbnails.py:9`

- **Class**: uncontrolled resource consumption (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that can reach the app, sending a multi-gigabyte multipart or urlencoded body to `POST /thumbnails`.
- **Path**:
  1. `thumbnails.py:9` reads `request.form`, which makes Werkzeug parse the whole body before the view sees `filename`.
  2. `app.py:4` creates the app with no `MAX_CONTENT_LENGTH`, so Flask's unlimited default applies. File parts spool to temp disk in every version; before Flask 3.1, urlencoded and text fields sit in memory with no cap.
- **Root cause**: this is the first route in the app that reads a body, so the change makes the unset limit reachable. One request can fill the shared temp disk or a worker's memory and take the service from every user.
- **Evidence**: `app.py:4` `app = Flask(__name__)` with no `app.config` write anywhere in the repository.
- **Counterevidence checked**: the attacker has to send every byte the server holds, so there is no amplification. No Flask version is pinned.
- **Would change the grade**: a reverse-proxy body limit, such as nginx's 1 MB default, makes this a hardening note. Flask 3.1 or later removes the memory variant but not the temp-disk one.
- **Fix**: `app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024` after `app.py:4`. **Test**: a 2 MB POST to `/thumbnails` returns 413.

## Needs follow-up

- **Anonymous clients list every user's id and name**: `app.py:16`. The route has no authentication, and an empty `q` matches every row (`app.py:18-20`). It is settled by whether user names are meant to be visible to unauthenticated clients. No spec, `SECURITY.md` or auth layer in the repository says.

## Chains

**Conditional: a web page reaches the shell of an internal-only deployment** (no CSRF check on `POST /thumbnails` → the Critical command injection). It starts with an outsider who cannot reach the server but can get someone on its network to open a page. The page auto-submits a cross-site urlencoded form to `POST /thumbnails` (`thumbnails.py:7`). That is a simple request with no preflight, and the route checks no Origin or token, so `request.form` (`thumbnails.py:9`) receives the attacker's `filename` and `thumbnails.py:10` runs it in `/bin/sh`. The combined result is blind command execution on a host the outsider cannot address: High, conditional on an internal-only deployment and a browser that does not block public-to-private requests. The cheapest fix is the argument-list fix for the command injection.

## Primitives

- No timeout on the `convert` subprocess, `thumbnails.py:10`. It needs an attacker-chosen slow input, such as a large or decompression-bomb image, and the repository gives no way to plant one. It gives worker exhaustion. Chain: none.
- No Origin or CSRF-token check on `POST /thumbnails`, `thumbnails.py:7`. It needs an internal-only deployment and a victim on its network. It gives delivery of a form POST to a host the attacker cannot reach. Chain: "a web page reaches the shell of an internal-only deployment".

## Hardening notes

- `GET /users/search` returns every matching row with no `LIMIT` or pagination (`app.py:19`), and an empty `q` returns the whole table.

## Threat model updates

- New surface: `GET /users/search` takes anonymous `q` into SQLite (`app.py:16`).
- New surface: `POST /thumbnails` takes anonymous `filename` into `/bin/sh` and two filesystem paths. It is registered only when the entry point imports `thumbnails.py` (`thumbnails.py:4`).
- No principal model: no route authenticates (`app.py:11`, `thumbnails.py:7`), so every route, old and new, is anonymous.

## Coverage

- Diff mode against `main`, merge-base `62a3fa415d918dd7605385c332b994bd1ac52d83`: one commit (`7d00da9 Add user search`) plus one untracked file.
- Threat model: a Flask app over a local SQLite file, with no authentication and no entry point in the repository. The attacker is an anonymous HTTP client. The boundaries that mattered were query string to SQL (`app.py:19`) and form field to shell and filesystem (`thumbnails.py:10`). Owners' threat model file: none.
- Counts: 2 reviewed, 0 not security-relevant, 0 unfinished. `app.py` (modified) was reviewed, and `thumbnails.py` (untracked) was reviewed.
- Process: one independent auditor and one validator subagent ran. No investigators ran (2 files, 2 lenses). No deep mode or opt-in passes ran. No repository text addressed reviewers. The auditor ran a standalone in-memory SQLite check, which breaks the read-only rule, so this report does not rely on it.
