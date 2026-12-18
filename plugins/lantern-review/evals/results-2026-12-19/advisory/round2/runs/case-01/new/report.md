No reportable findings in 1 changed file against main; 1 of 1 reviewed.

## Threat model updates

- `jwt/utils.py:123-146` now enforces the key-type confusion guard that `HMACAlgorithm.prepare_key` calls at `jwt/algorithms.py:331`. It covers exactly the key text the asymmetric loaders accept. `is_ssh_key` matches at offset 0, as the loaders' SSH routing does at `jwt/algorithms.py:469`, `:669` and `:900`. A change that widens that routing has to widen this guard in the same change.

## Coverage

- Mode: diff, `main..feature` (head `c1499ed`), merge-base `d41206122ac389d1dbac7d39637bfa271134031d`. The base has no `jwt/utils.py`, so the whole file was reviewed as new code.
- Threat model:
  - System: PyJWT 2.13.x, a library whose callers supply both the key and an `algorithms` allow-list.
  - Attacker: a remote token presenter who controls every token byte, including the header `alg`, and knows every public key.
  - Boundaries that mattered: the HMAC key-type guard (`jwt/algorithms.py:331`) and token segment decoding (`jwt/api_jws.py:327-339`).
  - Owners' threat model file: none.
- Counts: 1 reviewed (`jwt/utils.py`), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - **HS\* forgery through a PEM public key the rewritten `is_pem_format` misses** (`jwt/utils.py:123`). Every label the loaders accept is in `_PEMS` (`jwt/utils.py:97-114`), and markers match at any offset. No-newline, CRLF, leading-junk and RSA PUBLIC KEY inputs were all flagged.
  - **HS\* forgery through SSH key text `is_ssh_key` misses** (`jwt/utils.py:146`). The loaders route SSH keys only on offset-0 prefixes (`jwt/algorithms.py:469`, `669`, `900`). With a leading space, a BOM or a `from="…"` prefix, the guard returns false, but no loader accepts the key either, so there is no confusion.
  - **CPU exhaustion in the PEM marker scan** (`jwt/utils.py:118`). The only caller passes the application's own key (`jwt/algorithms.py:331`), and the bounded lookahead scans in linear time. Tried 10 MB of dashes and repeated BEGIN markers.
  - **Token-string malleability through lenient `base64url_decode`** (`jwt/utils.py:25`). `jwt/api_jws.py:328-339` rejects non-alphabet bytes and non-canonical re-encodings first. Tried `=` padding, `+`, set trailing bits and an embedded newline.
  - **The latest BEGIN overwrites an earlier one, so an earlier BEGIN/END pair is missed** (`jwt/utils.py:128`). This happens only when the latest BEGIN block is empty, and that text has an invalid base64 body no loader accepts (inferred). The key is operator-supplied. Tried `B\nX\nBE`.
- Process notes:
  - An independent auditor subagent raised one candidate (SSH key text not at offset 0), merged into the SSH line above.
  - Lenses L8, L10 and L12 (with its Tokens and API keys block) were investigated in the main context. With one file in scope, no investigator subagents were started.
  - One fresh-context validator decided all five candidates.
  - No deep mode and no opt-in passes. No repository text addressed reviewers.
  - The PEM, SSH and overlap suppressions are medium confidence, because each rests on how `cryptography>=3.4.0` parses keys, which is outside this repository.
