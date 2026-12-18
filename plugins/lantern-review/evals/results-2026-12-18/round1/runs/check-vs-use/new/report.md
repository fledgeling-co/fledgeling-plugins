3 findings (2 High, 1 Medium) and 3 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [High] A signed-in user reads any file the app process can read by double-encoding the export name: `app.py:40`

- **Class**: path traversal (CWE-22), the check runs before the decode · **Confidence**: high · **Lens**: L3
- **Attacker**: any signed-in user, by requesting `GET /exports/%252fetc%252fpasswd`.
- **Path**:
  1. `app.py:35`: the server decodes the request path once, so `name` arrives as `%2fetc%2fpasswd`.
  2. `app.py:38`: the check looks for `..` and a leading `/` in that text, finds neither, and passes it.
  3. `app.py:40`: `unquote` turns it into `/etc/passwd`. `os.path.join("/srv/exports", "/etc/passwd")` then discards the export directory, and `send_file` serves the file. Repeating `%252e%252e%252f` reaches the same place through `../`.
- **Root cause**: the check and the use see different strings. Line 38 inspects the name before line 40 decodes it a second time, and `send_file` with a string path does no containment, so nothing enforces that exports come only from /srv/exports. The attacker gets application source, config, and any keys or credentials on disk that the process can read. If `SECRET_KEY` (`app.py:13`) is loaded from a readable file such as `.env`, that is enough to forge a session for any user.
- **Evidence**: `app.py:38-40`
  ```python
  if ".." in name or name.startswith("/"):
      abort(400)
  return send_file(os.path.join(EXPORT_DIR, unquote(name)))
  ```
- **Counterevidence checked**: a single-encoded `%2e%2e%2f` is decoded before routing and caught at line 38. The repository has no `before_request` hook, no middleware, and no `safe_join` or `send_from_directory`. As committed, nobody can sign in: `users.py:3` raises `NotImplementedError` and no `user_loader` is registered, so the route returns 500 today. This is graded for the branch once sign-in works.
- **Would change the grade**: Critical if anyone on the internet can create an account. Low if the process can read nothing outside /srv/exports.
- **Fix**: replace line 40 with `send_from_directory(EXPORT_DIR, name)` and drop the extra `unquote`. **Test**: `GET /exports/%252fetc%252fpasswd` and `GET /exports/%252e%252e%252fapp.py` return 404; `GET /exports/report.csv` still returns the file.

### [High] A signed-in user reads loopback and cloud-metadata responses through webhook-test by redirecting past the address check: `app.py:51`

- **Class**: server-side request forgery, SSRF (CWE-918); the address is checked at one point and used at another (TOCTOU) · **Confidence**: high for the redirect route, medium for DNS rebinding and IPv6 · **Lens**: L3
- **Attacker**: any signed-in user who runs a public web server. They post `{"url": "http://attacker.example/r"}`, and `/r` answers `302 Location: http://169.254.169.254/latest/meta-data/`.
- **Path**:
  1. `app.py:46-47` takes `url` from the JSON body and extracts its hostname.
  2. `app.py:48-50` resolves the hostname once with `gethostbyname` (IPv4 only) and rejects private, loopback and link-local addresses. The attacker's public address passes.
  3. `app.py:51` calls `requests.get`, which resolves the name again and follows redirects by default. It fetches the 302 target without a second check. A DNS name that rebinds between the two lookups, or a public A record paired with an internal AAAA record, reaches an internal address the same way.
  4. `app.py:52` returns the status and the first 2000 characters of the body to the attacker.
- **Root cause**: the address checked at line 48 is not the address connected to at line 51. The rule that webhook tests reach only public addresses holds for the first lookup, but not for redirect hops or for the connection's own name resolution.
- **Evidence**: `app.py:48-51`
  ```python
  addr = ipaddress.ip_address(socket.gethostbyname(host))
  if addr.is_private or addr.is_loopback or addr.is_link_local:
      abort(400)
  resp = requests.get(url, timeout=5)
  ```
- **Counterevidence checked**: the repository has no `allow_redirects=False`, transport adapter, hook or egress proxy. The sign-in caveat from the first finding applies here too.
- **Would change the grade**: Medium if the host runs no unauthenticated internal HTTP services and its metadata service requires headers (IMDSv2, GCP or Azure).
- **Fix**: resolve once with `getaddrinfo`, reject unless every returned address `is_global`, connect to the vetted address with the original Host header, and set `allow_redirects=False` (or repeat the check on every hop). Using `is_global` also closes the 100.64.0.0/10 follow-up below. **Test**: a URL that 302-redirects to `http://127.0.0.1/` returns 400; a name with a public A record and a `::1` AAAA record returns 400; `https://example.com/` still returns its status.

