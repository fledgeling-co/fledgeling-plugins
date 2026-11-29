# Lookout CLI & MCP Use-Case Recipes

Copy-paste patterns covering every real-world Lookout integration. Each recipe shows both
**MCP tool arguments** and the equivalent **`lookout` CLI command**.

---

## 1. AI Coding Agent Handoff / Human Approval Needed

Use when an overnight or background agent finishes a milestone or hits a decision gate that
requires owner review.

**MCP (`lookout_send_update`):**
```json
{
  "title": "PR #142 ready for architecture review",
  "kind": "status",
  "topicID": "projects",
  "severity": "notice",
  "needsYou": true,
  "project": "lookout",
  "plain": [
    "All 69 tests pass across Mac, iPhone Duo, CLI, and Push Relay.",
    "One open question on production relay domain before release."
  ],
  "technical": [
    "Branch: feat/push-relay · commit 8a3f91c",
    "Suites: LookoutTests 36/36, LookoutPhoneTests 11/11, CLI 18/18, Relay 4/4"
  ],
  "links": [
    { "title": "View PR #142", "url": "https://github.com/org/lookout/pull/142", "kind": "repo" }
  ],
  "externalID": "agent:pr-142:review-v1",
  "notify": "force"
}
```

**CLI:**
```bash
lookout status-update \
  --title "PR #142 ready for architecture review" \
  --project lookout \
  --severity notice \
  --needs-you \
  --plain "All 69 tests pass across Mac, iPhone Duo, CLI, and Push Relay." \
  --plain "One open question on production relay domain before release." \
  --technical "Branch: feat/push-relay · commit 8a3f91c" \
  --link "View PR #142|https://github.com/org/lookout/pull/142|repo" \
  --external-id "agent:pr-142:review-v1" \
  --notify force --json
```

---

## 2. CI/CD Deployment Outcome (Live & Failed + Escalation)

Reuse the same `externalID` across deployment phases (`building` → `live` or `failed`). Lookout
deduplicates cleanly and notifies again if severity escalates from `info`/`notice` to `warning`.

**MCP (`lookout_send_deployment`):**
```json
{
  "title": "API deploy failed on production",
  "project": "billing-api",
  "environment": "production",
  "status": "failed",
  "plain": [
    "Health check timed out after database migration step.",
    "Previous revision remains live; rollback not required."
  ],
  "technical": [
    "Deploy ID: dpl_98f2a1 · exit 124 after 60s",
    "Migration 20261129_add_ledger_idx locked table orders"
  ],
  "url": "https://vercel.com/org/billing-api/dpl_98f2a1",
  "externalID": "deploy:billing-api:dpl_98f2a1",
  "notify": "auto"
}
```

**CLI (failed deploy):**
```bash
lookout deploy \
  --title "API deploy failed on production" \
  --project billing-api --env production --failed \
  --plain "Health check timed out after database migration step." \
  --technical "Deploy ID: dpl_98f2a1 · exit 124 after 60s" \
  --link "Inspector|https://vercel.com/org/billing-api/dpl_98f2a1|dashboard" \
  --external-id "deploy:billing-api:dpl_98f2a1"
```

**CLI (successful live deploy):**
```bash
lookout deploy \
  --title "Web app live on production" \
  --project web --env production --live \
  --plain "Release v2.4.0 deployed cleanly." \
  --link "Open site|https://app.example.com|web" \
  --external-id "deploy:web:v2.4.0"
```

---

## 3. Security Alerts (Public CVE vs. Internal Critical Breach)

Use `internal: true` / `--internal` for private operational or secret-leak alerts; escalate to
`notify: "critical"` only for genuine emergencies that must break through Focus/pause.

**MCP (`lookout_send_security_alert`):**
```json
{
  "title": "Exposed signing token detected in CI log",
  "internal": true,
  "severity": "critical",
  "needsYou": true,
  "project": "release-infra",
  "environment": "github-actions",
  "plain": [
    "Secret scanner flagged a bearer token in workflow run #812.",
    "Rotate token immediately and revoke the active key."
  ],
  "technical": [
    "Rule: lookout-bearer-entropy · run_id=99182734",
    "File: build-logs/step-4.txt line 88"
  ],
  "externalID": "sec:internal:run-99182734",
  "notify": "critical"
}
```

