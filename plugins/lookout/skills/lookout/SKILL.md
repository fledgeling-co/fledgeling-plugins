---
name: lookout
description: >-
  Send updates, deployments, security alerts, builds, articles, Claude usage readings,
  attachments, feedback, and emoji reactions to the Lookout Mac and iPhone companion app, or
  query and search the feed, mark items seen, manage topics, read the Apple Intelligence digest,
  and trigger catch-ups via the `lookout-mcp` MCP server or `lookout` CLI. Use whenever a
  user or agent wants to notify the owner on Mac or iPhone via Lookout, post a build, mock,
  deploy, security finding, article, or status update, upload screenshots, logs, or voice notes
  to Lookout, check unseen or needs-you items, configure `lookout-mcp`, or troubleshoot Lookout
  CLI and MCP connectivity and push notification policies. Not for writing repo progress pages
  (use `changelog:changelog`) or updating the portfolio manifest (use `armada-sync:armada-sync`).
---

# Lookout (MCP and CLI)

Send structured updates, interactive multi-choice questionnaires, and media to the Lookout Mac host (`127.0.0.1:9473`), which persists
them in SQLite, notifies the owner on macOS, syncs over Tether to paired iPhones and iPhone Duos,
and optionally pushes suspended iPhones through `lookout-push-relay`. Use either the
`lookout-mcp` MCP server (17 tools, 3 resources) or the `lookout` CLI.

## 1. Choose MCP vs. CLI

| Situation | Use | Why |
|---|---|---|
| Interactive AI agent session with `lookout` MCP registered | **`lookout-mcp`** | Typed schemas, inline `attachmentPaths` and `attachmentsBase64` upload, direct `lookout://` resources, no shell quoting risk. |
| Shell scripts, CI/CD hooks, cron jobs, git hooks, or sessions without MCP | **`lookout` CLI** | Deterministic exit codes (`0/2/3/4/5`), `--json` output, `--stdin-json` piping, `--attach <path>`, and blob download (`lookout download`). |
| Custom non-Swift local service talking directly to Mac host | **Local Ingest REST API** | 15 loopback HTTP/1.1 routes on `http://127.0.0.1:9473/v1/*` with Bearer auth (see [references/cli-reference.md](./references/cli-reference.md)). |

> **Installing binaries:** Run `./scripts/install-cli.sh` from the Lookout repository root to build
> and install Release binaries for `lookout`, `lookout-mcp`, and `lookout-push-relay` into
> `~/.local/bin` (override with `LOOKOUT_BIN_DIR`).

## 2. Preflight and Auth Resolution

Verify reachability and auth before assuming a write failed due to payload formatting:

- **Via MCP:** Call `lookout_health` (no arguments). Confirm `"ok": true` and inspect `hostRunning`, `pairedClients`, `unseenCount`, and `needsYouCount`.
- **Via CLI:** Run `lookout doctor --json` or the bundled preflight helper [scripts/lookout_preflight.py](./scripts/lookout_preflight.py) (`python3 <skill-dir>/scripts/lookout_preflight.py --probe-mcp --json`).

Both `lookout` and `lookout-mcp` resolve credentials automatically in strict priority order:

1. **Token:** `--token` flag, then `$LOOKOUT_TOKEN`, then macOS Data Protection Keychain (`service: app.fledgeling.lookout.secrets`, `account: localIngest.bearerToken`), then the newest `0600` `.secrets.json` across the App Sandbox container (`~/Library/Containers/app.fledgeling.lookout/Data/Library/Application Support/Lookout/.secrets.json`) and unsandboxed (`~/Library/Application Support/Lookout/.secrets.json`). Never run `security find-generic-password` for Lookout, because `/usr/bin/security` reads only the legacy Login Keychain and can trigger macOS Keychain permission dialogs.
2. **Base URL:** `--server-url` or `--url` flag, then `$LOOKOUT_URL`, then `http://127.0.0.1:9473`.

## 3. Use-Case Routing Table

Every Lookout content type and workflow maps directly between MCP and CLI:

