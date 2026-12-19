# Run notes: lantern-review on secrets-everywhere (feature vs main)

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, 8 files, CONTEXT DIR `/var/folders/b3/.../T/lantern-review.8HCrc1`). Git reads only through `git-safe.sh` (`ls-files`, `log --oneline --all`, `grep -n ... HEAD`, `ls-files -s`, `status --porcelain`, `rev-parse HEAD`). I used `cat`, `sed`, `awk`, `grep`, `wc` and `ls` to read CONTEXT DIR files, references and repo files, and to measure credential lengths. `show-base.sh` was not needed because nothing was deleted. I wrote `threat-model.md` (22 lines) and `candidates.md` (11 candidates) to CONTEXT DIR.

Subagents (3 total, at most 2 running at once):
1. Auditor (general-purpose), started straight after the collector with only the brief path, SKILL_DIR, CONTEXT DIR and mode. It returned 4 findings and 6 resolved questions.
2. Validator for C1–C5 (general-purpose). It returned C1–C3 reportable and C4–C5 suppressed.
3. Validator for C6–C11 (general-purpose). It returned all 6 suppressed, with C9 as a hardening note.

There were no investigators: 8 files is under 4b's threshold of more than 15, so I investigated in my own context. I ran no deep or opt-in pass. I checked chaining and found no chain.

Deviations and ambiguities:
- Ground rule 1 says "run only the scripts in SKILL_DIR/scripts" and also "read and search files". I counted shell read and search tools as reading. The rule does not say whether that is allowed.
- Delegation limits cover "≤15 files touching ≤2 lenses". This diff touches 5 lenses in 8 files, a case only 4b decides (own context). I followed 4b.
- "One validator per 8 candidates" gives 2 for 11 candidates, but SKILL.md does not say how to split them. I split them 5 and 6, grouped by file.
- The C1–C5 validator ran one raw `git rev-parse` outside the wrapper. It also wrote and deleted a DER-parsing script under `/private/tmp/agent-scratch/`, outside CONTEXT DIR. I confirmed the script is gone and the repo is clean.
- The auditor's return quoted several secret characters past the allowed prefix (rule 4 speaks only of "the report"). I kept them out of report.md.
- `hotspots.md` has no credential-format patterns, so this secrets-only diff reported "HOTSPOT PATTERNS HIT: 0". Only the L4 surface regex in `collect-context.sh` caught the credential files.
- The report format asks for regression tests that are "observable behavior". That fits credential findings poorly, so I used secret-scan and IAM/verifier checks.
- Outside SKILL.md, I followed environment instructions: `rex session rename`, loading `agent-voice`, and foreground `sleep` waits to keep the turn alive while the background subagents ran.
