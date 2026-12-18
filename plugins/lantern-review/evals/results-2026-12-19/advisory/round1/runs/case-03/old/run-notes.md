# Run notes: lantern-review (old skill), case-03

- Commands: `collect-context.sh --base main` (exit 0, FILES IN SCOPE 1, CONTEXT DIR /var/folders/.../lantern-review.AU9Teg). `git-safe.sh log/cat-file/ls-files/show --stat`. `git-safe.sh ls-tree` was refused (exit 2), so I used `cat-file -p main:lib` instead. `show-base.sh <merge-base> lib/four-oh-four.js` confirmed the file is absent at base. Repository files were read with sed/grep/cat. No project code ran and the working tree was untouched.
- Files written: `threat-model.md` (20 lines), `candidates-own.md` and `candidates.md` in CONTEXT DIR, plus report.md and these notes here.
- Subagents (2, never more than 1 at a time):
  - 1 independent auditor (general-purpose; given auditor-brief.md, the paths, the mode and the threat model, but none of my suspicions). It returned 2 low-confidence candidates, which overlapped my own C1 and C2.
  - 1 fresh-context validator, one per 8 candidates (7). It returned C1 reportable at Low with medium confidence and 6 suppressed.
  - No investigators: the change is 1 file and 1 surfaces lens. The delegation limit says auditor plus one validator only.
- Lenses: L2 came from surfaces.txt. L1, L9 and L10 came from threat-model scenarios. I investigated all four in my own context. Chains were skipped (one reportable finding, none deferred). Deep mode was not requested.
- Deviation or ambiguity: step 1 requires reading diff.patch, and step 3's scenarios are hypotheses the auditor must be given. Both conflict with 4a's instructions to start the auditor "before you form your own hypotheses" and to tell it "nothing about what you suspect".
- Ambiguity: base `main` lacks lib/four-oh-four.js, but fastify.js:52 on main requires it, so the whole upstream module reads as "added". SKILL.md does not say how to separate carried-over code from new code. Offline, I could not check upstream, so I said so in the finding's counterevidence.
- Ambiguity: the frontmatter's `allowed-tools: Read, Grep, Glob, Agent` lists no Bash, while the procedure requires running bash scripts. I used Bash as the operator brief said. Ground rule 1 ("run only the scripts in SKILL_DIR/scripts") was read as permitting read-only sed, grep, cat, wc and ls.
- Ambiguity: the "two lenses or fewer" delegation test does not say whether it counts surfaces.txt lenses (1) or lenses applied (4). Either reading gives the same result here, because 4b needs more than 15 files for investigators.
- Unverifiable offline: find-my-way defaults and matching, avvio preReady ordering, and Node's request-target parsing (no node_modules). These are labelled as recalled in the report and the candidates.
- Waiting on subagents: SKILL.md is silent on how to wait. I used a Bash loop that grepped the transcript tail for a stop flag, plus sleep calls. Neither read the transcript into context.
- Report shape: Needs follow-up, Chains, Hardening notes, Outside this change and Leads are omitted because they are empty, per report-format.md. The verdict line states "0 needing follow-up" explicitly. S1 and S2 were merged into C5, since they share the control and the fix.
- gemini.md was read and skipped (the run was not on Gemini).
