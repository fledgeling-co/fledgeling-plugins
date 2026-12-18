1 finding (1 Medium) and 1 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] A Discord user can make an email address they never verified the address on their forum account: `src/Providers/Discord.php:73`

- **Class**: insufficient verification of an identity claim (CWE-345) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any internet user with a Discord account. They sign up or link through `/auth/discord` with their Discord email set to an address they do not own and leave it unverified.
- **Path**:
  1. `src/Providers/Discord.php:73-77` checks `verified`, but only on the registration path, where it downgrades an unverified address to a suggestion.
  2. After any Discord login or link (`src/Controllers/AbstractOAuthController.php:240-250`, `:266`), `OAuthLoginSuccessful` carries the full Discord resource owner (`:306-318`).
  3. `src/Listeners/UpdateEmailFromProvider.php:39-43` queues `CheckAndUpdateUserEmail` with the raw `getEmail()`. The setting is on by default (`extend.php:59`).
  4. `src/Jobs/CheckAndUpdateUserEmail.php:70-79` checks only format and uniqueness, then calls `changeEmail()` and saves.
- **Root cause**: the change sets an invariant, that an unverified Discord email is only a suggestion, and the per-login email sync bypasses it. The sync trusts `getEmail()` for every provider, and Discord makes an unverified address free to produce. The expected control is the change's own check at `Discord.php:73`.
- **Evidence**:
  ```php
  // src/Providers/Discord.php:73-76: trust decided on registration only
  if ($payload['verified'] ?? false) {
      $registration->provideTrustedEmail($email);
  } else {
      $registration->suggestEmail($email);
  // src/Listeners/UpdateEmailFromProvider.php:39: sync takes getEmail() with no verified check
  if ((bool) $this->settings->get('fof-oauth.update_email_from_provider') && method_exists($event->userResource, 'getEmail')) {
  ```
- **Counterevidence checked**:
  - The `UserValidator` uniqueness check (`CheckAndUpdateUserEmail.php:71-75`) stops this from taking an existing member's address.
  - Admins can turn the setting off.
  - The job predates this change. Discord is a new entry point to it.
- **Would change the grade**:
  - **High** if Flarum core `User::changeEmail` leaves the account confirmed and core's email-match auto-link (`UPGRADE.md:44`, `:60`) binds the real owner's later Google or GitHub sign-in into this account, which the attacker still reaches through Discord.
  - **Low** if Discord never returns an unverified address in `email`, or if core already allows the same squat through an unconfirmed signup.
- **Fix**: add a hook to `Provider` that returns an email only when the provider attests that it is verified. Discord implements it with the line 73 check. `UpdateEmailFromProvider.php:39` dispatches the job only when the hook returns an address.
- **Test**: a Discord login with `verified: false` and a new email leaves the forum email unchanged. With `verified: true`, it still updates.

## Needs follow-up

- **An unverified Discord email may auto-link the attacker into an existing member's account**: `src/Providers/Discord.php:73-77`, which calls core `ResponseFactory::make` from `src/Controllers/AbstractOAuthController.php:253-260`.
- The gate holds only if core auto-links on provided emails alone. `tests/integration/AuthenticationFlowTest.php:112-127` expects an auto-link from a GitLab owner without `confirmed_at`, and `GitLab.php:76-80` only suggests that email.
- Settles it: whether Flarum 2.x `ResponseFactory::make` auto-links on a suggested email, or only on `getProvided()['email']`.

## Hardening notes

- `src/Providers/Discord.php:49-52` turns PKCE off. State is session-bound and compared with `hash_equals` (`AbstractOAuthController.php:213-223`). Turn PKCE on if Discord supports it (RFC 9700 recommends it for confidential clients).

## Outside this change

- `src/Jobs/CheckAndUpdateUserEmail.php:70-79` also syncs unverified emails from Google (`Google.php:76`), GitLab (`GitLab.php:76`) and LinkedIn (`LinkedIn.php:66`). The fix above should cover them.
- When `fof-oauth.log-oauth-errors` is on (default off, `extend.php:61`), `src/Controller.php:41-52` logs cookie and server params on OAuth errors, including session and remember cookies.

## Coverage

- Mode: diff against `main`, merge-base `fd1b3d63db555202f74bec167cdd0044da679803`. The one changed file is `src/Providers/Discord.php`, added. `src/OAuthServiceProvider.php:26` already tags it, so the change turns on `/auth/discord`.
- Threat model:
  - System: the fof/oauth Flarum 2.x extension, which handles OAuth login, registration and linking through one route, `GET /auth/{provider}`.
  - Attackers: an anonymous user holding a Discord account, a member with Discord linked, and a cross-site attacker.
  - Boundaries that mattered: the Discord profile deciding which email is provided versus suggested, core's email-match auto-link, the per-login email sync, and the state/PKCE check on the callback.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - **PKCE off allows a leaked code to be redeemed**: the source shows no code-leak channel, and state blocks cross-site injection (`AbstractOAuthController.php:218-220`). Moved to hardening notes.
  - **Avatar URL steers a server-side fetch**: the scheme and host are literals (`Discord.php:68-69`), and only the path comes from Discord's API. Path-only control is not SSRF.
  - **Profile fields reach payload or username unsafely**: `suggestUsername` only pre-fills an editable form. Nothing in `src/` or `js/src` reads the payload back or renders it raw (`Discord.php:79-81`).
  - 5 further scenario checks were resolved without a candidate:
    - login CSRF (`AbstractOAuthController.php:220`)
    - linking to another user (`:246`, `:282`)
    - disabled providers (`AuthController.php:32-43`)
    - fast-track resume (never written in `src/`)
    - secrets in the diff (settings-sourced, `Discord.php:43-44`)
- Process: an independent auditor and one validator ran in separate contexts from the reviewer. This was a single pass, not deep mode. No repository text addressed reviewers.
