# Lookout CLI Reference (`lookout`)

`lookout` is a zero-dependency Swift CLI talking to Lookout Mac's Local Ingest REST API.

## Global Options & Environment Variables

```text
lookout [global-options] <command> [options]
```

| Option / Env Var | Default | Notes |
|---|---|---|
| `--url <url>` / `$LOOKOUT_URL` | `http://127.0.0.1:9473` | Base API URL. In `lookout article`, use `--server-url` for the API host because `--url` sets the article URL. |
| `--server-url <url>` (alias `--api-url`) | `$LOOKOUT_URL` | Unambiguous API base URL flag accepted on every subcommand. |
| `--token <token>` / `$LOOKOUT_TOKEN` | Keychain → `.secrets.json` | Bearer token. Auto-discovered when omitted. |
| `--json` | off | Machine-readable JSON on `stdout` (and JSON error object on `stderr` on failure). |
| `--version` |: | Prints `lookout 0.1.0` (or JSON when combined with `--json`). |
| `-h`, `--help` |: | Prints root or per-subcommand help. |

## Exit Codes

| Code | Meaning |
|---:|---|
| `0` | Success |
| `2` | Usage error, invalid enum/date/fraction, unreadable file, or attachment > 50 MiB |
| `3` | Missing Bearer token or HTTP 401/403 Unauthorized |
| `4` | Lookout Mac app unreachable / offline |
| `5` | Server / HTTP error (400, 404, 413, 500, invalid response) |

---

## Diagnostics

### `lookout status` (alias `health`)
Checks `GET /v1/health` (unauthenticated). Prints reachability, update/unseen/needs-you counts, and Mac host pairing count.

### `lookout doctor`
Runs a full local check: resolved URL, token source (`flag`, `environment`, `keychain`, `fallbackFile`, `missing`), `/v1/health`, authenticated `GET /v1/topics`, Mac host status, and `~/.local/bin/lookout-mcp` presence.

---

## Sending Updates

### Common Flags Across `send`, `status-update`, `deploy`, `security`, `build`, `article`

| Flag | Repeatable | Values / Notes |
|---|---|---|
| `--title <text>` (alias `-t`, or first positional) | No | Required unless `--stdin-json` supplies `title`. |
| `--kind <kind>` | No | `status`, `deployment`, `securityPublic`, `securityInternal`, `build`, `usage`, `article`, `feedback` (also accepts aliases like `deploy`, `advisory`, `internal-sec`, `reading`). |
| `--topic <id>` | No | Target topic ID; auto-creates topic if unknown. |
| `--topic-name <name>` | No | Display name when auto-creating a new topic. |
| `--plain <bullet>` (alias `-p`) | Yes | Plain-language summary bullets. |
| `--technical <bullet>` | Yes | Technical detail bullets (defaults to `plain` if omitted). |
| `--severity <sev>` | No | `info`, `notice`, `warning`, `critical` (aliases: `0..3`, `medium`, `warn`, `high`, `crit`). |
| `--needs-you` | Flag | Marks update as waiting for owner action. |
| `--source <name>` | No | Origin label (default `lookout-cli`). |
| `--project <name>` | No | Project name. |
| `--env <env>` (alias `--environment`) | No | Environment (`production`, `staging`, `preview`, branch name). |
| `--link "Title\|URL\|kind"` | Yes | Also accepts `"Title\|URL"` or bare `"URL"`. `kind`: `testFlight`, `mock`, `web`, `repo`, `dashboard`. |
| `--external-id <key>` | No | Stable deduplication key. |
| `--read-minutes <int>` | No | Reading time estimate. |
| `--date <iso8601>` | No | Explicit RFC 3339 / ISO-8601 timestamp. |
| `--notify <policy>` | No | `auto`, `force`, `silent`, `critical`. |
| `--attach <path>` | Yes | Uploads each local file via `POST /v1/blobs` (≤50 MiB) and attaches it. |
| `--stdin-json` | Flag | Reads an `EventRequest` JSON object from `stdin`; CLI flags override fields. |

### Command-Specific Shorthands

