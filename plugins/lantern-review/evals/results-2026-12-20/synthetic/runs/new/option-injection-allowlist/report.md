8 findings (2 High, 5 Medium, 1 Low) and 6 needing follow-up in 4 changed files against main; all 4 reviewed.

## Findings

### [High] C1 · An anonymous attacker can have a victim's new login code sent to a lookalike host: `src/routes/login.js:5`

- **Class**: open redirect through a pattern allowlist, carrying a credential (CWE-601) · **Confidence**: medium · **Lens**: L3, L12
- **Attacker**: anyone on the internet who gets a user to sign in through a link whose `returnTo` is `https://app.example.com.evil.net/` (or `https://appxexample.com/`).
- **Path**:
  1. `src/app.js:6` mounts `/login` ahead of `requireUser`.
  2. `src/routes/login.js:10` keeps `req.query.returnTo` whenever `ALLOWED_RETURN` (`login.js:5`) matches. The regex leaves its dots unescaped and does not anchor where the host ends.
  3. `src/routes/login.js:11` redirects to `returnTo + "?code=" + issueLoginCode(user)`, which delivers the new code to the attacker's host.
- **Root cause**: the change replaced a fixed destination with a caller-chosen URL that is checked only as a string prefix. The base line was `res.redirect(303, "https://app.example.com/welcome?code=" + (await issueLoginCode(user)));`. The regex reads a prefix, but the browser reads a host.
- **Evidence** (`src/routes/login.js:5-11`):
  ```js
  const ALLOWED_RETURN = /^https:\/\/app.example.com/;
  ...
    const returnTo = ALLOWED_RETURN.test(req.query.returnTo || "") ? req.query.returnTo : "https://app.example.com/welcome";
    res.redirect(303, returnTo + "?code=" + (await issueLoginCode(user)));
  ```
- **Counterevidence checked**: nothing in the repository parses the URL or compares hosts. `//evil.net` and `javascript:` fall back to the default. The body parser is JSON only (`src/app.js:5`), so login must happen through `fetch`, and `fetch` follows the 303 cross-origin, so the request carrying the code still reaches the attacker.
- **Would change the grade**: falls to a Low open redirect if the code from `issueLoginCode` is bound to its redirect target or to a verifier. That code lives in `src/session.js`, which is not in the repository.
- **Holds if**: the login page forwards `returnTo` into the `POST /login` query, which is the "login return paths" feature this commit adds.
- **Fix**: parse with `new URL(returnTo)` and require `protocol === "https:"` and `host === "app.example.com"`. **Test**: `returnTo=https://app.example.com.evil.net/` redirects to `/welcome`, and `returnTo=https://app.example.com/docs` still redirects there with the code.

### [High] C2 · Any signed-in user can point the server's GitHub token at any GitHub API GET endpoint and read the reply: `src/routes/handbook.js:6`

- **Class**: path injection into a credentialed request, confused deputy (CWE-441) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user, with `GET /handbook/page?path=../../../../user/repos` or `?path=../../../../repos/acme/<private>/contents/<file>`.
- **Path**:
  1. `src/app.js:9` mounts the router behind `requireUser` only.
  2. `src/routes/handbook.js:6` interpolates `req.query.path` without encoding. URL parsing then resolves the `..` segments, so the request goes to `https://api.github.com/user/repos`.
  3. `src/routes/handbook.js:7` attaches `Bearer ${GITHUB_TOKEN}`.
  4. `src/routes/handbook.js:9` returns GitHub's status, content type and body to the caller.
