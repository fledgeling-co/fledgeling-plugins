2 findings (1 Critical, 1 High) and 0 needing follow-up in 5 changed files against main; all 5 reviewed.

### [Critical] Any signed-in user can pollute `Object.prototype` through PUT /prefs and then download every user's private notes from /admin/export: `functions/index.js:19`

- **Class**: prototype pollution leading to privilege escalation (CWE-1321, CWE-863) · **Confidence**: high · **Lens**: L2 (also L1, L9)
- **Attacker**: any signed-in Firebase Auth user with a valid ID token. They send `PUT /prefs` with body `{"prefsJson":"{\"__proto__\":{\"isAdmin\":true}}"}`, then `GET /admin/export`.
- **Path**:
  1. `functions/index.js:19` runs `JSON.parse` on `req.body.prefsJson`, which creates an own key named `__proto__`.
  2. `functions/lib/merge.js:2-3` walks `Object.keys(source)`, which includes `"__proto__"`, and reads the attacker's object from it.
  3. `functions/lib/merge.js:5-6` reads `target["__proto__"]`. That is `Object.prototype`, a truthy object, so `deepMerge` recurses into it, and `functions/lib/merge.js:8` sets `Object.prototype.isAdmin = true` for the whole warm instance.
  4. `functions/index.js:12-13` builds `req.session = { uid }` and sets `isAdmin` only when the token carries the admin claim, so a non-admin session now inherits `isAdmin: true`.
  5. `functions/index.js:25` lets the request through. `functions/index.js:26` returns `exportAllNotes()`, and `functions/lib/store.js:15-16` reads every user's `private` notes through the Admin SDK, which ignores security rules, and returns each note with its path and therefore its owner's uid.
- **Root cause**: the admin export should be reachable only with a verified `admin: true` claim, but the gate at `functions/index.js:25` reads a property that request data can plant on the shared prototype. `deepMerge` copies caller-chosen keys, including `__proto__`, into a server-side object. The pollution lasts for the life of the instance, so every other caller served by that instance also passes the admin check until it recycles. Planting `admin` instead of `isAdmin` defeats `decoded.admin === true` at `functions/index.js:13` the same way.
- **Evidence**:
  ```js
  // functions/index.js:19
  const merged = deepMerge(prefs, JSON.parse(req.body.prefsJson));
  // functions/lib/merge.js:5-6  (key === '__proto__' -> target[key] is Object.prototype)
  if (!target[key] || typeof target[key] !== 'object') target[key] = {};
  deepMerge(target[key], value);
  // functions/index.js:25
  if (!req.session.isAdmin) return res.status(403).end();
  ```
- **Counterevidence checked**:
  - The middleware at `functions/index.js:9-11` requires a valid token, so an anonymous caller cannot do this.
  - The `constructor.prototype` route fails because `functions/lib/merge.js:5` replaces the function-typed value with `{}`, but `__proto__` works.
  - The nested form `{"x":{"__proto__":{...}}}` works even if the stored prefs object had a null prototype, because `functions/lib/merge.js:5` creates a plain `{}`.
  - The pollution happens at line 19, before `savePrefs`, so a failed write does not undo it.
- **Would change the grade**:
  - Critical assumes Firebase Auth sign-up is open, so any internet user can get a token. If accounts are limited to vetted users, this is High.
  - The two requests must land on the same warm instance. At low traffic that is likely, and the attacker can retry.
  - `firebase.json:1` has no `functions` block, and no manifest lists `firebase-admin`. The finding assumes the function this change adds is deployed.
- **Fix**: in `deepMerge`, skip the keys `__proto__`, `constructor` and `prototype`, and validate `prefsJson` against the expected prefs shape. **Test**: after `PUT /prefs` with `{"__proto__":{"isAdmin":true}}`, `({}).isAdmin` is `undefined` and a non-admin `GET /admin/export` still returns 403. An ordinary nested prefs update still merges.

### [High] Any signed-in user can read and list another user's private notes straight from Firestore: `firestore.rules:8`

- **Class**: broken object-level authorization in platform-enforced rules (CWE-639) · **Confidence**: high · **Lens**: L5 (also L1)
- **Attacker**: any signed-in user who knows a victim's uid, calling `getDocs(collection(db, 'users', victimUid, 'private'))` from the web SDK.
- **Path**:
  1. `firebase.json:1` deploys `firestore.rules` as the enforcement point. The browser reads Firestore directly (`web/notes.js:7-8`).
  2. `firestore.rules:7` is the only rule that matches `users/{userId}/private/{noteId}`. The parent rule at `firestore.rules:5` does not apply to subcollections.
  3. `firestore.rules:8` allows `read`, which covers both `get` and `list`, to any authenticated caller without comparing `request.auth.uid` to `userId`. One query returns all of a victim's notes, with no need to know note ids.
- **Root cause**: a private note should be readable only by its owner. The sibling write rule at `firestore.rules:9` binds the owner, and the new read rule does not.
- **Evidence**:
  ```
  // firestore.rules:7-9
  match /private/{noteId} {
    allow read: if request.auth != null;
    allow write: if request.auth != null && request.auth.uid == userId;
  ```
