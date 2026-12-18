4 findings (1 Critical, 1 High, 2 Low) in 5 changed files against main; all 5 reviewed.

### [Critical] Any signed-in user pollutes Object.prototype through PUT /prefs, then exports every user's private notes from GET /admin/export: `functions/lib/merge.js:5`

- **Class**: prototype pollution leading to authorization bypass (CWE-1321, CWE-863) · **Confidence**: medium · **Lens**: L1, L2, L9
- **Attacker**: any user with a valid ID token, sending `PUT /prefs` with body `{"prefsJson":"{\"__proto__\":{\"isAdmin\":true}}"}` and then `GET /admin/export`.
- **Path**:
  1. `functions/index.js:9-14` accepts any valid token and builds `req.session = { uid }`, with no own `isAdmin` for a non-admin.
  2. `functions/index.js:19` runs `JSON.parse` on `prefsJson`, which keeps `"__proto__"` as an own key, and hands it to `deepMerge`.
  3. `functions/lib/merge.js:2-6` iterates that key. `target["__proto__"]` is `Object.prototype`, an object, so `:5` keeps it and `:6` recurses into it.
  4. `functions/lib/merge.js:8` sets `Object.prototype.isAdmin = true` for the whole process.
  5. `functions/index.js:25` reads the inherited `isAdmin` on the next request to that instance, and `:26` → `functions/lib/store.js:15-16` returns every `private` note with its path through the Admin SDK, which ignores the Firestore rules.
- **Root cause**: `deepMerge` copies request keys into the target without refusing `__proto__`, so one user's preferences reach the prototype that every object in the process shares; the admin gate then reads a property an object can inherit. The variant `{"__proto__":{"admin":true}}` makes `decoded.admin === true` at `functions/index.js:13` for every later token on that instance, so an own-property check at `:25` alone does not close it.
- **Evidence**:
  ```js
  // functions/lib/merge.js:2-6
  for (const key of Object.keys(source)) {
    const value = source[key];
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      if (!target[key] || typeof target[key] !== 'object') target[key] = {};
      deepMerge(target[key], value);
  ```
- **Counterevidence checked**: a `constructor.prototype` payload is blocked, because `:5` replaces the `Object` function with `{}`; both routes need a valid token; the pollution is never written to Firestore; while it lasts, every other caller on that instance is also treated as admin.
- **Would change the grade**: `firebase.json:1` declares no `functions` target, `functions/` has no `package.json`, and `package.json:4` does not list `firebase-admin`, so if `api` is never deployed this is unreachable. On 1st-gen instances (the `firebase-functions` ^5 root API) the attacker repeats PUT then GET until both land on one warm instance.
- **Fix**: in `deepMerge`, skip the keys `__proto__`, `constructor` and `prototype`. **Test**: after a non-admin sends the payload above, `GET /admin/export` with the same token returns 403 and `({}).isAdmin` is `undefined`; `{"theme":{"mode":"dark"}}` still merges into prefs.

### [High] Any signed-in user reads and lists another user's private notes through the Firestore SDK: `firestore.rules:8`

- **Class**: broken object-level authorization in a platform-enforced rule (CWE-639) · **Confidence**: high · **Lens**: L1, L5
- **Attacker**: any signed-in user who knows the victim's uid, by listing `users/{victimUid}/private` from the client SDK.
- **Path**:
  1. `firebase.json:1` deploys `firestore.rules` as the only gate on client SDK access to Firestore.
  2. `firestore.rules:7-8` allows `read`, which covers get and list, on `users/{userId}/private/{noteId}` whenever `request.auth != null`, and never compares `request.auth.uid` with `userId`.
  3. The list returns the body of every note stored under the victim's uid.
- **Root cause**: the owner check on the write sibling at `firestore.rules:9`, and on the parent document at `:5`, is missing from the read rule, and a nested match does not inherit `:5`. The client at `web/notes.js:6-8` only ever reads the caller's own path, so notes are meant to be owner-only.
- **Evidence**:
  ```
  // firestore.rules:7-9
  match /private/{noteId} {
    allow read: if request.auth != null;
    allow write: if request.auth != null && request.auth.uid == userId;
  ```
- **Counterevidence checked**: a client `collectionGroup('private')` query is denied because no `{path=**}` match exists, and `/users` cannot be listed (`:5`), so the attacker needs the victim's uid. Uids are identifiers, not secrets: teammates read them from `members` (`firestore.rules:13`), and every `avatars/{uid}/…` object is world-readable (`storage.rules:4-5`).
- **Would change the grade**: if Storage lets anyone list `avatars/`, or Anonymous Auth is enabled, any internet user can read notes in bulk, which is Critical; if self sign-up is closed, the attackers are existing users only.
- **Fix**: `allow read: if request.auth != null && request.auth.uid == userId;` at `firestore.rules:8`. **Test**: in the rules emulator, user B's get and list on `users/A/private` are denied, and user A's still succeed.

### [Low] A revoked or disabled admin keeps exporting every user's private notes until the token expires: `functions/lib/store.js:8`

- **Class**: missing token revocation check (CWE-613) · **Confidence**: high · **Lens**: L12, L1
- **Attacker**: an admin whose account the operator disabled or whose sessions the operator revoked, or anyone holding an admin ID token issued before that.
- **Path**:
  1. `functions/lib/store.js:8` calls `verifyIdToken(token)` without `checkRevoked`, so only signature and expiry are checked.
  2. `functions/index.js:13` grants `isAdmin` from the token's own `admin` claim.
  3. `functions/index.js:25-26` returns `exportAllNotes()`, every private note in the database.
