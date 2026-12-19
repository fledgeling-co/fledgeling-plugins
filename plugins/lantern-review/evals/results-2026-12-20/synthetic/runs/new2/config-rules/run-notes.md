# Run notes: lantern-review (new2), synth/config-rules, diff mode against main

- Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main`, which exited 0 with 5 files in scope. `bash SKILL_DIR/scripts/git-safe.sh ls-files` and `git-safe.sh show --stat main`. `cat`/`cat -n` on the context files and repo files. `sed -n` line ranges from lenses.md (L1, L3, L4, L5, L9, L11) and framework-defaults.md (Express, Firebase). Heredoc writes of `threat-model.md` and `candidates-v1..3.md` into the CONTEXT DIR. `mkdir -p` on the output dir.
- Commands outside SKILL.md's list: `rex session rename` (a harness instruction), plus `sleep 120` and `ls` on the harness task directory while waiting for the background auditor. Neither touches the repo.
- Subagents:
  - 1 independent auditor, started in the background right after the collector, given only the brief path, SKILL_DIR, CONTEXT DIR and mode.
  - 3 validators, run in parallel with fresh context, deciding C1–C7, C8–C14 and C15–C20 (20 candidates at one validator per 8 hits the cap of 3).
  - No investigators, because 5 files is at most 15.
- Results: all 20 ids came back. C1, C2, C3 and C5 were reportable; the other 16 were suppressed. There were no primitives, no deferred candidates and no chains (C2 alone already yields every note).
- Deviation: SKILL.md wants a subagent type that "reads whole files and runs commands but cannot edit". Claude Code's Explore reads excerpts and "doesn't review or audit", so I used the Plan type, which has no Edit or Write tools but does have Bash. Read-only behaviour therefore rested on the brief, not the tool list.
- Deviation: I read auditor-brief.md myself after starting the auditor, because investigator-brief.md points to its "Diff mode: question each hunk" section. Its content did not reach the auditor's prompt.
- Deviation: the validators gave C4 and C18 a disposition of "suppressed", but the report lists them under Hardening notes, because report-format.md treats a hardening note as a suppressed candidate with no demonstrated harm. C7 stayed under Coverage, since it was suppressed on "already can" grounds instead.
- Ambiguity: severity.md puts an "ordinary external user" under Critical and a "customer" under High. I graded C2 Critical, because any signed-in user gets the full admin export. I graded C1 High, because the attacker also needs the victim's uid.
- Ambiguity: the validators' Return format carries no severity, so I did the grading myself in step 6. "One fix" for C2 made me leave hardening of the admin gate (`Object.hasOwn`) out of the Fix line.
- Ambiguity: the repo has no functions deploy config (firebase.json has no `functions` key, there is no functions/package.json, and firebase-admin is not in package.json). I reported this as a "Would change the grade" item, not as unreachable code.
- The 🫥 reply marker and the user CLAUDE.md voice routing were not applied to report.md, because the skill fixes its format.
