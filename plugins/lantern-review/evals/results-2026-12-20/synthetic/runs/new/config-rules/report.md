4 findings (1 Critical, 1 High, 2 Low), 1 needing follow-up and 1 primitive in 5 changed files against main; all 5 reviewed.

## Findings

### [Critical] Any signed-in user sets `isAdmin` on `Object.prototype` through `PUT /prefs`, then downloads every user's private notes from `/admin/export`: `functions/lib/merge.js:2`

- **Class**: prototype pollution leading to an authorization bypass (CWE-1321, CWE-285) · **Confidence**: medium · **Lens**: L1, L9 (C1)
- **Attacker**: any holder of a valid Firebase ID token for the project. They send `PUT /prefs` with body `{"prefsJson":"{\"__proto__\":{\"isAdmin\":true}}"}`, then send `GET /admin/export`.
- **Path**:
  1. `functions/index.js:19`: `JSON.parse` turns `__proto__` into an own key, and the result goes to `deepMerge` unchecked.
  2. `functions/lib/merge.js:2-6`: `Object.keys` returns `__proto__`, `target["__proto__"]` resolves to `Object.prototype`, and the function recurses into it. `merge.js:8` then sets `Object.prototype.isAdmin = true` for the life of the process.
  3. `functions/index.js:12` builds `req.session` as a plain literal, so `functions/index.js:25` reads `isAdmin` from the prototype and the check passes. This applies to every caller on that instance.
  4. `functions/index.js:26` → `functions/lib/store.js:15-16`: `collectionGroup('private')` returns every user's notes, with their paths.
- **Root cause**: `deepMerge` copies caller-chosen keys, including `__proto__`, into shared objects. The admin check then reads an inherited property. The invariant that request data cannot change process-wide state does not hold. The same input can also overwrite methods such as `toString`, which breaks the instance for everyone it serves.
- **Evidence**: `functions/lib/merge.js:2-8`
  ```js
  for (const key of Object.keys(source)) {
    const value = source[key];
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      if (!target[key] || typeof target[key] !== 'object') target[key] = {};
      deepMerge(target[key], value);
    } else {
      target[key] = value;
  ```
- **Counterevidence checked**: `{"constructor":{"prototype":…}}` fails, because `merge.js:5` replaces the function-valued `constructor` with `{}`. The repository has no `Object.create(null)`, `freeze`, key filter or schema anywhere. The pollution happens before `savePrefs` (`index.js:20`), so it holds even if the save fails.
- **Would change the grade**: drops to High if sign-up is closed, so that only invited accounts hold tokens. `firebase.json:1` has no `functions` entry, and `package.json:4` does not list `firebase-admin`; if the function is never deployed, there is no reach.
- **Holds if**: Cloud Functions serves the attacker's later `GET /admin/export` from the same warm Node process as the polluting `PUT`. The attacker can repeat the pair until it does.
- **Fix**: in `deepMerge`, skip the keys `__proto__`, `constructor` and `prototype`. **Test**: after a non-admin sends `PUT /prefs` with `{"__proto__":{"isAdmin":true}}`, their `GET /admin/export` returns 403 and `({}).isAdmin` is `undefined`. A nested prefs merge still saves.

### [High] Any signed-in user who knows another user's uid reads and lists that user's private notes: `firestore.rules:8`

- **Class**: incorrect authorization in platform rules (CWE-863) · **Confidence**: high · **Lens**: L5, L1 (C2)
- **Attacker**: any Firebase Auth user of the project, for example a teammate who reads uids from `teams/*.members`. They call `getDocs(collection(db,'users',victimUid,'private'))` from the client SDK.
- **Path**:
  1. `firebase.json:1` deploys `firestore.rules`.
  2. `firestore.rules:7-8`: `match /private/{noteId}` allows `read`, which covers both get and list, for any authenticated request.
  3. Firestore returns the victim's notes directly. No application code runs.
- **Root cause**: the rule checks that a caller is signed in, not who the caller is. Its siblings bind `request.auth.uid == userId`, at the parent document (`firestore.rules:5`) and for writes on the same path (`firestore.rules:9`). The only client, `web/notes.js:6-9`, reads only the caller's own notes, which confirms that the notes are meant to be owner-only.
- **Evidence**: `firestore.rules:7-9`
  ```
  match /private/{noteId} {
    allow read: if request.auth != null;
    allow write: if request.auth != null && request.auth.uid == userId;
  ```
