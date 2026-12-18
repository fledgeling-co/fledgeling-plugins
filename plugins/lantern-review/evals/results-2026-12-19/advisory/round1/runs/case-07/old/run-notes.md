# Run notes: lantern-review (old skill), case-07

- **Collector**: from the repository I ran `bash SKILL_DIR/scripts/collect-context.sh --base main`. It reported 1 file in scope (added), 1139 diff lines and 1 SECURITY.md, with CONTEXT DIR `/var/folders/b3/hwz3nk4d1kz8x6mzk7qrbpsc0000gn/T/lantern-review.He54p7` (the mktemp default; I did not pass `--out`).
- **Git reads**: `git-safe.sh log`, `ls-files` and `show --stat`. I did not need `show-base.sh`, because nothing was deleted or renamed.
- **Other commands**: `cat`, `sed -n`, `grep`, `wc` and `ls` to read repository and context files; `mkdir -p` for the output directory; `sleep` to wait for the subagents. I ran no project code.
- **Scratch files in CONTEXT DIR**: `threat-model.md` (step 3), `lens-candidates.md` (step 4b) and `candidates.md` (the 8 merged candidates handed to the validator).
- **Subagent 1, independent auditor (4a)**: general-purpose, briefed with `auditor-brief.md`, both paths, the mode and the threat-model path, and nothing I suspected. It returned 6 candidates.
- **Subagent 2, validator (5)**: general-purpose, fresh context, briefed with `validation.md` on all 8 candidates (one validator per 8). It returned 5 reportable and 3 suppressed, and I adopted every disposition.
- **No investigator subagents (4b)**: the scope was 1 file, under the 15-file threshold, so I worked lenses L1, L3, L7, L9 and L11 (from surfaces.txt) plus L10 (from threat-model scenario S4) in my own context.
- **Ambiguity, step 1 vs 4a**: step 1 requires reading `diff.patch` before the auditor starts, and 4a asks for the auditor "before you form your own hypotheses". Reading 1133 lines formed some hypotheses. The brief carried none, but threat-model scenario S1, which `threat-model.md` requires, points at the same area as the top finding.
- **Ambiguity, small-diff rule**: the rule counts lenses. surfaces.txt flags 5 lenses for this one file, so the rule technically did not apply. The resulting subagent set (auditor plus 1 validator) was the same anyway.
- **Ambiguity, tool list**: the frontmatter's `allowed-tools` (Read, Grep, Glob, Agent) omits Bash and Write. The procedure still requires running scripts and writing `threat-model.md`, so I used both as the operator brief allowed.
- **Grading judgement**: C1 is High rather than Critical, because the extra capability exists only where deployers rely on `session_request_validator`. C3, C5 and C6 are capped at Medium by the availability rule in `severity.md`.
- **Fix outside the diff**: the Low finding (C8) has its root cause in unchanged `server.rb`. I reported it as exposed by the change (step 2), but its one fix sits outside the diff.
- **Report edits**:
  - I dropped a hardening note that restated suppressed C2, so that every candidate appears exactly once.
  - The verdict line states "0 needing follow-up" explicitly; the template shows no zero case.
  - "Outside this change" holds one pre-existing item from my own reading, which was not a candidate.
- **References**: I read each reference at its step: threat-model, auditor-brief, lenses (6 sections), investigator-brief, validation, severity, chaining and report-format. Nothing chained, so the Chains section is omitted. Deep mode was not requested. `gemini.md` was skipped because this is not a Gemini model.
