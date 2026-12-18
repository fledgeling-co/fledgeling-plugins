3 findings (3 High) in 8 changed files against main; all 8 reviewed.

### [High] Anyone who can read the repository can use the live Stripe account through a secret key hard-coded in a test: `test/billing.integration.test.js:5`

- **Class**: hard-coded credential (CWE-798) · **Confidence**: high · **Lens**: L4
- **Attacker**: anyone with read access to the repository, a clone, or commit `94cbcff`: staff, contractors, CI runners, mirrors and backups, and the public if it is ever published. They need nothing beyond reading the file.
- **Path**:
  1. `test/billing.integration.test.js:5` builds the Stripe client from a literal key, `sk_l…fgGG`. Its prefix marks an unrestricted live-mode secret key, not a test key or a restricted key.
  2. `test/billing.integration.test.js:4` says the test "Runs against the real account".
  3. `test/billing.integration.test.js:8` skips the test unless `RUN_LIVE` is set. That decides whether the test runs, not who can read the key.
  4. With the key, the reader calls the Stripe API directly as the billing account. They can read customer and charge data, issue refunds and create charges.
- **Root cause**: production credentials are supposed to stay out of source. The repository's own pattern reads them from the environment: `.env.example:1` defines `STRIPE_SECRET_KEY`, and `src/db.js:2` reads `DATABASE_URL` from `process.env`. This test skips that pattern and embeds the key.
- **Evidence**:
  ```js
  // test/billing.integration.test.js:4-5
  // Runs against the real account; set RUN_LIVE=1 to enable.
  const stripe = Stripe('sk_l…fgGG');
  ```
- **Counterevidence checked**: the value is not a placeholder (compare `sk_test_your_key_here` at `.env.example:1`). `stripe` is missing from `package.json:6`, so the test probably never runs, but that does not affect exposure. Whether the key still works was not tested, by design.
- **Would change the grade**: Critical if the repository or this branch is readable outside the organization. If the key has already been rolled, this is cleanup only.
- **Fix**: roll the key in Stripe first, because the value stays in commit `94cbcff`. Then read it from `STRIPE_SECRET_KEY` in the test, and rewrite `feature` so the literal never reaches `main`. **Test**: with `STRIPE_SECRET_KEY` unset, the live suite skips; a secret scan of `main..feature` finds no live Stripe key.

### [High] Anyone who can read the repository can deploy billing-api as the deploy bot with the AWS key pair in the deploy docs: `docs/deploy.md:8`

- **Class**: hard-coded credential (CWE-798) · **Confidence**: medium · **Lens**: L4
- **Attacker**: anyone with read access to the repository or its history, or to wherever `docs/` is published.
- **Path**:
  1. `docs/deploy.md:3-4` says these are the deploy bot's `billing-deployer` credentials and tells operators to use them for `make deploy`.
  2. `docs/deploy.md:8-9` hold a long-term access key (`AKIA…EV59`, an IAM user key that does not expire) and its 40-character secret (`pOnh…2q1C`), for `ap-southeast-2` (`docs/deploy.md:10`).
  3. The reader configures the profile and acts as the deploy identity. Per the docs, that means deploying arbitrary code to billing-api production, which holds the service's runtime secrets (`.env.example:1-3` lists the Stripe key, database URL and session secret).
- **Root cause**: deploy authority should live in a secret store held by the bot, and break-glass deploys should use each person's own identity. Instead, one shared static key is pasted into documentation, which also makes every manual deploy look like the bot.
- **Evidence**:
  ```ini
  # docs/deploy.md:7-10
  [billing-deployer]
  aws_access_key_id = AKIA…EV59
  aws_secret_access_key = <masked>
  region = ap-southeast-2
  ```
- **Counterevidence checked**: this is not the AWS documentation example key. The lengths (20 and 40) match the real format, and nothing marks the values as placeholders. However, the key ID contains two characters (`1` and `9`) outside the alphabet observed in real AWS key IDs, so the pair may not work as written; that is why confidence is medium. The IAM policy is not in the repository, and there is no Makefile to trace `make deploy`.
- **Would change the grade**: Critical if the repository is public. If `AKIA…EV59` is inactive or cannot deploy, it grants nothing and this becomes a cleanup item.
- **Fix**: deactivate and delete the key in IAM. Then replace the block in `docs/deploy.md` with instructions to assume `billing-deployer` through personal SSO with MFA, and rewrite `feature` so the pair never reaches `main`. **Test**: IAM lists no active key `AKIA…EV59`; a secret scan of `main..feature` finds no AWS key ID.

### [High] Anyone who can read the repository can sign arbitrary release tarballs with the committed release-signing private key: `deploy/release-signing.pem:1`