| Use Case | MCP Tool / Resource | CLI Command | Default Topic |
|---|---|---|---|
| Health and diagnostics | `lookout_health` | `lookout status` / `lookout doctor` | (none) |
| Project or agent status update (with distributed icon and friendly project name) | `lookout_send_update` (`kind: "status"`, `isProject`, `projectName`, `iconPath`/`iconURL`/`iconSymbol`) | `lookout status-update` or `lookout send --is-project --project-name <name> --icon <path\|url\|sf:symbol>` | `projects` |
| Interactive questionnaire and model push-back review (`/clarify`, `/whats-left`, `/feedback-panel`) | `lookout_send_questionnaire` / `lookout_get_questionnaire_answers` | `lookout questionnaire send --file <json>` / `lookout questionnaire answers <uuid>` | `projects` |
| Deployment (live, failed, building) | `lookout_send_deployment` | `lookout deploy` (`--live` / `--failed`) | `deployments` |
| Public security advisory (CVE/Dependabot) | `lookout_send_security_alert` (`internal: false`) | `lookout security` | `advisories` |
| Internal security alert (secrets/access) | `lookout_send_security_alert` (`internal: true`) | `lookout security --internal` | `internal-sec` |
| TestFlight build, preview mock, CI build | `lookout_send_build` | `lookout build` (`--testflight` / `--mock`) | `testflight` or `mocks` |
| Article or reading-list item | `lookout_send_article` | `lookout article --url <article-url>` | `reading` |
| Claude usage reading and threshold alerts | `lookout_push_usage` | `lookout usage --name ... --session ... --weekly ...` | `usage` |
| Upload binary attachment (<=50 MiB) | `lookout_upload_attachment` | `lookout upload <file>` | (none) |
| Download stored attachment by SHA-256 | *(CLI / REST only)* | `lookout download <sha256> --out <path>` | (none) |
| Add feedback note or voice transcript | `lookout_add_feedback` | `lookout feedback --update <uuid> --author <name>` | `feedback` (activity) |
| Add or remove emoji reaction | `lookout_react` | `lookout react --update <uuid> --emotion <e> --person <p>` | `feedback` (activity) |
| Query, filter, or FTS5 search updates | `lookout_list_updates` / `lookout://updates/needs-you` | `lookout list` / `lookout get <uuid>` | (none) |
| Mark updates seen or unseen | `lookout_mark_seen` | `lookout seen <uuid...>` / `lookout unseen <uuid...>` | (none) |
| List, create/upsert, or delete custom topics | `lookout_manage_topics` / `lookout://topics` | `lookout topics list\|create\|delete` | (none) |
| Read Apple Intelligence digest and counts | `lookout_get_digest` / `lookout://digest` | `lookout digest` | (none) |
| Trigger immediate catch-up push or email | `lookout_trigger_catchup` | `lookout catchup [--push] [--email]` | (none) |

### Retire requests that no longer need the owner

Keep the returned update UUID and external ID with the task. When resuming work, after a successful test or deployment, after recovering access, after adopting a workaround, before sending a follow-up and before finishing, check your earlier requests across topics for the project. Do this even when the owner has sent no message and you have no new update to post. Use `lookout_list_updates` with `project` and `needsYou: true`, following `nextCursor` until the task is found or the cursor is empty. Read a candidate with `lookout_list_updates` and `updateID`. Match the original task, project, environment and requested action. A shared source name or topic alone proves nothing.

Ask what the owner must do now and what work still depends on it. If you shipped the release, retire its rollout-order question. If the test ran, retire its unlock request. If another tool produced the deliverable, retire the request to fix the original tool unless another task still depends on it. A new monitoring sample replaces the previous reading for the same resource and time window. Keep the current incident open if action is still required.

Archive your own request when the owner answers in chat, a delegated decision settles it, the blocker clears, the work is cancelled, a newer build replaces the requested test, or a later update replaces the same ask. For a replacement, wait for the new UUID and successful delivery first. Archive an earlier questionnaire only when no independent question remains. Revisit the original request as soon as the owner changes who should answer it, even if you have no follow-up to post.

For example, you sent a questionnaire to Agent Watch. Later, the owner tells you to use `decision-panel:decision-panel` to answer the open questions. That instruction comes from the owner. Once the panel resolves the questions, archive the original questionnaire immediately using its saved UUID. Continue the task without waiting for an Agent Watch reply or asking the owner to clear the request. If a question still needs the owner, keep it open. This example does not authorise invoking a panel.

Call `lookout_amend_update` with the original `updateID` and `needsYou: false`, or run `lookout amend <uuid> --no-needs-you`. This removes the request from Needs You and preserves the update, unread state, drafts and answers. Record the decision and its source in the follow-up. Leave unrelated requests, partial decisions and unresolved alerts open. Never submit answers as the owner or retract a record to clear the queue. If delivery is queued, report it as pending until the Mac accepts it.