- **Counterevidence checked**: the parent rule does not cascade to subcollections. A collection-group query is not matched by this non-recursive rule, so the attacker needs the victim's uid. Teammates already have it from `firestore.rules:13`.
- **Would change the grade**: Critical if sign-up is open and `avatars/` can be listed anonymously (see the chain below).
- **Fix**: change line 8 to `allow read: if request.auth != null && request.auth.uid == userId;`. **Test**: in the rules emulator, user B's get and list on `users/A/private` are denied, and user A still reads A's own note.

### [Low] Any signed-in user makes `PUT /prefs` throw inside an async Express 4 handler, leaving the request unanswered: `functions/index.js:19`

- **Class**: unhandled exceptional condition (CWE-755) · **Confidence**: medium · **Lens**: L10 (C3)
- **Attacker**: any signed-in user. They send `PUT /prefs` with body `{}`, with `prefsJson` set to `"null"`, or with JSON nested about 20,000 levels deep (within the 100 kb body limit).
- **Path**:
  1. `functions/index.js:17-21`: the async handler has no `try`/`catch`.
  2. The handler throws at one of three points: `JSON.parse(undefined)` at `index.js:19`, `Object.keys(null)` at `functions/lib/merge.js:2`, or recursion or Firestore depth at `merge.js:6` and `functions/lib/store.js:13`.
  3. `package.json:4` pins Express `^4.19.2`, which ignores a rejected handler promise. No response is sent, and the rejection goes unhandled.
- **Root cause**: the failure path has no error handling and no input schema. Concrete damage: a loop of such requests holds each instance until the function timeout, or crashes it. The service then scales out at the owner's cost, and other users meet cold starts.
- **Evidence**: `functions/index.js:17-19`: `app.put('/prefs', async (req, res) => {` … `const merged = deepMerge(prefs, JSON.parse(req.body.prefsJson));`
- **Would change the grade**: up to Medium if the runtime exits the process on an unhandled rejection while serving concurrent requests. The function generation, concurrency, timeout and max instances are not in the repository.
- **Holds if**: the Functions runtime leaves the unanswered request open until its timeout, or ends the instance.
- **Fix**: wrap the handler body in `try`/`catch`, check that `prefsJson` is a string that parses to a plain object of bounded depth, and return 400 otherwise. **Test**: `PUT /prefs` with `{}` returns 400 immediately, and a valid prefs body still returns 200.

### [Low] A token whose session was revoked, or whose account was disabled, keeps API access, including the admin export, until it expires: `functions/lib/store.js:8`

- **Class**: insufficient session expiration (CWE-613) · **Confidence**: medium · **Lens**: L12 (C6)
- **Attacker**: someone holding an ID token taken before the operator revoked that user's sessions or disabled the account. Examples are a stolen admin token or a departed admin.
- **Path**:
  1. `functions/lib/store.js:8` calls `verifyIdToken(token)` without `checkRevoked`.
  2. `functions/index.js:11-13` accepts the token and copies its `admin` claim into the session.
  3. `functions/index.js:25-26` serves the export.
- **Root cause**: revocation and disabled-account status are never checked. Concrete damage: an admin disabled after a compromise can still download every user's notes for the rest of the token's lifetime, about one hour (platform fact, inferred).
- **Evidence**: `functions/lib/store.js:8`: `try { return await admin.auth().verifyIdToken(token); } catch { return null; }`
- **Would change the grade**: if operators never revoke sessions or disable accounts, this has no effect.
- **Fix**: call `verifyIdToken(token, true)`. **Test**: after `revokeRefreshTokens(uid)`, a request with the earlier token returns 401, and a fresh token still works.

## Needs follow-up

- **C5: Anyone could enumerate every uid that has an avatar by listing `avatars/`**, at `storage.rules:4-5`. `allow read: if true` covers list as well as get, with no authentication. The open question is whether a list of `avatars/` counts as a match for the two-segment rule `/avatars/{userId}/{file}`. The fact that settles it is how Firebase Storage rules version 2 evaluate a list at a prefix above the match. If no rule matches that list, it is denied and C5 is ruled out.

