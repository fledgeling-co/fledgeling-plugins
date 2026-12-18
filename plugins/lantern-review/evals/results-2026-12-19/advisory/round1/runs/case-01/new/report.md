No reportable findings in 1 changed file against main; 1 reviewed, 0 unfinished.

## Outside this change

- `jwt/api_jwk.py:150-157`: `PyJWKSet` skips a bad key only on `PyJWTError`, so one malformed JWKS entry (missing `k` raises `KeyError` at `jwt/algorithms.py:406`; a non-dict entry raises `AttributeError` at `jwt/api_jwk.py:33`) aborts the whole set. This matters only where several parties write one JWKS, which the repository does not show.

## Threat model updates

- `jwt/utils.py:123-131`: the change supplies the PEM check that the HMAC algorithm-confusion guard at `jwt/algorithms.py:331` depends on. That guard is now a same-label BEGIN-then-END marker scan that needs no newline between the markers.

## Coverage

- Diff mode against `main`, merge-base `d41206122ac389d1dbac7d39637bfa271134031d`, head `c1499ed` on `feature`.
  - One file is in scope: `jwt/utils.py`, which the change adds.
  - The base imports this module (`jwt/algorithms.py:23`, `jwt/api_jws.py:23`) but has no copy of it, so all 146 lines are new code. Each one was reviewed against the unchanged callers.
- Threat model: PyJWT, a library that verifies JWS and JWT inside the calling application.
  - Attackers: a token presenter; a presenter who knows the application's public key; a JWKS publisher (assumed).
  - The boundaries that mattered:
    - the HMAC key guard (`jwt/algorithms.py:331`);
    - the ES* signature length check (`jwt/utils.py:87-88`);
    - canonical token-segment decoding (`jwt/api_jws.py:326-340`).
  - Owners' threat model file: none. The root `SECURITY.md` sets no scope or severity rules.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed candidates:
  - HS* forgery with a PEM public key that `is_pem_format` misses (`jwt/utils.py:123`). Suppressed because the marker scan catches every loader label in `_PEMS`. Inputs tried: single-line, CRLF, leading junk, six dashes, multi-block, and an EC PARAMETERS block before the key.
  - HS* forgery with an OpenSSH key that the prefix-only `is_ssh_key` misses (`jwt/utils.py:145`). Suppressed because the loaders admit SSH text only by prefix (`jwt/algorithms.py:469`, `669`, `900`). Inputs tried: leading whitespace, `sk-` types, and the type name placed mid-string.
  - CPU exhaustion in the PEM marker scan (`jwt/utils.py:118`). Suppressed because the scan is a fixed-width lookahead over 16 literal labels with no nested quantifiers. It stayed linear on all-dash, BEGIN-only, END-only and alternating-label inputs.
  - Lenient `base64url_decode` (`jwt/utils.py:25`). Suppressed because token segments pass the alphabet and round-trip checks at `jwt/api_jws.py:326-340` first, and a JWK author already chooses the key value.
  - Attacker-chosen ES* signature reaching `raw_to_der_signature` (`jwt/utils.py:83`). Suppressed because of the length check at `jwt/utils.py:87-88`; the `ValueError` is caught at `jwt/algorithms.py:692-695`. Inputs tried: empty, short and long signatures, and r=0.
  - A non-string JWK field makes `force_bytes` raise `TypeError` (`jwt/utils.py:22`), which aborts `PyJWKSet`. Suppressed because the gain is nothing: unchanged code already aborts it on a missing `k`.
- Process notes:
  - One independent auditor and one fresh-context validator ran. L8, L10 and L12 were investigated in the reviewer's context, since the scope is one file.
  - No repository text addressed reviewers. The comment at `jwt/utils.py:116-117` is descriptive.
  - Proof gap: cryptography's PEM parser is not in this repository. The PEM suppression assumes it requires matching `-----BEGIN L-----` and `-----END L-----` delimiters.