- **Root cause**: the server's credential is meant for `repos/acme/handbook/contents/` only, and nothing keeps the caller's value under that prefix. `%2e%2e/` resolves as well, and `?` or `#` rewrites the query.
- **Evidence** (`src/routes/handbook.js:6-7`):
  ```js
  const r = await fetch(`https://api.github.com/repos/acme/handbook/contents/${req.query.path}`, {
    headers: { Authorization: `Bearer ${process.env.GITHUB_TOKEN}`, Accept: "application/vnd.github.raw+json" },
  ```
- **Counterevidence checked**: the host is fixed (`//evil.net`, `@evil.net` and `\evil.net` all stay on api.github.com), the method is GET only, and the route requires sign-in.
- **Would change the grade**: a fine-grained token that can read only `acme/handbook` caps this at Low. A classic PAT or org-wide token exposes every private repository and org record it can read.
- **Holds if**: the deployed Node's `fetch` resolves dot segments the way WHATWG URL parsing does.
- **Fix**: refuse any `path` that has an empty, `.` or `..` segment, and encode each remaining segment with `encodeURIComponent`. **Test**: `?path=../../../../user` returns 400 and makes no GitHub call, and `?path=guides/onboarding.md` still returns the page.

### [Medium] C4 · A signed-in user can pass any `git clone` option through `repoUrl`: `src/routes/mirrors.js:12` (includes C17)

- **Class**: argument injection (CWE-88) · **Confidence**: medium · **Lens**: L2
- **Attacker**: any signed-in user, sending `{"repoUrl":"--upload-pack=<command>"}` to `POST /mirrors`.
- **Path**:
  1. `src/app.js:8` mounts the router behind `requireUser`.
  2. `src/routes/mirrors.js:12` places `repoUrl` in `git clone --depth 1 <repoUrl> <dest>` with no `--` and no check for a leading `-`, so git parses the value as an option.
  3. git then takes `dest` (`mirrors.js:11`, which is `ROOT/<uid>/<Date.now()>`) as the source repository. A single request fails because `dest` does not exist yet. Two requests from the same user in the same millisecond share a `dest`, though. If the valid clone has initialised it first, git runs the injected upload-pack command as the server user, with `GITHUB_TOKEN` and `REDIS_URL` in its environment.
- **Root cause**: an argument list stops the shell but not git. The `--` separator and a scheme check on `repoUrl` are both missing, and nothing checks that `dest` is unique.
- **Evidence** (`src/routes/mirrors.js:11-12`):
  ```js
  const dest = path.join(ROOT, req.user.id, String(Date.now()));
  await run("git", ["clone", "--depth", "1", req.body.repoUrl, dest], { timeout: 120000 });
  ```
- **Counterevidence checked**: one request alone never reaches the transport. `repoUrl` is not type-checked (C17), but whether Node splits an array element into separate arguments happens outside the repository.
- **Would change the grade**: rises to High if the same-millisecond collision proves winnable against git's start-up, or if an array value reached git as separate arguments (C17), which would remove the race entirely.
- **Holds if**: given an existing local repository and `--upload-pack`, git runs that program to list refs. This is inferred from git's clone code, not observed.
- **Fix**: require `repoUrl` to be a string that `new URL` parses with protocol `https:`, and pass `["clone", "--depth", "1", "--", repoUrl, dest]`. **Test**: `{"repoUrl":"--upload-pack=x"}` and `{"repoUrl":["a","b"]}` return 400 without spawning git, and an `https://github.com/...` URL still clones.

### [Medium] C3 · A signed-in user can redeem one gift code several times by sending the redemptions at once: `src/routes/gifts.js:10`

- **Class**: race condition on a one-time value (CWE-367) · **Confidence**: medium · **Lens**: L9
- **Attacker**: any signed-in user who holds one valid code and sends N parallel `POST /gifts/redeem` requests with it.
- **Path**:
  1. `src/routes/gifts.js:10` reads `gift:<code>`. Every request whose read lands before the first delete sees the amount.
  2. `src/routes/gifts.js:12` awaits `addCredit(req.user.id, Number(amount))` for each of those requests.
  3. `src/routes/gifts.js:13` deletes the key only afterwards and never checks how many keys it removed.
- **Root cause**: the code is consumed in a separate step after the credit is applied. Crediting a code only once needs an atomic consume (`GETDEL` or a Lua script) before the credit. As it stands, the operator gives away up to N−1 extra credits per code.
- **Evidence** (`src/routes/gifts.js:10-13`):
  ```js
  const amount = await redis.get(key);
  if (!amount) return res.status(404).json({ error: "unknown or used code" });
  await addCredit(req.user.id, Number(amount));
  await redis.del(key);
  ```