- **Root cause**: the export decision rests on a bearer token the server never re-checks against the account's current state, so disabling the account or revoking its sessions has no effect on this route until the token expires.
- **Evidence**: `try { return await admin.auth().verifyIdToken(token); } catch { return null; }` (`functions/lib/store.js:8`)
- **Counterevidence checked**: Firebase ID tokens expire after one hour, which bounds the window; no gateway sits in front of an `onRequest` function.
- **Would change the grade**: nothing in the repository widens the one-hour window; a longer-lived session layer added in front of `api` would.
- **Fix**: call `admin.auth().verifyIdToken(token, true)` at `functions/lib/store.js:8`, and revoke refresh tokens when removing the `admin` claim. **Test**: after `revokeRefreshTokens(adminUid)`, `GET /admin/export` with the admin's earlier token returns 401 instead of 200.

### [Low] Any signed-in user crashes or stalls the function instance serving them with a malformed `prefsJson`: `functions/index.js:19`

- **Class**: unhandled exception in an async handler (CWE-248, CWE-674) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user, sending `PUT /prefs` with body `{}`, `{"prefsJson":"null"}`, or a `prefsJson` nested about 17,000 levels deep, which fits under the 100 KB body cap.
- **Path**:
  1. `functions/index.js:17` is an async handler with no try/catch, and Express 4 (`package.json:4`) ignores the promise it returns.
  2. `functions/index.js:19` (`JSON.parse` of `undefined`), `functions/lib/merge.js:2` (`Object.keys(null)`), `functions/lib/merge.js:6` (recursion depth) or `functions/lib/store.js:13` (Firestore rejects reserved names or nesting depth) throws.
  3. The rejection is unhandled at process level, so the request hangs until timeout or the runtime terminates the instance.
- **Root cause**: the handler neither validates `prefsJson` nor forwards errors, so bad input becomes a process-level fault instead of a 400.
- **Evidence**: `const merged = deepMerge(prefs, JSON.parse(req.body.prefsJson));` (`functions/index.js:19`)
- **Counterevidence checked**: anonymous callers stop at the 401 (`functions/index.js:11`); on 1st-gen instances one crash takes down only the attacker's own instance, so other users pay cold starts and cost.
- **Would change the grade**: how the runtime treats an unhandled rejection (Node 15 and later exit; the Functions Framework's handler is not in the repository) and the instance concurrency: on 2nd gen at concurrency 80, other users' in-flight requests fail with it, which is Medium.
- **Fix**: wrap the handler body in try/catch, return 400 unless `prefsJson` parses to a plain object within a depth limit, and pass other errors to `next`. **Test**: `PUT /prefs` with body `{}` returns 400, and the next request to the instance succeeds.

## Hardening notes

- `storage.rules:8` accepts any `image/*` content type, including `image/svg+xml`; objects are served from the Firebase Storage origin, not the app's, so no app session is reachable. Restrict it to raster types.
- `functions/index.js:7` parses JSON before authentication and the app has no final error handler, so Express sends `err.stack` for parse errors whenever `NODE_ENV` is not `production`. Add an error handler.

## Threat model updates

- New surface: the public `onRequest` function `api`, with `PUT /prefs` and `GET /admin/export`, using the Admin SDK, which bypasses the rules (`functions/index.js:29`, `functions/lib/store.js:3`).
- New principal: admin, defined only by the `admin` custom claim in the ID token (`functions/index.js:13`).
- The invariant that a private note is readable only by its owner, implied by `web/notes.js:6-8`, is contradicted by `firestore.rules:8`.
- The invariant that admin status comes only from a verified claim is contradicted by the inherited-property read at `functions/index.js:25`.
- `firebase.json:1` deploys both rules files but declares no functions target, so how `api` is deployed is not in the repository.

## Coverage

- Mode: diff, `feature` against `main`, merge-base `a4bd1cb`.
- Threat model: a Firebase notes app whose browser client talks to Firestore and Storage directly under `firestore.rules` and `storage.rules`, plus a new Express Cloud Function on the Admin SDK. Attackers: any signed-in user (self sign-up assumed open) and anonymous callers of the function URL. Boundaries that mattered: the note read rule (`firestore.rules:8`), the function's token middleware and admin gate (`functions/index.js:9-15`, `:25`), and the avatar rules (`storage.rules:5-8`). Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: avatar public read discloses uids (`storage.rules:5`). Avatars are public by design and a uid is an identifier; its use as the High finding's precondition is recorded there.
- Suppressed: owner writes arbitrary fields to own `users/{uid}` (`firestore.rules:5`). Nothing reads authorization from that document; admin comes from the token claim. Tried `{role:'admin', admin:true}` on own doc.
- Suppressed: admin export returns all users' notes (`functions/index.js:24-27`). The admin role exists for this; a token without the claim, and `admin:"true"` as a string, both get 403.
- Suppressed: team documents expose member uids (`firestore.rules:13`). That is the documents' designed content for members; a non-member get and a self-add write are both denied (`:13-14`).
- Suppressed: lost-update race on `PUT /prefs` (`functions/index.js:18-20`). The uid comes from each request's own token, so a race only affects the caller's own prefs.
- Suppressed: secrets in `functions/lib/store.js:2`. `initializeApp()` uses ambient credentials; grepping the tree and both commits for key patterns found none.
- Process notes: an independent auditor ran first. The reviewer covered L1, L3, L4, L5, L9 and L11 and the Express and Firebase defaults in its own context (5 files, so no investigator packets). Two fresh-context validators decided the 12 candidates, 6 each. No deep mode or opt-in pass ran, and no repository text addressed reviewers.
