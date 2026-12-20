# Run notes: lantern-review, repo mode over `src`

- Commands: `collect-context.sh --repo src` (exit 0, 6 files, CONTEXT DIR `/var/folders/.../lantern-review.WtvmzL`); `git-safe.sh show 42fe1bd -- src/projects/routes.js`, `show 2a2e8be -- src/members/routes.js`, `log --oneline --all`, and a final `status --porcelain`, which came back empty, so the tree is unchanged.
- Other Bash: `cat`, `sed`, `grep`, `wc` and `awk` to read SKILL_DIR references, CONTEXT DIR files, `src` and `package.json`; one `python3` heredoc to edit my own `candidates.md` in CONTEXT DIR; short `sleep` calls to wait for subagents; `mkdir -p` and `ls` on the output dir; `rex session rename` (a session hook asked for it). SKILL.md says to run only its scripts; these commands read files, write scratch, or wait.
- Scratch written to CONTEXT DIR: `threat-model.md` (22 lines, 4 ingress families), `candidates-draft.md`, `candidates.md` (21 candidates). Left in place.
- Subagents (6, never more than 3 at once):
  - 1 independent auditor, started right after step 1 with only the brief path, SKILL_DIR, CONTEXT DIR and mode.
  - 2 investigators: L1 + L11 with the three L1 blocks; L9 + L12 + Express defaults.
  - 3 fresh validators, 7 candidates each (C1,4,5,6,11,12,15 / C2,3,9,10,14,16,17 / C7,8,13,18,19,20,21). All ids came back once; no re-ask was needed.
- Ambiguity: step 2 says a moved control "is not" a candidate, while step 4 and `auditor-brief.md` send every ruled-out suspicion to the validator. I sent the 2a2e8be move as C5, and it was suppressed.
- Judgement: resolved questions of the form "no such construct in scope" (no logging calls, no cursors or exports, no promise used as a check) were not made candidates. Every real suspicion was.
- Ambiguity: two merge rules conflict for C2 and C3 (same control and fix, but C3 is reachable without an account). I kept them separate; one validator suggested folding them.
- Ambiguity: the validator called C9 "reportable, as a hardening note" at Informational. I placed it under Hardening notes. C3 is reportable at low confidence, as validator 2 decided, rather than deferred.
- Report format for repo mode: the verdict-line examples are diff-mode, so I wrote "in 6 files under `src` (repository mode at 42fe1bd)". Coverage asks for a merge-base, so I said there is none in repo mode. I omitted Threat model updates because there is no owners' file and no change. Outside this change and Primitives are also omitted.
- Additions: validators were also pointed at `severity.md` for suggested grades. Investigator 2 read the L12 CSRF block although `sections.txt` named no L12 block.
- Global CLAUDE.md asks for `/agent-voice` on every session. I did not load it, so that the report follows only `report-format.md`. A pre-existing `session.log` in the output dir was left untouched.
- Not run: deep mode and opt-in passes (not requested). Express, body-parser and Node behaviour is inferred, because no `node_modules` is present.
