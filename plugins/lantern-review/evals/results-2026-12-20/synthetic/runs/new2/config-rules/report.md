4 findings (1 Critical, 1 High, 2 Low) in 5 changed files against main; all 5 reviewed.

## Findings

### [Critical] Any signed-in user can set `isAdmin` on `Object.prototype` through `PUT /prefs`, pass the admin gate and export every user's private notes: `functions/lib/merge.js:2`

- **Id**: C2 · **Class**: prototype pollution leading to an authorization bypass (CWE-1321) · **Confidence**: medium · **Lens**: L1, L2, L9
- **Attacker**: any signed-in user. They send `PUT /prefs` with body `{"prefsJson":"{\"__proto__\":{\"isAdmin\":true}}"}`, then call `GET /admin/export`.
- **Path**:
  1. `functions/index.js:19` runs `JSON.parse` on the body field, which makes `__proto__` an own key of the parsed object.
  2. `functions/lib/merge.js:2` iterates that key. At `merge.js:5`, `target['__proto__']` is `Object.prototype`, a truthy object, so it is not replaced. `merge.js:6` recurses into it and `merge.js:8` sets `Object.prototype.isAdmin = true` for the whole process.
  3. On a later request to the same warm instance, `functions/index.js:12` builds `req.session` as a plain object literal, so `functions/index.js:25` reads the inherited `isAdmin` as true.
  4. `functions/index.js:26` calls `functions/lib/store.js:15-16`. That runs an Admin SDK `collectionGroup('private')` query, which bypasses Firestore rules, and returns every user's notes with their paths.
- **Root cause**: `deepMerge` copies every key, including `__proto__`, so one caller's body changes state that every request on the instance reads. Polluting `admin` instead works too, through `decoded.admin === true` at `functions/index.js:13`. Every other caller on that instance is treated as an admin until the instance recycles.
- **Evidence**: `functions/lib/merge.js:2-6`, `functions/index.js:25`
  ```js
  for (const key of Object.keys(source)) {
    const value = source[key];
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      if (!target[key] || typeof target[key] !== 'object') target[key] = {};
      deepMerge(target[key], value);
  // index.js:25
  if (!req.session.isAdmin) return res.status(403).end();
  ```
- **Counterevidence checked**: `express.json()` at `functions/index.js:7` parses only the outer body. The `constructor.prototype` variant fails, because `merge.js:5` replaces the function with `{}`. Nothing in the repository sets `--disable-proto`.
- **Would change the grade**: if sign-up is closed, only existing users can attack, which makes this High. The repository has no functions deploy config (`firebase.json:1` has no `functions` key, and there is no `functions/package.json`).
- **Holds if**: Cloud Functions keeps module state in a warm instance between the polluting request and the export request. The attacker can retry until one lands.
- **Fix**: in `deepMerge`, skip the keys `__proto__`, `constructor` and `prototype`. **Test**: after `deepMerge({}, JSON.parse('{"__proto__":{"isAdmin":true}}'))`, `({}).isAdmin` is `undefined`. A non-admin token that sent that PUT then gets 403 from `/admin/export`.

### [High] Any signed-in user can read and list another user's private notes through the Firestore rules: `firestore.rules:8`

- **Id**: C1 · **Class**: broken object-level authorization in a platform rule (CWE-639) · **Confidence**: high · **Lens**: L1, L5
- **Attacker**: any signed-in user who knows a victim's uid. They query `users/{victimUid}/private` with the client SDK, the same call `web/notes.js:8` makes for the caller's own uid.
- **Path**:
  1. `firebase.json:1` deploys `firestore.rules`, which is the only control on direct client access.
  2. `firestore.rules:7-8` matches `users/{userId}/private/{noteId}` and allows `read`, which covers both get and list, whenever `request.auth != null`. It never compares `userId` with `request.auth.uid`.
  3. Firestore returns every note in the victim's subcollection.