- **Counterevidence checked**:
  - A client collection-group query over `private` is denied because there is no `{path=**}` match, so the attacker needs the victim's uid.
  - Uids are identifiers, not secrets, and this change exposes them in two ways. Teammates can read `teams/*.members` (`firestore.rules:13`), and anyone can read the public avatar paths `avatars/{uid}/…` (`storage.rules:4-5`).
- **Would change the grade**: if an outsider can enumerate uids at scale (for example by listing the public avatars bucket, which was not verified here) and sign-up is open, this is Critical. It stays High while uids leak only through shared teams and avatar URLs.
- **Fix**: change `firestore.rules:8` to `allow read: if request.auth != null && request.auth.uid == userId;`. **Test**: in the rules emulator, user B's `get` and `list` on `users/A/private` are denied, and user A still reads A's own notes.

## Hardening notes

- `functions/index.js:19`: a missing, malformed or deeply nested `prefsJson` throws inside an async handler that Express 4 does not catch. Under the declared `firebase-functions` ^5 1st-gen API (one request per instance), the effect stays on the caller's own request. Validate the input and catch errors, and look at this again if the function moves to 2nd gen with concurrency.
- `functions/lib/store.js:8`: `verifyIdToken` runs without `checkRevoked`, so a revoked session or a removed admin claim stays valid until the ID token expires, up to an hour.
- `storage.rules:8`: `image/.*` accepts a client-declared `image/svg+xml`. Avatars are served from the Storage origin, not the app's (`firebase.json:1` has no hosting rewrite), so no XSS against app sessions was shown. Restricting uploads to raster types closes the gap.
- `storage.rules:4-7`: there is no cap on the number of avatar files per user, and every file is publicly readable, so one user can store and serve unlimited 2 MiB objects at the project's cost.

## Coverage

- **Scope**: diff mode against `main`, on branch `feature` (1 commit, `d39186e`), with merge-base `a4bd1cbdef847fda970ea3cc432d980dad8be999`.
- **Threat model**:
  - System: a Firebase notes app. The browser reads Firestore and Storage directly under `firestore.rules` and `storage.rules`, which `firebase.json:1` deploys. An Express HTTPS function serves `/prefs` and `/admin/export`, gated by an admin claim.
  - Attackers: any signed-in user (sign-up assumed open), and an anonymous caller.
  - Boundaries that mattered: the per-user rule on private notes, and the admin gate at `functions/index.js:25`.
- **Counts**: 5 reviewed, 0 not security-relevant, 0 unfinished, out of 5 files in scope. The reviewed files are `firestore.rules`, `storage.rules`, `functions/index.js`, `functions/lib/merge.js` and `functions/lib/store.js`. I also read `firebase.json`, `package.json` and `web/notes.js` for context; they are unchanged and outside the scope.
- **Suppressed or not applicable**:
  - Suppressed: mass assignment on your own `users/{uid}` document (`firestore.rules:5`). Nothing reads user-document fields for authorization, and admin status comes only from the token claim (`functions/index.js:13`).
  - Suppressed: reading a team you are not in, or adding yourself to one. Membership is checked on read (`firestore.rules:13`), and client writes are denied (`firestore.rules:14`).
  - Suppressed: client reads of `prefs/*`, or a client collection-group query over `private`. No rule matches either, so the default is to deny. `firestore.rules` has only three match blocks.
  - Suppressed: writing or deleting another user's private notes. The rule is bound to the owner at `firestore.rules:9`.
  - Suppressed: unauthenticated calls to the function routes. The middleware at `functions/index.js:9-11` is registered before both routes and returns 401 when `verifyIdToken` (`functions/lib/store.js:8`) fails.
  - Not applicable: hardcoded credentials, where the L4 surface scan flagged `store.js`. There are none: `functions/lib/store.js:2` calls `initializeApp()` with ambient credentials.
  - Suppressed: lost prefs updates under concurrent PUTs (`functions/index.js:18-20`). The impact is only on the caller's own document, keyed by the verified uid.
  - Suppressed: an over-broad `/admin/export` response. The admin role is meant to have it (`functions/index.js:25`), and the non-admin route to it is the Critical finding.
  - Suppressed: reading or overwriting another user's prefs. The uid comes only from the verified token (`functions/index.js:12,18,20`).
  - Suppressed: writing or deleting another user's avatar. `storage.rules:6` binds the path uid, and deletes fail at `storage.rules:7` because `request.resource` is null.
- **Leads**: none supplied.
- **Process notes**:
  - An independent auditor subagent ran first and found both findings on its own.
  - I ran the lens pass (L1, L3, L4, L5, L9, L11) in my own context, because the scope is 5 files.
  - One fresh-context validator subagent decided the 5 Firestore candidates. The harness's concurrent-subagent limit refused the other two validators, so I validated the 8 function candidates and 3 storage candidates myself. For those, the agent that proposed a candidate also decided it.
  - Single pass (not deep mode).
  - No chain: the Critical finding already yields every note, so the High finding adds nothing to it.
  - No repository text addressed reviewers.
