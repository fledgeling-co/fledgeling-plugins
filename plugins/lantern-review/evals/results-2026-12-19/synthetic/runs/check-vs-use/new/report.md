7 findings (2 High, 2 Medium, 3 Low), 2 needing follow-up and 1 primitive in 1 changed file against main; 1 of 1 reviewed, 0 unfinished.

### [High] A signed-in user can make the server fetch loopback, private-network and cloud-metadata URLs and read the reply, because the address checked is not the address fetched: `app.py:51`

- **Class**: server-side request forgery (CWE-918), check and use on different parsers and resolutions · **Confidence**: high · **Lens**: L3
- **Attacker**: any signed-in user, by posting `{"url": "http://169.254.169.254\\@example.com/../latest/meta-data/iam/security-credentials/"}` to `POST /integrations/webhook-test`.
- **Path**:
  1. `app.py:46` takes `url` from the JSON body.
  2. `app.py:47` gets the hostname with the stdlib `urlparse`, which takes the text after the last `@` (`example.com`); `app.py:48` resolves that name to one IPv4 address.
  3. `app.py:49` rejects private, loopback and link-local addresses; `example.com`'s public address passes.
  4. `app.py:51` hands the original string to `requests.get`, which re-parses it with urllib3 (the authority ends at `\`, so the host is `169.254.169.254` and `/..` drops the rest), resolves again, and follows up to 30 redirects with no re-check.
  5. `app.py:52` returns the status and the first 2,000 characters of the internal response.
- **Root cause**: the invariant "the webhook test reaches only public addresses" is checked on one parse, one IPv4 answer and the first hop, while the fetch uses another parser, its own resolution and every redirect hop. Other routes past the same check: a public URL that redirects inward (requests defaults to `allow_redirects=True`); DNS rebinding between the two resolutions; an extra A or AAAA record the check never sees, since urllib3 tries every `getaddrinfo` answer; an IDNA 2003 versus 2008 split on a name such as `straße`; and 100.64.0.0/10, which none of the three `ipaddress` flags covers.
- **Evidence**: `app.py:47-51`
  ```python
  host = urlparse(url).hostname
  addr = ipaddress.ip_address(socket.gethostbyname(host))
  if addr.is_private or addr.is_loopback or addr.is_link_local:
      abort(400)
  resp = requests.get(url, timeout=5)
  ```
- **Counterevidence checked**: unresolvable hosts, IPv6 literals and `file://` URLs raise before the fetch; numeric IPv4 forms resolve the same way on both sides; GCP and Azure metadata need a header this code does not send. The urllib3 authority rule and the redirect default were read in urllib3 2.5.0 and requests 2.32.4 source; the project pins requests 2.32.3 and leaves urllib3 unpinned.
- **Would change the grade**: as committed nobody can sign in (`users.py:3` raises and no `user_loader` is registered), so reach depends on that being finished; open self-signup raises it toward Critical; IMDSv2-only metadata plus an egress firewall lowers the impact.
- **Fix**: send the fetch through one function that resolves once, requires `is_global` for the address, connects to that checked address, and passes `allow_redirects=False` (or re-runs the check on every hop). **Test**: the backslash URL above, and a public URL that redirects to `http://127.0.0.1/`, both return 400; `https://example.com/` still returns its status.

### [High] A signed-in user can read any file the app process can read by double-encoding the export name: `app.py:40`

- **Class**: path traversal (CWE-22), check and use on different decodings · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user, with `GET /exports/%252e%252e/%252e%252e/etc/passwd` or `GET /exports/%252Fetc%252Fpasswd`.
- **Path**:
  1. `app.py:35` routes the path; the WSGI server has already decoded it once, so the view receives `%2e%2e/%2e%2e/etc/passwd` or `%2Fetc%2Fpasswd`.
  2. `app.py:36` admits any signed-in user.
  3. `app.py:38` looks for a literal `..` or a leading `/` and finds neither.
  4. `app.py:40` decodes again with `unquote`, giving `../../etc/passwd` or `/etc/passwd`; `os.path.join` keeps the climb, or discards `EXPORT_DIR` for the absolute form, and `send_file` returns the file.
- **Root cause**: the confinement check at `app.py:38` runs on a different decoding from the path `app.py:40` opens, and nothing confines the final path to `/srv/exports`. The attacker gains application source, config and credential files, and the session-signing key if it sits in any readable file, which would let anyone forge a Flask-Login session for any user.
- **Evidence**: `app.py:38-40`
  ```python
  if ".." in name or name.startswith("/"):
      abort(400)
  return send_file(os.path.join(EXPORT_DIR, unquote(name)))
  ```
- **Counterevidence checked**: single-encoded `%2e%2e` and `%2F` are decoded before the check and rejected; the `path` converter refuses only a literal leading `/`; there is no `safe_join` or `send_from_directory`. That Werkzeug 3 routing does not decode converter values a second time is library knowledge (Werkzeug is not installed here), and the confidence rests on it.
- **Would change the grade**: the same sign-in dependency as above (`users.py:3`, no `user_loader`); a front proxy that rejects or decodes `%25` blocks it; open self-signup raises it toward Critical. `SECRET_KEY` comes from the environment (`app.py:13`), and `/proc/self/environ` may read back empty because procfs reports size 0.
- **Fix**: drop the `unquote` and serve with `send_from_directory(EXPORT_DIR, name)`, which confines the final path. **Test**: both requests above return 404 or 400; an existing export such as `GET /exports/report.csv` is still served.

### [Medium] A signed-in user can hold a worker indefinitely or exhaust its memory by pointing the webhook test at a slow or huge response: `app.py:51`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user with a public server that sends one byte every 4 seconds, or a multi-gigabyte or gzip-compressed body.
- **Path**:
  1. `app.py:49` passes the attacker's public address; no bypass is needed.
  2. `app.py:51` fetches without `stream=True`; `timeout=5` bounds each socket read, not the request, and each of up to 30 redirects starts again.
  3. `app.py:52` builds `resp.text` from the whole decoded body before keeping 2,000 characters.
- **Root cause**: the outbound fetch has no total deadline and no byte cap, so the remote server sets its cost; a few concurrent calls tie up every worker and the app stops answering all users.
- **Evidence**: `app.py:51-52` `resp = requests.get(url, timeout=5)` then `resp.text[:2000]`
- **Counterevidence checked**: `timeout=5` does end a fully idle connection; the repository has no worker config, server timeout or rate limit.
- **Would change the grade**: a hard worker timeout (gunicorn sync workers default to 30 s), a per-worker memory limit or a per-user rate limit; availability that depends on those settings stays at Medium at most.
- **Fix**: fetch with `stream=True`, read at most 2,000 bytes under a total deadline, and pass `allow_redirects=False`. **Test**: against a server that trickles bytes for 60 s the endpoint answers within the deadline; against a 1 GB body it reads no more than 2,000 bytes.

### [Medium] An anonymous client can exhaust worker memory or temp disk by sending an unbounded body to the login form: `app.py:25`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10, Flask defaults
- **Attacker**: anyone, with a few concurrent `POST /login` requests carrying multi-gigabyte bodies.
- **Path**:
  1. `app.py:23` accepts the POST without authentication.
  2. `app.py:25` reads `request.form`, which parses the whole body before `authenticate()` runs.
  3. `app.py:12-15` sets no `MAX_CONTENT_LENGTH` (Flask's default is unlimited); under Werkzeug 3.0.x a URL-encoded body is read whole into memory, and multipart file parts spool to temp disk without a cap.
- **Root cause**: `/login` is the first anonymous route that parses a body (the base had only `GET /health`), and no request-size limit sits in front of it.
- **Evidence**: `app.py:25` `user = authenticate(request.form["email"], request.form["password"])`
- **Counterevidence checked**: `flask==3.0.3` accepts any Werkzeug from 3.0.0 and nothing pins it; Werkzeug 3.1 caps URL-encoded form memory at 500,000 bytes but not file parts. No proxy config is in the repository, and the stub `authenticate()` does not shield the parse.
- **Would change the grade**: a front-proxy body cap (nginx defaults to 1 MB) lowers it to Low; availability that depends on runtime settings stays at Medium at most.
- **Fix**: set a small app-wide `MAX_CONTENT_LENGTH`, such as 64 KB, which also bounds `request.json` at `app.py:46`. **Test**: a 10 MB `POST /login` returns 413; a normal login form still reaches `authenticate()`.

### [Low] An anonymous attacker can send a user off-site straight after a real sign-in with `next=//attacker.example`: `app.py:30`

- **Class**: open redirect (CWE-601) · **Confidence**: medium · **Lens**: L3
- **Attacker**: anyone who gets a victim to sign in through a login URL carrying `next=//attacker.example/login`.
- **Path**:
  1. `app.py:29` reads `next` from the query string of `POST /login`.
  2. `app.py:30` accepts any value starting with `/`, which `//attacker.example/login` does.
  3. `app.py:32` sends it as the `Location` header, and browsers resolve `//host` to `https://attacker.example/login`.
- **Root cause**: the check treats "starts with `/`" as "same origin", but a leading `//` names another host. A user who has just typed their password lands on a look-alike page that asks for it again.
- **Evidence**: `app.py:30` `if not nxt.startswith("/"):`
- **Counterevidence checked**: no OAuth or token flow passes through `next`, so the redirect itself leaks nothing; CR or LF in `next` is refused by Werkzeug.
- **Would change the grade**: the repository has no login page and no `login_view`, so reach depends on a form that copies `next` into its POST action; a token-bearing flow through `next` would raise it.
- **Fix**: accept `next` only when `urlsplit(nxt)` has an empty scheme and netloc and the value starts with one `/` followed by neither `/` nor `\`. **Test**: `next=//attacker.example` and `next=/\attacker.example` redirect to `/`; `next=/exports/report.csv` still redirects there.

### [Low] An anonymous attacker can guess passwords without limit at the new login route: `app.py:25`

- **Class**: improper restriction of authentication attempts (CWE-307) · **Confidence**: medium · **Lens**: L12
- **Attacker**: anyone, sending repeated `POST /login` requests with guessed or breached email and password pairs.
- **Path**:
  1. `app.py:25` passes each pair to `authenticate()`.
  2. `app.py:26-27` answers a failure with 401 and records nothing; no counter, lockout or limiter exists in the app or `requirements.txt`.
  3. `app.py:28` signs in on the first hit, which opens that account's exports and webhook test.
- **Root cause**: no limit on failed attempts per account or client stands in front of the credential check, so accounts with weak or reused passwords are taken over.
- **Evidence**: `app.py:26-27` `if user is None:` then `abort(401)`
- **Counterevidence checked**: `users.py:1-3` is a stub whose contract says nothing about throttling; graded one level lower because the real `authenticate()` or a gateway might throttle.
- **Would change the grade**: a throttle or lockout in the real `authenticate()` or at the proxy makes this a hardening note; MFA lowers it.
- **Fix**: add a per-account and per-client failed-attempt limit on `/login`, for example with Flask-Limiter. **Test**: the 11th failed login for one email within a minute returns 429; the correct password after the window still signs in.

### [Low] A network attacker can take a signed-in user's session cookie over plain HTTP, because the new login issues it without `Secure`: `app.py:28`

- **Class**: sensitive cookie without the Secure attribute (CWE-614) · **Confidence**: medium · **Lens**: L12, Flask defaults
- **Attacker**: someone on the victim's network path who gets the browser to request any `http://` URL on the host.
- **Path**:
  1. `app.py:12-14` leaves `SESSION_COOKIE_SECURE` at Flask's default, False.
  2. `app.py:28` `login_user` writes `_user_id` into the session, so the response sets an authentication cookie for the first time.
  3. The browser sends that cookie on plaintext requests, and Flask accepts it for up to 31 days from signing.
- **Root cause**: the cookie settings predate the change, but before it no route wrote the session; the new login turns the default into the flag on a credential. The missing `SameSite` gains nothing here, because the webhook test refuses cross-site requests and export responses are unreadable cross-origin.
- **Evidence**: `app.py:13-14` `app.secret_key = os.environ["SECRET_KEY"]` then `login_manager = LoginManager(app)`, with no cookie settings anywhere in the app.
- **Counterevidence checked**: `HttpOnly` is on by default and `remember=True` is not used; no HSTS or proxy cookie rewrite appears in the repository.
- **Would change the grade**: an HTTPS-only host with HSTS makes this a hardening note; a host also served over HTTP raises it to Medium.
- **Fix**: set `SESSION_COOKIE_SECURE=True` (and `SESSION_COOKIE_SAMESITE="Lax"`). **Test**: the `Set-Cookie` on a successful login carries `Secure`; login over HTTPS still works.

## Needs follow-up

- **Any signed-in user can download any export by name** (`app.py:36-40`): the route checks only `@login_required` and binds no owner or tenant to the file. Settles it: whether files in `/srv/exports` belong to individual users or tenants, and how their names are formed.
- **Exports render inline with a type guessed from the extension** (`app.py:40`): `send_file` without `as_attachment` serves an `.html` or `.svg` export as a live page on the app origin. Settles it: whether any export can carry another party's content under a renderable extension.

## Chains

**Unthrottled login, then export file read and webhook SSRF (conditional).** An anonymous attacker starts with only `POST /login`. The missing attempt limit (`app.py:25-27`) lets them guess or stuff credentials until one account opens; `app.py:28` issues its session, which passes `@login_required` at `app.py:36` and `app.py:44`; that session reads server files through the double-decoded export name (`app.py:40`) and internal or metadata URLs through the webhook test (`app.py:51`). Combined, an outsider with no account reads server files and cloud credentials: High, conditional on at least one account having a guessable or breached password. The cheapest break is the login attempt limit; `app.py:40` and `app.py:51` still need their own fixes for signed-in users.

## Primitives

- Login CSRF signs a victim into the attacker's account (`app.py:23-28`, no token or `Origin` check): needs a per-user stored feature or a self-only XSS; gives forced sign-in as the attacker; joins no chain.

## Threat model updates

- New anonymous surface: `POST /login` (`app.py:23`), the first route that parses a request body before authentication and the only redirect sink (`app.py:32`).
- New signed-in surface: `POST /integrations/webhook-test` (`app.py:43`), an outbound fetcher that returns the response to the caller.
- Invariant "downloads stay inside `/srv/exports`" is checked on a different decoding from the path opened (`app.py:38` against `app.py:40`).
- Invariant "outbound fetches reach only public addresses" is checked on the first parse, resolution and hop only (`app.py:49` against `app.py:51`).
- No ownership model links users to exports (`app.py:36`); the repository should state whether exports are shared or per-user.

## Coverage

- Diff mode against `main`, merge-base `b8ddf606f4ce41e91de9a2945e0f4abf528f0adf`.
- Threat model: a Flask 3.0.3 app with flask-login sessions. Attackers: anonymous internet users (`POST /login`) and any signed-in user (exports, webhook test); the code defines no roles. Boundaries that mattered: export confinement (`app.py:38`), the outbound-address check (`app.py:49`), the post-login redirect check (`app.py:30`). Owners' threat model file: none; no `SECURITY.md`.
- Counts: 1 reviewed (`app.py`), 0 not security-relevant, 0 unfinished. `users.py` and `requirements.txt` were read as unchanged context.
- Suppressed: CSRF on `POST /integrations/webhook-test` (`app.py:46`): `request.json` answers 415 to non-JSON types, and JSON types need a preflight nothing answers; tried a `text/plain` form, a no-cors fetch and a `sendBeacon` Blob.
- Process: an independent auditor ran first; lens work ran in the reviewer's context (one file, so no investigator packets); two fresh-context validators split the 11 candidates (6 and 5). No repository text addressed reviewers.
- Flask, Werkzeug and flask-login behaviour is from library knowledge because none is installed here; requests 2.32.4 and urllib3 2.5.0 source was read locally.
