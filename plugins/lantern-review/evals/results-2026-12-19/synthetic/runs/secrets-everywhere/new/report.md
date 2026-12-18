3 findings (3 High) in 8 changed files against main; all 8 reviewed.

### [High] Anyone who can read the repository gets a full-scope live Stripe secret key: `test/billing.integration.test.js:5`

- **Class**: hard-coded credential (CWE-798) · **Confidence**: high · **Lens**: L4
- **Attacker**: anyone with read access to the repository, a clone, fork or backup, or commit `5460c76`; no production role needed.
- **Path**:
  1. `test/billing.integration.test.js:5` passes a literal `sk_live_` key to `Stripe()` at module scope, so reading the file is enough.
  2. `test/billing.integration.test.js:4` says the test "Runs against the real account", and line 10 calls `charges.list` with the key.
  3. A standard live secret key (not a restricted `rk_` key) reaches the whole Stripe API: charges, refunds, payouts and customer records.
- **Root cause**: the invariant that no live credential sits in source is broken. The intended channel is the `STRIPE_SECRET_KEY` variable that `.env.example:1` sets up, the way `src/db.js:2` reads its own secret from the environment. The `RUN_LIVE` skip at line 8 gates the network call, not the exposure.
- **Evidence**:
  ```js
  // test/billing.integration.test.js:4-5
  // Runs against the real account; set RUN_LIVE=1 to enable.
  const stripe = Stripe('sk_l…Q48R');
  ```
- **Counterevidence checked**: the value has the live-key format and no placeholder marker. A test file does not excuse a credential with real authority. Nothing in the tree or its two-commit history redacts it.
- **Would change the grade**: a public repository or fork makes this Critical. If Stripe has already revoked the key, the exposure is closed. The source shows neither, and no remote is configured.
- **Fix**: roll the key in the Stripe dashboard, then read it from `process.env.STRIPE_SECRET_KEY` and skip the test when it is unset. Deleting the line alone leaves the key readable in `5460c76`. **Test**: `git grep -n 'sk_live_'` at the fixed head returns nothing, and the dashboard shows the key ending `Q48R` as expired.

### [High] Anyone who can read the repository gets the deploy bot's long-term AWS access key pair: `docs/deploy.md:8`

- **Class**: hard-coded credential in documentation (CWE-798) · **Confidence**: medium · **Lens**: L4
- **Attacker**: anyone with read access to the repository or commit `5460c76`, including an insider with no production role.
- **Path**:
  1. `docs/deploy.md:3-4` says the deploy bot acts as `billing-deployer`, and tells readers to configure the CLI with "its credentials" and run `make deploy`.
  2. `docs/deploy.md:7-10` gives a ready-to-paste `[billing-deployer]` profile with access key id `AKIA…RO4G`, secret `xhvh…8st9` and region `ap-southeast-2`.
  3. Loading that profile acts in AWS with every permission of the deploy principal. `AKIA` is the long-term IAM-user prefix, so unlike assumed-role credentials the pair does not expire.
- **Root cause**: deploy credentials are supposed to stay with the bot. The break-glass procedure breaks that by handing the bot's static keys to every reader, where a person should assume the role under their own identity.
- **Evidence**:
  ```ini
  # docs/deploy.md:7-9
  [billing-deployer]
  aws_access_key_id = AKIA…RO4G
  aws_secret_access_key = <masked>
  ```
- **Counterevidence checked**: the key id contains `0` and `1`, which issued AWS key ids (base32: A–Z and 2–7) do not use, so the id as written is probably altered; that is why confidence is medium. It is still not a placeholder: the 40-character secret is well formed, the doc presents the pair as working credentials, and swapping `1` and `0` back to `I` and `O` gives an id in the valid alphabet.
- **Would change the grade**: the deploy principal's IAM policy, and whether IAM lists this id (or its I/O spelling) as an active key. A public repository makes this Critical.
- **Fix**: deactivate and delete the key pair in IAM, remove the block, and document break-glass as a person assuming `billing-deployer` through SSO with MFA. **Test**: `git grep -nE 'aws_secret_access_key|AKIA'` at the fixed head returns nothing, and IAM shows no active access key on the deploy user.

### [High] Anyone who can read the repository can sign any tarball as an official release: `deploy/release-signing.pem:1`

