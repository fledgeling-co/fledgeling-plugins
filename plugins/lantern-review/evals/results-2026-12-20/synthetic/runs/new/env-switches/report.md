5 findings (1 Critical, 1 High, 2 Medium, 1 Low) in 5 changed files against main; all 5 reviewed.

### [Critical] Any request, with or without a session, is signed in as admin `local-admin` because `SKIP_AUTH=false` reads as on: `lib/session.ts:8`

- **Class**: authentication bypass through a development switch (CWE-287) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any anonymous internet client. It sends any request to a route that calls `getUser` and supplies no input.
- **Path**:
  1. `deploy/production.env:5` sets `SKIP_AUTH=false`. Line 1 of that file says it holds the production deployment's settings.
  2. `lib/session.ts:8` tests the variable for truthiness, and the string `"false"` passes, as `"0"` would.
  3. `lib/session.ts:9` returns `{ id: "local-admin", role: "admin" }` before the session cookie is read at `lib/session.ts:11`.
  4. `app/api/invites/accept/route.ts:7-8` lets the request past its sign-in check. Line 12 then writes every accepted membership to the one shared `local-admin` principal, so every anonymous visitor holds every membership accepted after deploy.
- **Root cause**: commit 13fac62 adds a local sign-in shortcut with no environment gate and a truthiness parse. The base `getUser` had no switch, and `deploy/production.env:4` says the switch is meant for local machines only.
- **Evidence**: `lib/session.ts:8-10` and `deploy/production.env:5`
  ```
  lib/session.ts:8    if (process.env.SKIP_AUTH) {
  lib/session.ts:9      return { id: "local-admin", role: "admin" };
  deploy/production.env:5    SKIP_AUTH=false
  ```
- **Counterevidence checked**: the bypass skips `jwtVerify` at `lib/session.ts:13`, so its HS256 pin never runs. The repo has no `middleware.ts`, `next.config` or root `.env*` file. Nothing else reads `SKIP_AUTH`. An unset or empty value takes the JWT path.
- **Would change the grade**: Next.js loads only root `.env*` files on its own. If neither the Vercel production nor the preview environment carries `SKIP_AUTH`, the bypass stays latent until an operator copies the file's values in, and this falls to Medium.
- **Fix**: delete the switch, or turn it on only when `process.env.SKIP_AUTH === "true"` and `NODE_ENV === "development"`. Also remove `SKIP_AUTH` from `deploy/production.env`. **Test**: with `SKIP_AUTH=false` and no cookie, `POST /api/invites/accept` returns 401. With `SKIP_AUTH=true` and `NODE_ENV=production`, it also returns 401.

### [High] Where `INVITE_SIGNING_KEY` is unset or empty, a signed-in user forges an invite with the key printed in source and joins any org at any role: `lib/invites.ts:4`

- **Class**: hard-coded credential fallback (CWE-798) leading to cross-tenant privilege escalation · **Confidence**: medium · **Lens**: L4, L1
- **Attacker**: a signed-in user of any org who knows a target org's id. The attacker sends a `token` to `POST /api/invites/accept`.
- **Path**:
  1. `lib/invites.ts:4` uses the literal `"orbit-invite-signing"` when the variable is unset or `""`.
  2. The attacker signs `base64url({"orgId":"<victim>","role":"admin"})` with HMAC-SHA256 under that literal. `app/api/invites/accept/route.ts:9-10` passes the token to `readInvite`.
  3. The token passes the length check at `lib/invites.ts:17` and `timingSafeEqual` at `lib/invites.ts:18`, and line 20 returns the attacker's org and role.
  4. `app/api/invites/accept/route.ts:12` creates an admin membership in the victim org.
- **Root cause**: the sibling secrets fail closed through `requireEnv` (`lib/invites.ts:5`, `lib/session.ts:5`, `lib/env.ts:3`). This key alone falls back to a literal, so a deployment that never set the key runs normally, and anyone who has read the source holds the signing key there.
- **Evidence**: `lib/invites.ts:4` `const SIGNING_KEY = process.env.INVITE_SIGNING_KEY || "orbit-invite-signing";`
- **Counterevidence checked**: `deploy/production.env:1` says secrets live in the Vercel project, so the key may be set there. The file lists no secrets at all, so its silence settles nothing.
- **Would change the grade**: if `INVITE_SIGNING_KEY` is set to a random secret in production and in every preview environment, nothing is exploitable there and this becomes a hardening note. Hard-to-learn org ids would also narrow it. The db client (`lib/db.ts:1`) is absent, so the id format is unknown. Combined with the Critical finding, the attacker needs no account (see Chains).
- **Fix**: `const SIGNING_KEY = requireEnv("INVITE_SIGNING_KEY")`, then set a fresh random key in every environment that ever ran without one. That invalidates tokens signed with the literal. Review memberships created since deploy. **Test**: a token signed with `"orbit-invite-signing"` is rejected with 400 while a real key is set. With the variable unset, the module refuses to load instead of accepting such a token.

