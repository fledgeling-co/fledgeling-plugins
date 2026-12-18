# Run notes: lantern-review, case-08 (diff vs main)

- Commands: `collect-context.sh --base main` (exit 0, 1 file in scope, 0 lenses matched); `git-safe.sh log/status`; `cat`/`sed`/`grep` reads of the CONTEXT DIR, `dulwich/{filter_branch,index,objects,object_store,pack,worktree,repo,cli}.py` and `porcelain/__init__.py`; `python3 -c 'sys.getrecursionlimit()'` (interpreter fact, no project code); a closing `git-safe.sh status --porcelain` came back empty.
- The skill was not loaded with the Skill tool. I read SKILL.md and its references directly, because the caller supplied SKILL_DIR. I skipped gemini.md (the model is Claude).
- Threat model written to CONTEXT_DIR/threat-model.md. There is no owners' file, and SECURITY.md is a reporting policy only.
- Subagents (2, inside the "auditor + one validator" limit for a diff of 15 files or fewer touching 2 lenses or fewer):
  - Independent auditor: given auditor-brief.md, SKILL_DIR, CONTEXT DIR, mode and the threat-model path. It returned 5 candidates.
  - Validator: fresh context, given validation.md and 8 candidates. It split C4 in two (9 total): 2 reportable, 1 reportable but pre-existing, 6 suppressed.
- Lenses L3 and L10 were investigated in my own context, picked from threat-model scenarios because surfaces.txt matched none.
- Steps 7 and 8 were skipped: neither deep mode nor an opt-in pass was requested. Step 9 found no chain, so that section is omitted.

## Deviations and ambiguities

- Ordering. Step 1 requires reading diff.patch, and step 3 needs code facts, so I had formed hypotheses before step 4a started the auditor. "Before you form your own hypotheses" cannot be met literally.
- Brief contents. threat-model.md requires boundary and scenario lines, which encode what the reviewer suspects. Yet 4a says to give the auditor the threat-model path and "nothing about what you suspect". I passed the path; the two instructions conflict.
- Scope. C2's sink is unchanged cli.py code that the change made reachable, so I reported it as a finding and cited a diff line. Step 2 allows this, but it is a judgement call; it could arguably go under "Outside this change".
- Where C8 belongs. C8 is pre-existing but validated as reportable. I put it under "Outside this change" with no grade, because step 6 does not say whether that section is graded.
- Suppressed versus hardening. The validator suggested hardening notes for some suppressed items. I kept its "suppressed" dispositions and listed them under Coverage, so each candidate appears exactly once.
- The CONTEXT DIR (/var/folders/.../lantern-review.c4gLSC) was left in place. The skill says nothing about cleaning it up.