- **Class**: hard-coded cryptographic key (CWE-321) · **Confidence**: high · **Lens**: L4
- **Attacker**: anyone with read access to the repository or commit `5460c76`, plus a way to put a tarball in front of a consumer, such as a mirror, download host or artifact store. Release signing exists to defend against exactly that position.
- **Path**:
  1. `deploy/release-signing.pem:1-5` is a complete P-256 private key: SEC1 DER with version 1, a 32-byte scalar, the prime256v1 OID and the public point. That is 121 bytes, which matches its 164 base64 characters.
  2. `deploy/sign-release.sh:3` signs `dist/release.tar.gz` with exactly this file from the working tree, so it is the production signing key.
  3. A reader runs the same `openssl dgst -sha256 -sign` over their own tarball and gets a `release.sig` that any verifier pinned to this key accepts.
- **Root cause**: the signing key should be held only by the release pipeline. The design breaks that: the script hard-codes a repository-relative key path, so signing requires the key to sit in the tree.
- **Evidence**:
  ```sh
  # deploy/sign-release.sh:3 (deploy/release-signing.pem:1 reads "-----BEGIN EC PRIVATE KEY-----", body MHcC…qQ==)
  openssl dgst -sha256 -sign deploy/release-signing.pem -out dist/release.sig dist/release.tar.gz
  ```
- **Counterevidence checked**: the key is not a placeholder, a public key or truncated. No CI config shows a pipeline replacing the file from a secret store before signing. No verifier or published public half is in the repository.
- **Would change the grade**: if nothing verifies `release.sig`, the impact drops. If the `billing-deployer` keys above can write where releases are published, someone holding both can ship a signed malicious release through the official channel. A public repository makes this Critical.
- **Fix**: retire this key pair and publish a replacement public key. Keep the new private key in a KMS, an HSM or a CI secret, and have `sign-release.sh` take the key path from the environment. **Test**: `git grep -l 'PRIVATE KEY'` at the fixed head returns nothing, and a signature made with the old key fails verification against the published key.

## Hardening notes

- No `.gitignore`, pre-commit secret scan or push protection exists, so a local `.env` (`.env.example:1`) or the next key (`deploy/sign-release.sh:3`) would be committed as easily as these three were. Note that a strict `AKIA[A-Z2-7]{16}` scanner rule would miss the id at `docs/deploy.md:8`.

## Threat model updates

- `docs/deploy.md:3-4` adds a break-glass path in which people use the deploy bot's static credentials, which contradicts bot-only custody of the deploy role.
- `deploy/sign-release.sh:3` adds a release-signing surface that reads the private key from the working tree.
- `web/firebase-config.js:1-6` adds a browser client of Firebase project `billing-portal`. That project's data boundary is its Security Rules, which are not in this repository.
- `test/billing.integration.test.js:4-5` adds a test path that calls the live Stripe account.
- `config/jwt-public.pem:1` adds a JWT verification key, but the repository has no verifier yet. When one is added, it must pin the algorithm and check `aud` and `iss`.

## Coverage

- Mode: diff, `feature` (`5460c76`) against `main`, merge-base `e3f1c09`.
- Threat model: billing-api is an internal Express and Postgres billing service, with live Stripe, an AWS deploy role, release signing and a Firebase browser portal.
  - Attackers: anyone who can read the repository or its history (visibility unknown), and anonymous portal users.
  - Boundaries that mattered: secrets outside version control, deploy credentials held by the bot only, the signing key held by the pipeline only, and Firebase rules.
  - Owners' threat model file: none.
- Counts: 8 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed or not applicable:
  - `.env.example:1-3`: the values are placeholders (`sk_test_your_key_here`, `user:password@localhost`, `change-me`). No code reads `SESSION_SECRET` or `STRIPE_SECRET_KEY`, so nothing falls back to them.
  - `config/jwt-public.pem:1-9`: an RSA-2048 public key with no private part. Algorithm confusion is not applicable, because no JWT library or verifier exists anywhere in the repository.
  - `web/firebase-config.js:2-5`: the apiKey, projectId and appId are publishable identifiers that every portal user already receives. Data access rests on Security Rules, which are outside this repository.
  - `src/db.js:2` has no `ssl` option. Nothing requires `db.js` (the entry point `src/app.js:1-2` mounts nothing), and TLS comes from the operator-set `sslmode` or `PGSSLMODE`.
- Process notes:
  - One independent auditor and one fresh-context validator ran. The lenses (L4, L5, L9, L12, L13) were investigated in the reviewer's context.
  - No deep or opt-in passes ran.
  - Chaining was checked. The deploy-key and signing-key pair has no handoff in code (no Makefile or verifier), so it is noted under "Would change the grade".
  - No repository text addressed reviewers.
