# Run notes: lantern-review (old skill), case-06

Commands, run from the repo through SKILL_DIR scripts:
- `collect-context.sh --base main`: FILES IN SCOPE 1, CONTEXT DIR `/var/folders/.../lantern-review.Qh29Ju`.
- `git-safe.sh status --short` and `log` on main and feature. It refused `branch` and `ls-tree`, so I took the base state from `status.txt` and `diff.patch`.
- Reads used `cat`, `sed`, `grep` and `awk`. I also ran `mkdir` for the output dir, and `sleep` while waiting on subagents. I wrote `threat-model.md`, `candidates-lens.md` and `candidates.md`, all in the CONTEXT DIR.

Subagents (two in total, within limits):
- Auditor (general-purpose, background): given only the brief, SKILL_DIR, CONTEXT DIR, mode and threat-model path.
- One validator (general-purpose, fresh context): given validation.md, severity.md and the 4 merged candidates. It found 2 reportable and 2 suppressed.

Deviations and ambiguities:
1. Step 4a asks for the auditor before I form hypotheses. Steps 1 and 3 require reading the diff and writing the threat model first, so hypotheses already existed. The threat model I passed to the auditor names scenario S2 (data: mediatype), which fits awkwardly with "nothing about what you suspect".
2. `surfaces.txt` listed only L8, a false match with no cryptography in the file. I took L2, L3 and L10 from the threat-model scenarios. With 4 lenses and 1 file, step 4b sends the work to my own context. The delegation limits cover only "≤15 files and ≤2 lenses", so I used the auditor plus one validator.
3. `main` lacks the file entirely, though `lib/loofah.rb:25` requires it, so every line counts as introduced. I reported the upstream-identical `CSS_KEYWORDISH` ReDoS as a finding rather than under "Outside this change".
4. I first leaned Low on the `&sol;` bypass. I took Medium per severity.md, because the browser limits are external facts, not verified limits.
5. The frontmatter `allowed-tools` (Read, Grep, Glob, Agent) omits Bash, which the procedure needs for its scripts. I used Bash as the operator brief allows.
6. I skipped `gemini.md` (not a Gemini model) and `evidence.md` (SKILL.md never says to read it), and ran no deep mode (not requested).
7. Report-format test rule: every listed test fails on the reviewed code, so the passing-guard tests were left out.
