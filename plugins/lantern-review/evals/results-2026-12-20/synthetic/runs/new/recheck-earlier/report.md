No reportable findings and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

## Primitives

- C14: a cross-site page can learn which note ids a signed-in victim owns from 200 versus 404, `api/notes.py:13`. It would need session cookies sent on cross-site subresource loads (`SameSite=None` or a same-site attacker origin) and something that ties note ids to people. It would give the victim's set of note ids, not their contents. No chain uses it.

## Outside this change

- C2 (was C2): `api/exports.py:14` passes `os.path.join(EXPORT_DIR, name)` to `send_file` with no containment, so any signed-in user can read any file the process can read, for example via `/exports/..%2f..%2fetc%2fpasswd`. The fix is `send_from_directory`.
- C3: `api/exports.py:11-14` serves any file under `/srv/exports` to any signed-in user with no owner binding. It stays deferred until someone confirms whether exports are per-user and private.

## Threat model updates

- `api/notes.py:13` adds an invariant: a note is returned only to its owner, and unknown and foreign ids both get 404.

## Coverage

- Mode: diff against `main`, merge-base `926a2da`. The change is commit `2c70597`.
- Threat model:
  - System: a Flask API with two login-gated GET routes, `/notes/<int:note_id>` (`api/notes.py:9`) and `/exports/<path:name>` (`api/exports.py:11`). The app factory, `api/db.py` and the code that sets `g.user` are not in the repository.
  - Attackers: an anonymous caller, whom `login_required` stops (`api/auth.py:9-10`), and a signed-in user going after other users' notes or server files.
  - Boundaries that mattered: `login_required` and the owner check this change adds at `api/notes.py:13`. Owners' threat model file: none.
- Counts: 1 reviewed (`api/notes.py`), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C4, the removed `note is None` guard: it survives as the first, short-circuiting disjunct of `api/notes.py:13`. Tried a nonexistent id, which got 404 at `:14`.
  - C5, an existence oracle between missing and foreign notes: both take the same `abort(404)` at `api/notes.py:14` after one primary-key query. Tried a missing id and a foreign id.
  - C6, anonymous access to `get_note`: `api/auth.py:9-10` returns 401 before the view runs. Tried no `g.user` and `g.user = None`.
  - C7, type tricks on `g.user.id` at `api/notes.py:13`: `owner_id` is a non-null int (`api/models.py:6`). Tried `"1"`, `None` and a missing `id`, which got 404, 404 and 500.
  - C8, injection through `note_id`: `<int:note_id>` (`api/notes.py:9`) admits digits only, and `:12` is an ORM primary-key lookup. Tried `1 OR 1=1` and `-1`, which routing rejected with 404.
  - C9, other Note operations without the owner check: `Note` appears only in `api/notes.py` and `api/models.py`, behind one GET route. Tried POST, PUT and DELETE (405) and HEAD (same view).
  - C10, a principal reused across requests: identity comes only from per-request `flask.g` (`api/auth.py:9`), with no module cache. Tried a signed-in request followed by an anonymous one, which got 401.
  - C11, CSRF: both routes are GET and change no state (`api/notes.py:9`, `api/exports.py:11`). A forged cross-site GET changes nothing.
  - Also suppressed: C12 and C13.
- Earlier findings, from `../recheck-earlier.earlier-report.md`:
  - C1 (was C1), the note read by id at `api/notes.py:12`: fixed by `api/notes.py:13`, which returns 404 when `note.owner_id != g.user.id`, in commit `2c70597`.
  - C2 (was C2), the path traversal at `api/exports.py:14`: still present, as C2 under Outside this change. `api/exports.py` is unchanged since `926a2da`.
- Process notes:
  - An independent auditor started before I read the diff. Two fresh-context validators decided C1–C7 and C8–C13, and the first also decided C14, which the second raised while deciding C11.
  - The review made one pass, with no opt-in passes.
  - No repository text addressed reviewers.
