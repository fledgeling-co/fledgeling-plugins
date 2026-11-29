# Lookout MCP Server Reference (`lookout-mcp`)

`lookout-mcp` is a zero-dependency Swift binary speaking **MCP JSON-RPC 2.0** over `stdin`/`stdout`.

## Transport & Protocol

- **Framing:** Auto-detects **newline-delimited JSON** and LSP-style **`Content-Length:` headers** per incoming message, replying in the matching framing mode. Diagnostics go strictly to `stderr`.
- **Protocol versions negotiated:** `2025-03-26`, `2024-11-05` (defaults to `2024-11-05`).
- **Methods:** `initialize`, `notifications/initialized` (no reply), `ping`, `tools/list`, `tools/call`, `resources/list`, `resources/read`.
- **CLI options:** `lookout-mcp [--url <url>] [--token <token>] [--version] [--help]`.
  Falls back to `$LOOKOUT_URL` (`http://127.0.0.1:9473`) and `$LOOKOUT_TOKEN` → macOS Data Protection Keychain → `~/Library/Application Support/Lookout/.secrets.json`.
- **Tool return envelope:** Every tool returns MCP `content: [{ "type": "text", "text": "<pretty JSON>" }]` with `"isError": false` (or `true` with an actionable error message on client/HTTP failure).

## Shared Enums & Reusable Input Shapes

- **`kind` (`UpdateKind`):** `status` | `deployment` | `securityPublic` | `securityInternal` | `build` | `usage` | `article` | `feedback`
- **`severity` (`Severity`):** `info` | `notice` | `warning` | `critical`
- **`notify` (`NotificationPolicy`):** `auto` | `force` | `silent` | `critical`
- **`emotion` (`Emotion`):** `celebrate` (🎉) | `love` (😍) | `thanks` (🙏) | `watching` (👀) | `unsure` (🤔) | `worried` (😬): emoji glyphs are also accepted.
- **`LinkKind`:** `testFlight` | `mock` | `web` | `repo` | `dashboard`
- **`AttachmentKind`:** `photo` | `file` | `voice`
- **Built-in topic IDs (cannot be deleted):** `projects`, `deployments`, `advisories`, `internal-sec`, `testflight`, `mocks`, `usage`, `reading`, `feedback`.
- **Link object (`links[]`):** `{ "url": string (required), "title"?: string, "kind"?: LinkKind }`
- **Local paths (`attachmentPaths[]`):** `string[]`: uploaded via `POST /v1/blobs` before the event/feedback call.
- **Base64 uploads (`attachmentsBase64[]`):** `[{ "filename": string, "dataBase64": string, "kind"?: AttachmentKind, "duration"?: number }]`
- **Pre-uploaded refs (`attachments[]`):** `[{ "sha256": string, "name": string, "kind": AttachmentKind, "byteCount": integer, "duration"?: number }]`

---

## All 17 Tools

### 1. `lookout_health`
Check reachability of `GET /v1/health` and inspect feed and Mac host counts.
- **Parameters:** none (`{}`)
- **Returns:** `{ ok, service, version, port, updatesCount, unseenCount, needsYouCount, hostRunning, pairedClients }`

### 2. `lookout_send_update`
Send any `UpdateKind` to Lookout (defaults to `kind: "status"`, `source: "lookout-mcp"`, `topicID: <kind default>`).
- **Required:** `title` (string)
- **Optional:** `kind`, `topicID`, `topicName`, `severity`, `plain` (`string[]`), `technical` (`string[]`), `needsYou` (bool), `source`, `project`, `environment`, `links`, `externalID`, `readMinutes` (int), `date` (ISO-8601), `notify`, `attachmentPaths`, `attachmentsBase64`, `attachments`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 3. `lookout_send_deployment`
Shorthand for `kind: "deployment"` (default topic `deployments`).
- **Required:** `title`
- **Optional:** `project`, `environment`, `status` (`"live" | "failed" | "building" | "cancelled"`), `failed` (bool: sets default `severity: "warning"` and `needsYou: true`), `severity`, `needsYou`, `plain`, `technical`, `url` (appended as `"Deployment"` web link), `links`, `topicID`, `topicName`, `externalID`, `source`, `notify`, `attachmentPaths`, `attachmentsBase64`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 4. `lookout_send_security_alert`
Shorthand for `securityPublic` (default topic `advisories`) or `securityInternal` (`internal: true`, default topic `internal-sec`). Defaults `severity` to `"warning"`.
- **Required:** `title`
- **Optional:** `internal` (bool), `severity`, `needsYou`, `project`, `environment`, `plain`, `technical`, `links`, `topicID`, `topicName`, `externalID`, `source`, `notify`, `attachmentPaths`, `attachmentsBase64`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 5. `lookout_send_build`
Shorthand for `kind: "build"`. Defaults `topicID` to `"testflight"` when `testflightURL` is provided, otherwise `"mocks"`.
- **Required:** `title`
- **Optional:** `project`, `testflightURL` (adds `testFlight` link), `mockURL` (adds `mock` link), `links`, `plain`, `technical`, `severity`, `needsYou`, `topicID`, `topicName`, `externalID`, `source`, `notify`, `attachmentPaths`, `attachmentsBase64`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 6. `lookout_send_article`
Shorthand for `kind: "article"` (default topic `reading`).
- **Required:** `title`
- **Optional:** `url` (adds `web` link titled with host), `readMinutes` (int), `plain`, `technical`, `links`, `topicID`, `topicName`, `externalID`, `source`, `severity`, `needsYou`, `notify`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 7. `lookout_push_usage`
Replace Claude usage account readings and trigger deduplicated threshold alerts (default thresholds: 50%, 75%, 90%; 90%+ flags `severity: "warning"` and `needsYou: true`).
- **Batch form:** `accounts: [{ name (req), session (req, 0..1 or 0..100), weekly (req, 0..1 or 0..100), id?, plan?, sessionResets?, weeklyResets?, history? }]`, optional `notify`.
- **Single-account shorthand:** top-level `name`, `session`, `weekly`, plus optional `id`, `plan`, `sessionResets`, `weeklyResets`, `history`, `notify`.
- **Returns:** `{ ok, accountCount, alertsTriggered, seq }`