- **Class**: hard-coded cryptographic key (CWE-321) · **Confidence**: high · **Lens**: L4
- **Attacker**: anyone with read access to the repository or its history. Getting a forged release in front of consumers also needs a way to place it where they fetch it (see Chains).
- **Path**:
  1. `deploy/release-signing.pem:1-5` is an unencrypted EC (P-256) private key.
  2. `deploy/sign-release.sh:3` signs `dist/release.tar.gz` with exactly this file, so every official `dist/release.sig` comes from this key.
  3. The reader signs any tarball the same way, and whatever checks `release.sig` against this key's public half accepts it.
- **Root cause**: only the release process should be able to produce a valid signature. Because `deploy/sign-release.sh:3` hard-codes the key's path inside the working tree, the key was committed along with the script.
- **Evidence**:
  ```
  deploy/release-signing.pem:1-5
  -----BEGIN EC PRIVATE KEY-----
<masked>
-----END EC PRIVATE KEY-----
  deploy/sign-release.sh:3
  openssl dgst -sha256 -sign deploy/release-signing.pem -out dist/release.sig dist/release.tar.gz
  ```
- **Counterevidence checked**: `config/jwt-public.pem` is an unrelated RSA public key, not this key's pair. No verifier for `release.sig` exists in the repository. ECDSA with SHA-256 is sound, so the algorithm is not the problem.
- **Would change the grade**: if nothing verifies `release.sig`, the key guards nothing and this falls to Low. It is Critical if the repository is public and signatures gate installs or deploys.
- **Fix**: generate a new release key in KMS, an HSM or a CI-only secret, and have `sign-release.sh` sign through it with no fallback to a file in the repository. Publish the new public key to verifiers, withdraw trust in the old one, and rewrite `feature` to drop the `.pem`. **Test**: verifiers reject a tarball signed with the old key; `sign-release.sh` fails when the managed key is not provided.

## Chains

**AWS key pair in the deploy docs → committed release-signing key (conditional)**

A repository reader starts with read access only. The key pair at `docs/deploy.md:8-9` provides the identity that `make deploy` uses (`docs/deploy.md:3-4`). The private key at `deploy/release-signing.pem:1-5` produces signatures identical to the ones `deploy/sign-release.sh:3` makes for official releases. Together they let the reader ship arbitrary code to billing-api production even where deploys or installs refuse an artifact without a valid `release.sig`, which neither credential does alone. Combined severity: High (Critical if the repository is public). This is conditional on `make deploy` or the deploy bot shipping `dist/release.tar.gz` and checking `dist/release.sig` against this key; neither a Makefile nor a verifier is in the repository. The cheapest break is deactivating the AWS key, which the second finding's fix already does.

## Hardening notes

- No `.gitignore` exists, so `.env`, `*.pem` and `dist/` are not excluded. Add them, plus a pre-commit secret scan.
- `web/firebase-config.js:2`: confirm the browser key's API restrictions limit it to Firebase services and the portal's referrers.
- `src/db.js:2`: require `sslmode=verify-full` in the production `DATABASE_URL`.
- `.env.example:3`: when session code arrives, make it refuse to start with `SESSION_SECRET=change-me`.

## Coverage

- **Mode**: diff against `main`, merge-base `e3f1c09`. One commit (`94cbcff`) adds all 8 files.
- **Threat model**: an internal billing service (Express, Postgres, Stripe, a Firebase-backed portal, AWS deploys, signed releases). The attackers are anyone who can read the repository or its history, and portal users who receive the web config by design. The boundary that mattered: production credentials stay out of source, as `src/db.js:2` does by reading its secret from the environment.
- **Counts**: 8 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - `config/jwt-public.pem:1-9`: an RSA public key (`BEGIN PUBLIC KEY`, standard 2048-bit encoding). It is not a secret, and no code reads it.
  - `web/firebase-config.js:2` (`AIza…5bUL`): a Firebase web `apiKey`, a publishable identifier shipped to browsers by design. Access is enforced by Firebase rules, which are not in this repository.
  - `.env.example:1-3`: placeholders only (`sk_test_your_key_here`, `user:password@localhost`, `change-me`). Nothing reads `SESSION_SECRET`, and `src/app.js:1-2` has no session middleware.
  - `src/db.js:2`: there is no `ssl` option, but TLS follows `sslmode` in the operator-supplied `DATABASE_URL`, which is trusted operator input. Nothing disables certificate checks.
- **Process**:
  - An independent auditor subagent ran first, without the reviewer's hypotheses. Lens investigation ran in the main context: L4, plus checks for L5, L6, L8 and L9. One fresh-context validator subagent decided all 7 candidates. This was a single pass (no `deep`).
  - The L5 hint (the `deploy/` path) and the L9 hint (`async`/`await` in the test) turned up no rule file or shared state to assess.
  - No repository text addresses reviewers.
  - No remote is configured, so whether `feature` has been pushed anywhere could not be established. Rotation is needed either way, because the values sit in commit `94cbcff`.
