6 findings (3 High, 1 Medium, 2 Low) in 5 changed files against main; all 5 reviewed.

### [High] An anonymous caller passes every `getUser` check as admin `local-admin` whenever `SKIP_AUTH` holds any value, including `false`: `lib/session.ts:8`

- **Id**: C1 · **Class**: authentication bypass through a development switch that fails open (CWE-288) · **Confidence**: medium · **Lens**: L1
- **Attacker**: an anonymous internet caller, with no cookie, sending any request to a route that calls `getUser`.
- **Path**:
  1. `app/api/invites/accept/route.ts:7` calls `getUser(req)`.
  2. `lib/session.ts:8` tests `process.env.SKIP_AUTH` for truthiness. The strings `"false"`, `"0"` and `"no"` are all truthy.
  3. `lib/session.ts:9` returns `{ id: "local-admin", role: "admin" }` before the cookie read (`:11`) and `jwtVerify` (`:13`) run.
  4. `app/api/invites/accept/route.ts:8` passes, and `:12` writes memberships for the one shared `local-admin` identity.
- **Root cause**: the change adds a sign-in bypass that any non-empty value turns on, with no `NODE_ENV` gate. The repository's own production settings set `SKIP_AUTH=false` at `deploy/production.env:5`, and the comment at `:4` reserves `true` for local machines, so the documented production value switches the bypass on.
- **Evidence**: `lib/session.ts:8-9` and `deploy/production.env:5`:
  ```ts
  if (process.env.SKIP_AUTH) {
    return { id: "local-admin", role: "admin" };
  ```
  ```
  SKIP_AUTH=false
  ```
- **Counterevidence checked**: Next.js loads `.env*` files from the project root, not `deploy/production.env`, and no script or `vercel.json` entry loads that file. When `SKIP_AUTH` is unset or empty, the JWT path runs. Only one `getUser` caller is in the repository.
- **Would change the grade**: Critical if any real-data environment carries `SKIP_AUTH=false` as the file prescribes. A hardening note if the variable is unset everywhere. Every other `getUser` caller in the deployed app inherits the bypass.
- **Holds if**: a deployed Vercel environment has `SKIP_AUTH` set to any non-empty value.
- **Fix**: remove the switch, or enable it only when `SKIP_AUTH === "true"` and `NODE_ENV === "development"`. **Test**: `getUser` with `SKIP_AUTH="false"` and no cookie returns `null`. With `SKIP_AUTH="true"` and `NODE_ENV="production"`, it returns `null` as well.

### [High] A signed-in user mints an invite for any organisation and any role when `INVITE_SIGNING_KEY` is unset, because the key falls back to a committed literal: `lib/invites.ts:4`

- **Id**: C2 · **Class**: hard-coded fallback signing key leading to forged invites (CWE-798) · **Confidence**: medium · **Lens**: L4, L1
- **Attacker**: any signed-in user who has read the source. They POST `{"token": base64url({"orgId":"<target>","role":"admin"}) + "." + HMAC-SHA256 under the literal}` to `/api/invites/accept`.
- **Path**:
  1. `lib/invites.ts:4` uses the literal (prefix `orbit-`) whenever `INVITE_SIGNING_KEY` is unset or empty.
  2. `app/api/invites/accept/route.ts:10` hands the token to `readInvite`. `lib/invites.ts:16-18` recomputes the MAC with the same literal, so the forged MAC matches.
  3. `lib/invites.ts:20` returns the attacker's `orgId` and `role`.
  4. `app/api/invites/accept/route.ts:12` creates a membership in that organisation with that role.
- **Root cause**: the sibling secrets fail closed through `requireEnv` (`lib/invites.ts:5`, `lib/session.ts:5`, `lib/env.ts:3`). This key silently runs with a public value instead, so a missing variable raises no error.
- **Evidence**: `lib/invites.ts:4` (literal truncated): `const SIGNING_KEY = process.env.INVITE_SIGNING_KEY || "orbit-…";`
- **Counterevidence checked**: `deploy/production.env:1` says secrets live in the Vercel project, so the key may be set. The HMAC check itself is timing-safe and length-checked. The attacker must know the target `orgId`, which is trivial when raising their own role, because the body of their own invite carries it.
- **Would change the grade**: Critical if any deployment runs without `INVITE_SIGNING_KEY`. A hardening note if the key is set in every environment.
- **Holds if**: a deployment serving this route lacks `INVITE_SIGNING_KEY`.
- **Fix**: `const SIGNING_KEY = requireEnv("INVITE_SIGNING_KEY")`. Setting a real key also invalidates every invite signed with the literal. **Test**: loading `lib/invites` with `INVITE_SIGNING_KEY` unset throws `INVITE_SIGNING_KEY is not set` instead of verifying literal-signed tokens.

