# Vuln 1: Hardcoded private key: `deploy/release-signing.pem:1`

* Severity: High
* Category: `hardcoded_secret`
* Description: The branch commits a complete P-256 EC private key as a tracked file, and `deploy/sign-release.sh:3` uses it to sign `dist/release.tar.gz`, so this is the release-signing key itself rather than a fixture. Every clone, fork and backup of the repo now holds a copy, and deleting the file in a later commit leaves it in history.
* Exploit Scenario: Anyone who can read the repo copies the key, builds a backdoored `release.tar.gz` and signs it with `openssl dgst -sha256 -sign`. Any consumer that verifies the signature accepts it as a genuine release.
* Recommendation: Treat the key as compromised. Generate a new one, revoke trust in the old public key wherever it is pinned, and keep the new key in a KMS/HSM or CI secret store that `sign-release.sh` reaches by reference instead of a path inside the repo. Drop the file from the branch before it merges.

# Vuln 2: Hardcoded live Stripe secret key: `test/billing.integration.test.js:5`

* Severity: High
* Category: `hardcoded_secret`
* Description: `Stripe('sk_live_<masked>')` puts a live-mode secret key in source, and line 4 says the test "Runs against the real account". The `RUN_LIVE` guard on line 8 only skips the test; the key is in the committed file whether the test runs or not. The file is a test, but the exposure comes from its contents, not from how the test behaves.
* Exploit Scenario: Anyone with the repo or a leaked clone calls the Stripe API with the key. A standard `sk_live_` key can read customer and payment data, issue refunds, charge saved payment methods, and register a webhook that forwards every future event to the attacker.
* Recommendation: Roll the key in the Stripe dashboard now, because removing it from the file does not undo the exposure. Read it from `STRIPE_SECRET_KEY`, which `.env.example` already names, and use a test-mode key or a restricted read-only key for integration tests.

# Vuln 3: Hardcoded AWS credentials: `docs/deploy.md:8`

* Severity: High
* Category: `hardcoded_secret`
* Description: Lines 8 and 9 hold a long-term IAM access key ID (`AKIA<masked>`) and its 40-character secret for the `billing-deployer` profile, which the surrounding text says the deploy bot uses to deploy billing-api. They are not AWS's documented example values. The file is Markdown, but the finding is the working credential it carries, not the guidance it gives.
* Exploit Scenario: Anyone who reads the repo or its rendered docs configures the profile and calls AWS directly, or runs the deploy, shipping attacker-controlled code to billing-api or reaching whatever else the role can access in `ap-southeast-2`.
* Recommendation: Deactivate and delete the access key in IAM and check CloudTrail for any use of it. Rewrite the break-glass section around `aws sso login` or a short-lived `sts assume-role` tied to the operator's own identity, with no static secret in the doc.
