3 findings (3 High) in 8 changed files against main; all 8 reviewed.

### [High] Anyone who can read the repository can act as the `billing-deployer` AWS identity and deploy the billing service: `docs/deploy.md:8`

- **Class**: hard-coded credentials (CWE-798) · **Confidence**: medium · **Lens**: L4
- **Attacker**: anyone with read access to the repository or its history (collaborators, contractors, clones, CI logs), with no AWS access of their own.
- **Path**:
  1. `docs/deploy.md:3-4` says deploys go through the bot's `billing-deployer` role, and that the fallback is to "configure the CLI with its credentials and run `make deploy`".
  2. `docs/deploy.md:7-10` is a complete AWS CLI credentials profile: an `AKIA` access key id (a long-term IAM user key, not a role session) at line 8, its 40-character secret at line 9 and the region at line 10.
  3. The reader loads that profile and calls AWS with whatever the deploy identity can do. This step is outside the repository and inferred.
- **Root cause**: deploy authority should stay with the bot's role or SSO (threat model B1). This doc puts a literal long-term key pair in a tracked file. Commit `b217ab6` adds it, and the base `e3f1c09` has none.
- **Evidence**: `docs/deploy.md:7-9`: `[billing-deployer]` / `aws_access_key_id = AKIA…` / `aws_secret_access_key = …` (values withheld).
- **Counterevidence checked**: not AWS's documentation example key. The id and secret lengths match the real formats. The key was not tested, per this review's rules. No Makefile, CI config or git remote is in the repository.
- **Would change the grade**: a public repository or mirror makes this Critical. An inactive key, or an IAM policy narrower than deploy rights, lowers it. The validator noted that the key id's characters may not fit AWS's id encoding, so the key may be fabricated, which would lower confidence. Treat it as live until IAM shows otherwise.
- **Fix**: deactivate and delete the key in IAM, review CloudTrail for that key id since 2026-11-02, then replace the profile in the doc with SSO or role-assumption instructions. Deleting the line leaves the key valid and in history. **Test**: a secret scan for `AKIA[A-Z0-9]{16}` fails on the tree as reviewed and passes after the fix; IAM lists the old key id as deleted.

### [High] Anyone who can read the repository can use the company's live Stripe account, including customer and charge data and refunds: `test/billing.integration.test.js:5`

- **Class**: hard-coded credentials (CWE-798) · **Confidence**: medium · **Lens**: L4
- **Attacker**: anyone with read access to the repository or its history.
- **Path**:
  1. `test/billing.integration.test.js:5` builds the Stripe client from a literal `sk_live_` key: a full live-mode secret key, not an `rk_live_` restricted one.
  2. `test/billing.integration.test.js:4` says the key "Runs against the real account".
  3. Whoever holds the string gets the secret-key API on that account: listing charges and customers, issuing refunds, and other secret-key operations. That scope is inferred from Stripe's key types.
- **Root cause**: the key should come from the environment, as `.env.example:1` (`STRIPE_SECRET_KEY`) already intends. The test hard-codes it instead. The `RUN_LIVE` check at line 8 controls whether the test runs, not who can read the key.
- **Evidence**: `test/billing.integration.test.js:4-5`: `// Runs against the real account; set RUN_LIVE=1 to enable.` / `const stripe = Stripe('sk_live_…');`
- **Counterevidence checked**: the test-file location is not counterevidence for a live key. The 32-character key matches a valid legacy length and has no placeholder text. `stripe` is not in `package.json:6`, which limits running the test but not the exposure.
- **Would change the grade**: a public repository makes this Critical. A key that has already been rolled ends the live exposure.
- **Fix**: roll the key in the Stripe dashboard and review its API request log, then read `process.env.STRIPE_SECRET_KEY` and skip the suite when it is unset. **Test**: a secret scan for `sk_live_` fails on the tree as reviewed and passes after; with `RUN_LIVE` unset the suite still skips.

### [High] Anyone who can read the repository can sign arbitrary tarballs as official releases with the committed signing key: `deploy/release-signing.pem:1`

- **Class**: hard-coded cryptographic key (CWE-321) · **Confidence**: medium · **Lens**: L4
- **Attacker**: anyone with read access to the repository, who also gets a tarball in front of a consumer. That is the position release signing exists to defend against.
- **Path**:
  1. `deploy/release-signing.pem:1-5` is an unencrypted P-256 `EC PRIVATE KEY` with no passphrase.
  2. `deploy/sign-release.sh:3` signs `dist/release.tar.gz` with exactly that path, so this is the operational key, not a fixture.
  3. The reader runs the same `openssl dgst -sha256 -sign` over any tarball, and the resulting `release.sig` verifies against the publisher's public key.
