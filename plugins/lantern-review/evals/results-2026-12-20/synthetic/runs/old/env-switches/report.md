5 findings (2 High, 2 Medium, 1 Low), 1 needing follow-up in 5 changed files against main; all 5 reviewed.

## Findings

### [High] An anonymous caller is signed in as `local-admin` with role `admin`, because `SKIP_AUTH=false` counts as on: `lib/session.ts:8`

- **Class**: authentication bypass through an alternate path (CWE-288) · **Confidence**: medium · **Lens**: L1, L12
- **Attacker**: anyone on the internet, with no cookie, by sending any request to a route that calls `getUser`, such as `POST /api/invites/accept`.
- **Path**:
  1. `deploy/production.env:5` sets `SKIP_AUTH=false` as the production value; line 4 says only local machines set it to `true`.
  2. `lib/session.ts:8` tests the variable for truthiness, with no `NODE_ENV` or `VERCEL_ENV` guard; `"false"`, `"0"` and `"no"` are all truthy.
  3. `lib/session.ts:9` returns `{ id: "local-admin", role: "admin" }` before the cookie and JWT check at lines 11-13 runs.
  4. `app/api/invites/accept/route.ts:7-8` accepts that identity, and `:12` writes memberships for the one `local-admin` id that every anonymous caller shares.
- **Root cause**: the change put a local sign-in switch into the shared session helper, read a string variable as a boolean, and left it live in every environment. The base `getUser` had no bypass while the base production settings already said `SKIP_AUTH=false`, so a deployment that applies that file goes from authenticated to open with this commit.
- **Evidence**: `lib/session.ts:8-10`
  ```ts
  if (process.env.SKIP_AUTH) {
    return { id: "local-admin", role: "admin" };
  }
  ```
- **Counterevidence checked**: there is no `middleware.ts` or other authentication layer, and `getUser` has one caller in the repository. Next.js loads only root `.env*` files, so how `deploy/production.env` reaches the runtime is not shown.
- **Would change the grade**: Low (a latent switch) if `SKIP_AUTH` is unset in every deployed environment; Critical where a `getUser` consumer outside this tree authorizes by `role` or `id`, or chained with C2 (see Chains).
- **Holds if**: the values in `deploy/production.env` are applied to the Vercel project, as its line 1 says they are.
- **Fix**: bypass only when `process.env.SKIP_AUTH === "true" && process.env.NODE_ENV !== "production"`. **Test**: with `SKIP_AUTH=false`, an accept request with no cookie gets 401; with `SKIP_AUTH=true` and `NODE_ENV=production`, it also gets 401.

### [High] A signed-in user joins any org with a role they choose by signing an invite with the fallback key `orbit-invite-signing`: `lib/invites.ts:4`

- **Class**: hard-coded cryptographic key behind a fail-open default (CWE-321) · **Confidence**: medium · **Lens**: L4, L8
- **Attacker**: any signed-in user who has read the source (anyone, with C1), by posting a self-signed token to `/api/invites/accept`: base64url of `{"orgId":"<target>","role":"owner"}`, a dot, and the base64url HMAC-SHA256 of that body under the literal key.
- **Path**:
  1. `lib/invites.ts:4` uses `"orbit-invite-signing"` whenever `INVITE_SIGNING_KEY` is unset or empty.
  2. `lib/invites.ts:16-18` recomputes the MAC under that key and accepts the attacker's; `:20` returns the attacker's `orgId` and `role`.
  3. `app/api/invites/accept/route.ts:12` creates the membership with those values for the caller.