### 8. `lookout_upload_attachment`
Upload a binary blob (≤50 MiB) to Lookout's content-addressed blob store (`POST /v1/blobs`).
- **Parameters (provide `path` OR `filename` + `dataBase64`):** `path` (local path on Mac), `dataBase64`, `filename`, `kind` (`photo|file|voice`), `duration` (seconds, number).
- **Returns:** `{ ok, id, sha256, name, kind, byteCount, duration }`

### 9. `lookout_add_feedback`
Append a comment and/or attachments to an existing update (and emit a `feedback` activity update unless `notify: "silent"`).
- **Required:** `updateID` (UUID), `author` (string), plus at least one of `text` or attachments (`attachmentPaths`, `attachmentsBase64`, `attachments`).
- **Optional:** `transcript` (pre-populated transcript for an attached audio note; if omitted, Mac runs on-device speech recognition automatically), `notify`.
- **Returns:** `{ ok, id, seq, attachmentCount }`

### 10. `lookout_react`
Add or remove an emoji reaction on an update (emits a `feedback` activity update when `on: true` and `notify != "silent"`).
- **Required:** `updateID` (UUID), `emotion`, `person`
- **Optional:** `on` (bool, default `true`), `notify`
- **Returns:** `{ ok, seq }`

### 11. `lookout_list_updates`
Filter/search updates or fetch a single update by UUID.
- **Single-update mode:** `updateID` (UUID) → calls `GET /v1/updates/<uuid>` and returns `{ ok, update }`.
- **Query mode:** `topic`, `kind`, `unseen` (bool), `needsYou` (bool), `q` (or alias `search`: SQLite FTS5 across title, plain, technical, source, project, environment), `limit` (1..200, default 50) → returns `{ ok, updates, total }`.

### 12. `lookout_mark_seen`
Mark one or many updates as seen (`seen: true`, default) or unseen (`seen: false`).
- **Parameters:** `updateID` (UUID) and/or `updateIDs` (`string[]`), optional `seen` (bool, default `true`).
- **Returns:** `{ ok, id, seen, seq }` (single) or `{ ok, results: [...] }` (batch).

### 13. `lookout_manage_topics`
List, create/upsert, or delete custom topics.
- **Parameters:**
  - `action`: `"list"` *(default)* | `"create"` | `"upsert"` | `"delete"`
  - For `create`/`upsert`: `id` (req), `name` (req), `kind` (req), `detail`, `subscribed` (default `true`), `push` (default `true`), `critical` (default `false`).
  - For `delete`: `id` (req; fails with HTTP 400 on built-in topics).
- **Returns:** `{ ok, topics }` | `{ ok, topic, seq }` | `{ ok, deleted, seq }`.

### 14. `lookout_get_digest`
Fetch the latest Apple Intelligence digest plus live unseen and needs-you counts.
- **Parameters:** none (`{}`)
- **Returns:** `{ ok, digest: { text, writtenAt, authorDevice } | null, unseenCount, needsYouCount }`

### 15. `lookout_trigger_catchup`
Trigger an immediate Mac catch-up push notification and/or catch-up email.
- **Parameters:** `push` (bool; defaults to `true` when `email` is omitted), `email` (bool, default `false`).
- **Returns:** `{ ok, pushSent, emailSent, body }`

### 16. `lookout_send_questionnaire`
Send an interactive multi-choice questionnaire and/or `/feedback-panel` model push-back card with preselected model-recommended defaults, target audience (`targetUsers`), `daily`/`frontier` model roster metadata, distributed project icon, and per-question/per-pushback local image galleries (auto-ingested as SHA-256 blobs).
- **Required:** `title` (string), plus `questions` and/or `pushbacks`.
- **Optional:** `topicID`, `topicName`, `isProject`, `project`, `projectName`, `friendlyName`, `iconPath`, `iconURL`, `iconSymbol`, `severity`, `notify`, `source`, `externalID`, `plain`, `technical`, `sourceSkill`, `difficulty` (`"daily" | "frontier"`), `modelsUsed`, `targetUsers`, `introSummary`, `understoodPoints`, `questions`, `pushbacks`.
- **Returns:** `{ ok, id, topicID, seq, isNew, notified }`

### 17. `lookout_get_questionnaire_answers`
Read back all submitted user responses (selected option IDs, free-text per-question notes, push-back Accept/Override/Discuss stances, opposite push-back notes, and general notes) for a questionnaire update.
- **Required:** `updateID` (UUID)
- **Returns:** `{ ok, updateID, answered, pendingFor, submissions, questionnaire }`

---

## All 3 Resources

Read via MCP `resources/read` (all return `mimeType: "application/json"`):

| URI | Name | Contents |
|---|---|---|
| `lookout://digest` | Lookout Digest | Latest Apple Intelligence digest plus `unseenCount` and `needsYouCount`. |
| `lookout://topics` | Lookout Topics | Full topic list with `subscribed`, `push`, and `critical` flags. |
| `lookout://updates/needs-you` | Updates Needing Attention | Unseen updates where `needsYou == true`. |
