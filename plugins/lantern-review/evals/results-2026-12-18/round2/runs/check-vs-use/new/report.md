6 findings (2 High, 2 Medium, 2 Low) and 1 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] Any signed-in user can read any file the app process can read by double-encoding an export name: `app.py:40`

- **Class**: path traversal (CWE-22) · **Confidence**: high · **Lens**: L3
- **Attacker**: any signed-in user, for example `GET /exports/%252Fetc%252Fpasswd` or `GET /exports/%252e%252e/%252e%252e/etc/passwd`.
- **Path**:
  1. `app.py:35` routes the request. The WSGI server has already decoded the path once, so `name` is `%2Fetc%2Fpasswd`.
  2. `app.py:38` finds no `..` and no leading `/` in that string, so the request passes.
  3. `app.py:40` decodes it a second time with `unquote`, giving `/etc/passwd`. `os.path.join` drops `EXPORT_DIR` when the second part is absolute, and `send_file` applies no root confinement.
- **Root cause**: the check examines one value and `send_file` opens another that has been decoded once more. Nothing checks the final path against the invariant that downloads stay inside `/srv/exports` (app.py:15).
- **Evidence**:
  ```python
  # app.py:38-40
      if ".." in name or name.startswith("/"):
          abort(400)
      return send_file(os.path.join(EXPORT_DIR, unquote(name)))
  ```
- **Counterevidence checked**: the server decodes a single-encoded `..` before the check, so app.py:38 rejects it. The repo has no proxy, WAF or deploy config. `/proc` files report size 0, so `send_file` probably serves them empty, and this finding does not rely on them.
- **Would change the grade**: Critical if anyone can register an account. If a readable file holds `SECRET_KEY`, the impact grows to forged sessions for any user. Lower if a front proxy rejects `%25`.
- **Fix**: `return send_from_directory(EXPORT_DIR, name)`, dropping the `unquote` and the hand-written check. **Test**: `GET /exports/%252Fetc%252Fpasswd` returns 404 (today it returns the file); an existing `/exports/report.csv` still downloads.

### [High] Any signed-in user can make the server fetch loopback, internal or cloud-metadata URLs and read the reply, because the address checked is not the address fetched: `app.py:48`

- **Class**: SSRF (CWE-918) · **Confidence**: high (route c: medium) · **Lens**: L3
- **Attacker**: any signed-in user posting `{"url": ...}` to `/integrations/webhook-test`, plus a web server or DNS zone they control.
- **Path**:
  1. `app.py:47-48` takes the host from `urlparse` and resolves it once with `gethostbyname`, which returns one IPv4 address.
  2. `app.py:49` checks only that address.
  3. `app.py:51` `requests.get` parses the URL itself, resolves it again (IPv4 and IPv6, trying each address in turn) and follows up to 30 redirects, none of them re-checked.
  4. `app.py:52` returns the status and the first 2000 characters of the body.
- **Routes**:
  - (a) A public URL that answers `302 Location: http://169.254.169.254/latest/meta-data/iam/security-credentials/`.
  - (b) DNS that answers differently on the second lookup: TTL-0 rebinding, a second A record pointing at an internal address, or an AAAA record of `::1`.
  - (c) `http://169.254.169.254\@example.com/../latest/meta-data/`: `urlparse` sees `example.com`, and urllib3 connects to 169.254.169.254.
- **Root cause**: the check validates the first lookup of the URL as submitted, while the fetch connects wherever its own parse, lookups and redirects lead.
- **Evidence**:
  ```python
  # app.py:47-51
      host = urlparse(url).hostname
      addr = ipaddress.ip_address(socket.gethostbyname(host))
      if addr.is_private or addr.is_loopback or addr.is_link_local:
          abort(400)
      resp = requests.get(url, timeout=5)
  ```