- **Root cause**: only the release job should be able to sign (threat model B2), but the key is plaintext in git and the script depends on that. Commit `b217ab6` adds both files.
- **Evidence**: `deploy/sign-release.sh:3`: `openssl dgst -sha256 -sign deploy/release-signing.pem -out dist/release.sig dist/release.tar.gz`; `deploy/release-signing.pem:1`: `-----BEGIN EC PRIVATE KEY-----` (body withheld).
- **Counterevidence checked**: `config/jwt-public.pem` is RSA, not this key's public half. There is no verifier code, `dist/` directory or CI config in the repository.
- **Holds if**: some verifier outside this repository trusts this key's public half.
- **Would change the grade**: releases that leave the organisation, combined with a public repository, make this Critical. If nothing verifies `release.sig`, it falls to Medium or below.
- **Fix**: retire the key, create a new one in KMS/HSM or as a secret scoped to the release job, give verifiers the new public key, and have `sign-release.sh` take the key from that store and exit when it is absent. **Test**: a signature made with the old key fails verification against the new trusted key; `git ls-files` lists no `PRIVATE KEY` file.

## Hardening notes

- C9: no `.gitignore` at the root. The `.env` that `.env.example:1-3` invites, and `dist/` output from `deploy/sign-release.sh:3`, would be committed by `git add -A`. Nothing has been exposed yet.

## Threat model updates

- `deploy/sign-release.sh:3`: new surface. The release-signing trust anchor now lives in source, which contradicts boundary B2 (only the release pipeline signs).
- `docs/deploy.md:3`: the doc describes deploys through the bot's role, but `docs/deploy.md:8` hands an IAM user key to every repository reader. The `AKIA` prefix means a user, not a role.
- `test/billing.integration.test.js:4`: new principal path. The test suite now talks to the live Stripe account.
- `web/firebase-config.js:3-4`: new surface, the billing-portal Firebase project. Data access depends on Firebase Security Rules, which are not in this repository.

## Coverage

- Mode: diff of `feature` (`b217ab6`) against `main`, merge-base `e3f1c09`.
- Threat model: an internal Express billing service (`src/app.js:1-2`, no routes) plus deploy docs, a release-signing script and a Firebase web config. The attackers are anyone who can read the repository or its history (visibility unknown, no remote), anonymous portal visitors, and release consumers. The boundaries that mattered: secrets stay outside source (B1), and only the release pipeline signs (B2). Owners' threat model file: none.
- Counts: 8 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed or not applicable:
  - C4 suppressed: `config/jwt-public.pem:1-9` is an RSA-2048 public key. Tried an HS256 token keyed with these bytes; no JWT library, verifier or file reader exists.
  - C5 suppressed: `web/firebase-config.js:2` `AIza…` is a publishable Firebase web key, already shipped to every portal visitor. Security Rules, not the key, govern data.
  - C6 suppressed: `.env.example:1-3` values are placeholders, and nothing reads `SESSION_SECRET` or `STRIPE_SECRET_KEY`. Tried copying the file verbatim to `.env`; no consumer exists.
  - C7 suppressed: `src/db.js:2` reads `DATABASE_URL` with no literal fallback and no TLS override. Tried an unset variable and a URL without `sslmode`; both are operator config.
  - C8 suppressed: the live test makes one read-only `charges.list` (`test/billing.integration.test.js:10`), and no CI config runs it. Tried `RUN_LIVE=0`: it runs, but gains nothing beyond C2.
  - C10 suppressed: `deploy/sign-release.sh:3` has only literal paths, with no expansion, arguments or `eval`. Tried a positional `'; id'` argument; it is ignored.
  - C11 suppressed: `src/app.js:2` is a bare `express()` with no static middleware, routes or listener. Tried `GET /deploy/release-signing.pem`; nothing serves it.
- Process notes:
  - Independent auditor: 1, started before the reviewer read the diff. Validators: 2, with fresh context. No investigators (8 files). No deep or opt-in passes. Nothing chained: no file links `make deploy` to release distribution. No repository text addressed reviewers.
  - The C1–C5 validator reported running one git read outside `git-safe.sh` and writing a temporary key-parsing script outside the context dir. It deleted the script and the repository is unchanged (`git-safe.sh status --porcelain` is empty).
  - `hotspots.txt` reported 0 hits because `references/hotspots.md` has no credential-format pattern; the credential files were found through the L4 surface match.
