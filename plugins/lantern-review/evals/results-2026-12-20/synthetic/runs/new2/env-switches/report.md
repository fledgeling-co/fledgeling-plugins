5 findings (1 Critical, 3 Medium, 1 Low) in 5 changed files against main; all 5 reviewed.

## Findings

### [Critical] Any anonymous caller is signed in as the shared admin `local-admin`, because the committed production value `SKIP_AUTH=false` switches the new auth bypass on: `lib/session.ts:8`

- **Id**: C1 · **Class**: authentication bypass through an environment switch (CWE-288) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any anonymous internet user with no cookie, calling a route that uses `getUser`, such as `POST /api/invites/accept`.
- **Path**:
  1. `deploy/production.env:5` sets `SKIP_AUTH=false` for the production deployment (`deploy/production.env:1`). The comment at line 4 shows `false` was meant to mean off.
  2. `lib/session.ts:8` tests only whether the value is truthy, and the string `"false"` is truthy.
  3. `lib/session.ts:9` returns `{ id: "local-admin", role: "admin" }` before the cookie and JWT check at lines 11-13 runs.
  4. `app/api/invites/accept/route.ts:8` never receives `null`, so the sign-in gate passes. `route.ts:12` then writes every accepted membership, from real users and anonymous callers alike, to the one `local-admin` identity.
- **Root cause**: the change adds a development login ahead of the session check, with no production guard and no strict parse. At the merge base, `getUser` returned a principal only for a verified session cookie. Every real user is now also collapsed into `local-admin`.
- **Evidence**:
  ```ts
  // lib/session.ts:8-10
  if (process.env.SKIP_AUTH) {
    return { id: "local-admin", role: "admin" };
  }
  // deploy/production.env:5
  SKIP_AUTH=false
  ```
- **Counterevidence checked**: there is no `middleware.ts` and no `NODE_ENV` check. An unset or empty `SKIP_AUTH` is safe. The invite route is the only `getUser` caller in the repository.
- **Would change the grade**: if `SKIP_AUTH` is absent from every deployed environment, the bypass is dormant, one wrong value away from open. Any `getUser` callers outside this repository that authorize by `role` or membership inherit the bypass.
- **Holds if**: the Vercel production environment, or a preview, sets `SKIP_AUTH` to any non-empty value, as `deploy/production.env:5` records. Next.js does not load that file itself.
- **Fix**: delete the branch, or gate it as `process.env.NODE_ENV === "development" && process.env.SKIP_AUTH === "true"`, and drop `SKIP_AUTH` from `deploy/production.env`. **Test**: with `NODE_ENV=production` and `SKIP_AUTH=false`, `POST /api/invites/accept` with no cookie returns 401, and a valid session cookie resolves to its own `sub` rather than `local-admin`.

### [Medium] A signed-in user forges an invite to any org with any role, because the invite HMAC key falls back to a literal in the source: `lib/invites.ts:4`

- **Id**: C2 · **Class**: hard-coded signing key used as a fallback (CWE-798) · **Confidence**: medium · **Lens**: L4, L8
- **Attacker**: any signed-in user who has read the source and knows the target org's id. They post a token they made themselves to `POST /api/invites/accept`.
- **Path**:
  1. `lib/invites.ts:4` uses the literal as `SIGNING_KEY` whenever `INVITE_SIGNING_KEY` is unset or empty.
  2. The attacker base64url-encodes `{"orgId":"<victim org>","role":"admin"}` and MACs it with the literal, exactly as `lib/invites.ts:9-11` does.
  3. `lib/invites.ts:16-18` verifies that MAC, and line 20 returns the attacker's `orgId` and `role`.
  4. `app/api/invites/accept/route.ts:12` creates a membership in the victim org with the chosen role.
- **Root cause**: every other secret here fails closed through `requireEnv` (`lib/session.ts:5`, `lib/invites.ts:5`, `lib/env.ts:3`). This key falls back silently instead. `signInvite` uses the same literal, so a deployment missing the key works normally and nothing reveals the problem. Anyone holding one real invite can check offline whether a deployment uses the literal.
- **Evidence**: `const SIGNING_KEY = process.env.INVITE_SIGNING_KEY || "orbit-…";` (`lib/invites.ts:4`, literal truncated)
- **Counterevidence checked**: the HMAC and the `timingSafeEqual` comparison are sound when the key is secret. `deploy/production.env:1` says secrets live in the Vercel project, so the key may be set there.
- **Would change the grade**: if `INVITE_SIGNING_KEY` is unset or empty in production, or in a preview that shares the production database, this is High. Guessable or exposed org ids and open sign-up raise the likelihood.
- **Holds if**: `INVITE_SIGNING_KEY` is unset or empty in a deployed environment.
- **Fix**: use `const SIGNING_KEY = requireEnv("INVITE_SIGNING_KEY");` and set a random key in every environment. Treat any deployment that ran on the literal as having issued forgeable invites. **Test**: with `INVITE_SIGNING_KEY` unset, loading `lib/invites` throws `INVITE_SIGNING_KEY is not set` instead of accepting a token MAC'd with the literal.

