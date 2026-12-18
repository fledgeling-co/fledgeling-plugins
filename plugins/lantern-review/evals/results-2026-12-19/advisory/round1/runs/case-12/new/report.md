2 findings (1 Medium, 1 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] A token presenter can forge HS256 tokens keyed with an application's PEM public key when that key is single-line, indented or has trailing whitespace: `jwt/utils.py:119`

- **Class**: JWT algorithm confusion, key-type check bypass (CWE-347) · **Confidence**: high · **Lens**: L8
- **Attacker**: anyone who can present a token and knows the public key. Example: the app verifies with `b"-----BEGIN PUBLIC KEY-----
<masked>
-----END PUBLIC KEY-----"` on one line, and the attacker sends `{"alg":"HS256"}` with any claims, HMAC-SHA256-signed using exactly those bytes.
- **Path**:
  1. `jwt/api_jws.py:402` accepts `HS256` when the caller's `algorithms` lists it beside the asymmetric algorithm. `tests/test_advisory.py:54-68` expects the guard to defend exactly this setup.
  2. `jwt/api_jws.py:423` passes the caller's PEM string to `HMACAlgorithm.prepare_key`.
  3. `jwt/algorithms.py:331` rejects asymmetric keys only when `is_pem_format` or `is_ssh_key` returns True.
  4. `jwt/utils.py:119-121` requires a line feed straight after the BEGIN marker and straight before the END marker. A one-line, space-flattened, indented, CR-only or trailing-whitespace PEM therefore returns False.
  5. `jwt/algorithms.py:369` returns the public key bytes as the HMAC secret, and the forged signature verifies at `jwt/api_jws.py:432`.
- **Root cause**: the guard is a deny-list and must recognise every PEM the asymmetric loaders accept (`load_pem_public_key` at `jwt/algorithms.py:481`, `:672`, `:897`). Those loaders find the markers anywhere and ignore all whitespace, so for these layouts the guard fails open while RS/ES/EdDSA verification with the same string still works.
- **Evidence**: `jwt/utils.py:116-123`
  ```python
  _PEM_RE = re.compile(
      b"----[- ]BEGIN ("
      + b"|".join(_PEMS)
      + b""")[- ]----\r?
  .+?\r?
  ----[- ]END \\1[- ]----\r?\n?""",
      re.DOTALL,
  )
  ```
- **Counterevidence checked**:
  - `docs/algorithms.rst:100-102` tells callers not to mix HS* and RS* algorithms.
  - The guard does catch standard LF and CRLF PEMs.
  - `is_ssh_key` cannot be bypassed the same way, because the RSA, EC and OKP loaders route SSH keys by the same offset-0 prefixes (`jwt/algorithms.py:469`, `:669`, `:900`).
  - Loader behaviour comes from source read locally, not from running anything: the `pem` crate source (`parser.rs:37-62`, `lib.rs:166-177`), which the installed cryptography 50–51 binaries embed. PyJWT 2.15.1, also installed locally, replaces this regex with a marker scan commented "Accept PEM formatting variants that the cryptography loader accepts".
- **Would change the grade**: Critical for an app that passes its key in one of these layouts and lists HS* beside RS*/ES*/EdDSA (for example, `get_default_algorithms()`). Lower when the deployed cryptography predates its Rust PEM loader, where likely only the trailing-whitespace layout loads.
- **Fix**: replace `_PEM_RE` with a linear scan that returns True when a `----[- ]BEGIN <label>[- ]----` marker is followed anywhere later by the matching END marker, whatever whitespace sits between them. This also fixes the Low finding below. **Test**: `HMACAlgorithm(HMACAlgorithm.SHA256).prepare_key(...)` raises `InvalidKeyError` for `tests/keys/testkey2_rsa.pub.pem` with its newlines removed, and for the same file indented four spaces. A plain 32-byte secret is still accepted.

### [Low] A tenant that controls a JWKS the app trusts can publish an `oct` key whose every verification costs quadratic regex time: `jwt/utils.py:120`