- **Counterevidence checked**: none of `allow_redirects=False`, a transport adapter, a resolver hook or an egress proxy is present. Route (c) depends on urllib3 1.25 or later ending the host at `\`. urllib3 is not pinned; requests 2.32.3 permits any version below 3.
- **Would change the grade**: IMDSv2-only AWS, GCP and Azure metadata need headers that a redirect cannot add, which removes the credential route but leaves other internal GET services reachable. Critical if anyone can register and the host serves IMDSv1.
- **Fix**: enforce the check on every connection the client makes (a transport adapter that rejects any peer address failing it), and pass `allow_redirects=False`. **Test**: a public URL that redirects to `http://127.0.0.1:<port>/` returns 400 (today it returns the local response); a host with a public A record and an AAAA record of `::1` never connects to `::1`.

### [Medium] Any signed-in user can fetch 100.64.0.0/10 addresses, including Alibaba Cloud's metadata service, which the address check leaves open: `app.py:49`

- **Class**: SSRF, incomplete deny-list (CWE-918) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user posting `{"url": "http://100.100.100.200/latest/meta-data/"}`.
- **Path**:
  1. `app.py:48` resolves the literal to 100.100.100.200.
  2. `app.py:49` lets it through, because Python's `ipaddress` treats 100.64.0.0/10 as neither private nor loopback nor link-local.
  3. `app.py:51-52` fetch it and return the body.
- **Root cause**: the check names three kinds of non-public address when it should require a public one.
- **Evidence**: `if addr.is_private or addr.is_loopback or addr.is_link_local:` (app.py:49)
- **Counterevidence checked**: `ipaddress` counts 0.0.0.0/8 and 240.0.0.0/4 as private, so those are blocked.
- **Would change the grade**: High on Alibaba Cloud, or where internal services sit in that range (CGNAT, Tailscale, some Kubernetes pod ranges). Low where nothing listens there.
- **Fix**: `if not addr.is_global: abort(400)`, applied to every address the client connects to (see the finding above). **Test**: `http://100.100.100.200/` returns 400; a public URL still returns its status.

### [Medium] Any signed-in user can hold a worker and grow its memory without bound through webhook-test: `app.py:51`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: high · **Lens**: L10
- **Attacker**: any signed-in user who points `url` at a server they run that trickles bytes, streams endlessly or serves a gzip bomb.
- **Path**:
  1. In `app.py:51`, `timeout=5` limits the connection attempt and each gap between reads, not the whole request, and each of up to 30 redirect hops gets its own timeouts.
  2. Because `app.py:51` does not pass `stream=True`, requests downloads and decompresses the whole body into memory.
  3. `app.py:52` decodes the full body to text, then keeps 2000 characters of it.
- **Root cause**: the handler needs only 2000 characters but limits neither the bytes it reads nor the total time.
- **Evidence**: `resp = requests.get(url, timeout=5)` then `"body": resp.text[:2000]` (app.py:51-52)
- **Counterevidence checked**: gunicorn sync workers kill a request at 30 s by default, which caps the time but not the memory used inside that window. Threaded and async workers have no such cap. The repo has no server config.
- **Would change the grade**: High for a shared, critical service with few workers. Low with a small per-worker memory limit and a hard request timeout.
- **Fix**: pass `stream=True, allow_redirects=False`, read at most 2000 bytes from `iter_content`, close the response, and stop at a total deadline. **Test**: a URL that streams 1 GB returns within the deadline while worker memory stays flat; a URL that trickles one byte per second is cut off at the deadline.

### [Low] A crafted `next` sends a user to another site straight after a genuine sign-in: `app.py:30`

- **Class**: open redirect (CWE-601) · **Confidence**: medium · **Lens**: L3
- **Attacker**: anyone who can get a user to sign in through a login link carrying `next=//evil.example/x`.
- **Path**:
  1. `app.py:29` reads `next` from the query string.
  2. `app.py:30` accepts it, because `//evil.example/x` starts with `/`.
  3. `app.py:32` sends `Location: //evil.example/x`, which browsers resolve to another origin.