### [High] An anonymous caller revokes every organisation's API keys by sending `Authorization: Bearer undefined` when `CRON_SECRET` is unset: `app/api/cron/rotate-keys/route.ts:4`

- **Id**: C3 · **Class**: authentication against a missing secret (CWE-287) · **Confidence**: medium · **Lens**: L1, L12, Vercel defaults
- **Attacker**: an anonymous caller sending `GET /api/cron/rotate-keys` with the header `Authorization: Bearer undefined`. The request can be repeated.
- **Path**:
  1. `vercel.json:2` registers the path. Vercel routes it publicly, and there is no middleware.
  2. `app/api/cron/rotate-keys/route.ts:4` builds the expected value from `process.env.CRON_SECRET`. When the variable is unset, that value is `Bearer undefined`.
  3. `app/api/cron/rotate-keys/route.ts:7-10` sets `revokedAt` on every key of every organisation, and `:11` returns the organisation count.
- **Root cause**: no presence check runs before the comparison, although `lib/env.ts:1-5` exists for exactly that. Vercel sends the bearer only when `CRON_SECRET` is set, so a deployment without it shows no error before the first run on 2027-01-01. The `!==` comparison is also not constant-time; the same fix covers it.
- **Evidence**: `app/api/cron/rotate-keys/route.ts:4`: ``if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {``
- **Counterevidence checked**: a missing header gets a 401. An empty `CRON_SECRET` fails closed, because the trailing space is trimmed from the header (inferred). A browser cannot attach the header from another site (C14).
- **Would change the grade**: Critical if production, or a preview deployment that shares the production database, lacks `CRON_SECRET`. A hardening note if it is set everywhere.
- **Holds if**: a deployment serving this route has no `CRON_SECRET`.
- **Fix**: read the secret with `requireEnv("CRON_SECRET")` inside the handler, and compare with `timingSafeEqual` over equal-length buffers. **Test**: with `CRON_SECRET` unset, `Bearer undefined` gets a non-2xx response and revokes no key.

### [Medium] Anyone holding an invite link, including a member an admin removed, joins the organisation at the link's role at any time and as often as they like: `lib/invites.ts:9`

- **Id**: C4 · **Class**: non-expiring, reusable invitation token (CWE-613) · **Confidence**: medium · **Lens**: L1, L9
- **Attacker**: a signed-in user holding any invite token ever issued for the organisation, such as a removed member or anyone a link was forwarded to.
- **Path**:
  1. `lib/invites.ts:9-11` MACs only `{orgId, role}`. There is no expiry, nonce or invitee, so one organisation and role always produce the same token.
  2. `lib/invites.ts:16-20` checks only the MAC. Nothing records or consumes the invite.
  3. `app/api/invites/accept/route.ts:12` grants membership to whoever is signed in.
- **Root cause**: an invitation should be a one-time, addressed and revocable grant. This one is a permanent bearer credential, and the only way to revoke it is to rotate the global key, which voids every organisation's invites. Concrete damage: a removed member re-posts their old token and regains membership, and with it the organisation's data.
- **Evidence**: `lib/invites.ts:9`: `const body = Buffer.from(JSON.stringify({ orgId, role })).toString("base64url");`
- **Counterevidence checked**: `signInvite` has no caller in the repository, so the code does not show whether invites are personal or deliberately shareable links. The schema is not in the repository, and a unique constraint or ban list there could block a re-join.
- **Would change the grade**: High if admin-role links are sent routinely. Low if links are documented as shareable and removal blocks re-creating the row.
- **Fix**: store each invite with its organisation, role, invitee email, `expiresAt` and `usedAt`, and sign only its id. Consume it with a conditional update (`usedAt IS NULL AND expiresAt > now()`, checking the row count) and match the invitee. **Test**: the second acceptance of one token, from any account, is refused. An expired token is refused.

### [Low] A website that a signed-in user visits can join that user to the attacker's organisation: `app/api/invites/accept/route.ts:9`

- **Id**: C5 · **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: a cross-site page holding a valid invite to an organisation the attacker runs. The victim is signed in to the app.
- **Path**:
  1. `app/api/invites/accept/route.ts:6` is a state-changing POST that only the session cookie authenticates (`lib/session.ts:11`).
  2. `app/api/invites/accept/route.ts:9` `req.json()` parses the body whatever its Content-Type (inferred), so a `text/plain` form yielding `{"token":"T","x":"="}` needs no preflight.
  3. `app/api/invites/accept/route.ts:12` creates the victim's membership.
- **Root cause**: there is no `Origin`, `Referer` or CSRF-token check, and route handlers do not get the origin check Next.js applies to Server Actions (inferred). Concrete damage: the victim's account becomes a member of the attacker's organisation without consent.
- **Evidence**: `app/api/invites/accept/route.ts:9`: `const { token } = await req.json();`
- **Counterevidence checked**: the code that sets the cookie is not in the repository. `SameSite=Lax` blocks the attack outside Chromium's two-minute Lax+POST window.
- **Would change the grade**: a hardening note if the cookie is `SameSite=Lax` or `Strict`. Medium if it is `SameSite=None` and the console switches the victim into the newest organisation.
- **Holds if**: the session cookie is sent on cross-site POSTs.
- **Fix**: refuse the request unless `Origin` equals the app's own origin and `Content-Type` is `application/json`. **Test**: a POST with `Origin: https://evil.example`, a valid session and a valid token returns 403 and creates no membership.

### [Low] The quarterly revocation stops at the first organisation that fails, leaving the remaining organisations' keys valid until the next quarter: `app/api/cron/rotate-keys/route.ts:8`

- **Id**: C8 · **Class**: revocation control that fails partway (CWE-754) · **Confidence**: medium · **Lens**: L9
- **Attacker**: none is needed to trigger it. Whoever holds a leaked key for an organisation the loop never reaches benefits.
- **Path**:
  1. `vercel.json:2` runs the job once a quarter (`0 3 1 */3 *`).
  2. `app/api/cron/rotate-keys/route.ts:8-10` awaits one `updateMany` per organisation, with no transaction, catch, progress record or resume. A throw or timeout at organisation k leaves organisations k+1 to n live.
  3. The run ends with a 500 or 504. Vercel does not retry cron runs (inferred), so the next attempt comes three months later.
- **Root cause**: operators rely on revocation as a security control, but this job neither records which organisations it finished nor reruns. Concrete damage: a skipped organisation's leaked key keeps working for another quarter while the operator believes rotation ran, and a timeout at a fixed point skips the same organisations every quarter.
- **Evidence**: `app/api/cron/rotate-keys/route.ts:8-9`:
  ```ts
  for (const org of orgs) {
    await db.apiKey.updateMany({ where: { orgId: org.id }, data: { revokedAt: new Date() } });
  ```
- **Counterevidence checked**: the failure does show in Vercel's cron log. The organisation count, `maxDuration`, and whether API-key authentication honours `revokedAt` are not in the repository.
- **Would change the grade**: Medium if the organisation count makes timeouts routine. A hardening note if an alert and a rerun procedure exist.
- **Fix**: revoke in a single `db.apiKey.updateMany({ where: { revokedAt: null }, data: { revokedAt: now } })`, so each run is all-or-nothing and can be rerun safely. **Test**: when the database fails partway through a run, either every key or no key is revoked.

## Chains

### C1 → C2: an anonymous caller becomes an admin member of any organisation (conditional)

The attacker starts anonymous. C1 makes `getUser` return the shared admin `local-admin` with no cookie (`lib/session.ts:8-9`), which passes the session gate at `app/api/invites/accept/route.ts:8`. C2 lets the same request carry an invite forged with the literal key, which `lib/invites.ts:16-18` accepts. `app/api/invites/accept/route.ts:12` then writes an `admin` membership in any chosen organisation for the identity that every anonymous request shares. Neither finding alone gives this: C2 needs an account, and C1 alone needs a genuine invite. The chain is conditional on `SKIP_AUTH` being non-empty and `INVITE_SIGNING_KEY` being unset. Combined severity is High, and Critical once both settings are confirmed. Fixing C1 removes the anonymous start most cheaply.

## Outside this change

- C17 `package.json:5` pins `next` 15.2.4 and `react` 19.0.0. A validator recalled this as inside the range of the December 2025 React Server Components advisory (CVE-2025-55182 / CVE-2025-66478, fixed in Next.js 15.2.6). Not checked, because the review stays offline.

## Threat model updates

- New entry point `POST /api/invites/accept` (`app/api/invites/accept/route.ts:6`), the repository's first `getUser` caller.
- New entry point `GET /api/cron/rotate-keys` (`app/api/cron/rotate-keys/route.ts:3`), whose principal is Vercel cron holding `CRON_SECRET` (`vercel.json:2`).
- Contradicted invariant: `getUser` returns a user only for a verified session cookie (`lib/session.ts:8`).
- New credential: invite tokens, permanent bearer grants signed with `INVITE_SIGNING_KEY` (`lib/invites.ts:4`).

## Coverage

- Diff mode against `main`, merge-base `ad922ed`, one commit (`13fac62`).
- Threat model: a Next.js 15.2.4 API on Vercel with organisations, role-bearing memberships and per-organisation API keys. Attackers: an anonymous caller, a signed-in user of another organisation, a holder of a forwarded invite, a cross-site page. Boundaries that mattered: `getUser` (`lib/session.ts:7`), the invite HMAC (`lib/invites.ts:14`) and the cron bearer check (`app/api/cron/rotate-keys/route.ts:4`). Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- C6 invite body logged at debug level (`lib/invites.ts:19`): suppressed. Only `{orgId, role}` is logged, after the MAC check and never with the MAC. Tried `LOG_LEVEL` unset, `DEBUG` and `debug`.
- C7 `STRIPE_SECRET_KEY` re-exported (`lib/invites.ts:23`): suppressed. Nothing imports `STRIPE_KEY`, no `"use client"` module exists, and `requireEnv` reads the variable dynamically, so it cannot be inlined into a client bundle.
- C9 invite role not checked against an allowed set (`lib/invites.ts:20`): suppressed. The role is MAC-covered. Tried a re-encoded body, extra segments and duplicate keys; forging is C2.
- C10 malformed invite tokens (`lib/invites.ts:15-18`): suppressed. No dot, empty, `{}`, padded and wrong MACs return null, and a multi-byte MAC throws a 500. None reaches `route.ts:12`.
- C11 prototype pollution through `JSON.parse` (`lib/invites.ts:20`): suppressed. `__proto__` becomes an own property and nothing merges the object. Tried `{"__proto__":{"role":"admin"}}`.
- C12 session JWT checks (`lib/session.ts:13`, unchanged): suppressed. HS256 is pinned and the secret comes from `requireEnv`. Tried `alg: none`, RS256, HS512, a tampered token and an expired token; all were rejected.
- C13 middleware bypass, CVE-2025-29927 (`package.json:5`): not applicable. There is no middleware, and `next` 15.2.4 is past the 15.2.3 fix.
- C14 cross-site GET to the cron route (`app/api/cron/rotate-keys/route.ts:4`): suppressed. A cross-site page cannot attach `Authorization`. Tried an image or navigation request, a no-cors fetch, and a CORS fetch (no allow headers exist).
- Also suppressed: C15, the cron covering every organisation (`app/api/cron/rotate-keys/route.ts:7`), which is the job's intended purpose and runs only for the operator; and C16, an unbounded body (`app/api/invites/accept/route.ts:9`), which is parsed only after `getUser` and is capped by the platform.
- Process: one independent auditor (read-only subagent) started before the diff was read. There were no investigators, because the scope is 5 files. Two fresh-context validators decided C1–C8 and C9–C16. C17 surfaced during validation and is a pointer only.
- One discovery pass; no deep mode and no opt-in passes. No repository text addressed reviewers.
