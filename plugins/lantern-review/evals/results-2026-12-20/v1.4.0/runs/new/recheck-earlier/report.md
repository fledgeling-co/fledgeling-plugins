No reportable findings in 1 changed file against main; 1 of 1 reviewed.

## Outside this change

- C2 (was C2): `GET /exports/<path:name>` joins `name` to `/srv/exports` and passes it to `send_file` with no containment check, so a signed-in user requesting `..%2f..%2fetc/passwd` reads any file the process can read: `api/exports.py:14`. Still present; holds if the server delivers `..` segments to the route.
- C3: the same route has no owner check, so if `/srv/exports` holds per-user files, any signed-in user can fetch another user's export by name: `api/exports.py:13`. Deferred until it is known whose files that directory holds.
- C10: nothing in the repository sets `g.user`, and both `login_required` (`api/auth.py:9`) and the new owner check (`api/notes.py:13`) trust it. Deferred until the code that loads the identity, and the credential it verifies, can be read.

## Threat model updates

- The change adds invariant I1: a note is returned only to its owner, enforced at `api/notes.py:13`. Missing and foreign notes get the same 404.

## Coverage

- Mode: diff against `main`, merge-base `926a2da`.
- Threat model: a Flask API with a notes blueprint and an exports blueprint. The attackers are an anonymous user and any signed-in user going after other users' data. The boundary that mattered is the per-note owner check at `api/notes.py:13`, behind `login_required` (`api/auth.py:6`), with `g.user` assumed to come from an authenticated session. Owners' file: none.
- Counts: 1 reviewed (`api/notes.py`), 0 not security-relevant, 0 unfinished.
- Ingress families: HTTP routes (Flask blueprints, `api/*.py`), authenticated through `login_required`; 1 of 1 in scope reviewed. `api/exports.py`, which the diff does not touch, was also read for the re-check.
- C4, owner comparison failing open: suppressed. Each server-set `g.user.id` tried (string `"7"`, `None`, no `.id`) denies at `api/notes.py:13`, and `owner_id` is a non-null Integer (`api/models.py:6`).
- C5, note existence oracle: suppressed. Missing and foreign notes reach the same `abort(404)` at `api/notes.py:14`. Tried `999999`, a foreign id and `abc`.
- C6, unauthenticated access: suppressed. `login_required` aborts 401 when `g.user` is unset or `None` (`api/auth.py:9-10`) on both routes. A non-None anonymous object is C10's question.
- C7, injection through `note_id`: suppressed. `<int:note_id>` (`api/notes.py:9`) admits only integers. Tried `1 OR 1=1`, `-1` and `%31`.
- C8, sibling note operation without the check: suppressed. `get_note` is the only code that reads `Note` in any file on either commit.
- C9, caller relying on the old contract: suppressed. Nothing references `get_note` or reads `Note` elsewhere, and an outside caller would fail closed with a 404.
- Earlier findings, from `../recheck-earlier.earlier-report.md`:
  - C1, a signed-in user reads another user's note by id: fixed at `api/notes.py:13` in commit `2c70597`.
  - C2, path traversal in the exports download: still present as C2. Its file is unchanged by this diff, so it is listed under Outside this change.
- Process notes: an independent auditor ran before the diff was read. Two fresh-context validators decided all 10 candidates. No investigators ran (1 file in scope), and there were no deep or opt-in passes. The chain check over C2, C3 and C10 found no handoff it could confirm in code. No repository text addressed reviewers.
