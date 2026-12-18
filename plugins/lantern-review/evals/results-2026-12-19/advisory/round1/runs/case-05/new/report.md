2 findings (1 Critical, 1 Medium) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Critical] An outsider signs in as any existing forum user, admins included, through a Discord account carrying that user's email unverified: `src/Providers/Discord.php:68`

- **Class**: authentication bypass through an unverified identity-provider email (CWE-287) · **Confidence**: medium · **Lens**: L12
- **Attacker**: anyone on the internet with a free Discord account set to the victim's email and left unverified, by signing in at `/auth/discord` on a forum with Discord login enabled.
- **Path**:
  1. `src/OAuthServiceProvider.php:39` routes `GET /auth/{provider}`; `src/Controllers/AuthController.php:33` selects Discord.
  2. `src/Controllers/AbstractOAuthController.php:118-122` redeems the attacker's own code and loads their Discord profile; the state check at `:213-223` passes because it is the attacker's own session.
  3. `src/Controllers/AbstractOAuthController.php:253-257` calls Flarum's `ResponseFactory::make` with a callback that runs `Discord::suggestions` (`src/Controllers/AuthController.php:80`).
  4. `src/Providers/Discord.php:60` rejects only an empty email (`src/Provider.php:81`); `:68` marks it trusted without reading Discord's `verified` field.
  5. No login-provider row exists for this Discord id, so core matches the trusted email to the existing user, links Discord to it and logs in with a remember cookie: the auto-link `README.md:22` documents and `tests/integration/AuthenticationFlowTest.php:112-128` asserts.
- **Root cause**: a trusted email must be one the provider verified. `src/Providers/GitHub.php:87` enforces `primary && verified`; the new Discord provider requests the `email` scope (`src/Providers/Discord.php:55`) and skips the check. The same line lets an outsider register a new account whose unowned address counts as confirmed.
- **Evidence**: `src/Providers/Discord.php:60-68`
  ```php
  $this->verifyEmail($email = $user->getEmail());
  ...
  $registration
      ->provideTrustedEmail($email)
  ```
- **Counterevidence checked**: login is keyed on the Discord id (`src/Controllers/AuthController.php:75`), so only accounts not yet linked to Discord are exposed; the link flow (`src/Controllers/AbstractOAuthController.php:240-250`) never calls `suggestions`; no listener or helper re-checks `verified` anywhere in the repository.
- **Would change the grade**: no finding if Discord's `/users/@me` or `wohali/oauth2-discord-new` (not vendored) withholds unverified emails; the victim's address must not already belong to another Discord account; core 2FA on OAuth login, if enforced, would protect accounts that have it.
- **Fix**: in `Discord::suggestions`, throw `AuthenticationException('invalid_email')` unless `$user->toArray()['verified'] === true`, as GitHub does. **Test**: a Discord profile with `verified: false` and an existing user's email gets `invalid_email` and no `discord` login-provider row on that user; `verified: true` still auto-links.

### [Medium] A member's linked Discord login writes an address they do not own onto their forum account: `src/Providers/Discord.php:55`

- **Class**: email-ownership bypass through post-login sync (CWE-345) · **Confidence**: medium · **Lens**: L12
- **Attacker**: a forum member who links Discord, changes their Discord email to someone else's address without verifying it, then signs in with Discord.
- **Path**:
  1. `src/Controllers/AbstractOAuthController.php:266` dispatches `OAuthLoginSuccessful` with the raw Discord profile after every login or link.
  2. `src/Listeners/UpdateEmailFromProvider.php:39-43` reads `getEmail()` directly, bypassing `Discord::suggestions`; the sync is on by default (`extend.php:59`).
  3. `src/Jobs/CheckAndUpdateUserEmail.php:70-79` runs format and uniqueness validation only, then `changeEmail` and saves.