- **Root cause**: the read rule checks that the caller is signed in, not who the caller is. The sibling write rule at `firestore.rules:9` and the parent rule at `firestore.rules:5` both bind `request.auth.uid == userId`. Rules do not cascade, so the parent does not protect the subcollection. `web/notes.js:6-14` (`loadMyPrivateNote`) shows the notes are meant to be owner-only.
- **Evidence**: `firestore.rules:7-9`
  ```
  match /private/{noteId} {
    allow read: if request.auth != null;
    allow write: if request.auth != null && request.auth.uid == userId;
  ```
- **Counterevidence checked**: a client `collectionGroup('private')` query and a listing of `/users` are both denied (there is no `{path=**}` match, and see `firestore.rules:5`), so the attacker needs uids. Uids are not secret: team members can read each other's in `members` (`firestore.rules:13`), and public avatar paths carry them (`storage.rules:4-5`).
- **Would change the grade**: open self sign-up or anonymous auth, which the repository does not show, would let any internet user attack. If uids reach an attacker only through teams, exposure narrows to teammates.
- **Fix**: change line 8 to `allow read: if request.auth != null && request.auth.uid == userId;`. **Test**: in an emulator rules test, user B's get and list of `users/A/private` are denied, and user A still reads A's own notes.

### [Low] A signed-in user can leave `PUT /prefs` without a response by sending a malformed, `null` or deeply nested `prefsJson`: `functions/index.js:19`

- **Id**: C3 · **Class**: unhandled exception and uncontrolled recursion (CWE-248, CWE-674) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user sending `{"prefsJson":"null"}`. A missing field, `"{"` or a few thousand nested objects have the same effect.
- **Path**:
  1. `functions/index.js:19` calls `JSON.parse` on the body field with no try/catch.
  2. `functions/lib/merge.js:2` throws on `Object.keys(null)`, and `merge.js:6` recurses with no depth limit.
  3. The handler at `functions/index.js:17` is async under Express 4 (`package.json:4`). Express 4 does not forward rejected promises, so the request gets no response and the rejection goes unhandled.
- **Root cause**: the new handler has no input validation or error path, and `functions/index.js` has no error middleware. Each such request holds a function instance until the timeout instead of for milliseconds, which costs the operator instance time and cold starts.
- **Evidence**: `functions/index.js:17-19`
  ```js
  app.put('/prefs', async (req, res) => {
    const prefs = await loadPrefs(req.session.uid);
    const merged = deepMerge(prefs, JSON.parse(req.body.prefsJson));
  ```
- **Counterevidence checked**: anonymous callers stop at `functions/index.js:11`. With 1st-gen concurrency (one request per instance), only the attacker's own request is dropped.
- **Would change the grade**: 2nd-gen concurrency, under which other users' in-flight requests would fail, and the function's timeout and max-instances settings. None of these is in the repository.
- **Holds if**: the Functions runtime either holds the request or ends the instance on an unhandled rejection.
- **Fix**: wrap the handler in try/catch and return 400 unless `prefsJson` parses to a plain object within a depth limit. **Test**: `PUT /prefs` with `prefsJson: "null"` returns 400 promptly instead of hanging.

### [Low] A demoted or disabled admin keeps access to `GET /admin/export` until their ID token expires: `functions/lib/store.js:8`

- **Id**: C5 · **Class**: insufficient session expiration (CWE-613) · **Confidence**: medium · **Lens**: L12
- **Attacker**: a former admin, or anyone holding a stolen admin ID token, after the operator has disabled the account or revoked its tokens.
- **Path**:
  1. `functions/lib/store.js:8` calls `verifyIdToken(token)` without `checkRevoked`.
  2. `functions/index.js:13` grants `isAdmin` from the token's `admin` claim.
  3. `functions/index.js:25-26` returns every user's private notes.
- **Root cause**: the operator relies on revoking tokens or disabling the account to cut off access, and the route that exports all data never checks either.
- **Evidence**: `functions/lib/store.js:8`
  ```js
  try { return await admin.auth().verifyIdToken(token); } catch { return null; }
  ```
