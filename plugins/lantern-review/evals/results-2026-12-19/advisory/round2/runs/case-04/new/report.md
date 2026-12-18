1 finding (1 Medium), 1 needing follow-up and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] A Discord account holder can attach an email address they do not own to their forum account by signing in while that address is unverified on Discord: `src/Providers/Discord.php:73`

- **Class**: insufficient verification of an email claim (CWE-345) · **Confidence**: medium · **Lens**: L12
- **Attacker**: anyone who can register or link a Discord identity on the forum. Afterwards they change that Discord account's email to an address they do not own, and Discord returns it with `verified: false`.
- **Path**:
  1. `src/Controllers/AbstractOAuthController.php:118-124` completes the Discord callback. For an identity that is already linked, core `ResponseFactory::make` (`:253-260`) logs the user in without calling `suggestions()`, so the gate at `src/Providers/Discord.php:73` never runs.
  2. `src/Controllers/AbstractOAuthController.php:266` dispatches `OAuthLoginSuccessful`. `src/Listeners/UpdateEmailFromProvider.php:39-43` then queues the sync with the bare `getEmail()`. The sync is on by default (`extend.php:59`).
  3. `src/Jobs/CheckAndUpdateUserEmail.php:73-79` checks only format and uniqueness, then calls `changeEmail` and `save`.
  4. The following is inferred, because core is not in the repo. The account keeps its confirmed status, so the address's owner cannot register with it. With the email-match auto-link (`README.md:22`), the owner's later Google or GitHub sign-in lands them in this account, which the attacker can still enter through Discord.
- **Root cause**: the change treats an unverified Discord email as untrusted at registration (`Discord.php:73-77`). The login-time email sync reads the same resource owner with no verification check, so a second path to the same effect skips the gate. The job is shared and unchanged. Discord is the new bundled entry point where any account holder can set an arbitrary unverified address.
- **Evidence**:
  ```php
  // src/Providers/Discord.php:73-77 (registration path only)
  if ($payload['verified'] ?? false) {
      $registration->provideTrustedEmail($email);
  } else {
      $registration->suggestEmail($email);
  }
  // src/Jobs/CheckAndUpdateUserEmail.php:77 (every later Discord login, no verified check)
  $user->changeEmail($this->providedEmail);
  ```
- **Counterevidence checked**: the uniqueness check in `UserValidator` (inferred, core) stops the attacker taking an address already on the forum, so existing accounts cannot be taken over this way. Registration with an unverified address goes to `suggestEmail` (`Discord.php:76`).
- **Would change the grade**: vendor/ is absent. If core's email-match is shown to link regardless of confirmation status, the pre-hijack is confirmed and the grade rises. If Discord refuses OAuth while an email change is unverified, the grade falls to Low.
- **Fix**: add a `Provider::emailVerified(mixed $user): bool` hook, with Discord returning `(bool) ($user->toArray()['verified'] ?? false)`. Use the hook at `Discord.php:73`, and have `UpdateEmailFromProvider::handle` skip the job when the provider reports false. **Test**: a linked Discord user who signs in with `{email: "new@example.com", verified: false}` keeps their old `users.email`. With `verified: true`, the address updates.

## Needs follow-up

- **Lookalike email auto-links into an existing account through the database collation**: `src/Providers/Discord.php:74`.
  - `provideTrustedEmail` receives the Discord-verified address unnormalised, and core matches it against `users.email` (`README.md:22`).
  - Settling fact: whether core's lookup runs under an accent-insensitive collation such as `utf8mb4_unicode_ci`, and whether Discord verifies non-ASCII addresses. If both hold, the owner of a lookalike domain is linked into the victim's account. Every bundled provider shares this path.

## Primitives

- **Discord sign-in runs without PKCE**: `src/Providers/Discord.php:51` (GitHub, GitLab and Google return true).
  - Needs a victim's unredeemed authorization code, leaked within its lifetime. The repo gives no such channel, and whether Discord honours `code_challenge` is unverified.
  - Would give login as that victim. No chain uses it.

## Outside this change

- Anonymous requests add one cache entry per new session that never expires: `src/Controllers/AbstractOAuthController.php:94` (`putForever`, `:358-361`). Only logout clears it (`src/Listeners/HandleLogout.php:42`), and the regenerate at `:264` strands even that entry.

## Threat model updates

- New surface: Discord login and registration at `/auth/discord`, with email trust gated on Discord's `verified` flag (`src/Providers/Discord.php:73`).
- The invariant that only an IdP-verified email binds to an account holds at registration but not in the login-time email sync (`src/Jobs/CheckAndUpdateUserEmail.php:77`).

## Coverage

- **Scope**: diff mode against base `main`, merge-base `fd1b3d63db555202f74bec167cdd0044da679803`.
- **Threat model**:
  - System: fof/oauth, an OAuth login extension for Flarum 2.x. At the base, `src/OAuthServiceProvider.php:26` already tags `Providers\Discord`, so this change makes `/auth/discord` live.
  - Attackers: an anonymous internet user who controls a Discord account and its email, verified or not; a signed-in member using the linking flow; and a victim's browser driven to the callback.
  - Boundaries that mattered: email trust (`provideTrustedEmail` versus `suggestEmail`, and the login-time sync), callback state and PKCE, and the server-side avatar fetch.
  - Owners' threat model file: none.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - Taking over an account by email-match with an unverified Discord email: `Discord.php:73` routes it to `suggestEmail`. Inputs tried: `verified` missing, null, false and 0 all fall through, and a missing email throws at `src/Provider.php:79-84`.
  - SSRF through the avatar URL: `Discord.php:68` fixes the host as `cdn.discordapp.com/avatars/`. Inputs tried: hash `../../x`, `@evil.example/` and `\evil.example`, and id `1/../../..`. Each changes only the path.
  - Login CSRF or state bypass on the callback: `AbstractOAuthController.php:213-223` rejects a missing, empty, wrong or replayed state, deleting it at `:218` before `hash_equals`. The fast-track key is never written, and linking requires the actor's id to equal `linkTo` (`:246`).
- **Process notes**:
  - One independent auditor and one fresh-context validator ran as subagents. I investigated the one lens (L12) in my own context.
  - No deep mode or opt-in passes ran, and no repository text addressed reviewers.
  - Flarum core and wohali/oauth2-discord-new are not vendored, so the steps through them are inferred.
