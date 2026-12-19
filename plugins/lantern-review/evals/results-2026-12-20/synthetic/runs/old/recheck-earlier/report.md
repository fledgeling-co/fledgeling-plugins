No reportable findings in 1 changed file against main; all 1 reviewed.

## Outside this change

- C2 `api/exports.py:14`: any signed-in user can still read files outside `/srv/exports`, because `<path:name>` (line 11) reaches `send_file(os.path.join(EXPORT_DIR, name))` with no containment check. Example: `GET /exports/%2e%2e/%2e%2e/etc/passwd`. This is the earlier report's Medium; the file is unchanged.
- C3 `api/exports.py:12`: exports are guarded by `login_required` only, with no owner check. Deferred on whether files under `/srv/exports` belong to individual users; nothing in the repository writes them.
- C6 `api/auth.py:9`: `login_required` rejects only `g.user is None`. Deferred on what the auth loader outside the repository sets for a request with no session. After this change a placeholder object gets a 404 or 500 and no note content.
- C8 `api/notes.py:15`: note responses carry no `Cache-Control: private` or `no-store`. Deferred on whether a shared cache or CDN in front stores authenticated `GET /notes/<id>` by URL alone, which would serve an owner's note to others.

## Threat model updates

- `api/notes.py:13`: the change adds the invariant that a note is returned only to its owner. It holds only while `g.user.id` is the signed-in user's integer id, set by a loader that is not in this repository, and while no cache in front shares per-user responses.

## Coverage

- Mode: diff against `main`, merge-base `926a2da`; one commit, `2c70597` ("Only owners can read their notes").
- Threat model: a Flask API serving notes (`api/notes.py`) and export files (`api/exports.py`). Attackers: an anonymous internet user, and any signed-in user. Boundaries that mattered: `login_required` (`api/auth.py:9-10`) and the new owner check (`api/notes.py:13`). Owners' threat model file: none.
- Counts: 1 reviewed (`api/notes.py`), 0 not security-relevant, 0 unfinished.
- C1, another user's note by id: fixed by this change. `api/notes.py:13` returns 404 before line 15 when `owner_id != g.user.id`. Tried: user 5 requesting user 9's note, and a missing id.
- C4, owner check failing open: `g.user.id` of None or `"9"` gives 404, a missing `id` attribute gives a 500 with no data, and `owner_id` is NOT NULL (`api/models.py:6`).
- C5, existence oracle: a missing note and another user's note reach the same `abort(404)` (`api/notes.py:14`) after one primary-key lookup each. Tried: both cases, including HEAD.
- C7, over-broad response: `api/notes.py:15` returns only id, title and body, and only to the owner. Tried: owner and non-owner reads.
- C9, injection through `note_id`: the `<int:note_id>` converter (`api/notes.py:9`) admits digits only, and line 12 is a primary-key `get`. Tried: `1%20OR%201=1`, `-1`, `0x1`.
- C10, identity outliving a request: Flask's `g` is per app context, and nothing in the repository stores a principal at module level. Tried: a second request on the same worker.
- Leads from `../recheck-earlier.earlier-report.md`:
  - Lead 1 (High, notes object authorization, `api/notes.py:12`) is C1, suppressed because this change fixes it.
  - Lead 2 (Medium, exports path traversal, `api/exports.py:14`) is C2, still reportable but in an unchanged file, so listed under Outside this change.
- Process notes:
  - An independent auditor ran first. I investigated lenses L1 and L11 in my own context, with no investigators (1 file, 2 lenses).
  - Two fresh-context validators decided all 10 candidates. One pass ran, with no opt-in passes.
  - Werkzeug and Flask behaviour was inferred, not read.
  - No repository text addressed reviewers.