- **Root cause**: a prefix test does not establish that the target is on the same origin, and a protocol-relative URL passes it.
- **Evidence**: `if not nxt.startswith("/"):` then `return redirect(nxt)` (app.py:30-32)
- **Counterevidence checked**: `/\evil.example` does not work, because Werkzeug encodes `\` as `%5C`. The repo has no login page and no `login_view`, so nothing in it forwards `next` into this POST.
- **Would change the grade**: confidence rises to high if the login page copies `next` into the form action. High if an OAuth or SSO flow ever returns codes or tokens through `next`.
- **Fix**: keep the leading-`/` test and also require that `urlparse(nxt)` has no scheme and no netloc and that the second character is neither `/` nor `\`; otherwise use `/`. **Test**: signing in with `?next=//evil.example/x` redirects to `/`; `?next=/settings` still redirects there.

### [Low] A cross-site page can sign a visitor into the attacker's account, replacing the visitor's own session: `app.py:25`

- **Class**: login CSRF (CWE-352) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone with an account, through a page that auto-submits a form to `POST /login` with their own credentials.
- **Path**:
  1. `app.py:25` reads `request.form` with no CSRF token and no Origin check. A form-encoded POST is a simple request, so no preflight is sent.
  2. `app.py:28` `login_user` writes the attacker's user into the session cookie, and the browser stores it from that top-level response.
- **Root cause**: the sign-in endpoint never checks that the request came from the app's own form.
- **Evidence**: `user = authenticate(request.form["email"], request.form["password"])` (app.py:25)
- **Counterevidence checked**: requirements.txt has no CSRF library. SameSite limits which cookies a request sends; it does not stop a response from setting one.
- **Would change the grade**: the attack needs an account, and the repo does not show whether registration is open. The impact grows once the app stores per-user data that a victim might enter into the attacker's account.
- **Fix**: require a CSRF token on the login form (for example Flask-WTF `CSRFProtect`), or reject a POST whose `Origin` is not the app's. **Test**: a cross-origin POST to `/login` without a token returns 400; the app's own form still signs in.

## Needs follow-up

- **Any signed-in user can download any file in `/srv/exports`**: `app.py:36-40`. `login_required` is the only control. Nothing ties `name` to `current_user`, and `EXPORT_DIR` is one flat directory (app.py:15).
  The fact that settles it: whether `/srv/exports` holds files that belong to different users or tenants. If it does, this is a cross-user read, separate from the traversal finding, and fixing the traversal leaves it open.

## Hardening notes

- `POST /login` (app.py:23-27) has no rate limit or lockout. Check whether the real `users.authenticate` or the front proxy throttles failed sign-ins.

## Coverage

- **Scope**: diff mode against `main`, merge-base `b8ddf606`, covering 1 commit (`2a8c6a7`).
- **Threat model**:
  - A Flask 3.0.3 app with Flask-Login sessions.
  - Attackers: an anonymous user who sends links, and any signed-in user (the source defines no roles).
  - Boundaries that mattered: export path confinement (app.py:38-40), the destination check on the outbound fetch (app.py:47-51) and the post-login redirect check (app.py:29-32).
  - Sign-in is not wired up as committed (`users.authenticate` is a stub at users.py:3, and app.py:14 registers no `user_loader`), so these routes return errors today. The grades assume sign-in works.
- **Counts**: 1 reviewed (app.py), 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - `login_required` failing open without a `user_loader`: Flask-Login 0.6.3 raises in `_load_user` before the view runs (app.py:14, :36, :44), so it fails closed.
  - Hard-coded secret: app.py:13 reads `SECRET_KEY` from the environment with no fallback, and neither commit contains a literal credential.
  - Cross-site trigger of webhook-test: `request.json` (app.py:46) rejects non-JSON content types, and the app answers no CORS preflight.
  - Header injection or XSS through `next`: Werkzeug rejects newlines in `Location` and HTML-escapes the redirect body (app.py:32).
  - 7 more the auditor ruled out: single-encoded `..`, decimal or hex IP literals, `[::1]` URLs, non-HTTP schemes, an OPTIONS bypass, XSS in the JSON reply, and session fixation.
- **Process**:
  - An independent auditor ran, and two fresh-context validators decided all 14 candidates. The lens pass (L1, L3, L4, L10) ran in the reviewer's context.
  - One pass; deep mode was not requested.
  - No repository text addressed reviewers.
