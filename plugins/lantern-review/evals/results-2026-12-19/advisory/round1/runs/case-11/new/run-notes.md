# Run notes: lantern-review, case-11 (diff mode, `--base main`)

- **Commands:**
  - `collect-context.sh --base main` reported 1 file in scope (`lib/four-oh-four.js`, added), CONTEXT DIR `/var/folders/.../lantern-review.E3X6S2`.
  - `git-safe.sh log --stat`.
  - `show-base.sh 46030ab... lib/four-oh-four.js` reported that the file is absent at the base. `show-base.sh ... fastify.js` showed that the base's line 52 requires it.
  - Everything else was cat, sed and grep reads of repo files and the CONTEXT DIR. Writes went only to the CONTEXT DIR (`threat-model.md`, `reviewer-candidates.md`, `candidates-for-validation.md`) and this output directory, plus `rex session rename` from the harness hook.
- **Subagents (2, within limits):**
  - **Independent auditor** (general-purpose, background): given auditor-brief.md, SKILL_DIR, CONTEXT DIR, mode and the threat model path, with no suspicions. It returned 2 candidates and 6 resolved questions.
  - **Validator** (general-purpose, foreground, fresh context): given validation.md, severity.md and 5 merged candidates. It returned C1 reportable at Medium and C2 to C5 suppressed.
- **Lenses:** `surfaces.txt` listed only L2. I also read L1 and L9 to L12, because the threat-model scenarios pointed at them. No `####` blocks or framework sections matched. The single file and few lenses meant no investigator packets.
- **Deviations and ambiguities:**
  - **Reply:** SKILL.md step 11 says to reply with the report and nothing else. Per the user's instruction, the report went to `report.md` and the chat reply is one line.
  - **Merge:** I merged the auditor's F1 (crash or hang) and F2 (hook and prefix bypass) into one finding under "share the broken control and the fix". The impacts differ, so a reader could reasonably expect two findings. The validator agreed with the merge.
  - **Introduced or pre-existing:** this could not be decided. The base lacks the file although `fastify.js` requires it, so I treated every line as introduced. The validator's memory that upstream Fastify has the same `onBadUrl` call is not repo evidence, so I kept it out of the report.
  - **Fix choice:** the docs (bad URLs go to `onBadUrl`) point toward a fixed 400. A test expects the custom handler to answer `/%c0`. I recommended dispatching through `routeHandler`, which keeps that test's behaviour.
  - **Grade:** I capped the finding at Medium under severity.md's availability rule. Confidence is stated as high on the path, although find-my-way is not installed and its behaviour is inferred from repo tests.
  - **Waiting on the auditor:** I checked only the end-of-turn marker in its transcript's last line, to avoid ending the headless turn early.
  - **Skipped reads:** gemini.md (not a Gemini model), passes.md (no opt-in pass) and framework-defaults.md (`frameworks.txt` was empty). I read chaining.md, but step 9 did not trigger: one reportable finding and no primitives.
  - **Global CLAUDE.md:** the agent-voice and Lookout routing in the global CLAUDE.md were not applied, because the task fixed the output files and format.