- **`lookout send`**: Generic ingest (`default kind: status`).
- **`lookout status-update`**: Sets `kind: status`, default topic `projects`.
- **`lookout deploy`**: Sets `kind: deployment`, default topic `deployments`. Extra flags:
  - `--failed`: defaults `severity: warning` and `needsYou: true`.
  - `--live`: defaults `severity: info`.
- **`lookout security`**: Sets `kind: securityPublic` (topic `advisories`), default `severity: warning`. Extra flag:
  - `--internal`: switches to `kind: securityInternal` (topic `internal-sec`).
- **`lookout build`**: Sets `kind: build`. Extra flags:
  - `--testflight <url>`: appends `testFlight` link and defaults topic to `testflight`.
  - `--mock <url>`: appends `mock` link (default topic `mocks`).
- **`lookout article`**: Sets `kind: article` (topic `reading`). Extra flags:
  - `--url <article-url>` or `--article-url <article-url>`: appends a `web` link. Use `--server-url` for API endpoint override.

---

## Usage Readings

### `lookout usage`
Pushes Claude usage readings to `POST /v1/usage` and evaluates configured threshold alerts.

```bash
lookout usage --name "Work Mac" --session 82% --weekly 0.48 \
  --plan Max --id claude-work \
  --session-resets 2026-11-29T18:00:00Z \
  --weekly-resets 2026-12-04T00:00:00Z \
  --history "0.2,0.35,0.5,0.68,0.82" \
  --notify auto
```

- `--session` and `--weekly` accept fractions (`0..1`), percentages (`0..100%`), or numbers (`0..100`).
- `--account` is an alias for `--name`.
- `--stdin-json` accepts a full `UsageRequest` JSON (`{ "accounts": [...], "notify": "auto" }`) for multi-account updates.

---

## Blobs (Attachments)

### `lookout upload <file> [--kind photo|file|voice] [--duration <seconds>]`
Uploads a local file (≤50 MiB) to `POST /v1/blobs` and returns `{ ok, id, sha256, name, kind, byteCount, duration }`.

### `lookout download <sha256>` (alias `blob`)
Downloads a stored blob via `GET /v1/blobs/<sha256>`.
- `--out <path>` (aliases `-o`, `--output`): destination file path (defaults to server filename or `<sha256>.bin`).

---

## Feedback & Reactions

### `lookout feedback`
```bash
lookout feedback --update <uuid> --author <name> \
  [--text <comment>] [--attach <file>...] [--transcript <text>] [--notify <policy>]
```
- `--update-id` is an alias for `--update`. Requires `--text` and/or at least one `--attach`.

### `lookout react`
```bash
lookout react --update <uuid> --emotion <emotion> --person <name> [--off] [--notify <policy>]
```
- `--emotion`: `celebrate`, `love`, `thanks`, `watching`, `unsure`, `worried` (or emoji glyph `🎉`, `😍`, `🙏`, `👀`, `🤔`, `😬`).
- `--off` removes the reaction instead of adding it.

---

## Topics, Queries, Seen State, Digest & Catch-ups

### `lookout topics`
- `lookout topics list` (default when no subcommand is given)
- `lookout topics create --id <id> --name <name> --kind <kind> [--detail <text>] [--muted] [--critical] [--unsubscribed]` (alias `upsert`)
- `lookout topics delete <id>` (aliases `remove`, `rm`; also accepts `--id <id>`; refuses built-in topics)

### `lookout list`
```bash
lookout list [--topic <id>] [--kind <kind>] [--unseen] [--needs-you] [--search <query>] [--limit <1..200>]
```
- `-q` / `--q` is an alias for `--search` (SQLite FTS5 search).

### `lookout get <uuid>`
Fetches full detail (plain, technical, links, feedback) for a single update.

### `lookout seen <uuid...>` / `lookout unseen <uuid...>`
Marks one or more updates seen or unseen in a single command.

### `lookout digest`
Fetches the latest Apple Intelligence digest plus unseen and needs-you counts.

### `lookout catchup [--push] [--email]`
Triggers an immediate Mac catch-up push notification (`--push`, default when neither flag is given) and/or catch-up email (`--email`, requires Resend or webhook configured in Mac Settings).
