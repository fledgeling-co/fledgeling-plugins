# Lookout Skill Evidence and Rule Traceability

## Research Scope

No paid Dossier deep-research panel ran for `lookout` 0.1.0 (owner-chosen posture on 2026-11-29: source-grounded traceability plus deterministic self-tests and negative controls). Because this skill wraps a specific local application (`Lookout.app`), its loopback REST server (`127.0.0.1:9473`), its zero-dependency Swift CLI (`lookout`), and its stdio MCP server (`lookout-mcp`), every rule in `SKILL.md` is traced directly to the verified source files and unit/subprocess test suites in the Lookout repository rather than external surveys.

## Rule-to-Source Traceability Matrix

| # | Rule in `SKILL.md` | Grounded Source (Lookout repo) | Verified By |
|---:|---|---|---|
| 1 | Default Local Ingest API bind `127.0.0.1:9473` and 15 routes | `Shared/Model.swift` (`LookoutConstants.localIngestHTTPPort = 9473`), `Lookout/Ingestion/LocalIngestServer.swift` (`route(_:)`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 2 | Token discovery order (`--token`, `$LOOKOUT_TOKEN`, Data Protection Keychain, `.secrets.json`) | `Tools/LookoutCLI/Sources/LookoutClientKit/TokenResolver.swift` (`resolveTokenWithSource`) | `LookoutCLITests` (`LookoutClientKitTests`) |
| 3 | URL discovery order (`--server-url`/`--url`, `$LOOKOUT_URL`, `http://127.0.0.1:9473`) | `Tools/LookoutCLI/Sources/LookoutClientKit/TokenResolver.swift` (`resolveBaseURL`) | `LookoutCLITests` (`LookoutClientKitTests`) |
| 4 | `lookout article` reserves `--url` for article URL; use `--server-url` for API endpoint | `Tools/LookoutCLI/Sources/lookout/LookoutCLI.swift` (`allowURLFlagAsServerURL: mode != .article`) | `LookoutCLITests` (`LookoutCLICommandTests`) |
| 5 | 15 MCP tools and 3 `lookout://` resources | `Tools/LookoutCLI/Sources/lookout-mcp/MCPToolCatalog.swift`, `MCPServerHandler.swift` | `LookoutCLITests` (`LookoutMCPServerTests`, `LookoutSubprocessIntegrationTests`) |
| 6 | MCP stdio framing auto-detects newline JSON and `Content-Length` | `Tools/LookoutCLI/Sources/lookout-mcp/MCPProtocol.swift` (`MCPStreamTransport`) | `LookoutCLITests` (`LookoutMCPServerTests`) |
| 7 | Notification policy matrix (`auto`, `force`, `silent`, `critical`) | `Shared/Notifier.swift` (`evaluatePolicy`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 8 | Duplicate `externalID` stays silent unless severity escalates to `>= warning` | `Shared/Notifier.swift` (`evaluatePolicy`), `LocalIngestServer.swift` (`previousSeverity`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 9 | Routine burst coalescing (3 alerts in 2.0s window); `warning`/`critical`/`needsYou` never coalesced | `Shared/Notifier.swift` (`registerBurstCheck`, `burstWindowSeconds = 2.0`, `burstRoutineLimit = 3`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 10 | 60-second cross-transport Tether/APNs deduplication | `Shared/Notifier.swift` (`duplicateSuppressionWindowSeconds = 60.0`, `claimDeliverySlot`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 11 | 50 MiB blob cap (`52,428,800` bytes) and SHA-256 content addressing | `Lookout/Ingestion/LocalIngestServer.swift` (`maxBlobBodyBytes`), `Tools/LookoutCLI/Sources/LookoutClientKit/LookoutModels.swift` | `LookoutTests` & `LookoutCLITests` |
| 12 | Automatic Mac voice transcription unless `transcript` is explicitly provided | `Lookout/Ingestion/LocalIngestServer.swift` (`handlePostFeedback`, `onFeedbackAudioAdded`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 13 | 9 protected built-in topics refuse deletion with HTTP 400 | `Shared/Model.swift` (`DefaultTopics.builtInIDs`), `LocalIngestServer.swift` (`handleDeleteTopic`) | `LookoutTests` (`NotificationAndIngestTests`) |
| 14 | Deterministic CLI exit codes (`0`, `2`, `3`, `4`, `5`) | `Tools/LookoutCLI/Sources/LookoutClientKit/LookoutErrors.swift` (`LookoutExitCode`) | `LookoutCLITests` (`LookoutCLICommandTests`) |
| 15 | Never print/commit Bearer tokens; Keychain fallback uses `0600` inside `0700` dir | `Shared/Persistence/KeychainStore.swift` | `LookoutTests` (`KeychainAndAttachmentTests`), `scripts/test_lookout_skill.py` |
| 16 | Verify delivery receipts (`ok`, `id`, `seq`, `notified`) before reporting done | `LocalIngestServer.swift` (`handlePostEvent`), `LookoutCLI.swift` (`runSend`) | `scripts/test_lookout_skill.py` |
| 17 | Route progress pages to `changelog:changelog` and portfolio manifest to `armada-sync:armada-sync` | House convention across `fledgeling-plugins` (non-duplication boundary) | `scripts/check_skill_references.py` |

## Held Loosely / Open Empirical Questions

- Whether agents without this skill reliably infer the `lookout article --url` vs. `--server-url` distinction, avoid misusing `notify: "critical"` on routine updates, and avoid attempting `DELETE` on built-in topics has not yet been measured in a live with-skill vs. no-skill agent comparison. `evals/evals.json` holds six prompts structured to measure those exact failure modes when a comparison runs.