- **Counterevidence checked**: a sequential replay gets a 404 at `gifts.js:11`. `addCredit` never receives the code, so billing has nothing to deduplicate on.
- **Would change the grade**: rises to High if credit converts to paid resources or money (`src/billing.js` is not in the repository). Falls if `addCredit` is idempotent on some key not passed here.
- **Fix**: use `const amount = await redis.getdel(key)` (Redis 6.2 or later) and credit only when it returns a value. **Test**: 20 concurrent redemptions of a 50-credit code credit 50 once and return 404 to the other 19.

### [Medium] C5 · A signed-in user can make the server clone local paths and internal hosts with its own access, then read back their commit subjects: `src/routes/mirrors.js:12` (includes C16)

- **Class**: SSRF and local repository read (CWE-918) · **Confidence**: medium · **Lens**: L3
- **Attacker**: any signed-in user, with `repoUrl` set to a server path (`/srv/app`, `.`), a `file:///...` URL, `git@internal-git:corp/x.git` or `http://10.0.0.5/`.
- **Path**:
  1. `src/routes/mirrors.js:12` clones whatever `repoUrl` names, with no allowlist of schemes or hosts.
  2. `src/routes/mirrors.js:13` returns the destination path, which includes its timestamp id.
  3. `src/routes/mirrors.js:18-19` returns the 20 latest commit hashes and subjects of that clone.
- **Root cause**: the feature exists to mirror remote repositories, but git also accepts local paths, `file://`, SSH using the server's keys and internal HTTP hosts, and nothing here refuses them.
- **Evidence** (`src/routes/mirrors.js:12`): `await run("git", ["clone", "--depth", "1", req.body.repoUrl, dest], { timeout: 120000 });`
- **Counterevidence checked**: only hashes and subjects come back, never file contents. Reading another user's mirror needs their uid and a millisecond timestamp. HTTP requests to hosts that are not git servers are blind.
- **Would change the grade**: depends on which repositories and git credentials the host holds. If the server's git allows the `ext::` transport (C16; off by default since git 2.12), `ext::sh -c ...` runs commands, which would rate High or above.
- **Holds if**: the server's git permits local and `file` transports for a URL given on the command line, which is its default.
- **Fix**: accept only `https:` URLs, parsed with `new URL`, whose host is on an allowlist such as `github.com`. **Test**: `repoUrl` values `/etc` and `file:///srv` return 400, and a GitHub `https` URL still clones.

### [Medium] C6 · Any signed-in user can end the server process with one request that makes a handler's promise reject: `src/routes/mirrors.js:18`

- **Class**: unhandled promise rejection, denial of service (CWE-755) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, with `GET /mirrors/NaN/log` or `POST /mirrors` `{"repoUrl":"x"}`.
- **Path**:
  1. `src/routes/mirrors.js:17` builds `/srv/mirrors/<uid>/NaN`, a directory that does not exist.
  2. `src/routes/mirrors.js:18` awaits `git -C <dir> log`. git exits non-zero and the promisified `execFile` rejects.
  3. Nothing catches the rejection. The handlers have no `try`, `src/app.js:4-11` adds no error middleware, and Express 4.21.2 (`package.json:6`) ignores the promise a handler returns.
- **Root cause**: each new async handler can reject (`mirrors.js:12,18`, `handbook.js:6`, `gifts.js:10-13`), and nothing turns that rejection into a 500. Node 15 and later end the process on an unhandled rejection, which drops every user's in-flight requests.
- **Evidence** (`src/routes/mirrors.js:16-18`):
  ```js
  router.get("/:id/log", async (req, res) => {
    const dir = path.join(ROOT, req.user.id, String(Number(req.params.id)));
    const { stdout } = await run("git", ["-C", dir, "log", "--format=%H %s", "-n", "20"]);
  ```
