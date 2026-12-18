2 findings (1 Critical, 1 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Critical] Anyone whose Discord account carries a forum user's email, verified or not, is logged in as that user: `src/Providers/Discord.php:68`

- **Class**: improper authentication through an unverified identity-provider email (CWE-287) · **Confidence**: medium · **Lens**: L1
- **Attacker**: an anonymous internet user on a forum where an admin has enabled Discord login (`src/Controllers/AuthController.php:34`). They set the victim's address, admins included, as their Discord email and never verify it.
- **Path**:
  1. `src/Controllers/AbstractOAuthController.php:108-122` validates the attacker's own state, redeems their code and fetches their Discord profile.
  2. `src/Controllers/AbstractOAuthController.php:253-260` hands the unlinked Discord id to core's `ResponseFactory::make`, which calls `Discord::suggestions` through `src/Controllers/AuthController.php:80`.
  3. `src/Providers/Discord.php:60` checks only that the email is non-empty (`src/Provider.php:81`), and `src/Providers/Discord.php:68` marks it trusted.
  4. Core finds the user with that email, links the attacker's Discord id to them and logs the attacker in with a remember cookie (`README.md:22`, asserted in `tests/integration/AuthenticationFlowTest.php:112-128`). The link holds for later logins. With email sync on by default (`extend.php:59`), the attacker can also move the account's email to an address they own, which hands them password reset.
- **Root cause**: an identity provider's email should be trusted only when the provider says it verified it. Discord reports that in `verified`, and nothing reads it. The sibling `src/Providers/GitHub.php:87` keeps only `primary && verified` addresses. When no forum user has the address yet, the same trusted email pre-registers an account under it. The victim's later Google or GitHub sign-in is then auto-linked into that account, and the attacker keeps Discord access to it.
- **Evidence**: `src/Providers/Discord.php:60-68`, with `verifyEmail` at `src/Provider.php:81` testing `empty($email)` only:
  ```php
  $this->verifyEmail($email = $user->getEmail());
  // ...
  $registration
      ->provideTrustedEmail($email)
  ```
- **Counterevidence checked**: the state check (`AbstractOAuthController.php:213-223`) and the linking branch (`:240-250`) don't apply, because the attacker runs their own login flow. No in-repo listener on `SettingSuggestions` rejects the email.
- **Would change the grade**: the attack rests on Discord returning `email` with `verified: false` for unverified accounts and letting those accounts authorise apps. That is the Discord API's behaviour, not something this repository shows. If Discord withheld unverified emails, the finding would fall away. Discord refuses an address already used by another Discord account, so a victim who uses Discord with the same address can't be targeted.
- **Fix**: in `Discord::suggestions`, call `provideTrustedEmail($email)` only when `Arr::get($user->toArray(), 'verified') === true`. Otherwise call `suggestEmail($email)`, so Flarum runs its own confirmation. **Test**: a Discord callback for `emailmatch@machine.local` with `verified: false` neither logs in as user 4 nor creates a `login_providers` row. The same callback with `verified: true` still auto-links.

### [Medium] A Discord-linked member can put any unregistered address on their forum account by changing their Discord email and signing in again: `src/Providers/Discord.php:55`

- **Class**: insufficient verification of provider data, leading to account pre-hijacking (CWE-345) · **Confidence**: medium · **Lens**: L1
- **Attacker**: a signed-up member. They link Discord from the security page (`src/Controllers/AbstractOAuthController.php:275-301`, which never calls `suggestions`), then set an unverified victim address as their Discord email.
- **Path**:
  1. `src/Providers/Discord.php:55` requests the `email` scope, so Discord's address arrives with every profile.
  2. `src/Controllers/AbstractOAuthController.php:266` and `:311-317` dispatch `OAuthLoginSuccessful` with the raw Discord profile on each login.
  3. `src/Listeners/UpdateEmailFromProvider.php:39-44` queues `CheckAndUpdateUserEmail` with `getEmail()`. The listener is on by default (`extend.php:59`).
  4. `src/Jobs/CheckAndUpdateUserEmail.php:71-77` checks the address's format and uniqueness only, then calls `changeEmail`.