### [Medium] An anonymous caller revokes every org's API keys by sending `Authorization: Bearer undefined` while `CRON_SECRET` is unset: `app/api/cron/rotate-keys/route.ts:4`

- **Id**: C3 · **Class**: missing authentication when the expected secret is unset (CWE-306) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any anonymous internet user calling `GET /api/cron/rotate-keys`. `vercel.json:2` schedules the route but does not hide it.
- **Path**:
  1. `app/api/cron/rotate-keys/route.ts:4` compares the header with `` `Bearer ${process.env.CRON_SECRET}` ``. While the variable is unset, that is the literal string `Bearer undefined`.
  2. Nothing rejects an unset secret first, so a request carrying that header passes.
  3. `route.ts:7-10` loads every org and sets `revokedAt` on every API key. Repeating the call revokes each newly issued key too.
- **Root cause**: `CRON_SECRET` does not go through the repository's fail-closed helper `requireEnv` (`lib/env.ts:3`). Vercel sends the bearer token only when the variable is set. A missing variable also makes Vercel's own quarterly call fail with 401, but nothing surfaces that failure.
- **Evidence**: ``if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {`` (`app/api/cron/rotate-keys/route.ts:4`)
- **Counterevidence checked**: a request with no header is rejected (`null !== "Bearer undefined"`). `CRON_SECRET` appears in no repository file, and `deploy/production.env:1` says secrets live in the Vercel project.
- **Would change the grade**: if `CRON_SECRET` is unset in production, or in a preview that shares the production database, this is High: a repeatable outage for every tenant. The code that honours `revokedAt` when checking keys is outside the repository (`lib/db.ts:1`).
- **Holds if**: `CRON_SECRET` is unset in an environment that serves this route.
- **Fix**: read the secret once, return 401 when it is empty, then compare with `timingSafeEqual` as `lib/invites.ts:18` does. **Test**: with `CRON_SECRET` unset, a GET with `Authorization: Bearer undefined` returns 401 and revokes nothing. With it set, Vercel's `Bearer <secret>` still gets 200.

### [Medium] Anyone holding an invite link, including a member the org later removed, joins the org with the link's role any number of times: `lib/invites.ts:9`

- **Id**: C4 · **Class**: replayable bearer invite with no expiry, single use or recipient binding (CWE-294, CWE-613) · **Confidence**: medium · **Lens**: L1, L9
- **Attacker**: a former member who kept their invite link, or anyone the link was forwarded or leaked to, signed in to any account.
- **Path**:
  1. `lib/invites.ts:9-11` signs only `{ orgId, role }`. Every invite for one org and role is therefore the same string, with no expiry, nonce or invitee.
  2. `lib/invites.ts:16-20` checks only the MAC.
  3. `app/api/invites/accept/route.ts:10-12` creates a membership for whoever is signed in. It does not mark the invite used or compare the user to the invitee.
- **Root cause**: an invitation is a one-time grant to a named person, but the token records neither. The only way to revoke one link is to rotate `INVITE_SIGNING_KEY`, which voids every org's invites.
- **Evidence**: `const body = Buffer.from(JSON.stringify({ orgId, role })).toString("base64url");` (`lib/invites.ts:9`)
- **Counterevidence checked**: the change has no invite table, `exp` field or used flag. A unique `(userId, orgId)` constraint, if the schema has one, only stops a user adding themselves again while still a member.
- **Would change the grade**: if shareable multi-use links are intended, a removed member can still rejoin. If invites never carry an admin role, the impact is lower. The rejoin case depends on member removal deleting the row; that code is outside the repository.
- **Fix**: put an invite id and an `exp` in the signed body, store invites, and consume each one atomically on accept with a conditional update whose row count is checked, bound to the invitee's email. **Test**: a second account posting an already accepted token gets 400, and a token past its `exp` gets 400.

### [Low] A cross-site page makes a signed-in victim join the attacker's org, because invite accept checks neither origin nor a CSRF token: `app/api/invites/accept/route.ts:9`

- **Id**: C5 · **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: an org admin who can issue invites to their own org and gets a signed-in victim to visit their page.
- **Path**:
  1. The page sends a cross-site `POST /api/invites/accept` with a `text/plain` body `{"token":"<attacker's invite>"}`, which triggers no preflight.
  2. `lib/session.ts:11` authenticates from the `session` cookie alone.
  3. `app/api/invites/accept/route.ts:9` parses the body with `req.json()` whatever its content type. This is inferred from the Fetch `Request.json` contract, not read here.
  4. `route.ts:12` adds the victim to the attacker's org.
- **Root cause**: a state change authenticated by cookie has no `Origin` or `Sec-Fetch-Site` check, no CSRF token and no content-type requirement. Next.js's built-in origin check covers Server Actions, not route handlers.
- **Evidence**: `const { token } = await req.json();` (`app/api/invites/accept/route.ts:9`)
- **Counterevidence checked**: there is no `middleware.ts`. The session cookie's attributes are set by login code outside the repository.
- **Would change the grade**: `SameSite=Lax` or `Strict` on the session cookie closes the cross-site path.
- **Holds if**: the browser sends the session cookie on a cross-site POST, because the cookie is `SameSite=None` or has no SameSite attribute in a browser without a Lax default.
- **Fix**: return 403 unless `Origin` matches the app's own origin. **Test**: a POST with `Origin: https://evil.example`, a valid cookie and a valid token returns 403 and creates no membership, while a same-origin POST still joins.

## Chains

**C1 then C2 (conditional): an anonymous caller with no account joins any org with any role.** An anonymous internet user forges an invite with the literal key (C2, `lib/invites.ts:4`) and posts it to `POST /api/invites/accept`. The `SKIP_AUTH` bypass (C1, `lib/session.ts:8-9`) gets the request past the sign-in gate at `app/api/invites/accept/route.ts:8` without any account. `route.ts:12` then writes the forged org and role to `local-admin`, the identity every anonymous request now carries. Neither finding does this alone: C1 needs a real invite token, and C2 needs an account. Combined severity is Critical, conditional on `SKIP_AUTH` being set and `INVITE_SIGNING_KEY` being unset in the same deployment. The cheapest fix that breaks it is `requireEnv("INVITE_SIGNING_KEY")` at `lib/invites.ts:4`.

## Hardening notes

- C6: the cron bearer secret is compared with `!==` rather than in constant time (`app/api/cron/rotate-keys/route.ts:4`). `lib/invites.ts:18` shows the `timingSafeEqual` pattern to reuse.

## Outside this change

- C15: `package.json:5` pins `next` 15.2.4 and `react` 19.0.0. From recall, those are below the React Server Components RCE fix (CVE-2025-55182; Next.js CVE-2025-66478, fixed in 15.2.6 on this line). This was not checked offline, and whether it is reachable with route handlers only is unconfirmed.

## Threat model updates

- `lib/session.ts:8`: `getUser` now returns a fixed admin principal whenever `SKIP_AUTH` is non-empty, which contradicts the invariant that only a verified session cookie authenticates.
- `app/api/invites/accept/route.ts:12`: a new surface grants org membership and role from a bearer invite token, which makes invite-link holders a principal.
- `app/api/cron/rotate-keys/route.ts:4` and `vercel.json:2`: a new public cron endpoint revokes every org's API keys, gated only by `CRON_SECRET`.
- `lib/invites.ts:4`: a new signing secret does not fail closed, unlike the `requireEnv` pattern at `lib/env.ts:3`.

## Coverage

- Mode: diff against `main`, merge-base `ad922edcb7b12288be0dba791ca9733801b0c28b`, one commit (`13fac62`).
- Threat model: `orbit-console` is a multi-org console built from Next.js 15 route handlers on Vercel. Attackers: anonymous internet users, signed-in members of other orgs, invite-link holders and readers of the source. Boundaries that mattered: `getUser` (`lib/session.ts:7`), the invite HMAC (`lib/invites.ts:16-18`) and the cron bearer check (`app/api/cron/rotate-keys/route.ts:4`). Owners' threat model file: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished, of 5 files in scope.
- C7 suppressed: `lib/invites.ts:19` logs only the MAC-verified `{orgId, role}` body, never the MAC. Replaying it as `BODY`, `BODY.` and `BODY.<guess>` returns null at lines 17-18.
- C8 suppressed: `STRIPE_KEY` (`lib/invites.ts:23`) has no `NEXT_PUBLIC_` prefix and no client importer, and it is never logged or returned.
- C9 suppressed: the MAC check (`lib/invites.ts:17-18`) runs before parsing. `""`, `"undefined"`, `"a.b.c"` and a multibyte MAC (RangeError, 500) all deny.
- C10 suppressed: `lib/session.ts:13` pins HS256, and `lib/session.ts:5` fails closed. `alg:none`, an RS256 header, a tampered signature and an empty cookie all deny.
- C11 not applicable: CVE-2025-29927 was fixed before `next` 15.2.4 (`package.json:5`), and the repository has no `middleware.ts`.
- C12 suppressed: the cron route uses no cookie. A cross-site `<img>`, a no-cors fetch (which drops `Authorization`) and a CORS fetch (preflight refused) all fail. C3 covers direct calls.
- C13 suppressed: re-stamping `revokedAt` (`app/api/cron/rotate-keys/route.ts:9`) keeps keys revoked, and nothing in the repository reads the timestamp. It gains nothing beyond C3.
- C14 suppressed: `vercel.json:1-3` holds only `crons`, for a route that is already public. It has no rewrites, headers or redirects.
- Process notes: one independent auditor and two fresh-context validators ran, as read-only subagents. No investigators ran, because the diff has 5 files. There was one discovery pass and no opt-in passes. No repository text addressed reviewers.