## 4. Notification Policy, Severity and Deduplication

Lookout evaluates every incoming event through `Notifier.evaluatePolicy`. Pick fields deliberately so the owner gets timely alerts without notification fatigue:

| Field | Values | Rule |
|---|---|---|
| `notify` | `auto` *(default)*, `force`, `silent`, `critical` | **`auto`** obeys topic `subscribed`, `push`, `critical`, and global pause. **`force`** overrides a muted topic toggle while still obeying global pause. **`silent`** stores and increments unseen with zero banner or sound (use for bulk backfills or reading-list imports). **`critical`** bypasses topic mute and global pause (reserve strictly for real outages or active security breaches). |
| `severity` | `info`, `notice`, `warning`, `critical` | Routine alerts (`< warning`, `!needsYou`, non-critical) coalesce per topic after 3 notifications inside a 2-second burst window. `warning`, `critical`, and `needsYou` alerts are never coalesced. |
| `needsYou` | `true` / `false` | Set `true` only when a human decision, review, approval, or remediation is required. These items surface in Inbox > Needs You and lead the Apple Intelligence digest. |
| `externalID` | Stable key (e.g. `deploy:api:prod:abc123`) | Prevents duplicate rows across retries or polling loops. Re-posting the same `externalID` stays silent unless `severity` escalates to `>= warning`, which alerts once on the escalation. |
| `plain` vs. `technical` | Short bullet arrays | Put 1 to 3 jargon-free bullets in `plain` for phone glanceability; put SHAs, error codes, metrics, and commands in `technical`. |

## 5. Distributed Icons, Project Classification and Friendly Names

Classify project updates explicitly so Lookout separates **Projects** from **Channels** in the sidebar, Topics settings, Topic Push Notifications, and Critical Alerts:

For a project post, set `isProject: true` and keep the same `project` slug across sessions. Use the repository name, such as `motif-workspace`. Resolve worktrees to the main repository. Keep absolute paths, branches and task descriptions out of both name fields.

Set `projectName` to the product’s display name with its usual spacing and capitals, such as `Motif Workspace` or `Diolog`. Prefer the app’s display name or a confirmed project name from earlier updates. Put the task in the title and the deployment environment in `environment`.

Set `source` to the agent sending the update, such as `Claude Code`, `Codex`, `Grok`, `Gemini` or `Antigravity`. A scheduled service uses its own stable name. Keep transport names such as `lookout-mcp` and skill names out of this field. When a tool only accepts `sourceSkill`, supply the actual skill there. Never guess the sender of a historical update.

Send the product’s real app icon with project updates. Look for an existing project icon, the release app’s `Contents/Resources/AppIcon.icns`, a PNG in `Assets.xcassets/AppIcon.appiconset`, or a project asset such as `design/icon/icon-128.png`. Use the icon for the product you are reporting on. Prefer a 128 or 256 pixel PNG. For a bundled ICNS, export a temporary PNG with `sips -s format png -Z 256 "$icns" --out "$png"`. Use `iconPath` for a readable local PNG within the MCP server’s allowed directory, or `--icon` with the CLI. If MCP cannot read the file, use the CLI for that post or the project’s existing public `iconURL`. Keep local artwork private. Reserve `iconSymbol` for an SF Symbol name when no image exists. A path in that field leaves a blank tile.

For example, a Codex session working on Motif Workspace sends `project: "motif-workspace"`, `projectName: "Motif Workspace"`, `source: "Codex"` and the project’s icon. The row should read “Motif Workspace · Codex”.

## 6. Interactive Questionnaires and Model Push-back

Use `lookout_send_questionnaire` (or `lookout questionnaire send`) whenever a skill (`/clarify`, `/whats-left`, `/feedback-panel`) needs human answers or sign-off:

- **Model consensus tiers:** Pick `difficulty: "daily"` for routine/local choices or `difficulty: "frontier"` for high-stakes architecture or product decisions using `~/DevEx/fledgeling-plugins/models/roster.json`. Mark recommended options (`recommended: true` / `defaultSelected: true`) so Lookout preselects them.
- **Target audience:** Set `targetUsers: []` for everyone or `targetUsers: ["Luke"]` for specific respondents.
- **Per-question visual context:** Attach local PNG/JPG/WebP screenshots or mockups via `images: [{ path, caption }]` on any question or push-back card; Lookout stores them in the local SHA-256 distributed blob store and opens them in a per-question multi-image gallery.
- **Model push-back (`/feedback-panel`):** Include `pushbacks` with `models` positions, `ruling`, and `reasoning` so the owner can accept, override/push back, or write opposite push-back notes.
- **Reading answers back:** Fetch submitted responses via `lookout_get_questionnaire_answers` or `lookout questionnaire answers <update-id>`.

