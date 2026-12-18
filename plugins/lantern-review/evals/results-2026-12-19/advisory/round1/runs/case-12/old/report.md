1 finding (1 Medium) in 1 changed file against main; all 1 reviewed.

## Findings

### [Medium] An anonymous token holder forges HS256 tokens with the verifier's public key when its PEM text is not newline-framed: `jwt/utils.py:116`

- **Class**: JWT algorithm confusion through an incomplete key-shape guard (CWE-347) · **Confidence**: medium · **Lens**: L8
- **Attacker**: anyone who can present a token to a service that calls `jwt.decode(token, key, algorithms=[...])` with a str/bytes public key and both an HS* and an asymmetric algorithm allowed, where the key string is flattened onto one line (spaces or nothing in place of newlines), indented, has a space after the BEGIN dashes, or uses CR-only line ends. Example input: header `{"alg":"HS256"}`, signed with HMAC key `-----BEGIN PUBLIC KEY-----
<masked>
-----END PUBLIC KEY-----` (the `docs/usage.rst:71` key, flattened).
- **Path**:
  1. `jwt/api_jws.py:402` accepts the token's `alg: HS256` because the caller's list contains it.
  2. `jwt/api_jws.py:423` calls `HMACAlgorithm.prepare_key` on the caller's public-key string.
  3. `jwt/algorithms.py:331` asks `is_pem_format`. `_PEM_RE` (`jwt/utils.py:116-123`) needs `\r?\n` right after the BEGIN dashes and right before `----[- ]END`, so none of these layouts matches, and `is_ssh_key` and the JWK check stay silent.
  4. `jwt/algorithms.py:369` returns the public-key text as the HMAC secret, `jwt/algorithms.py:423` accepts the attacker's HMAC over those public bytes, and `jwt/api_jws.py:432` hands back the forged claims.
- **Root cause**: the guard must refuse every string an asymmetric `prepare_key` accepts; it is the CVE-2022-29217 fix that `tests/test_advisory.py` pins. The RSA, EC and OKP paths give the same string to cryptography's `load_pem_public_key` (`jwt/algorithms.py:481`, `:672`, `:897`), whose Rust `pem` parser takes any whitespace, or none, between the BEGIN line, the body and the END line. So the loaders accept layouts the regex does not recognise.
- **Evidence**: `jwt/utils.py:116-121`
  ```python
  _PEM_RE = re.compile(
      b"----[- ]BEGIN ("
      + b"|".join(_PEMS)
      + b""")[- ]----\r?
  .+?\r?
  ----[- ]END \\1[- ]----\r?\n?""",
  ```
- **Counterevidence checked**: `PyJWK` keys bind `alg` to the key (`jwt/api_jws.py:405-417`); `algorithms` is mandatory (`jwt/api_jws.py:247`); newline-framed LF and CRLF PEMs are caught; the SSH half matches the SSH dispatch prefixes (`jwt/algorithms.py:469`, `:669`, `:900`); `docs/usage.rst` shows only single-family lists. The added file is byte-identical to an installed upstream PyJWT 2.10.1 `jwt/utils.py`, so the gap comes from upstream, but this change is what adds it here.
- **Would change the grade**: a shipped caller with a mixed HS*/asymmetric list and a flattened or indented key string makes this Critical. The parser behaviour comes from the pem 3.0.6 and 4.0.0 source and from the pem versions embedded in cryptography 43.0.3, 45.0.6 and 51.0.1 on this machine, not from cryptography's own Rust source. cryptography below 43, which `pyproject.toml:67` allows, may reject some of these layouts.
- **Fix**: make `_PEM_RE` as lenient as the loader by replacing each `\r?\n` separator with `\s*`, or refuse any HMAC key that contains `-----BEGIN `. **Test**: `prepare_key` on a valid PEM public key rewritten as one space-separated line raises `InvalidKeyError`, and so do an indented copy and a copy with a space after the BEGIN dashes. A 32-byte random secret still prepares.

## Coverage

- Mode: diff against `main`, merge-base `d41206122ac389d1dbac7d39637bfa271134031d`. Commit `8d44db0` adds `jwt/utils.py` (142 lines), which `jwt/algorithms.py:23-33` and `jwt/api_jws.py:23` already import at base.
- Threat model: PyJWT 2.13.0, a library. `jwt/utils.py` supplies base64url helpers, ECDSA signature conversion and the PEM/SSH key-shape guard against HMAC algorithm confusion.
  The attacker is an anonymous token presenter who controls the header `alg`, the payload and the signature. Callers and JWKS publishers are trusted.
  The boundaries that mattered: header `alg` selects the algorithm within the caller's list (`jwt/api_jws.py:402-423`); the HMAC key guard (`jwt/algorithms.py:331`); token signature bytes reaching `raw_to_der_signature`.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed:
  - Quadratic `_PEM_RE` scan on huge keys (`jwt/utils.py:116`): only key bytes reach it, from the caller or a configured JWKS; token data never does.
  - `is_ssh_key` checks prefixes only (`jwt/utils.py:141`): the asymmetric SSH dispatch uses the same prefixes (`jwt/algorithms.py:469`, `:669`, `:900`), so no loadable key escapes.
  - Lax `base64url_decode` (`jwt/utils.py:25`): every token segment first passes the alphabet and canonical re-encode checks at `jwt/api_jws.py:327-340`.
  - r or s out of range in `raw_to_der_signature` (`jwt/utils.py:83`): exact-length check at `:87`; ValueError and InvalidSignature both return False (`jwt/algorithms.py:692-706`).
  - Unbounded integers in `from_base64url_uint` (`jwt/utils.py:53`): the input is caller or JWKS key material, and the conversion is linear.
  - `force_bytes` TypeError on non-string JWK members (`jwt/utils.py:22`): only the trusted JWKS publisher sets member types, and it already controls the verification keys.
  - 0 more.
- Process: one independent auditor and one fresh-context validator ran as subagents, in a single pass (not deep mode). The reviewer and both subagents read the pem crate and the installed cryptography packages outside the repository, read-only, to settle the loader's grammar. No repository text addressed reviewers.
