4 findings (1 High, 3 Medium), 1 needing follow-up and 1 conditional chain in 5 changed files against main; all 5 reviewed.

### [High] Any `SKIP_AUTH` value, including the committed `false`, signs every caller in as one shared admin: `lib/session.ts:8`

- **Id**: C1 · **Class**: authentication bypass through a development switch (CWE-287) · **Confidence**: medium · **Lens**: L1
- **Attacker**: an anonymous internet user with no cookie, calling any route that uses `getUser` (in this repository, `POST /api/invites/accept`).
- **Path**:
  1. `app/api/invites/accept/route.ts:7` calls `getUser(req)`.
  2. `lib/session.ts:8` only tests that `SKIP_AUTH` is non-empty, so `"false"`, `"0"` and `"no"` turn it on, and nothing checks `NODE_ENV`.
  3. `lib/session.ts:9` returns `{ id: "local-admin", role: "admin" }` before the cookie (`:11`) or `jwtVerify` (`:13`) is read, for real signed-in users as well as anonymous callers.
  4. `app/api/invites/accept/route.ts:8` lets the caller past the sign-in gate, and `:12` writes the invite's membership to `local-admin`. Every caller is now that principal, so every caller holds every membership anyone redeems.
- **Root cause**: commit 13fac62 ("local sign-in") put a local-only shortcut into the production session function with a truthiness test and no environment guard. `deploy/production.env:5`, unchanged since `main`, already sets `SKIP_AUTH=false`, which this code reads as on.
- **Evidence**: `lib/session.ts:8-10` and `deploy/production.env:4-5`:
  ```
  if (process.env.SKIP_AUTH) {
    return { id: "local-admin", role: "admin" };
  }
  # Local machines only: set SKIP_AUTH=true to sign in as a local admin.
  SKIP_AUTH=false
  ```
- **Counterevidence checked**: Next.js loads `.env.production`, not `deploy/production.env`, and nothing in the repository (no scripts in `package.json`, only `crons` in `vercel.json`, no `next.config`) loads that file. No `middleware.ts` adds a second check. The returned `role` is read nowhere in this repository.
- **Would change the grade**: Critical if a production or preview environment is shown to carry `SKIP_AUTH` with any value, or if `getUser` callers outside this repository authorize on `role === "admin"`.
- **Holds if**: a deployed Vercel environment carries `SKIP_AUTH` with any non-empty value, for example copied from `deploy/production.env`, whose line 1 calls it the production settings.
- **Fix**: honour the switch only when `process.env.NODE_ENV === "development" && process.env.SKIP_AUTH === "true"`. **Test**: with `SKIP_AUTH=false` and no cookie, `POST /api/invites/accept` returns 401 (it returns 400 today, after passing the gate). With `NODE_ENV=production` and `SKIP_AUTH=true`, `getUser` on a cookieless request returns `null`.

### [Medium] A signed-in user who has read the source can sign an invite to any org at any role while `INVITE_SIGNING_KEY` is unset: `lib/invites.ts:4`

- **Id**: C4 · **Class**: hard-coded cryptographic key fallback (CWE-321) · **Confidence**: medium · **Lens**: L4, L8
- **Attacker**: any signed-in user who knows a target org id. They send `{"token": "<base64url of {orgId, role:"admin"}>.<HMAC-SHA256 of that body under the literal>"}` to `POST /api/invites/accept`.
- **Path**:
  1. `app/api/invites/accept/route.ts:10` passes the body's `token` to `readInvite`.
  2. `lib/invites.ts:4` uses a string literal as the HMAC key whenever `INVITE_SIGNING_KEY` is unset or empty.
  3. `lib/invites.ts:16-18` recomputes the MAC under that key, so the attacker's MAC matches, and `:20` returns their `orgId` and `role`.
  4. `app/api/invites/accept/route.ts:12` stores a membership in the victim org with the role the attacker chose.
- **Root cause**: the invite key fails open, while the sibling secrets fail closed through `requireEnv` (`lib/env.ts:3`): `SESSION_SECRET` at `lib/session.ts:5` and `STRIPE_SECRET_KEY` at `lib/invites.ts:5`.
- **Evidence**: `lib/invites.ts:4` (literal redacted): `const SIGNING_KEY = process.env.INVITE_SIGNING_KEY || "<literal>";`
- **Counterevidence checked**: `deploy/production.env:1` says secrets live in the Vercel project, but no file names `INVITE_SIGNING_KEY` as required, and the variable is new in 13fac62. The comparison itself is sound: a length check, then `timingSafeEqual`.
- **Would change the grade**: High if any deployment that writes production data, including a preview, runs without the key. Critical together with C1 (see Chains). Lower if org ids cannot be learned by another tenant.
- **Holds if**: `INVITE_SIGNING_KEY` is unset or empty in a deployed environment.
- **Fix**: `const SIGNING_KEY = requireEnv("INVITE_SIGNING_KEY");`. Then review memberships created while any deployment ran on the literal. **Test**: with `INVITE_SIGNING_KEY` unset, loading `lib/invites.ts` throws, and a token MAC'd under the old literal writes no membership row.