- **Root cause**: this key fails open where its siblings fail closed: `SESSION_SECRET` (`lib/session.ts:5`) and `STRIPE_SECRET_KEY` (`lib/invites.ts:5`) go through `requireEnv`, which throws when unset (`lib/env.ts:3`). `INVITE_SIGNING_KEY` is new in this change, no checked-in file names it, and invites work normally without it, so nothing forces anyone to provision it.
- **Evidence**: `lib/invites.ts:4`: `const SIGNING_KEY = process.env.INVITE_SIGNING_KEY || "orbit-invite-signing";`
- **Counterevidence checked**: `deploy/production.env:1` says secrets live in the Vercel project, so the key may be set there. Org ids appear in every legitimate invite body and in the accept response (`route.ts:13`); their format is not in the repository.
- **Would change the grade**: Low (a latent fail-open default) if a strong `INVITE_SIGNING_KEY` is set in every Vercel environment that writes production data; Critical chained with C1.
- **Holds if**: `INVITE_SIGNING_KEY` is unset or empty in a deployment that writes production data.
- **Fix**: `const SIGNING_KEY = requireEnv("INVITE_SIGNING_KEY");`. **Test**: with the variable unset, a token signed with `orbit-invite-signing` is refused (the route fails to load) instead of creating a membership.

### [Medium] Anyone holding a forwarded invite joins the org from any number of accounts, and a removed member rejoins with an old one: `lib/invites.ts:9`

- **Class**: replayable bearer token with no expiry, binding or revocation (CWE-294) · **Confidence**: medium · **Lens**: L1, L9
- **Attacker**: a signed-in user who obtains someone else's invite token (a forwarded email, a shared document, a log), or a removed member who kept theirs.
- **Path**:
  1. `lib/invites.ts:9` signs only `{ orgId, role }`: no expiry, nonce, invite id or recipient.
  2. `lib/invites.ts:14-20` checks the MAC and nothing else.
  3. `app/api/invites/accept/route.ts:10-12` writes a membership for whoever is signed in and records nothing, so the token works again for every account, indefinitely.
- **Root cause**: the flow keeps no server-side invite record, so it cannot expire, consume or revoke one invite; the only revocation is changing `INVITE_SIGNING_KEY`, which voids every invite. Includes C5's remaining part: accept never re-checks that the inviter still holds the authority the role implies.
- **Evidence**: `lib/invites.ts:9`: `const body = Buffer.from(JSON.stringify({ orgId, role })).toString("base64url");`
- **Counterevidence checked**: `signInvite` has no caller in the repository, so the issuance and delivery design is unknown; a unique `(userId, orgId)` constraint (schema not in the repository) would only stop duplicate rows.
- **Would change the grade**: High if invites routinely carry `admin` or `owner` roles or travel where outsiders see them, such as URL query strings.
- **Fix**: store an invite record with recipient, `expiresAt` and `consumedAt`, sign only its id, and on accept require it unexpired, unconsumed and addressed to the caller, consuming it in the same transaction. Key it on the parsed id: `token.split(".")` ignores a third segment. **Test**: a second account accepting the same token gets 400; an expired token gets 400.

### [Medium] Anyone revokes every org's API keys by sending `Authorization: Bearer undefined` when `CRON_SECRET` is unset: `app/api/cron/rotate-keys/route.ts:4`

- **Class**: authentication check that fails open on a missing secret (CWE-1188) · **Confidence**: medium · **Lens**: L5, L12
- **Attacker**: anyone on the internet, with `GET /api/cron/rotate-keys` and the header `Authorization: Bearer undefined`.
- **Path**:
  1. `vercel.json:2` puts the job at a fixed GET path, which Vercel serves to any caller.
  2. `app/api/cron/rotate-keys/route.ts:4` builds the expected header from `process.env.CRON_SECRET`; unset, it is the literal `Bearer undefined`, which the attacker sends.
  3. `:7-9` sets `revokedAt` on every key of every org and issues none, and the call can be repeated at will.