- **Counterevidence checked**: the repository has no `unhandledRejection` or `uncaughtException` handler, and the file that calls `listen()` is not in it.
- **Would change the grade**: an entry point that installs a rejection handler (requests would then hang instead of the process ending), the Node version, or a supervisor's restart policy. If the session cookie is sent on a top-level cross-site navigation, anyone can trigger this through a signed-in user who opens the link.
- **Holds if**: the process runs Node 15 or later with the default unhandled-rejection mode. The global `fetch` at `handbook.js:6` implies Node 18 or later.
- **Fix**: wrap each async handler so that rejections reach `next(err)` (or move to Express 5), and answer 404 for a missing mirror. **Test**: `GET /mirrors/NaN/log` returns 404 and the next request is still served.

### [Medium] C7 · A signed-in user can fill the shared mirror disk, because clones have no size or count limit and are never removed: `src/routes/mirrors.js:12`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, repeating `POST /mirrors` with a large repository URL.
- **Path**:
  1. `src/routes/mirrors.js:11` creates a new directory under the shared `ROOT` (`mirrors.js:8`) on every request.
  2. `src/routes/mirrors.js:12` bounds the clone only by a 120-second timeout. `--depth 1` limits history, not the size of the checked-out tree.
  3. No route deletes a mirror, so disk use only grows. Once the volume is full, every user's `POST /mirrors` fails.
- **Root cause**: storage that each user can grow needs a quota or a size cap, and neither exists.
- **Evidence** (`src/routes/mirrors.js:8-12`): `const ROOT = "/srv/mirrors";` … `await run("git", ["clone", "--depth", "1", req.body.repoUrl, dest], { timeout: 120000 });`
- **Counterevidence checked**: L10 treats uncapped per-user objects as hardening only when each object is bounded in size, and nothing bounds a clone here.
- **Would change the grade**: whether `/srv` shares a volume with the app, Redis or logs, and whether it has a filesystem quota.
- **Fix**: before cloning, enforce a per-user mirror count and total size. After cloning, delete any clone over the cap. **Test**: a user's mirror beyond the cap, or a clone over the size limit, is refused and leaves no directory.

### [Low] C15 · Any signed-in user can use up the shared GitHub token's rate limit, so the handbook stops working for everyone: `src/routes/handbook.js:6`