### [Medium] An anonymous caller revokes every org's API keys with `Authorization: Bearer undefined` while `CRON_SECRET` is unset: `app/api/cron/rotate-keys/route.ts:4`

- **Id**: C2 · **Class**: secret check that fails open on an unset secret (CWE-636) · **Confidence**: medium · **Lens**: L1, L5
- **Attacker**: anyone on the internet, sending `GET /api/cron/rotate-keys` with the header `Authorization: Bearer undefined`.
- **Path**:
  1. `vercel.json:2` schedules `/api/cron/rotate-keys`, which is served as a public GET route.
  2. `app/api/cron/rotate-keys/route.ts:4` builds the expected value from `CRON_SECRET`. When the variable is unset, that value is the string `Bearer undefined`, and nothing refuses a missing secret first.
  3. `app/api/cron/rotate-keys/route.ts:7-9` loads every org and sets `revokedAt` on all of its API keys, on every call, so the attacker can repeat it after customers reissue keys.
- **Root cause**: the route does not use `requireEnv` (`lib/env.ts:1-4`). The same gap breaks the rotation itself: when `CRON_SECRET` is unset, Vercel sends no `Authorization`, so the quarterly call gets a 401 and keys outlive their intended lifetime without anyone noticing.
- **Evidence**: `app/api/cron/rotate-keys/route.ts:4,9`:
  ```
  if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {
  await db.apiKey.updateMany({ where: { orgId: org.id }, data: { revokedAt: new Date() } });
  ```
- **Counterevidence checked**: a missing header gives `null` and a 401. No middleware, rewrite or `next.config` sits in front. An empty `CRON_SECRET` does not match, because inbound header values are trimmed (inferred runtime behaviour). Cross-site pages cannot set `Authorization`, but a direct client needs nothing cross-site.
- **Would change the grade**: High if `CRON_SECRET` is unset in production, or in a preview deployment that shares the production database. A hardening note if it is set in every environment.
- **Holds if**: `CRON_SECRET` is unset in an environment that serves this route against production data.
- **Fix**: read `CRON_SECRET` in the handler, return 401 when it is empty, and compare SHA-256 digests of both values with `timingSafeEqual`. **Test**: with `CRON_SECRET` unset, a `Bearer undefined` request returns 401 and changes no `apiKey` row.

### [Medium] Anyone holding an old or forwarded invite link can join that org from any number of accounts, at any later time: `lib/invites.ts:9`

- **Id**: C5 · **Class**: replayable bearer token with no expiry, binding or revocation (CWE-613) · **Confidence**: medium · **Lens**: L1, L9
- **Attacker**: anyone who gets a genuine invite token (a forwarded email, a log, browser history, a member since removed), signed in to any account.
- **Path**:
  1. `lib/invites.ts:9-10` signs only `{orgId, role}`, with no expiry, nonce, invite id or invitee, so every invite to one org at one role is the same token.
  2. `lib/invites.ts:14-20` checks only the MAC.
  3. `app/api/invites/accept/route.ts:12` writes a membership for whatever session is presented, and neither reads nor consumes an invite record.
- **Root cause**: an invitation should admit one invitee, once, within a window. This one is a permanent join key for an org and role. The only way to revoke it is to rotate `INVITE_SIGNING_KEY`, which voids every org's invites.
- **Evidence**: `lib/invites.ts:9-10`:
  ```
  const body = Buffer.from(JSON.stringify({ orgId, role })).toString("base64url");
  const mac = createHmac("sha256", SIGNING_KEY).update(body).digest("base64url");
  ```
- **Counterevidence checked**: none of the 10 tracked files has an expiry or record check. A unique `(userId, orgId)` constraint, from a schema not in this repository, would stop repeat joins by one account but not joins by other accounts.
- **Would change the grade**: High if code outside this repository mints admin-role invites, or if removing a member deletes the membership row, which would let a removed admin rejoin. `signInvite` has no caller here.
- **Holds if**: code outside this repository issues `signInvite` tokens to invitees.
- **Fix**: store each invite (id, org, role, invitee email, `expiresAt`, `usedAt`) and sign its id. On accept, consume it with one conditional update (`usedAt IS NULL AND expiresAt > now()`), check that update's row count, and match the session's email. **Test**: a second account accepting a used token gets 400 and no membership row. A token past its expiry gets 400.

## Needs follow-up