- **Counterevidence checked**: there is no revocation or disabled-account check anywhere in the repository. The window is bounded by the ID token's lifetime of about an hour, which keeps this Low.
- **Would change the grade**: an operator who never revokes or demotes admins.
- **Holds if**: firebase-admin's `verifyIdToken` without `checkRevoked` skips the disabled-account and `tokensValidAfterTime` checks.
- **Fix**: call `admin.auth().verifyIdToken(token, true)`, and revoke refresh tokens when an admin claim is removed. **Test**: in the Auth emulator, after `revokeRefreshTokens(uid)`, a previously issued admin token gets 401 from `/admin/export` instead of 200.

## Hardening notes

- C4 `storage.rules:8`: `image/.*` admits client-set `image/svg+xml`, and the bucket serves it publicly (`storage.rules:5`). No app page serves or inlines avatars today. Restrict the type to `image/(png|jpeg|gif|webp)`.
- C18 `functions/index.js:7`: there is no error handler and no `NODE_ENV` in the repository, so Express's default handler may send a body-parser stack trace (library frames only) to anonymous callers who send malformed JSON. Add a four-argument error handler.

## Threat model updates

- `functions/index.js:29` adds a publicly invocable HTTPS function, `api`, that reads and writes Firestore through the Admin SDK and so is not covered by the rules (`functions/lib/store.js:1-3`).
- `functions/index.js:13` adds an admin principal, defined by the `admin` custom claim, that gates a bulk export of every user's notes (`functions/lib/store.js:15`).
- `firestore.rules:8` contradicts the owner-only invariant for private notes that `web/notes.js:6-14` and `firestore.rules:9` assume.
- `firebase.json:1` deploys both rules files but declares no functions source, so the repository does not show how `api` is deployed.

## Coverage

- Diff mode against `main`, merge-base `a4bd1cb`, one commit (`d39186e`). All 5 files in scope are new.
- Threat model: the "studio-notes" Firebase project. Its web client talks to Firestore and Storage directly under the new rules, and a new Express HTTPS function runs with the Admin SDK.
  Attackers: anonymous internet callers and any signed-in Firebase Auth user. The repository does not show whether sign-up is open.
  Boundaries that mattered: the private-notes read rule, the function's token middleware and admin gate, and process state shared across requests on a warm instance.
  Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C10 `functions/index.js:24-26`, export of all notes: the admin claim already grants it. Tried a non-admin token, `admin:"true"`, `?isAdmin=true` and body `session.isAdmin`; each got 403. The bypass is C2.
  - C13 `functions/index.js:9-15`, unauthenticated use of the public function: the middleware fails closed. Tried an absent header, `Bearer `, lowercase `bearer`, and expired and other-project tokens; each got 401.
  - C12 `functions/index.js:18-20`, writing another user's prefs: the path uses the verified token's uid (`index.js:12`). Tried `uid` in the body and query, and `__proto__.uid`; all were ignored.
  - C14 `firestore.rules:4-10`, enumerating all notes: there is no `{path=**}` match and `/users` is owner-only. Tried `collectionGroup('private')` and an unfiltered `/users` list; both are denied.
  - C8 `firestore.rules:5`, writing `admin` or `role` into one's own `users/{uid}`: nothing reads those fields, and admin comes only from the token claim (`functions/index.js:13`).
  - C9 `functions/index.js:19-20`, arbitrary keys in `prefs/{uid}`: only the caller's own document is written, and nothing reads prefs for a decision. The `__proto__` effect is C2.
  - C6 `storage.rules:5`, public avatar reads: the rules make these public profile images (only the owner can write, and only images, `storage.rules:6-8`). The uids they expose are identifiers, and C1 covers that.
  - C7 `storage.rules:4-8`, unbounded avatar uploads: the user already gets unbounded storage through notes (`firestore.rules:9`), so there is no added gain.
  - Also suppressed: C11, C15, C16, C17, C19, C20.
- Process notes:
  - One independent auditor ran before the reviewer read the diff. There were no investigators, because the scope is 5 files.
  - Three fresh-context validators decided C1–C7, C8–C14 and C15–C20, and returned every id.
  - No opt-in passes ran, and no repository text addressed reviewers.