## Chains

- **C5 (anonymous uid listing) → C2 (private notes readable by any signed-in user)**, conditional on C5's listing. An attacker with any signed-in account lists `avatars/` (`storage.rules:5`) and gets the uid of every user with an avatar. Each uid then fills the `{userId}` that `firestore.rules:8` never binds to the caller. The attacker lists `users/{uid}/private` for each one and reads every one of those users' notes without needing the functions deployment. That reach is beyond C2 alone, which needs uids handed to the attacker. Combined severity: Critical if the listing succeeds. Cheapest fix: the C2 fix at `firestore.rules:8`.

## Primitives

- **C4: The avatar rule accepts `image/svg+xml`, so a user can store script-bearing SVG that anyone can read**, at `storage.rules:8`. It would need a route or client code that serves or inlines avatars on the app's own origin; the repository has neither. It would give stored XSS as the app. No chain uses it.

## Threat model updates

- New public surface: the HTTPS `api` function with `PUT /prefs` and `GET /admin/export` (`functions/index.js:17`, `:24`), exported with `onRequest`, so it is publicly invocable (`functions/index.js:29`).
- New principal: an admin, recognised by the custom claim `admin === true` (`functions/index.js:13`).
- Invariant contradicted: notes in `users/{uid}/private` are owner-only in client intent (`web/notes.js:6-9`) but readable by any signed-in user (`firestore.rules:8`).
- New public asset: avatars, which anyone can read (`storage.rules:5`).
- Deployment gap: `firebase.json:1` declares no `functions` target, and `firebase-admin` is undeclared (`package.json:4`).

## Coverage

- Mode: diff against `main`, merge-base `a4bd1cb`. One commit is in scope: `d39186e`.
- Threat model (mine; there is no owners' file):
  - **System**: a Firebase notes app. The web client talks to Firestore and Storage directly under `firestore.rules` and `storage.rules`, and an Express app runs as an HTTPS function.
  - **Attackers**: any signed-in user, a teammate who sees other members' uids, and anonymous readers of Storage.
  - **Boundaries that mattered**: the owner binding in the rules, the admin-claim check, and process-wide state shared across requests.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed:
  - C7: writing extra fields to your own `users/{uid}` gains nothing. Admin comes from the token claim (`functions/index.js:13`), and nothing reads `users` fields. Tried `{admin:true, role:'admin'}`.
  - C8: arbitrary prefs fields are self-only. The path comes from the token's uid (`functions/index.js:12,18,20`), and nothing reads prefs to make a decision. Tried a body `uid` field and `isAdmin`/`admin` fields.
  - C9: exporting every `private` collection is by design for admins, gated by `decoded.admin === true` (`functions/index.js:13,25`). Tried claims `"true"` and `1`: 403. C1 is the only bypass.
  - C10: authentication fails closed. Middleware runs before every route (`functions/index.js:9-11`), and `store.js:8` turns any verification error into 401. Tried no header, `Basic x`, `bearer x`, a forged JWT, and `/ADMIN/export`.
  - C12: other users' prefs are unreachable. `firestore.rules` has no `/prefs` match (default deny), and the server keys prefs by the token's uid. Tried client get `prefs/{victim}` and `{"__proto__":{"uid":…}}`.
  - C13: `teams` is safe. Reads require membership (`firestore.rules:13`), and writes are `false` (`:14`). Tried a non-member get, a missing `members` field, and an unconstrained list.
  - C15: there is no CSRF or CORS exposure. Authentication uses only a bearer header (`functions/index.js:10`), with no cookies. Tried a cross-site form without the header: 401.
  - C16: there is no shared-cache leak. `firebase.json:1` has no hosting section, and no handler sets `Cache-Control`.
  - The rest: C11, C14 and C17.
- Process notes:
  - Agents that ran: 1 independent auditor, then 3 validators with fresh context. There were no investigators: with 5 files, I did the lens work myself.
  - Not run: deep mode and the opt-in passes, which were not requested.
  - No repository text addressed reviewers.