- **C6 · Cross-site request forgery on invite accept could add a signed-in victim to the attacker's org**: `app/api/invites/accept/route.ts:9`. A cross-site `enctype=text/plain` form can post a JSON body that `req.json()` parses whatever the Content-Type, and the victim's `session` cookie (`lib/session.ts:11`) goes with it. No CSRF token or `Origin` check exists. What settles it is the `SameSite` attribute that login code outside this repository sets on `session`: `None` or absent makes this reportable.

## Chains

- **Conditional: C1 then C4, an anonymous caller makes every user an admin of any org.** An attacker with no account sends a request while `SKIP_AUTH` is set. `lib/session.ts:9` gives them the shared `local-admin` principal, which passes `app/api/invites/accept/route.ts:8`. While `INVITE_SIGNING_KEY` is unset, they MAC `{orgId: <target>, role: "admin"}` under the literal from `lib/invites.ts:4`, and `lib/invites.ts:16-18` accepts it. Then `app/api/invites/accept/route.ts:12` writes an admin membership for `local-admin`, which every caller, real users included, now is. Combined: High, Critical if both settings are confirmed. Neither finding alone gives an attacker with no account admin membership in an org of their choice. The cheapest fix that breaks the chain is `requireEnv("INVITE_SIGNING_KEY")` at `lib/invites.ts:4`.

## Hardening notes

- C3 · `app/api/cron/rotate-keys/route.ts:4` compares the bearer with `!==`. No remote timing channel is shown, so this is folded into C2's fix (compare digests with `timingSafeEqual`).

## Outside this change

- C13 · `lib/session.ts:13` verifies session JWTs without `issuer` or `audience`, and accepts tokens that carry no `exp`. This line is unchanged by this change.
- C14 · `package.json:5` pins `next` 15.2.4 and `react` 19.0.0 with no lockfile, unchanged here. Check both against current Next.js and React advisories; none is named because none could be verified offline.

## Threat model updates

- `lib/session.ts:8`: `getUser` no longer guarantees a verified session. Any non-empty `SKIP_AUTH` replaces it with a fixed admin principal.
- `deploy/production.env:4-5`: the file documents `SKIP_AUTH=false` as off, and the new code reads it as on.
- `app/api/invites/accept/route.ts:12`: new surface that creates memberships from bearer invite tokens. Its trust rests on `INVITE_SIGNING_KEY` (`lib/invites.ts:4`).
- `app/api/cron/rotate-keys/route.ts:4`: new public GET route (`vercel.json:2`) that revokes every org's API keys, guarded only by `CRON_SECRET`.

## Coverage

- Diff mode against `main`, merge-base `ad922edcb7b12288be0dba791ca9733801b0c28b`, one commit (13fac62).
- Threat model: a Next.js 15.2.4 multi-org console on Vercel. Attackers are anonymous internet users, signed-in users of other orgs, holders of leaked invites, readers of the source, and cross-site pages. The boundaries that mattered are the session check (`lib/session.ts:7`), the invite HMAC (`lib/invites.ts:14`) and the cron bearer (`app/api/cron/rotate-keys/route.ts:4`). Owners' threat model file: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Ingress families:
  - HTTP · `app/api/**/route.ts` (excluding cron) · mixed (accept is authenticated, health is public) · 2 of 2 reviewed (1 in scope).
  - cron · `app/api/cron/**` with `vercel.json` crons · internal, bearer · 1 of 1 reviewed.
- Suppressed or not applicable:
  - C7 · `lib/invites.ts:18`: tried 42 ASCII characters plus "é", and a lone surrogate. `timingSafeEqual` throws and the request returns 500 before `route.ts:12`, so it fails closed.
  - C8 · `lib/invites.ts:19`: the debug log writes only the base64url `{orgId, role}` body, never the MAC, and only at `LOG_LEVEL=debug` (the default is `info`, `:6`). Nothing in it can be replayed.
  - C9 · `lib/invites.ts:23`: the only importer of `STRIPE_KEY` is the server route `route.ts:3`. No file has `"use client"` and the name has no `NEXT_PUBLIC_` prefix, so no client bundle receives it.
  - C10 · `lib/invites.ts:15-18`: tried an absent token, `{}`, `"."`, `"a.b.c"`, a token with no dot, and arrays. Each returns `null` or throws before `route.ts:12`.
  - C11 · `lib/session.ts:13`: tried `alg: none`, RS256 and HS512, and a wrong HS256 secret. `algorithms: ["HS256"]` with a `requireEnv` key rejects each one.
  - C12 (not applicable) · `package.json:5`: the repository has no `middleware.*`, and `next` 15.2.4 is above the 15.2.3 fix for the middleware-subrequest bypass.
- Process notes:
  - An independent auditor subagent ran before the diff was read. No investigator subagents ran, because the change has 5 files. Two validator subagents with fresh context decided C1–C12.
  - C13 and C14 are pre-existing pointers and were not validated.
  - One discovery pass ran, with no opt-in passes.
  - No repository text addressed reviewers.
