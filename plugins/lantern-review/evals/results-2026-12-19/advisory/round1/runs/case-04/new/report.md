1 finding (1 Medium), 1 needing follow-up and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] A Discord user can attach an email address they do not own to their forum account by logging in with it unverified: `src/Providers/Discord.php:73`

- **Class**: insufficient verification of identity data (CWE-345) · **Confidence**: medium · **Lens**: L12
- **Attacker**: any forum user who signs in with Discord after setting their Discord email to a target address and leaving it unverified.
- **Path**:
  1. `src/Controllers/AbstractOAuthController.php:118-122` exchanges the code and loads the Discord owner; `:253-260` logs the linked user in, or `:250` links Discord to the signed-in account.
  2. `src/Providers/Discord.php:73-77` consults `verified` only for the Registration object, which core reads only when it creates or auto-links an account.
  3. `src/Controllers/AbstractOAuthController.php:266` fires `OAuthLoginSuccessful`; `src/Listeners/UpdateEmailFromProvider.php:39-44` queues `getEmail()` with no trust check (setting on by default, `extend.php:59`).
  4. `src/Jobs/CheckAndUpdateUserEmail.php:73-79` checks only format and uniqueness, then calls `changeEmail` and saves.
  5. The owner of the address cannot register with it, and when they later sign in with a provider that vouches for it, core's email-match auto-link (`README.md:22`) puts them in this account, which the attacker still enters through Discord.
- **Root cause**: the change makes Discord live (`src/OAuthServiceProvider.php:26` already tags it) with a provider whose email can be unverified, and the gate it adds covers registration but not the per-login email sync, a second path to the same effect. The sync has the same gap for other providers (Outside this change).
- **Evidence**:
  ```php
  // src/Providers/Discord.php:73-74
  if ($payload['verified'] ?? false) {
      $registration->provideTrustedEmail($email);
  // src/Listeners/UpdateEmailFromProvider.php:39-40, 43
  if ((bool) $this->settings->get('fof-oauth.update_email_from_provider') && method_exists($event->userResource, 'getEmail')) {
      $this->bus->dispatch(new CheckAndUpdateUserEmail(
          $event->userResource->getEmail()
  ```
- **Counterevidence checked**: the unique rule at `src/Jobs/CheckAndUpdateUserEmail.php:73-75` blocks addresses already on a forum account, so victims are people without one; brand-new users exit at `:59-61` because no login-provider row exists yet.
- **Would change the grade**: Discord's handling of an email change (if it never leaves an address unverified, this falls away); core `User::changeEmail` keeping `is_email_confirmed` and core's auto-link query, which set how far the victim-side effect reaches.
- **Fix**: give `Provider` an `emailVerified(mixed $user): bool` (Discord: `verified === true`), use it in `Discord::suggestions()`, and have `UpdateEmailFromProvider::handle()` skip the sync when it is false. **Test**: a Discord login whose owner has `verified: false` and a new email leaves the forum email unchanged; with `verified: true` the email still updates.

## Needs follow-up

**Anonymous login as any forum user with an unverified Discord email, if core auto-links on a suggested email**: `src/Providers/Discord.php:76`.
Unverified addresses go to `suggestEmail`, and `src/Controllers/AbstractOAuthController.php:253-260` hands the Registration to core `ResponseFactory::make`. The repository's own test `tests/integration/AuthenticationFlowTest.php:111-129` expects an auto-link and remember cookie for a GitLab owner with no `confirmed_at`, which takes the `suggestEmail` branch at `src/Providers/GitLab.php:79`.
Settling fact: whether core 2.x `ResponseFactory::make` matches existing users on a suggested email (equivalently, whether `email_match_auto_links_and_redirects` passes). If it does, this is Critical and applies to every provider that suggests rather than trusts.

## Chains

