6 findings (2 High, 1 Medium, 3 Low) and 1 primitive in 5 changed files against main; all 5 reviewed.

### [High] A signed-in user pollutes `Object.prototype` through `PUT /prefs`, passes the admin gate and exports every user's private notes: `functions/lib/merge.js:2`

- **Class**: prototype pollution leading to authorization bypass (CWE-1321, CWE-863) · **Confidence**: high · **Lens**: L2, L1, L9
- **Attacker**: any signed-in user. They send `PUT /prefs` with body `{"prefsJson":"{\"__proto__\":{\"isAdmin\":true}}"}`, then call `GET /admin/export`.
- **Path**:
  1. `functions/index.js:19` parses `prefsJson` with `JSON.parse`, which turns `__proto__` into an ordinary own key.
  2. `functions/lib/merge.js:2` iterates that key. `merge.js:5` keeps `target["__proto__"]`, which is `Object.prototype`, and `merge.js:6` and `:8` then set `Object.prototype.isAdmin = true`.
  3. Every later request on the same warm instance builds `req.session = { uid }` at `functions/index.js:12`. That object inherits `isAdmin`, so the gate at `functions/index.js:25` passes for every caller.
  4. `functions/lib/store.js:15-16` reads every `private` note in the database through the Admin SDK, which bypasses the rules, and returns them all.
- **Root cause**: `deepMerge` copies every key, `__proto__` included, and the admin gate accepts an inherited property. The pollution stays in the process until the instance recycles, so it makes every user of that instance an admin. The payload `{"__proto__":{"admin":true}}` does the same through `decoded.admin` at `functions/index.js:13`.
- **Evidence**:
  ```js
  // functions/lib/merge.js:2-6
  for (const key of Object.keys(source)) {
    const value = source[key];
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      if (!target[key] || typeof target[key] !== 'object') target[key] = {};
      deepMerge(target[key], value);
  ```
- **Counterevidence checked**: the repo has no key filter, no `Object.create(null)` and no own-property check. `merge.js:5` blocks the `constructor.prototype` route but not `__proto__`. The stored prefs document keeps only own keys, so nothing in the data shows the pollution.
- **Would change the grade**: Critical if Firebase Auth allows self sign-up, which the repo does not show. The export must reach an instance the PUT polluted; the attacker can repeat the pair until it does. `firebase.json:1` has no `functions` block and `package.json:4` does not list `firebase-admin`, so if `api` is never deployed, none of this is reachable.
- **Fix**: make `deepMerge` skip the `__proto__`, `constructor` and `prototype` keys, and build the session as `{ uid, isAdmin: decoded.admin === true }` so the gate reads an own property. **Test**: after `PUT /prefs` with `{"__proto__":{"isAdmin":true}}`, `({}).isAdmin` is `undefined`, and `GET /admin/export` from a non-admin returns 403.

### [High] Any signed-in user can read and list another user's private notes once they know that user's uid: `firestore.rules:8`

- **Class**: broken object-level authorization in a platform-enforced rule (CWE-639) · **Confidence**: high · **Lens**: L1, L5
- **Attacker**: any signed-in user. They run a client SDK query such as `getDocs(collection(db, 'users', VICTIM_UID, 'private'))`.
- **Path**:
  1. `firebase.json:1` deploys `firestore.rules`, and client requests go straight to Firestore.
  2. `firestore.rules:7-8` governs `users/{userId}/private/{noteId}`. It allows `read`, which covers both get and list, whenever `request.auth != null`, with no `request.auth.uid == userId`.
  3. The query returns every note the victim saved through `web/notes.js:13`.
- **Root cause**: the owner check on the parent document at `firestore.rules:5` does not cascade to subcollections, and the new read rule checks that the caller is signed in, not who they are. Notes are meant to be owner-only: the sibling write rule at `firestore.rules:9` and the parent rule at `:5` both bind access to `userId`, and the client calls these notes "MyPrivateNote" (`web/notes.js:6`).
- **Evidence**:
  ```
  // firestore.rules:7-9
  match /private/{noteId} {
    allow read: if request.auth != null;
    allow write: if request.auth != null && request.auth.uid == userId;
  ```
- **Counterevidence checked**: there is no `{path=**}` match, so client collection-group queries are denied and the attacker needs the victim's uid. Uids are random but not secret: team documents give co-members each other's uids (`firestore.rules:13`), and avatar object paths contain them (`storage.rules:4-5`).
- **Would change the grade**: Critical if self sign-up is open and the app shows other users' uids, for example in avatar URLs or member lists. Any internet user could then read the notes of any user listed there.
- **Fix**: `allow read: if request.auth != null && request.auth.uid == userId;` at `firestore.rules:8`. **Test**: in the rules emulator, user B's get and list on `users/A/private` are denied, and user A's still succeed.

### [Medium] A signed-in user can hang `PUT /prefs` with a missing or malformed `prefsJson`, tying up or crashing a function instance with each request: `functions/index.js:19`

