# Run notes: lantern-review (old) on synth/env-switches, diff vs main

- Commands: `collect-context.sh --base main` (5 files, CONTEXT DIR `$TMPDIR/lantern-review.gEYRFI`); `git-safe.sh ls-files`, `grep -n` (env vars, callers), `log --all --oneline`, `show --stat HEAD`; `cat`/`sed` over the 10 tracked files, the CONTEXT DIR files and the references; wrote `threat-model.md` and two candidate packets in the CONTEXT DIR; `sleep` loops in Bash while background subagents ran; `agent_voice_lint.py --format review` on the report.
- Subagents (3, at most 2 running at once): 1 independent auditor (started right after the collector, before I read anything, brief = auditor-brief.md + paths + mode); 2 validators with fresh context, one per 8 candidates (C1-C8 invite/session, C9-C15 cron/secrets/JWT). No investigators.
- Ambiguity: the delegation limits only say what a diff of <=15 files touching <=2 lenses uses; this one had 5 files and 6 lenses (L1, L4, L5, L8, L9, L12). I followed step 4b's "otherwise investigate in your own context", so no investigator subagents.
- Ambiguity: step 10 asks for a table of exactly FILES IN SCOPE rows while report-format's Coverage asks for counts; the report gives both.
- Ambiguity: severity.md puts "High-level impact behind a precondition the source cannot confirm" at Medium. I graded C1 High, because `deploy/production.env:5` shows the production value, and C2 High, because nothing forces the key to be provisioned. C9 stays Medium, because an unset CRON_SECRET also breaks the real cron.
- Interpretation: I used "Holds if" for deployment env-var facts; the format names dependencies, runtimes and services.
- Interpretation: validators suppressed C6, C10 and C13 with hardening advice, and the report lists them as hardening notes, which step 11 allows. Validator 1 folded C5's authority-at-accept part into C3, and C5 stays a suppressed line.
- Interpretation: C15 is pre-existing, but the validator found no defect, so it went under Coverage as suppressed rather than "Outside this change".
- Not read: evidence.md, passes.md (no opt-in passes), gemini.md (not a Gemini model).
- Outside SKILL.md: I loaded the user's agent-voice skill and linted the report. Hard checks are clean, and I left its advisories (bullets, length) alone because report-format prescribes those fields. I renamed the Rex terminal session.
- Left in place: the collector's CONTEXT DIR in $TMPDIR (SKILL.md doesn't say to delete it) and a pre-existing `session.log` in the output directory. The repository was not modified.