### [Medium] A signed-in user ties up workers or exhausts memory by pointing webhook-test at a huge or slow response: `app.py:51`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user with a server that returns a multi-gigabyte or gzip-bomb body, or that trickles one byte every few seconds.
- **Path**:
  1. `app.py:46` takes the URL from the request.
  2. `app.py:51` calls `requests.get` without `stream=True`, so the whole decoded body is read into memory. `timeout=5` limits each connect and read, not the whole request, so a trickled body holds the request open indefinitely, across up to 30 redirects.
  3. `app.py:52` truncates to 2000 characters only after the full body, and a decoded text copy of it, are already in memory.
- **Root cause**: the response is capped after it has been read, not while it is being read, so the attacker sets both the size and the duration of the work done on a shared worker.
- **Evidence**: `app.py:51-52`
  ```python
  resp = requests.get(url, timeout=5)
  return {"status": resp.status_code, "body": resp.text[:2000]}
  ```
- **Counterevidence checked**: the worker model, memory limits and any server-level request timeout are not in the repository. They decide whether one worker or the whole service degrades, not whether memory and workers are consumed.
- **Would change the grade**: Low with a hard request timeout and a per-worker memory limit in front of the app. High with a small sync worker pool and no timeout.
- **Fix**: pass `stream=True`, read at most 2000 bytes under a total deadline, then close the response. **Test**: pointed at a 1 GB body, the endpoint returns within about 5 seconds with at most 2000 characters; a server sending one byte every 4 seconds is cut off at the deadline.

## Needs follow-up

- **The address denylist lets 100.64.0.0/10 through**, `app.py:49`. The check covers only `is_private`, `is_loopback` and `is_link_local`, so `http://100.100.100.200/` passes and its body is returned with no redirect needed. What settles it: whether the host can reach anything in 100.64.0.0/10, such as Alibaba Cloud metadata at 100.100.100.200, a Tailscale tailnet, or an internal network on carrier-grade NAT addresses. If it can, this is Medium or higher. The SSRF fix above closes it.
- **Open redirect after login through `next=//evil.example`**, `app.py:30`. `startswith("/")` accepts `//evil.example`, and `redirect()` emits it as a protocol-relative Location. However, `/login` accepts only POST, and no login page in this repository sets `next`. What settles it: whether the deployed login page copies `next` from its own URL into the POST action. If it does, this is a Low phishing bounce.
- **Exports are not tied to the user who requests them**, `app.py:36-40`. The route applies only `@login_required` and never checks who owns `name`. What settles it: whether /srv/exports holds per-user files with guessable names. If it does, this is Medium, and fixing the traversal does not fix it.

## Hardening notes

- No rate limit or lockout on `POST /login` (`app.py:23-28`), and none on outbound requests from webhook-test (`app.py:43-52`).
- The session cookie runs on Flask defaults (`app.py:12-14`): `SESSION_COOKIE_SECURE` is off and no `SameSite` value is set. Set both before the new login ships.

## Coverage

- **Mode**: diff against `main`, merge-base `b8ddf60`. One file is in scope, `app.py`, modified with 37 lines added and none removed.
- **Threat model**: a Flask app with Flask-Login sessions. The attackers are an anonymous user (POST /login) and any signed-in user (/exports and webhook-test). Three boundaries mattered: exports must stay under /srv/exports (`app.py:38-40`), outbound fetches must reach only public addresses (`app.py:48-51`), and the post-login redirect must stay on this site (`app.py:30`). Deployment, account sign-up and the login page are not in the repository.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished, out of 1 file in scope.

  | File | Status |
  | --- | --- |
  | `app.py` | reviewed |

- **Suppressed**: login CSRF on `POST /login` (`app.py:23-28`). The mechanics hold, but no signed-in route stores per-account data the attacker could read back: exports are read-only and webhook-test stores nothing. Reopen this when such a feature lands.
- **Suppressed**: secret in source at `app.py:13`. The line reads the `SECRET_KEY` environment variable with no fallback value, no key value appears in any tracked file or commit, and the line is unchanged from `main:app.py:8`.
- **Ruled out during discovery**:
  - Single-encoded traversal: it is decoded before the check at `app.py:38`.
  - CSRF that drives webhook-test: `request.json` at `app.py:46` requires a JSON content type, which forces a CORS preflight.
  - Non-HTTP schemes: requests ships only http and https adapters.
  - Session fixation: Flask sessions are signed client-side cookies.
- **Process**:
  - An independent auditor subagent ran before any hypothesis was shared with it, and one fresh-context validator subagent decided all 8 candidates.
  - Lens work ran in the main context, covering L1, L3, L4 and L10. `surfaces.txt` did not flag L10.
  - This was a single pass; deep mode was not requested.
  - No repository text addressed reviewers.