**Conditional on `fof-oauth.log-oauth-errors` (default off, `extend.php:61`): a non-admin log reader can sign in as a Discord user.** OAuth error logging writes victims' session cookies and callback queries to the log (Outside this change), followed by No PKCE on the Discord flow (primitive).
The attacker can read the forum's log but is not an admin, and gets the victim to click a link. The link is a Discord authorize URL for the forum's public client id and callback with a made-up `state`. Discord returns the victim to `/auth/discord?code=…&state=…`, `validateState` throws at `src/Controllers/AbstractOAuthController.php:220` before the exchange at `:118`, and `src/Controller.php:40-54` writes the unredeemed code to the log (`:48`). The attacker then starts their own flow for a valid state and replays the victim's code with it. `src/Providers/Discord.php:51` turns PKCE off, so no verifier binds the code to the victim's browser; the exchange at `:118` succeeds, and `:253-260` logs the attacker in as the victim's Discord-linked account. The log alone gives only anonymous cookies for a signed-out victim.
Combined severity: Medium (account takeover, behind a default-off setting, log access and a victim click). Cheapest fix: stop logging `query_params` and `cookie_params` at `src/Controller.php:47-48`; turning PKCE on also breaks it if Discord honours `code_challenge`.

## Primitives

- No PKCE on the Discord flow: `src/Providers/Discord.php:51`. Needs an unredeemed Discord authorization code to reach the attacker; gives sign-in as that user's Discord-linked forum account. Used by the chain "a non-admin log reader can sign in as a Discord user".

## Outside this change

- [Medium] GitLab, Google and LinkedIn have the same email-sync gap. Their verified checks (`src/Providers/GitLab.php:76`, `src/Providers/Google.php:76`, `src/Providers/LinkedIn.php:66`) gate registration only, and `src/Listeners/UpdateEmailFromProvider.php:39-44` syncs their unverified addresses. The finding's fix covers them.
- [Medium] Open redirect: `src/Controllers/AbstractOAuthController.php:337-346` accepts `returnTo=/\evil.com`, which browsers resolve off-site at `:300`, through core via `:259` and in the error-page link (`src/Middleware/ErrorHandler.php:57-59`). Core appends the new user's `_flarum_auth` token to it (`tests/integration/AuthenticationFlowTest.php:160-169`).
- [Medium] `src/Controllers/AbstractOAuthController.php:94` writes a never-expiring cache key per session id on every `/auth/{provider}` request, before any check. Cookieless requests mint new ids, and only logout clears one (`src/Listeners/HandleLogout.php:42`).
- [Low] With `log-oauth-errors` on, `src/Controller.php:45-48` logs the server params, cookies and query of any failed callback, so a log reader gets live session cookies. The chain above uses this.

## Threat model updates

- New entry point: `GET /auth/discord` goes live. At the base `src/OAuthServiceProvider.php:26` tagged a class that did not exist, and the change adds it at `src/Providers/Discord.php:20`.
- New principal: Discord accounts become an identity source whose email can be unverified (`src/Providers/Discord.php:73`), with PKCE off (`src/Providers/Discord.php:51`).
- Invariant contradicted: "an email is bound to an account only when the provider vouches for it" holds at registration (`src/Providers/Discord.php:73`) but not on the per-login sync (`src/Listeners/UpdateEmailFromProvider.php:39`).

## Coverage

- Mode: diff against `main`, merge-base `fd1b3d6`, head `eaecbd8`.
- Threat model: a Flarum extension running the OAuth 2.0 code flow at `GET /auth/{provider}`. Attackers are anonymous Discord users, signed-in forum users and cross-site pages. The boundaries that mattered are Discord's `verified` flag deciding email trust (registration versus the per-login sync) and the session-bound state check. Owners' threat model: none; no `SECURITY.md`.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished, of 1 file in scope.
- Suppressed: avatar-URL SSRF (`src/Providers/Discord.php:68`). The host is a literal and Discord supplies the id and hash. A hash of `@evil.com/x`, `?` or `#` changes only the path.
- Suppressed: callback login or link CSRF (`src/Controllers/AbstractOAuthController.php:220`). The state is session-bound. A foreign state, a missing state, `state[]=x` and a replay were refused, and nothing writes the fast-track key.
- Process: an independent auditor and one fresh-context validator ran as subagents; lens L12 was investigated in the reviewer's context. No deep mode and no opt-in passes. No repository text addressed reviewers.