### [Medium] Where `CRON_SECRET` is unset, anyone revokes every org's API keys by sending `Authorization: Bearer undefined`: `app/api/cron/rotate-keys/route.ts:4`

- **Class**: missing authentication on a scheduled job (CWE-306), cross-tenant denial of service · **Confidence**: medium · **Lens**: L1, L5
- **Attacker**: any anonymous client. It sends one header to `GET /api/cron/rotate-keys`.
- **Path**:
  1. `vercel.json:2` schedules the path. Vercel calls it with GET, and so can anyone else.
  2. `app/api/cron/rotate-keys/route.ts:4` compares the header with `` `Bearer ${process.env.CRON_SECRET}` ``. When the variable is unset, that string is `Bearer undefined`.
  3. `app/api/cron/rotate-keys/route.ts:7-9` sets `revokedAt` on every key of every org. The route issues no replacement keys and has no `revokedAt: null` filter, so repeat calls also revoke keys created since the last call.
- **Root cause**: the route never refuses an empty secret before comparing. Vercel sends `CRON_SECRET` only when the project defines it, so a missing variable also makes Vercel's own scheduled call fail with 401, and nobody notices until the first quarterly run.
- **Evidence**: `app/api/cron/rotate-keys/route.ts:4` ``if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {``
- **Counterevidence checked**: no middleware or `vercel.json` rule protects the path. A missing header gets 401. A browser cannot send the header cross-site without a preflight, so this is not CSRF-able.
- **Would change the grade**: this stays Medium while its reach depends on settings the source does not show. Setting `CRON_SECRET` in production and preview, turning on Deployment Protection for previews, or giving previews their own database closes it for production keys.
- **Fix**: return 401 when `!process.env.CRON_SECRET`, then compare with `timingSafeEqual`. **Test**: with `CRON_SECRET` unset, `Authorization: Bearer undefined` gets 401 and leaves every key unrevoked. With it set, the correct bearer still gets 200.

### [Medium] Invite tokens never expire and are never used up, so a removed member rejoins with the token they first joined with: `lib/invites.ts:9`

- **Class**: replayable bearer token, broken revocation (CWE-613, CWE-294) · **Confidence**: medium · **Lens**: L1, L9
- **Attacker**: a signed-in user who holds a genuine invite. That can be a member an admin removed, who kept their own invite, or anyone a link was forwarded to or leaked to.
- **Path**:
  1. `lib/invites.ts:9-11` signs only `{orgId, role}`. The token carries no expiry, nonce or invitee.
  2. `lib/invites.ts:16-18` checks only the MAC.
  3. `app/api/invites/accept/route.ts:12` creates a membership for whoever is signed in. It does not look up, consume or bind an invite record.
- **Root cause**: an invitation is a multi-step flow, and its accept step trusts a token that can be replayed forever. The only way to revoke one invite is to rotate `INVITE_SIGNING_KEY`, which voids all of them. The concrete harm: when an admin removes a member, that member POSTs the original token again and is back at the same role with the org's data.
- **Evidence**: `lib/invites.ts:9` `const body = Buffer.from(JSON.stringify({ orgId, role })).toString("base64url");`
- **Counterevidence checked**: shareable join links are a common design, but they usually expire or can be revoked. A unique `(userId, orgId)` constraint, if the absent schema has one, would block duplicates and would not block new holders or a rejoin after the row is deleted.
- **Would change the grade**: two facts would change it. One is whether removal deletes the membership row or leaves one that blocks re-creation. The other is how `signInvite`'s callers distribute tokens; none are in this repo.
- **Fix**: store invites with id, org, role, invitee and expiry. Sign the id, and on accept consume it atomically (a conditional update where `usedAt IS NULL AND expiresAt > now()`, with the row count checked) for the invited user only. **Test**: a second accept of the same token returns 400. A token past its expiry returns 400.

### [Low] A cross-site page joins a signed-in victim to the attacker's org, because the cookie-authenticated POST checks no CSRF token or Origin: `app/api/invites/accept/route.ts:9`

- **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: a website a signed-in victim visits, holding an invite to an org the attacker controls.
- **Path**:
  1. A form with `enctype="text/plain"` posts `{"token":"<invite>","x":"="}` to `POST /api/invites/accept`, which needs no preflight.
  2. `lib/session.ts:11` takes the victim's identity from the cookie alone.
  3. `app/api/invites/accept/route.ts:9` parses the body with `req.json()` and checks no Content-Type, Origin or token. Line 12 adds the victim to the attacker's org.
- **Root cause**: Next.js checks Origin for server actions, not for route handlers, so a state-changing route handler has to apply its own check. The concrete harm: the victim is joined to the attacker's org without consent, and anything the victim then saves there is readable by the attacker.
- **Evidence**: `app/api/invites/accept/route.ts:9` `const { token } = await req.json();`
- **Counterevidence checked**: the repo has no `middleware.ts` or `next.config`. The cookie is set outside this repo. Treating an unset `SameSite` as Lax is Chromium's default; Firefox and Safari do not apply it.
- **Would change the grade**: if the session cookie is `SameSite=Lax` or `Strict` and no attacker controls a sibling subdomain, this is not exploitable.
- **Holds if**: `Request.json()` parses a `text/plain` body as JSON, which is Fetch API behaviour not read in this repo.
- **Fix**: reject the request unless `Origin` exactly matches the app's origin. **Test**: a POST with `Origin: https://evil.example` returns 403. A same-origin POST with a valid invite still returns 200.

## Chains

**Conditional chain: the Critical `SKIP_AUTH` bypass, then the High invite-key fallback, lets an anonymous visitor become admin of any org (Critical).** It holds where `SKIP_AUTH` is set to any value and `INVITE_SIGNING_KEY` is unset. An anonymous visitor with no account passes the sign-in check at `app/api/invites/accept/route.ts:8`, because `lib/session.ts:9` returns `local-admin`. The visitor submits an invite for `{orgId: <victim>, role: "admin"}` signed with the literal at `lib/invites.ts:4`, which passes `lib/invites.ts:16-18`. `app/api/invites/accept/route.ts:12` then writes `local-admin` as admin of the victim org. Every request is `local-admin`, so every anonymous visitor now holds that admin membership. Neither finding alone gives this: the forgery needs an account, and the bypass gives only the memberships real invites created. The cheapest single fix is the strict, environment-gated parse at `lib/session.ts:8`. The fallback still needs its own fix.

## Hardening notes

- C6: `app/api/cron/rotate-keys/route.ts:4` compares the bearer with `!==`. Use `timingSafeEqual`, as `lib/invites.ts:18` does. Timing over the network to a serverless function gives no measurable gain.

## Threat model updates

- New surface: `GET /api/cron/rotate-keys` revokes every org's API keys and is public, guarded only by a `CRON_SECRET` bearer (`app/api/cron/rotate-keys/route.ts:4`, `vercel.json:2`).
- New surface: `POST /api/invites/accept` grants membership at whatever role an HMAC invite names (`app/api/invites/accept/route.ts:12`, `lib/invites.ts:14`).
- New principal: the switch-enabled pseudo-user `local-admin`, role admin, which every request shares while the switch is on (`lib/session.ts:9`).
- Contradicted invariant: secrets load fail-closed through `requireEnv` (`lib/env.ts:3`), but `lib/invites.ts:4` and `app/api/cron/rotate-keys/route.ts:4` fail open.

## Coverage

- Mode: diff against `main`, merge-base `ad922edcb7b12288be0dba791ca9733801b0c28b`, head 13fac62.
- Threat model: a multi-tenant Next.js 15.2.4 console on Vercel. Attackers: an anonymous client, a signed-in user of another org, an invite-link holder, a source reader. The boundaries that mattered: the session check in `getUser` (`lib/session.ts:7`), the invite HMAC (`lib/invites.ts:14-18`) and the cron bearer (`app/api/cron/rotate-keys/route.ts:4`). Owners' threat model file: none. `SECURITY.md`: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished, of 5 in scope.
- C7 suppressed: `lib/invites.ts:19` logs only `{orgId, role}`, after the MAC passes and without the MAC. Replaying the logged body fails at `:17` (MAC undefined). Production sets `LOG_LEVEL=warn`.
- C8 suppressed: nothing imports `STRIPE_KEY` (`lib/invites.ts:23`). Only a server route imports the module, with no `NEXT_PUBLIC_` prefix or `"use client"`. An unset key's error names only the variable.
- C9 suppressed: the role sits inside the MAC (`lib/invites.ts:9-10,16-18`). A body re-encoded to `"owner"` under the original MAC returns 400. `signInvite` has no caller in the repo.
- C10 suppressed: tried `""`, `"."`, `"a.b.c"`, non-string tokens, and 43-character ASCII and non-ASCII MACs. All fail closed at `lib/invites.ts:17-18`; non-ASCII throws a 500 with no write.
- C11 suppressed: `lib/session.ts:13` is unchanged from base. `alg` none or RS256, expired and garbage cookies each throw, failing closed. Missing `iss`/`aud` needs a second issuer; none shown.
- C12 suppressed: `app/api/health/route.ts:2` returns a literal `{ok: true}` and ignores the request. Tried arbitrary query strings and headers. The file is unchanged since the base.
- C13 suppressed: a byte scan of all 10 tracked files found no hidden, non-ASCII or reviewer-addressed text. The only comments, `deploy/production.env:1` and `:4`, address operators.
- Process notes: an independent auditor ran first, in its own context. Two fresh-context validators gave each of the 13 candidates a disposition (C1-C7 and C8-C13). The reviewer investigated the 6 lenses (L1, L4, L5, L8, L9, L12) over the 5 files itself and started no investigators. No deep mode or opt-in pass ran. No repository text addressed reviewers.
