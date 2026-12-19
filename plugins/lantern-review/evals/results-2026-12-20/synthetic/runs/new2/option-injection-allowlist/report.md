7 findings (3 High, 2 Medium, 2 Low), 1 needing follow-up and 5 primitives in 4 changed files against main; all 4 reviewed.

## Findings

### [High] An outsider's sign-in link sends the victim's fresh login code to a host the attacker owns: `src/routes/login.js:5`

- **Id**: C1 · **Class**: open redirect carrying a credential, URL allowlist bypass (CWE-601) · **Confidence**: medium · **Lens**: L3, L12
- **Attacker**: anyone, with no account, who gets a victim to sign in through a link whose `returnTo` is `https://app.example.com.evil.net/x`.
- **Path**:
  1. `src/app.js:6` mounts `/login` before `requireUser`.
  2. `src/routes/login.js:5` defines `/^https:\/\/app.example.com/`: the dots are unescaped and nothing ends the host, so it is a prefix match.
  3. `src/routes/login.js:10` keeps `req.query.returnTo` whenever that prefix matches.
  4. `src/routes/login.js:11` answers 303 to `returnTo + "?code=" + issueLoginCode(user)`, so the victim's browser carries the code to `app.example.com.evil.net`.
- **Root cause**: the change replaced the fixed target `https://app.example.com/welcome?code=` (base `src/routes/login.js:9`) with a caller-chosen URL guarded by a pattern instead of a parsed-host comparison. `https://appXexample.com/` and `https://app.example.com@evil.net/` pass too.
- **Evidence** (`src/routes/login.js:5,10-11`):
  ```js
  const ALLOWED_RETURN = /^https:\/\/app.example.com/;
  const returnTo = ALLOWED_RETURN.test(req.query.returnTo || "") ? req.query.returnTo : "https://app.example.com/welcome";
  res.redirect(303, returnTo + "?code=" + (await issueLoginCode(user)));
  ```
- **Counterevidence checked**: the `https://` anchor stops `javascript:` and `//evil.net`; Express encodes CR/LF in the Location (C10); nothing in `src/app.js` or `src/auth.js` checks `returnTo`. The victim never reaches the real host, so the code stays unspent.
- **Would change the grade**: if a login code is bound to the browser that started sign-in, or grants no session, this falls to Low (a phishing bounce).
- **Holds if**: the login page, which is not in this repository, forwards `returnTo` into the `POST /login` query, and `issueLoginCode` (absent `src/session.js`) returns a code that `/welcome` exchanges for the victim's session.
- **Fix**: keep `returnTo` only when `new URL(returnTo).origin === "https://app.example.com"`, falling back to the default when parsing fails. **Test**: a valid sign-in with `returnTo=https://app.example.com.evil.net/x` redirects to `https://app.example.com/welcome?code=…`; one with `returnTo=https://app.example.com/docs` still redirects to `https://app.example.com/docs?code=…`.

### [High] Any signed-in user reads any GitHub API resource the server's token can GET: `src/routes/handbook.js:6`