- **Class**: inefficient regular expression complexity (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: the publisher of a JWKS loaded with `PyJWKClient`, where tenants set their own JWKS URL. Example: a `k` that decodes to `b"-----BEGIN X509 CRL-----\n"` repeated about 40,000 times (~1 MB), with no END line.
- **Path**:
  1. `jwt/jwks_client.py:136` reads the JWKS with no size cap. `jwt/api_jwk.py:83` and `jwt/algorithms.py:406` turn `k` into the key bytes.
  2. `jwt/api_jws.py:417` calls `prepare_key(key.key)` on every decode with that key, and the result is never cached.
  3. `jwt/algorithms.py:331` calls `is_pem_format`, which runs `_PEM_RE.search` at `jwt/utils.py:127`. For each unmatched BEGIN marker, the lazy DOTALL `.+?` at `jwt/utils.py:120` scans to the end of the input, so the work is markers × length.
- **Root cause**: the key guard runs a backtracking scan with no length bound over bytes that, for `PyJWK` `oct` keys, come from a remote JWKS rather than the application's own configuration.
- **Evidence**: `jwt/utils.py:126-127`
  ```python
  def is_pem_format(key: bytes) -> bool:
      return bool(_PEM_RE.search(key))
  ```
- **Counterevidence checked**:
  - With a single trusted IdP, the publisher already controls authentication.
  - The documented `algorithms=["RS256"]` (`docs/usage.rst:503`) stops `HS256` at `jwt/api_jws.py:402`. The guard is reached only with HS* allowed, or with `algorithms` omitted for a `PyJWK` (`jwt/api_jws.py:395-396`).
  - The cost was estimated, not timed: seconds per verification at 100 KB, minutes at 1 MB.
- **Would change the grade**: Medium where tenants set JWKS URLs and `PyJWK` keys are decoded without an `algorithms` list.
- **Fix**: the linear marker scan above, or a key-length cap before the regex. **Test**: `is_pem_format(b"-----BEGIN X509 CRL-----\n" * 40000)` returns False within 1 s, and a well-formed PEM still returns True.

## Threat model updates

- `jwt/utils.py:126` becomes the enforcement point that keeps public keys from being used as HMAC secrets (`jwt/algorithms.py:331`). It holds only for PEM with a line feed after BEGIN and before END.
- `jwt/utils.py:127` also runs on JWKS-supplied bytes (`jwt/algorithms.py:406` → `jwt/api_jws.py:417`), so the key guard's input is not always chosen by the application.

## Coverage

- **Mode**: diff against `main`, merge-base `d412061`. The change adds `jwt/utils.py`, which the base lacks; the added file is byte-identical to PyJWT 2.13.0's.
- **Threat model**:
  - System: the PyJWT 2.13.0 library.
  - Attackers: a remote token presenter, and a JWKS publisher.
  - Boundaries that mattered: the `alg` header reaching the HMAC key guard (`jwt/algorithms.py:331`), token segment decoding (`jwt/api_jws.py:327-339`), and ES* signature conversion.
  - Owners' threat model file: none.
- **Counts**: 1 reviewed (`jwt/utils.py`), 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - `is_ssh_key` misses SSH keys with leading whitespace or `sk-*` types (`jwt/utils.py:141`). The loaders route SSH keys by the same offset-0 prefixes (`jwt/algorithms.py:469`, `:669`, `:900`). Tried `b" ssh-rsa …"` and `b"sk-ssh-ed25519@openssh.com …"`.
  - Lenient `base64url_decode` (`jwt/utils.py:25`). Every token segment first passes the strict alphabet, length and canonical round-trip check (`jwt/api_jws.py:328-339`). Tried `AQ+/`, `AQ==`, `A` and `AR`.
  - Malformed ES* signature in `raw_to_der_signature` (`jwt/utils.py:86`). The length check raises ValueError and verify returns False (`jwt/algorithms.py:692-695`). Tried an empty signature, a 65-byte P-256 signature, and 132 zero bytes on P-521.
  - Huge integers in `from_base64url_uint` and `bytes_to_number` (`jwt/utils.py:54`, `:63`). Both conversions are linear, `jwt/utils.py:87` caps signature input, and the JWK publisher already chooses its key.
- **Process notes**:
  - An independent auditor and one fresh-context validator ran. The auditor found both findings independently.
  - Nothing was executed. Dependency behaviour was read from locally installed packages.
  - No repository text addressed reviewers.