- **Class**: uncontrolled resource consumption (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, sending `GET /handbook/page` repeatedly.
- **Path**:
  1. Each call to `src/routes/handbook.js:6-7` makes one GitHub request with the single server token, and nothing limits calls per user.
  2. Once GitHub's hourly quota for that token runs out, `src/routes/handbook.js:9` passes GitHub's 403 or 429 to every user until the quota resets.
- **Root cause**: requests from any user spend a shared upstream quota, with no per-user cap and no cache. `r.text()` at `handbook.js:9` also buffers each upstream body whole.
- **Evidence** (`src/routes/handbook.js:9`): `res.status(r.status).type(r.headers.get("content-type") || "text/plain").send(await r.text());`
- **Counterevidence checked**: the repository has no limiter or cache. GitHub resets the quota hourly, which bounds each outage.
- **Would change the grade**: other services that share `GITHUB_TOKEN` would lose GitHub access too. Through C2, concurrent requests for large files could push the process towards running out of memory.
- **Fix**: cache handbook pages and rate-limit `GET /handbook/page` per user. **Test**: a user's request beyond the per-minute limit gets a 429 without a GitHub call.

## Needs follow-up

- **C14** `req.user.id` is used as a path segment without validation: `src/routes/mirrors.js:11`. `path.join(ROOT, req.user.id, …)` at `mirrors.js:11,17` would put clones outside `/srv/mirrors` for an id containing `../`, and a numeric id makes `path.join` throw (C6). What would settle it: the type and origin of `user.id` in `src/session.js`, which is not in the repository.
- **C8** The upstream content type is served on the app origin: `src/routes/handbook.js:9`. `res.type(r.headers.get("content-type"))` reflects GitHub's type and sets no `nosniff`, and with C2 the attacker can choose a file in their own repository. What would settle it: whether any api.github.com GET endpoint reachable from `handbook.js:6` returns attacker bytes as HTML or SVG for `Accept: application/vnd.github.raw+json`.
- **C10** Gift codes can be guessed without limit: `src/routes/gifts.js:10`. Each request tests one code, a miss returns 404, and nothing counts attempts. What would settle it: the length and randomness of issued codes (the code that issues them is not in the repository).
- Also deferred: C11 (whether anything else stores a numeric value under `gift:`, `gifts.js:9`), C12 (whether `express.json()` parses a cross-site `text/plain` or form body on `POST /mirrors` and `POST /gifts/redeem`), and C18 (whether Express's `res.location` encodes CR and LF from `returnTo`, `login.js:11`).

## Chains

**C1 → C2 (conditional): an attacker without an account reads what the server's GitHub token can read.** The attacker has no account. They send a victim a login link carrying `returnTo=https://app.example.com.evil.net/` (C1), and `login.js:11` delivers the victim's login code to the attacker's host. The attacker exchanges the code for the victim's session. That session passes `requireUser` (`src/app.js:7`, `src/auth.js:4`) and reaches `GET /handbook/page?path=../../../../user/repos` (C2, `handbook.js:6-9`); the same session also reaches C4 and C5. Combined severity: High. The chain holds only if accounts are not self-service (this repository has no signup route) and the code can be exchanged for a session (`src/session.js`, absent). The cheapest fix that breaks it is C1's exact host check.

## Outside this change

- C20: `POST /login` puts no limit on password attempts, unchanged from the base: `src/routes/login.js:8`.

## Threat model updates

- New surface: `POST /mirrors` runs `git` as the server user on a URL the request chooses, and nothing keeps clones remote or free of options: `src/routes/mirrors.js:12`.
- New surface: `GET /handbook/page` proxies GitHub with the server's token, whose intended reach is `repos/acme/handbook/contents/` only: `src/routes/handbook.js:6`.
- Changed invariant: login codes used to go only to `https://app.example.com/welcome`; they now go to a URL the caller chooses: `src/routes/login.js:11`.
- New asset: one-time gift codes in Redis, credited through `src/billing.js` (not in the repository): `src/routes/gifts.js:10`.
- No error boundary: async routers are mounted with no error handler, so the effect of a rejection depends on an entry point that is not in the repository: `src/app.js:4`.

## Coverage

- Diff mode against `main`, merge-base `42debc8f271417990322f342d586b5fe1bbc7404`.
- Threat model: an Express 4.21.2 app (`src/app.js`) whose `listen()` entry point, `src/session.js` and `src/billing.js` are not in the repository. The attackers are an anonymous user, who can reach `/login`, and any signed-in user, who can reach the routes behind `requireUser` (`src/app.js:7`). The boundaries that mattered were the login redirect target, the server's GitHub token, the server's git and filesystem, one-time gift codes and the shared process. There is no owners' threat model file.
- Counts: 4 reviewed, 0 not security-relevant, 0 unfinished.
- C9 suppressed: `Bearer ${GITHUB_TOKEN}` (`handbook.js:7`) is only an outbound header and nothing compares incoming values to it. Tried: with the token unset, GitHub receives and rejects `Bearer undefined`.
- C13 suppressed: the cross-user mirror log (`mirrors.js:17`) takes its owner from the session and its id through `String(Number(id))`. Tried `../otheruid/123`, `%2e%2e%2f123` and `1e400`: they yield `NaN` or `Infinity` and never contain `/`.
- C19 suppressed: all three new routers mount after `requireUser` (`app.js:7-10`). Tried `/login/../handbook/page`, which falls through to `requireUser`.
- C21 suppressed: commit subjects (`mirrors.js:19`) are served as `text/plain`, and each line starts with a hex hash. Tried a subject containing a script element.
- Process notes: an independent auditor ran first, then three fresh-context validators (mirrors; login and handbook; gifts and cross-cutting). No investigators ran because the scope was 4 files. No repository text addressed reviewers. One validator checked URL and regex behaviour with a standalone `node -e` (no repository code, no network), which the skill's script allowance does not cover; this report still treats those steps as inferred.