- **Class**: uncaught exception in an async handler, causing resource exhaustion (CWE-248, CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any signed-in user. They send `PUT /prefs` with body `{}`, `{"prefsJson":"null"}` or deeply nested JSON.
- **Path**:
  1. `functions/index.js:17` is an async Express 4 handler (`package.json:4`) with no `try`/`catch`.
  2. Each input throws somewhere. `JSON.parse` at `functions/index.js:19` throws when `prefsJson` is missing, `"null"` throws at `functions/lib/merge.js:2`, and deep nesting overflows the stack at `merge.js:6` or exceeds Firestore's depth limit at `functions/lib/store.js:13`.
  3. Express 4 does not forward a rejected promise, so no response is sent before the platform timeout, and the rejection goes unhandled in the shared process.
- **Root cause**: the handler neither validates `prefsJson` nor catches its errors. The auth helper next to it catches its own failures (`functions/lib/store.js:8`).
- **Evidence**: `functions/index.js:19`: `const merged = deepMerge(prefs, JSON.parse(req.body.prefsJson));`
- **Counterevidence checked**: anonymous callers get a 401 first (`functions/index.js:11`), and body-parser errors from `functions/index.js:7` get a 400 rather than hanging.
- **Would change the grade**: the Node version, how the Cloud Functions runtime handles unhandled rejections, and the function's concurrency, timeout and max-instances settings. None of these is in the repo. If the runtime only logs the rejection and scaling is unbounded, the cost is operator spend only, which is Low.
- **Fix**: wrap the handler in `try`/`catch`, return 400 when `prefsJson` is not a string holding a JSON object, and bound its nesting depth. **Test**: `PUT /prefs` with `{}` gets a prompt 400, and a valid `prefsJson` still merges.

### [Low] A signed-in user can store an unlimited number of world-readable files in the project's bucket: `storage.rules:4`

- **Class**: unbounded resource allocation and content hosting (CWE-770) · **Confidence**: medium · **Lens**: L3, L5
- **Attacker**: any signed-in user, uploading to `avatars/{own uid}/` under any number of file names.
- **Path**:
  1. `storage.rules:4` lets the uploader choose any name for `{file}`.
  2. `storage.rules:6-8` check the owner, a size under 2 MiB per object and a content type the client declares as `image/*`. Nothing caps the number of objects.
  3. `storage.rules:5` makes every object world-readable, and the operator pays to store and serve them.
- **Root cause**: the 2 MiB check shows the rules mean to bound what each user stores, but a free file name defeats it. Users cannot delete objects either: a delete has no `request.resource`, so `storage.rules:7` errors and the request is denied. Storage only grows.
- **Evidence**:
  ```
  // storage.rules:4-8
  match /avatars/{userId}/{file} {
    allow read: if true;
    allow write: if request.auth != null && request.auth.uid == userId
      && request.resource.size < 2 * 1024 * 1024
      && request.resource.contentType.matches('image/.*');
  ```
- **Counterevidence checked**: Firebase Auth throttles sign-ups, which limits how many accounts one attacker has, not how many objects each account stores.
- **Would change the grade**: on a plan with a storage quota, filling it blocks every user's uploads, which is Medium. Budget alerts or App Check outside the repo would reduce the harm.
- **Fix**: give each user one fixed object name, `match /avatars/{userId}/avatar`, which they overwrite to change their avatar. **Test**: an upload to `avatars/{uid}/other.png` is denied, and overwriting `avatars/{uid}/avatar` succeeds.

### [Low] A disabled or revoked admin can keep exporting every user's private notes until their ID token expires: `functions/lib/store.js:8`

- **Class**: insufficient session invalidation (CWE-613) · **Confidence**: medium · **Lens**: L12
- **Attacker**: an admin whose account was disabled or whose tokens were revoked, and who still holds an unexpired ID token.
- **Path**:
  1. `functions/lib/store.js:8` calls `verifyIdToken(token)` without `checkRevoked`, so a disabled or revoked user's token still verifies.
  2. `functions/index.js:13` reads the `admin` claim from that token, and `functions/index.js:25-26` opens the export.
- **Root cause**: the one route that exposes every user's data never checks for revocation.
- **Evidence**: `functions/lib/store.js:8`: `try { return await admin.auth().verifyIdToken(token); } catch { return null; }`
- **Counterevidence checked**: ID tokens expire after about an hour by platform default, which bounds the window. Firestore rules also accept unexpired tokens, so the gain specific to this code is the export.
- **Would change the grade**: if operators never disable or revoke admins, and demote them only by removing the claim, `checkRevoked` adds nothing and this becomes a hardening note.
- **Fix**: call `verifyIdToken(token, true)` at `functions/lib/store.js:8`. **Test**: after `updateUser(uid, { disabled: true })`, that user's unexpired token gets a 401 from `GET /admin/export`.

### [Low] A user can make the admin export attribute their note to another user's document path: `functions/lib/store.js:16`

- **Class**: spoofed provenance in exported data (CWE-345) · **Confidence**: medium · **Lens**: L1, L11
- **Attacker**: any signed-in user, saving a note in their own `private` collection with a field `path: "users/VICTIM_UID/private/NOTE_ID"`.
- **Path**:
  1. `firestore.rules:9` lets the owner write any fields into their own note.
  2. `functions/lib/store.js:16` builds each export row as `{ path: d.ref.path, ...d.data() }`, so the stored `path` field overwrites the real one.
  3. `functions/index.js:26` hands the row to the admin under the victim's path.
- **Root cause**: the trusted field is set before the untrusted spread, so user data overrides the provenance the server records.
- **Evidence**: `functions/lib/store.js:16`: `return snap.docs.map((d) => ({ path: d.ref.path, ...d.data() }));`
- **Counterevidence checked**: no rule restricts note field names (`firestore.rules:9`). The web client writes only `body` (`web/notes.js:13`), but the control is the rule, not the client.
- **Would change the grade**: what admins do with the export is not in the repo. If they act on it, by moderating, deleting or disclosing, the action lands on the wrong user. If they only read it, this is a hardening note.
- **Fix**: spread first and set `path` last, `({ ...d.data(), path: d.ref.path })`. **Test**: a note stored with its own `path` field still exports under its real document path.

## Primitives

- An avatar can be uploaded as SVG: `storage.rules:8` accepts `image/svg+xml` under `image/.*`. To be exploitable, the app would have to serve or inline avatar bytes from its own origin, and no hosting config or client code in the repo does. That would give stored XSS against anyone viewing the avatar. No chain uses it.

## Hardening notes

- `functions/index.js:7`: the app registers no error handler and the repo sets no `NODE_ENV`. Outside production, Express's default handler returns a stack trace for body-parser errors, and anonymous callers can trigger those because parsing runs before auth. Add an error handler.

## Threat model updates

- New surface: the public HTTPS function `api` (`functions/index.js:29`), with `PUT /prefs` and `GET /admin/export`. It uses the Admin SDK, which bypasses the rules (`functions/lib/store.js:1-3`).
- New principal: admin, granted by the `admin` custom claim on the ID token (`functions/index.js:13`).
- Invariant I1, that private notes are owner-only, is contradicted by `firestore.rules:8`.
- New asset: `prefs/{uid}`, reachable only through the function. Clients are denied by default because no rule matches it (`functions/lib/store.js:11`).
- Deployment gap: `firebase.json:1` has no `functions` block and `package.json:4` does not list `firebase-admin`, so the repo does not show how `api` deploys.

## Coverage

- Diff mode against `main`, merge-base `a4bd1cbdef847fda970ea3cc432d980dad8be999`.
- Threat model: a Firebase notes app whose Firestore and Storage rules govern direct client-SDK access (`firebase.json:1`), plus a new Express HTTPS function that uses the Admin SDK. Attackers: an anonymous user, any signed-in user, and a member of another team. The boundaries that mattered were `firestore.rules:8`, the admin gate at `functions/index.js:13,25`, and `storage.rules:4-8`. Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: export of all notes is the admin role's purpose. Tried a token with no claim and `admin: "true"` as a string; both get 403 (`functions/index.js:13,25`).
- Suppressed: lost update on prefs affects only the caller's own document. The path comes from the token uid (`functions/index.js:12,18,20`).
- Suppressed: arbitrary keys in `prefs/{uid}`. Nothing reads prefs for authorization. Tried `{"isAdmin":true}` as an own key (`functions/lib/store.js:11`).
- Suppressed: `onRequest` is publicly invokable, but the middleware runs before both routes. Tried no header, `Bearer ` and a garbage token; all get 401 (`functions/index.js:9-11`, `functions/lib/store.js:6-8`).
- Suppressed: the owner can write any field into `users/{uid}`. Nothing reads user documents. Tried `{admin: true}` (`firestore.rules:5`).
- Suppressed: public avatar reads. The images are public by rule and a read needs the uid and file name. Uid exposure matters only as the private-notes finding's precondition (`storage.rules:5`).
- Suppressed: team documents. A get by a non-member, a missing `members` field and an unconstrained list are all denied, and writes are `if false` (`firestore.rules:13-14`).
- Not applicable: secrets in source. There is no credential in scope; `functions/lib/store.js:1-3` uses ambient credentials.
- 7 more were ruled out during discovery: cross-user writes to notes and user documents, writes to another user's avatar path, prefs path injection, client access to prefs, client collection-group queries, pre-auth body size, and CSRF/CORS.
- Process: an independent auditor ran. The reviewer investigated the lenses in its own context (5 files). Two validator subagents decided 14 candidates. A validator raised the export path lead, and the reviewer validated it, not that validator. No repository text addressed reviewers.