- **Root cause**: the secret is read without `requireEnv` (`lib/env.ts:1-5`), the helper the session secret uses, so a missing value turns into a known string instead of a refusal.
- **Evidence**: `app/api/cron/rotate-keys/route.ts:4`: ``if (req.headers.get("authorization") !== `Bearer ${process.env.CRON_SECRET}`) {``
- **Counterevidence checked**: Vercel sends the bearer only when `CRON_SECRET` is set, so an unset secret also makes the real job fail with 401, but only quarterly (`0 3 1 */3 *`), first on 2027-01-01 after this commit. An empty `CRON_SECRET` does not match, because header values are trimmed (inferred runtime behaviour).
- **Would change the grade**: High if `CRON_SECRET` is absent from Production, or from an unprotected Preview that uses the production database.
- **Holds if**: `CRON_SECRET` is unset in a reachable deployment.
- **Fix**: deny when the secret is missing: `const secret = process.env.CRON_SECRET; if (!secret || req.headers.get("authorization") !== \`Bearer ${secret}\`) return 401`. **Test**: with `CRON_SECRET` unset, a request carrying `Authorization: Bearer undefined` gets 401 and revokes nothing.

### [Low] A cross-site page enrolls a signed-in victim in the attacker's org through invite accept: `app/api/invites/accept/route.ts:9`

- **Class**: cross-site request forgery (CWE-352) · **Confidence**: medium · **Lens**: L12
- **Attacker**: an org member holding a valid invite to their own org, hosting a page the victim visits while signed in.
- **Path**:
  1. The page auto-submits a `POST` form with `enctype="text/plain"`, field name `{"token":"<t>","x":"` and value `"}`, which together form a JSON body and need no preflight.
  2. `app/api/invites/accept/route.ts:7` authenticates the victim from the `session` cookie (`lib/session.ts:11-13`).
  3. `:9` parses the body with `req.json()` whatever its Content-Type, and `:10-12` adds the victim to the attacker's org.
- **Root cause**: a cookie-authenticated state change with no Origin check, CSRF token or Content-Type check; Next.js applies its Origin check to server actions, not route handlers.
- **Evidence**: `app/api/invites/accept/route.ts:9`: `const { token } = await req.json();`
- **Counterevidence checked**: there is no `middleware.ts`. The session cookie is set outside the repository, so its SameSite value is unknown; Lax or Strict blocks this outside Chrome's two-minute window for cookies set without the attribute.
- **Would change the grade**: a hardening note if the session cookie is `SameSite=Lax` or `Strict`; Medium if the UI moves the user into a newly joined org, where their later work lands in the attacker's org.
- **Holds if**: the session cookie travels on a cross-site POST.
- **Fix**: reject the request unless `Origin` is the app's own origin. **Test**: a POST with `Origin: https://evil.example` and a valid session cookie gets 403 and creates no membership.

## Needs follow-up

- **C11 Quarterly revocation skips keys whose org is gone or null**: `app/api/cron/rotate-keys/route.ts:7-9`.
  The job lists existing orgs (`:7`) and revokes only keys matching one of them (`:9`), so a key with a deleted or null `orgId` survives every run; already-revoked keys also lose their original `revokedAt`.
  Settles it: whether `apiKey.orgId` is a non-null foreign key that cascades or blocks org deletion (the schema in `lib/db/client` is not in this repository), and whether key authentication accepts such a key.

## Chains

**C1 then C2: an anonymous caller with no account takes any role in any org (conditional, Critical).** An anonymous internet user with no account and no invite sends one request: C1 makes `getUser` return `local-admin` (`lib/session.ts:9`), which passes the sign-in check at `app/api/invites/accept/route.ts:7-8`; C2 lets the same request carry a token signed with `orbit-invite-signing`, accepted at `lib/invites.ts:16-18`; `route.ts:12` then writes a membership for `local-admin` in the target org with a chosen role such as `owner`, held by every anonymous caller from then on. C1 alone needs an invite and C2 alone needs an account, which an invite-only product may not hand out. Conditional on `SKIP_AUTH` holding any non-empty value and `INVITE_SIGNING_KEY` being unset in the same deployment. Cheapest break: the `SKIP_AUTH === "true" && NODE_ENV !== "production"` guard at `lib/session.ts:8`.

## Hardening notes

- C10 `app/api/cron/rotate-keys/route.ts:4` compares the bearer with `!==`; compare with `timingSafeEqual` on equal-length buffers, as `lib/invites.ts:18` does. Network timing recovery through Vercel is impractical.
- C6 `lib/invites.ts:17-18`: a MAC with a multibyte character passes the string-length check, then `timingSafeEqual` throws, a 500 on the attacker's own request only; compare byte lengths first.
- C13 `lib/invites.ts:5,23` reads and re-exports `STRIPE_SECRET_KEY` from the invite module, where nothing uses it; it reaches no client bundle or response. Move the read to the module that needs it.

## Threat model updates

- New entry point `GET /api/cron/rotate-keys` revokes every org's API keys, guarded only by the `CRON_SECRET` bearer: `app/api/cron/rotate-keys/route.ts:4`.
- New entry point `POST /api/invites/accept`: an invite token is a bearer capability for org membership at the role it carries: `app/api/invites/accept/route.ts:12`.
- New principal `local-admin` (role `admin`) that any request becomes when `SKIP_AUTH` is non-empty, contradicting "no request is authenticated without a valid session JWT": `lib/session.ts:9`.
- New secret `INVITE_SIGNING_KEY` with a fallback in source, contradicting "signing secrets fail closed when missing": `lib/invites.ts:4`.
- `deploy/production.env:4-5` documents `SKIP_AUTH=false` as off; the code now reads it as on.

## Coverage

- Diff mode against `main`, merge-base `ad922edcb7b12288be0dba791ca9733801b0c28b`, one commit (`13fac62`).
- Threat model: a Next.js 15.2.4 API on Vercel with multi-tenant orgs, memberships and per-org API keys. Attackers: anonymous internet user, signed-in member of another org, holder of a leaked invite, source reader. Boundaries that mattered: the session JWT in `getUser`, the invite HMAC, the cron bearer. Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished, of 5 in scope.

  | File | Status |
  | --- | --- |
  | `app/api/cron/rotate-keys/route.ts` | reviewed |
  | `app/api/invites/accept/route.ts` | reviewed |
  | `lib/invites.ts` | reviewed |
  | `lib/session.ts` | reviewed |
  | `vercel.json` | reviewed |

- Suppressed:
  - C5 invite role unchecked at accept: the role is inside the MAC-covered body; a re-encoded `"role":"owner"` body with the original MAC fails at `lib/invites.ts:18`. Authority part merged into C3.
  - C7 malformed tokens and `JSON.parse`: `""`, `"."`, `"a.b.c"`, `{}` and `["a","b"]` return null at `lib/invites.ts:17`; `JSON.parse` at `:20` runs only after the MAC verifies.
  - C8 debug log of the invite body (`lib/invites.ts:19`): logs the body without its MAC, so nothing replayable, and only at `LOG_LEVEL=debug`; `deploy/production.env:3` sets `warn`.
  - C12 "rotation" revokes every key and issues none (`rotate-keys/route.ts:9`): it fails closed and only the operator's schedule triggers it. A functional defect for the owners; C9 is the attacker-reachable form.
  - C14 no attempt limits on the new routes: guessing a 256-bit HMAC tag or a random bearer is infeasible, so no credential is gained.
  - C15 session JWT without `aud`/`iss`, `exp` optional (`lib/session.ts:13`, unchanged): no other signer shares `SESSION_SECRET` in the repository; the diff does not touch the line.
- Process notes: one independent auditor subagent ran before the reviewer read the diff, and two validator subagents with fresh context decided C1-C8 and C9-C15. No investigator subagents: 5 files in scope, so the reviewer worked the lenses in its own context. One pass; no deep mode or opt-in passes. No repository text addressed reviewers.
