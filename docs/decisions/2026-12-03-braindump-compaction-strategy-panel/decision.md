# Decision: braindump compaction strategy

**Question:** How should braindump work with Claude Code's compaction from here: keep 2.7 as shipped, add the compaction-pass reader on every compaction (beside the summary, or through the summariser), or make the reader opt-in pending a confirmatory eval?

## Options
- **A. Keep 2.7 as shipped, no reader.** v4 addendum (Relay) + braindump's archive hook (C2 block). Refresh the installed 2.7.0 snapshot to the fixed block. Measured: 0.714 summary only, 0.823 with archive lookup. Zero added latency or spend.
- **B. Reader on every compaction, block delivered beside the summary.** PreCompact hook runs `compaction-pass/SKILL.md` headless over the rendered window, stashes the block; SessionStart(compact) injects it next to the summary. Measured (D-beside): 0.803 summary+block, 0.859 with lookup; panel 18-2 over C2. Adds 59-84 s and $1.42-2.27 list per compaction.
- **C. Reader on every compaction, block delivered through the summariser.** Same reader; its block goes into the compaction prompt (PreCompact stdout) and the summariser opens the summary with it. Measured (D): 0.803, 0.850 with lookup; panel 15-6 over C2; summariser copied 238/238 block lines verbatim. Same latency and spend as B.
- **D. Ship A now; make the reader opt-in until a confirmatory eval clears it.** Reader off by default (env/setting or manual `/compact` only), then re-run D-beside with an out-of-family probe writer and a second run per arm before defaulting it on.

## Measured arms (7 real auto-compactions, 225 probes, graded blind by gemini-4-carbon + muse-wonder-full)
| Arm | Score | Wrong | Abstain |
|---|---:|---:|---:|
| A built-in | 0.707 | 2.0% | 16.9% |
| B v4 (live) | 0.707 | 2.0% | 13.8% |
| C archive v1 | 0.720 / 0.803 lookup | 1.3% | 13.8% / 9.8% |
| C2 archive shipped | 0.714 / 0.823 lookup | 2.0% / 1.8% | 15.6% / 8.0% |
| D reader through summariser | 0.803 / 0.850 lookup | 2.4% / 2.2% | 8.4% / 6.7% |
| D-beside | 0.803 / 0.859 lookup | 2.7% / 1.8% | 7.6% / 6.0% |
Panel (consistent wins, fable excluded): v4>built-in 14-5; C2>v4 14-2; D>C2 15-6; D-beside>C2 18-2.

## Constraints
- Owner, in conversation: "I use the braindump skill for every autocompaction ... it's an important skill"; and for the reader: "ensure that the skill is only what it needs to be at that compaction point, remove anything unnecessary".
- Owner's global CLAUDE.md: "anything destructive, irreversible, outward-facing or costly gets asked about regardless".
- Claude Code cuts each PreCompact hook's stdout at 10,000 characters (/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/references/input-archive.md:46); one reader block came back at 9,497 chars.
- A PreCompact hook blocks compaction while it runs; the reader needs a renderer at hook time (this eval used resume-session's, a separate plugin; /Volumes/LLMs/Dev/fledgeling-plugins/plugins/create-skill/skills/create-skill/SKILL.md:158 "a plugin is a distribution unit").
- v4 text is owned by Relay/Perch's drift test (/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/references/compact-addendum.md:19).
- Caveats: reader and probe writer both Opus reading the same render; replay context 480-870k vs production ~967k; one run per arm (/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/evals/EVALS.md:58-76, 216-244).

## Files
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/evals/EVALS.md
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/compaction-pass/SKILL.md
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/references/input-archive.md
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/hooks/hooks.json
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/references/compact-addendum.md
/Volumes/LLMs/Dev/fledgeling-plugins/plugins/braindump/evals/results-compaction-1m-2026-12-03.json