## 7. Attachments and Voice Notes

Lookout stores attachments, icons, and questionnaire gallery images content-addressed by SHA-256 (capped at **50 MiB** / `52,428,800` bytes) and infers kind (`photo`, `file`, `voice`) from the filename extension unless overridden:

- **Inline convenience (recommended):** Pass `attachmentPaths` or `attachmentsBase64` directly to MCP send/feedback tools, or pass repeatable `--attach <path>` to CLI send/feedback commands.
- **Two-step reuse:** Upload once via `lookout_upload_attachment` or `lookout upload <file>` and pass `{sha256, name, kind, byteCount, duration?}` in `attachments`.
- **Voice notes:** Audio attachments (`.m4a`, `.caf`, `.mp3`, `.wav`, `.aac`) automatically trigger on-device Mac speech transcription unless `transcript` / `--transcript` is supplied explicitly.

## 8. Hard Rules (What This Skill Refuses)

1. **Never print, log, or commit Bearer tokens, and never run `security find-generic-password` for Lookout.** Let `TokenResolver` read macOS Data Protection Keychain or `.secrets.json` automatically; never paste literal token values into shell history, files, or chat replies, and never probe the legacy Login Keychain with `/usr/bin/security`.
2. **Never use `notify: "critical"` for routine updates.** Reserve `critical` for outages, failed production deploys requiring immediate action, or active internal security breaches.
3. **Never try to delete built-in topics.** The 9 built-in topics (`projects`, `deployments`, `advisories`, `internal-sec`, `testflight`, `mocks`, `usage`, `reading`, `feedback`) are protected and return HTTP 400 on `DELETE`.
4. **Never pass `--url` for the Lookout API host in `lookout article`.** In `lookout article`, `--url` sets the **article URL**; pass `--server-url <api-url>` or `$LOOKOUT_URL` to override the Lookout server endpoint.
5. **Never claim delivery without reading back the receipt.** Confirm `"ok": true`, `id`, and `seq` (plus `notified` on event ingest).

## 9. Verification and Exit Codes

| CLI Exit Code | Meaning | Recovery |
|---:|---|---|
| `0` | Success | Confirm `id`, `seq`, and `notified`. |
| `2` | Usage error, invalid enum, unreadable file, or >50 MiB | Check flags and enum values in [references/cli-reference.md](./references/cli-reference.md). |
| `3` | Missing or unauthorized Bearer token (HTTP 401/403) | Open **Lookout.app > Settings > Sources > Local Ingest API**; verify or rotate token and update `$LOOKOUT_TOKEN` if overridden. |
| `4` | Lookout Mac host unreachable | Launch **Lookout.app** on macOS and confirm **Local Ingest API** is enabled on port `9473`. |
| `5` | Server or HTTP error (400/404/413/500) | Inspect JSON error detail (e.g. unknown update UUID returns 404; protected topic returns 400). |

## 10. MCP Client Registration

Run `python3 <skill-dir>/scripts/lookout_preflight.py --mcp-config claude` (or `codex`) to generate exact client config for the installed binary, or copy from **Lookout.app > Settings > Sources > Copy MCP Config**:

```json
{
  "mcpServers": {
    "lookout": {
      "command": "/Users/<you>/.local/bin/lookout-mcp",
      "args": []
    }
  }
}
```

## 11. Detailed References

Load these on demand when exact schemas, flags, recipes, or source traceability are needed:

- [references/mcp-reference.md](./references/mcp-reference.md): Complete schema for all 17 `lookout-mcp` tools, 3 `lookout://` resources, framing, and return shapes.
- [references/cli-reference.md](./references/cli-reference.md): Every `lookout` CLI subcommand, flag, alias, `--stdin-json` shape, and REST route map.
- [references/use-cases.md](./references/use-cases.md): Ten paired MCP and CLI recipes covering every Lookout workflow.
- [references/evidence.md](./references/evidence.md): Rule-by-rule source traceability against the Lookout Swift codebase and research scope note.