- **Root cause**: the email sync takes the provider's address on trust, as the Critical finding does, but on a path that never reaches `Discord::suggestions`, so fixing `suggestions` leaves this open. Once the attacker squats the victim's address, the victim's later Google or GitHub sign-in with it is email-matched (`README.md:22`) into the attacker's account, which the attacker still reaches through Discord.
- **Evidence**: `src/Listeners/UpdateEmailFromProvider.php:39-43`:
  ```php
  if ((bool) $this->settings->get('fof-oauth.update_email_from_provider') && method_exists($event->userResource, 'getEmail')) {
      $this->bus->dispatch(new CheckAndUpdateUserEmail(
          $event->providerName,
          $event->userResource->getId(),
          $event->userResource->getEmail()
  ```
- **Counterevidence checked**: the uniqueness rule in `UserValidator` (`CheckAndUpdateUserEmail.php:73-75`) blocks addresses already registered on the forum. The listener and job predate the change (base `3733b46`); the change adds Discord as a source of unverified addresses.
- **Would change the grade**: this rests on the same Discord behaviour as the Critical finding. It would be High if another extension granted groups by confirmed email domain; none is in this repository.
- **Fix**: in `UpdateEmailFromProvider::handle`, return early when `Arr::get($event->userResource->toArray(), 'verified') === false`. **Test**: a linked Discord login that returns a new address with `verified: false` leaves the user's email unchanged. With `verified: true` it updates.

## Hardening notes

- `src/Providers/Discord.php:50` turns PKCE off. The session-bound, single-use state check (`AbstractOAuthController.php:213-223`) and the client secret already cover login CSRF, so turning PKCE on (if Discord's token endpoint accepts it) would guard only against a leaked code.

## Outside this change

- `src/Controllers/AbstractOAuthController.php:337-346`: `returnTo=/\evil.com` passes `validateReturnTo` and becomes the redirect `Location` (`:300`), and browsers read `/\` as `//`. That is a Low open redirect. It is worse if core appends the `_flarum_auth` registration token to it on the new-user path.
- `src/Providers/Google.php:73`, `GitLab.php:71`, `Facebook.php:59` and `LinkedIn.php:63` also trust `getEmail()` without a verified check. LinkedIn even fetches `email_verified` (`Custom/LinkedIn/Provider/LinkedIn.php:43`) and ignores it. I did not check whether each of these providers can return an unverified address.

## Coverage

- Mode: diff against `main`, merge-base `3733b46ad347584def492d43d65d2bc45eead5fa`. The scope is one added file, `src/Providers/Discord.php`.
- Threat model: fof/oauth is a Flarum 2 extension that adds OAuth login, registration and account linking at `GET /auth/{provider}`. The attackers are anonymous users with a provider account and signed-in members. Two boundaries mattered:
  - Discord profile to forum identity: the trusted email and core's email-match auto-link.
  - Provider email to the linked account's email: the sync job.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed (SSRF through the avatar fetch): the host is fixed to `cdn.discordapp.com` (`Discord.php:64-65`), and the Discord-supplied id and hash reach only the path.
- Suppressed (full Discord profile stored as the registration payload, `Discord.php:70`): it stays server-side on core's token. The browser gets only the token (`AuthenticationFlowTest.php:135-169`).
- Suppressed (code injection because PKCE is off): no in-scope channel leaks an unredeemed code, and the state is session-bound and single-use. Kept as a hardening note.
- Not applicable (open redirect through `returnTo`): it predates this change and affects every provider. Listed under Outside this change.
- Process: an independent auditor, given no hypotheses, ran first. One validator with fresh context then decided all 6 candidates, in a single pass. There is no `vendor/` directory, so the behaviour of Flarum core and the Discord API rests on the repository's own integration test and README and is named where it matters. No repository text addressed reviewers.