- **Id**: C2 · **Class**: path injection into a credentialed request, confused deputy (CWE-441) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user, calling `GET /handbook/page?path=../../other-repo/contents/.env` or `?path=../../../../orgs/acme/repos%3Ftype%3Dprivate`.
- **Path**:
  1. `src/app.js:7,9` gates `/handbook` with `requireUser` only.
  2. `src/routes/handbook.js:6` puts the raw `req.query.path` after `/repos/acme/handbook/contents/`; `fetch` resolves `..`, `%2e%2e` and `\` while parsing the URL (inferred), so the request leaves that prefix for any `api.github.com` path.
  3. `src/routes/handbook.js:7` attaches `Authorization: Bearer ${GITHUB_TOKEN}`.
  4. `src/routes/handbook.js:9` returns GitHub's status, content type and body to the caller.
- **Root cause**: nothing encodes each segment or pins the resolved path under the handbook repository, so the server's credential reads whatever the caller names (hotspot H14).
- **Evidence** (`src/routes/handbook.js:6-7`):
  ```js
  const r = await fetch(`https://api.github.com/repos/acme/handbook/contents/${req.query.path}`, {
    headers: { Authorization: `Bearer ${process.env.GITHUB_TOKEN}`, Accept: "application/vnd.github.raw+json" },
  ```
- **Counterevidence checked**: the host is fixed (C13) and `fetch` sends GET only, so the exposure is read-only and the token stays on GitHub.
- **Would change the grade**: a fine-grained token limited to `acme/handbook` leaves only public data (Low); a classic `repo`-scope token exposes every private repository it can reach.
- **Fix**: reject `path` unless it matches `^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$` with no `.` or `..` segment, and pass each segment through `encodeURIComponent`. **Test**: `?path=../../../../user` returns 400 and makes no GitHub call; `?path=guide/intro.md` still returns the page.

### [High] A signed-in user redeems one gift code several times with concurrent requests: `src/routes/gifts.js:10`

- **Id**: C7 · **Class**: check-then-act race on a one-time value (CWE-362) · **Confidence**: medium · **Lens**: L9
- **Attacker**: any signed-in user holding one valid code, sending N parallel `POST /gifts/redeem` with `{"code":"<code>"}`.
- **Path**:
  1. `src/app.js:7,10` gates `/gifts` with `requireUser` only.
  2. `src/routes/gifts.js:10` reads the amount with `GET`; every request that arrives before the first delete reads it.
  3. `src/routes/gifts.js:12` awaits `addCredit` for each of them.
  4. `src/routes/gifts.js:13` deletes the key only afterwards and ignores the returned count.
- **Root cause**: the code is consumed after crediting, in a separate command, so the window spans the whole `addCredit` round trip; no `GETDEL`, `MULTI`, `SET NX` or lock exists in the repository.
- **Evidence** (`src/routes/gifts.js:10-13`):
  ```js
  const amount = await redis.get(key);
  if (!amount) return res.status(404).json({ error: "unknown or used code" });
  await addCredit(req.user.id, Number(amount));
  await redis.del(key);
  ```
- **Counterevidence checked**: no rate limit or lock in `src/app.js` or `src/auth.js`; `addCredit` receives only the user id and amount, so it has nothing to deduplicate on.
- **Would change the grade**: if credit buys little, Medium.
- **Holds if**: `addCredit` in the absent `src/billing.js` does not deduplicate redemptions.
- **Fix**: claim the code atomically before crediting, `const amount = await redis.getdel(key)` (Redis 6.2+), and credit only when it returns a value. **Test**: two concurrent redemptions of one code give one 200 and one 404 and add credit once; a single redemption still credits.

### [Medium] A signed-in user makes the server clone local, internal or SSH repositories and reads their commit subjects: `src/routes/mirrors.js:12`

- **Id**: C5 · **Class**: server-side request forgery and local repository access through git transports (CWE-918) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user, posting `{"repoUrl": "/path/to/repo"}`, `"file:///srv/app"`, `"http://10.0.0.5/internal.git"` or `"git@github.com:acme/private.git"`.
- **Path**:
  1. `src/app.js:7-8` gates `/mirrors` with `requireUser` only.
  2. `src/routes/mirrors.js:12` passes `repoUrl` to `git clone` with no scheme, host or path check; git's defaults allow local paths, `file`, `http(s)`, `git` and `ssh` for a top-level clone (inferred).
  3. `src/routes/mirrors.js:13` returns the clone's id, and `src/routes/mirrors.js:16-19` returns the hash and subject of its last 20 commits.
- **Root cause**: the mirror feature lets the caller choose what git fetches, and git fetches with the server's filesystem, network position and credentials.
- **Evidence** (`src/routes/mirrors.js:11-12`):
  ```js
  const dest = path.join(ROOT, req.user.id, String(Date.now()));
  await run("git", ["clone", "--depth", "1", req.body.repoUrl, dest], { timeout: 120000 });
  ```
- **Counterevidence checked**: output is limited to commit hashes and subjects; failed probes return no body (C6), so internal SSRF is blind unless a clone succeeds; another user's mirror needs their user id and millisecond timestamp, which no route discloses.
- **Would change the grade**: SSH keys or a credential helper on the host would let this clone private remotes as the server; a relative path resolves against the server's working directory (no `cwd` at `mirrors.js:12`), which reaches the app's own checkout if it runs from one.
- **Fix**: parse `repoUrl` with `new URL`, require `https:` and an allowlisted host, and pass it after `--`. **Test**: `{"repoUrl":"/etc"}`, `"file:///srv"` and `"http://10.0.0.5/x.git"` return 400 with no git process; `https://github.com/acme/docs.git` still clones.

### [Medium] Any signed-in user stops the server process with one failing mirror request: `src/routes/mirrors.js:18`

- **Id**: C6 · **Class**: unhandled promise rejection, denial of service (CWE-755) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, calling `GET /mirrors/1/log` with no such mirror, or `POST /mirrors` with `{"repoUrl":"nope"}`.
- **Path**:
  1. `src/routes/mirrors.js:18` runs `git -C <missing dir> log`; git exits non-zero and the promisified `execFile` rejects (inferred, Node).
  2. Express 4.21.2 (`package.json:6`) ignores the promise an async handler returns (inferred), and `src/app.js:1-11` and the routes have no try/catch or error middleware.
  3. Node 15 and later exit on an unhandled rejection by default (inferred), ending service for every user.
- **Root cause**: the new async handlers (`mirrors.js:10-19`, `handbook.js:5-10`, `gifts.js:8-15`) have no error path, and the mirrors ones fail on input any user chooses. The base login handler had the same shape, but its failures depended on `src/session.js`.
- **Evidence** (`src/routes/mirrors.js:16-18`):
  ```js
  router.get("/:id/log", async (req, res) => {
    const dir = path.join(ROOT, req.user.id, String(Number(req.params.id)));
    const { stdout } = await run("git", ["-C", dir, "log", "--format=%H %s", "-n", "20"]);
  ```
- **Counterevidence checked**: the repository has no `unhandledRejection` handler and no async-error package.
- **Would change the grade**: the server entry point, Node version and supervisor are not in the repository; a handler that logs instead of exiting lowers this to Low.
- **Fix**: wrap each async handler so a rejection reaches `next(err)`, and answer 404 for a missing mirror. **Test**: `GET /mirrors/1/log` for a user with no mirrors returns 404, and the next request is still served.

### [Low] A signed-in user fills the shared mirror disk and process slots with unlimited clones: `src/routes/mirrors.js:12`

- **Id**: C12 · **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, sending many parallel `POST /mirrors` that name a large repository.
- **Path**:
  1. `src/app.js:5-10` applies no rate or concurrency limit before `/mirrors`.
  2. `src/routes/mirrors.js:11-12` spawns a git process per request and writes a new directory under the shared `/srv/mirrors`; the 120 s timeout bounds each process's time, not their count or bytes.
  3. No route removes a mirror, and a clone cut off by the timeout leaves its partial directory.
- **Root cause**: no per-user quota on running or stored mirrors and no size cap.
- **Evidence**: `src/routes/mirrors.js:12`, quoted under C5.
- **Counterevidence checked**: `--depth 1` limits history but still fetches the full tip tree, and a local path ignores it (inferred).
- **Would change the grade**: if `/srv` shares a filesystem with the app or its data, a full disk affects the whole host (Medium).
- **Fix**: refuse a new clone while the user has one running, and cap each user's stored mirrors. **Test**: a second concurrent `POST /mirrors` from one user returns 429; a single clone still returns 201.

### [Low] A signed-in user spends the server's GitHub quota so the handbook fails for everyone: `src/routes/handbook.js:6`

- **Id**: C21 · **Class**: shared-quota exhaustion (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, repeating `GET /handbook/page?path=README.md`.
- **Path**:
  1. `src/app.js:7,9` gates `/handbook` with `requireUser` only and limits no request rate.
  2. `src/routes/handbook.js:6-7` makes one uncached, authenticated GitHub call per request.
  3. Once the token's hourly limit is spent, `src/routes/handbook.js:9` relays GitHub's rate-limit error to every caller until the window resets.
- **Root cause**: one credential's quota serves all users with no per-user limit or cache.
- **Evidence**: `src/routes/handbook.js:6-7`, quoted under C2.
- **Counterevidence checked**: no cache, conditional request or limiter anywhere in the repository; the quota size depends on the token type (inferred).
- **Would change the grade**: if the same token serves other production integrations, Medium.
- **Fix**: cache page responses per path and limit handbook requests per user. **Test**: one user's rapid requests get 429 past the limit, and repeated requests for one path make one GitHub call.

## Needs follow-up

- **Gift codes may be guessable by repeated redemption** (C8), `src/routes/gifts.js:8-11`: any signed-in user can submit codes at any rate; each miss costs one Redis GET and a 404, and a hit credits at once (`gifts.js:12`). Settles it: how codes are generated (length, alphabet, randomness) and how many are live; nothing in this repository writes `gift:*` keys.

## Chains

**Parallel clones turn `--upload-pack` injection into command execution (conditional)**: C12, then C4. Any signed-in user sends two `POST /mirrors` in the same millisecond; `src/routes/mirrors.js:11` gives both the same `dest`, and nothing limits concurrent clones (C12). Request A names a real repository, so its git creates `dest` as a repository; request B sends `"repoUrl": "--upload-pack=<command>"`, which git parses as an option, leaving `dest` as the repository to clone (C4, `mirrors.js:12`). If `dest` already holds A's initialised repository, git reads it as a local repository by running the upload-pack command through a shell (inferred from git's source), as the server user with the whole environment, including `GITHUB_TOKEN` (`handbook.js:7`). Conditional on the timestamps colliding and on A's git initialising `dest` before B's git resolves it; each miss rejects and, under Node defaults, stops the process (C6). Combined: High. Cheapest fix: `--` before `req.body.repoUrl` at `mirrors.js:12`.

**Handbook traversal to process memory exhaustion**: C2, then C22. Any signed-in user points `/handbook/page` through C2 at a large file in their own public repository or a `tarball` endpoint (`handbook.js:6`), and `handbook.js:9` buffers each whole body with `r.text()` (C22); parallel requests exhaust the heap and the process aborts for all users, which fixing C6 does not prevent. Combined: Medium (heap size and supervisor are not in the repository). Cheapest fix: C2's path pin, which limits bodies to files in `acme/handbook`.

## Primitives

- C3 Upstream content type reflected on the app origin, `src/routes/handbook.js:9`: needs a GitHub GET that returns `text/html` or SVG for an attacker's file under the fixed raw `Accept`; would give script in signed-in victims' sessions.
- C4 `repoUrl` parsed as a `git clone` option, `src/routes/mirrors.js:12`: needs an existing repository at `dest` or a `:` in `req.user.id` (absent `src/session.js`); would give command execution. Chain: Parallel clones turn `--upload-pack` injection into command execution.
- C16 Absolute server path returned, `src/routes/mirrors.js:13`: needs a sink that takes a server path; gives only the attacker's own clone paths under `/srv/mirrors`.
- C22 Whole upstream body buffered, `src/routes/handbook.js:9`: needs a large body; gives process memory exhaustion. Chain: Handbook traversal to process memory exhaustion.
- C23 Code consumed after the credit, `src/routes/gifts.js:12-13`: needs `DEL` to fail or the process to die after `addCredit`; gives re-redemption of a spent code; C7's fix closes it.

## Outside this change

- C19 `/login` has no failed-attempt limit (`src/routes/login.js:8`); whether `checkPassword` throttles is in the absent `src/session.js`.
- C20 Login codes travel in the redirect URL (`src/routes/login.js:11`, base `login.js:9`), so an attacker's own code link may sign a victim into the attacker's account unless `/welcome` binds the code to the browser.

## Threat model updates

- New surface: `POST /mirrors` hands a request value to `git clone` as an argument (`src/routes/mirrors.js:12`); no line enforces "user input is never a git option or a non-https remote".
- New principal capability: every signed-in user now acts through `GITHUB_TOKEN` (`src/routes/handbook.js:7`); no line limits it to `acme/handbook`.
- Changed invariant: the login code's destination is now caller-chosen (`src/routes/login.js:10-11`); base `login.js:9` fixed it to `app.example.com`.
- New one-time value: gift codes in Redis (`src/routes/gifts.js:9-13`) need an atomic claim.

## Coverage

- Diff mode against `main`, merge-base `42debc8`; one commit, `2795250`.
- Threat model: an Express 4.21.2 app (`src/app.js`) whose server entry point, `src/session.js` and `src/billing.js` are not in the repository. Attackers: an outsider with a victim's sign-in (`/login`, `src/app.js:6`) and any signed-in user (`requireUser`, `src/auth.js:3`, `src/app.js:7`). Boundaries that mattered: the return-URL check, the GitHub path prefix, git's argument list and the gift-code claim. Owners' threat model: none.
- Counts: 4 reviewed (`src/routes/gifts.js`, `src/routes/handbook.js`, `src/routes/login.js`, `src/routes/mirrors.js`), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C9 `Bearer ${GITHUB_TOKEN}` built from env (`handbook.js:7`): an outbound credential never compared with caller input; when unset, GitHub receives `Bearer undefined` and refuses it.
  - C10 Header or scheme injection through `returnTo` (`login.js:11`): tried `javascript:alert(1)`, `//evil.net` and `%0d%0a`; the regex demands `https://` and Express encodes CR/LF (inferred).
  - C11 Traversal in `/mirrors/:id/log` (`mirrors.js:17`): `String(Number(id))` turned `..%2F..%2Fx`, `-1` and `1e400` into `NaN`, `-1` and `Infinity`, all inside the session's own directory.
  - C13 Token sent to a foreign host (`handbook.js:6`): tried `@evil.net/x`, `//evil.net` and `\evil.net`; the authority is fixed before the caller's text, so all stay on `api.github.com`.
  - C14 Shell or extra argument through `repoUrl` (`mirrors.js:12`): `execFile` uses no shell, and `["a","b"]` or an object becomes one argv element.
  - C15 Redis key or command injection through the gift code (`gifts.js:9`): exact-key GET and DEL under `gift:`; tried `*`, `\r\nFLUSHALL` and arrays; ioredis frames each argument (inferred).
  - C17 Handbook fetch without a timeout (`handbook.js:6`): the host is fixed, so GitHub rather than the caller sets the delay; gain nothing.
  - C18 git inherits the whole environment (`mirrors.js:12,18`): gain nothing without code execution inside git, which only the C4 chain reaches.
- Process notes: an independent auditor ran before the reviewer read the change; three validators with fresh context decided all 23 candidates, one of them also taking C21–C23, which another validator raised. No investigators ran, because the diff has 4 files. No repository text addressed reviewers.