**CLI (internal critical alert):**
```bash
lookout security --internal \
  --title "Exposed signing token detected in CI log" \
  --severity critical --needs-you \
  --project release-infra --env github-actions \
  --plain "Secret scanner flagged a bearer token in workflow run #812." \
  --external-id "sec:internal:run-99182734" \
  --notify critical
```

**CLI (public dependency advisory):**
```bash
lookout security \
  --title "High-severity CVE-2026-44102 in openssl" \
  --severity warning --needs-you --project api \
  --plain "Upgrade openssl to 3.4.2 across production images." \
  --link "Advisory|https://github.com/advisories/GHSA-xxxx-xxxx|web" \
  --external-id "cve:2026-44102:api"
```

---

## 4. TestFlight Build or Design Mock Drop with Screenshots

Attach screenshots, PDFs, or preview URLs directly so the owner can inspect and leave feedback
or a voice note right from iPhone Duo.

**MCP (`lookout_send_build`):**
```json
{
  "title": "LookoutPhone build 14 ready on TestFlight",
  "project": "Lookout",
  "testflightURL": "itms-beta://beta.itunes.apple.com/v1/app/6740000001",
  "needsYou": true,
  "plain": [
    "Fixes Tabletop crease clearance and adds APNs push device status.",
    "Ready for physical Duo verification."
  ],
  "attachmentPaths": [
    "/Users/lukerhodes/Dev/lookout/design/icon/icon-256.png"
  ],
  "externalID": "testflight:lookout:build-14"
}
```

**CLI (preview mock + screenshot attachment):**
```bash
lookout build \
  --title "New onboarding flow mock v3" \
  --project Lookout \
  --mock "https://preview.example.com/onboarding-v3" \
  --needs-you \
  --plain "Updated spacing for iPhone Duo open and tabletop poses." \
  --attach ./screenshots/onboarding-v3.png \
  --external-id "mock:onboarding:v3"
```

---

## 5. Reading List / Article Capture

Save research links or posts with reading-time estimates into the `reading` topic (use `silent`
or `auto` depending on whether you want a banner).

**MCP (`lookout_send_article`):**
```json
{
  "title": "SQLite WAL Mode Internals and Write Contention",
  "url": "https://sqlite.org/wal.html",
  "readMinutes": 8,
  "plain": ["Deep dive on WAL checkpointing, reader snapshots, and BEGIN IMMEDIATE."],
  "externalID": "article:sqlite-wal",
  "notify": "silent"
}
```

**CLI:**
```bash
lookout article \
  --title "SQLite WAL Mode Internals and Write Contention" \
  --url "https://sqlite.org/wal.html" \
  --read-minutes 8 \
  --plain "Deep dive on WAL checkpointing, reader snapshots, and BEGIN IMMEDIATE." \
  --external-id "article:sqlite-wal" \
  --notify silent
```

*(Note: when overriding the Lookout API URL for `lookout article`, pass `--server-url http://127.0.0.1:9473` because `--url` is the article URL.)*

---

## 6. Claude Usage Telemetry & Threshold Alerts

Push usage percentages from remote boxes or custom harnesses; Lookout updates the Dashboard
sparklines and triggers deduplicated alerts when crossing configured thresholds (default 50%, 75%, 90%).

**MCP (`lookout_push_usage`):**
```json
{
  "accounts": [
    {
      "id": "claude-build-node",
      "name": "Build Node",
      "plan": "Max",
      "session": 0.92,
      "weekly": 0.61,
      "history": [0.18, 0.25, 0.32, 0.44, 0.56, 0.63, 0.71, 0.78, 0.84, 0.88, 0.90, 0.92]
    }
  ],
  "notify": "auto"
}
```

**CLI:**
```bash
lookout usage \
  --id claude-build-node \
  --name "Build Node" \
  --plan Max \
  --session 92% \
  --weekly 61% \
  --history "0.18,0.25,0.32,0.44,0.56,0.63,0.71,0.78,0.84,0.88,0.90,0.92"
```