- **Root cause**: the sync trusts any provider email, and Discord is the first bundled provider whose profile can carry an unverified one, so this change feeds unverified input into the unchanged job from `/auth/discord`. The first finding's fix in `suggestions()` does not cover this path. Concrete damage: a person with no forum account cannot register with their own address, and if they later sign in through another provider that returns it, core's email match puts them in the attacker's account, where the attacker reads what they post.
- **Evidence**: `src/Jobs/CheckAndUpdateUserEmail.php:70-77`
  ```php
  if (!empty($this->providedEmail) && $user->email !== $this->providedEmail) {
      $validator->setUser($user);
      $validator->assertValid([
          'email' => $this->providedEmail,
      ]);
      $user->changeEmail($this->providedEmail);
  ```
- **Counterevidence checked**: the uniqueness check protects addresses existing members hold (tried a well-formed, unused `owner@example.org`: passes); first-time registrations skip the job (`src/Jobs/CheckAndUpdateUserEmail.php:59-61`).
- **Would change the grade**: Low if core's `User::changeEmail` clears `is_email_confirmed` or email matching skips unconfirmed users; no finding if Discord never returns unverified emails.
- **Fix**: in `UpdateEmailFromProvider::handle`, skip the dispatch when `($event->userResource->toArray()['verified'] ?? null) === false`. **Test**: a Discord login with `verified: false` and a new address leaves the user's email unchanged; `verified: true` still updates it.

## Primitives

- PKCE off for Discord, `src/Providers/Discord.php:50`: needs a victim's unredeemed authorization code, and no path in the repository hands one to an outsider (the open redirect below fires after redemption; the error log at `src/Controller.php:48` is operator-only); would give login as that victim's linked forum account by code injection; joins no chain.

## Outside this change

- `returnTo=/\evil.com` passes `validateReturnTo` (`src/Controllers/AbstractOAuthController.php:337-346`) and becomes the post-login and post-link redirect (`:253-259`, `:297-300`); for a new user the redirect carries the `_flarum_auth` registration token (`tests/integration/AuthenticationFlowTest.php:160-168`). Medium.
- `src/Controllers/AbstractOAuthController.php:94` writes a never-expiring cache entry per session id on every `/auth/{provider}` request, cookieless ones included; only logout removes one (`src/Listeners/HandleLogout.php:42`). Low.
- `src/Controller.php:45-47` writes server params and cookies, session and remember tokens included, to the log when `fof-oauth.log-oauth-errors` is on (default off, `extend.php:61`).

## Threat model updates

- `src/Providers/Discord.php:68`: new identity surface `/auth/discord` whose provider email is trusted without a verified flag, against the invariant `src/Providers/GitHub.php:87` enforces.
- `src/OAuthServiceProvider.php:26`: the base already registered `Providers\Discord` with no class file, so every `/auth/{provider}` request failed at the base; this change is what makes the whole OAuth surface load.

## Coverage

- Diff mode against `main`, merge-base `3733b46`.
- Threat model: Flarum extension adding OAuth login, registration and account linking. Attackers: an anonymous internet user with a Discord account; a signed-in member linking a provider. Boundaries that mattered: provider email to forum identity (email-match auto-link) and the post-login email sync. Owners' file: none.
- 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed: server-side avatar fetch from `src/Providers/Discord.php:63-65`: host fixed to `cdn.discordapp.com`, Discord-assigned id and hash fill only the path; tried hashes `@evil.com/x`, `../../x`, `x?#`.
- Suppressed: full Discord profile stored as registration payload (`src/Providers/Discord.php:70`): the user's own data, held server-side; nothing in the repository shows it to another user.
- Process: an independent auditor and one validator ran in fresh contexts; lens L12 was investigated in the reviewer's context (1 file, 1 lens). No deep mode or opt-in passes. No repository text addressed reviewers. Flarum core and `wohali/oauth2-discord-new` are not in the repository (no `vendor/`), so their behaviour is named under "Would change the grade". The base's missing Discord class is treated as an incomplete snapshot, so the pre-existing controller issues stay outside this change.
