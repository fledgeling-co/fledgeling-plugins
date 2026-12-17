VERDICT: B
CONFIDENCE: medium

### Changed from round one
Yes — round one made default-on conditional on an out-of-family, second-run confirmation, and the confirmatory eval cleared those bars: the full reader beat C2 summary-only on Gemini-written Q2 by +0.081 and +0.092 across two runs ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:34)), Sonnet pinned-only stayed within noise of the full reader with lookup (−0.011 Q1, −0.020 Q2, intervals spanning zero) ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:39)), and a setsid-detached child survived PreCompact exit ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:53)).

### Why
Sonnet pinned-only still beats C2 with lookup on both question sets, +0.024 [+0.002, +0.049] and +0.037 [+0.006, +0.067] ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:38)), at $0.66–1.02 and 31–40 s versus $1.42–2.31 and 48–88 s for the full Opus tier, with a 4,084–5,847-character block well under the 10,000-character cap ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:44)). Detached, that time hides inside measured 94–624 s compactions and failing open to the C2 summary caps the downside while the renderer, recursion guard and trim are built first ([confirmatory.md](/tmp/decision-panel/braindump-compaction-strategy/confirmatory.md:53)). A forfeits a now-confirmed gain on every autocompaction, C pays roughly double for a non-significant difference, and D re-delays a decision whose stated evidence bar has been met. Per the stated constraint, the recurring spend (~$150–230 per 10 days at list) still goes to the owner before switch-on.

### What would change my mind
If production billing lands near list and the owner declines that spend, or a production-scale pilot shows the Sonnet lookup gain's interval spanning zero or frequent detached-join misses, I would fall back to D.