---

## 7. Follow-Up Feedback, Voice Notes & Emoji Reactions

Attach follow-up logs, screenshots, or voice notes (with optional pre-computed transcript) to
an existing update UUID, or react to acknowledge it.

**MCP (`lookout_add_feedback`):**
```json
{
  "updateID": "550E8400-E29B-41D4-A716-446655440000",
  "author": "QA Agent",
  "text": "Verified fix on Duo simulator across all 6 poses.",
  "attachmentPaths": ["/tmp/duo-tabletop.png"],
  "notify": "auto"
}
```

**CLI (feedback with voice note + transcript):**
```bash
lookout feedback \
  --update 550E8400-E29B-41D4-A716-446655440000 \
  --author "Release Bot" \
  --text "Attached quick walkthrough note." \
  --attach /tmp/summary.m4a \
  --transcript "Build 14 passed smoke tests and is ready for rollout."
```

**MCP (`lookout_react`) / CLI (`lookout react`):**
```json
{
  "updateID": "550E8400-E29B-41D4-A716-446655440000",
  "emotion": "celebrate",
  "person": "CI Agent",
  "on": true
}
```
```bash
lookout react --update 550E8400-E29B-41D4-A716-446655440000 --emotion celebrate --person "CI Agent"
```

---

## 8. Reading Triage Queue, Marking Seen & Catch-Up Triggers

Before starting a session or at the end of a workday, inspect what still needs attention and
clear resolved items:

1. **Read waiting items:** Read MCP resource `lookout://updates/needs-you` (or call `lookout_list_updates` with `{ "unseen": true, "needsYou": true }`, or CLI `lookout list --unseen --needs-you --json`).
2. **Full-text search:** Call `lookout_list_updates` with `{ "q": "TestFlight migration", "limit": 20 }` or CLI `lookout list --search "TestFlight migration"`.
3. **Read digest:** Read MCP resource `lookout://digest` or call `lookout_get_digest` / `lookout digest`.
4. **Mark handled items seen:** Call `lookout_mark_seen` with `{ "updateIDs": ["<uuid-1>", "<uuid-2>"], "seen": true }` or CLI `lookout seen <uuid-1> <uuid-2>`.
5. **Send an on-demand catch-up:** Call `lookout_trigger_catchup` with `{ "push": true, "email": true }` or CLI `lookout catchup --push --email`.

---

## 9. Custom Topic Lifecycle & Silent Bulk Backfill

Create a dedicated muted or critical custom topic for a specialized pipeline, pipe JSON events
silently over `stdin`, and clean up temporary topics when done:

```bash
# 1. Create a custom topic (muted by default so nightly reports don't buzz)
lookout topics create \
  --id nightly-bench \
  --name "Nightly Benchmarks" \
  --kind build \
  --detail "Automated nightly performance runs" \
  --muted

# 2. Pipe structured JSON silently from another script
cat <<'JSON' | lookout send --stdin-json --notify silent --json
{
  "topicID": "nightly-bench",
  "kind": "build",
  "severity": "info",
  "title": "Nightly bench: p95 latency 18.4ms (-6%)",
  "plain": ["Median and p95 latency improved after WAL index tuning."],
  "technical": ["p50=6.1ms p95=18.4ms p99=27.0ms (n=10000)"],
  "externalID": "bench:2026-11-29"
}
JSON

# 3. Delete custom topic later (built-in topics are protected and cannot be deleted)
lookout topics delete nightly-bench
```

---

## 10. Two-Step Binary Upload & Download

Upload once, reuse the returned `sha256` across multiple updates, or fetch an attachment back
out of Lookout's blob store:

```bash
# Upload and capture SHA-256
META="$(lookout upload ./report.pdf --kind file --json)"
SHA="$(echo "$META" | python3 -c 'import json,sys; print(json.load(sys.stdin)["sha256"])')"

# Download later to another location
lookout download "$SHA" --out /tmp/retrieved-report.pdf
```
