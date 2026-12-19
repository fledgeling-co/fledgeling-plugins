# Run notes: lantern-review, recheck-earlier, `main ../recheck-earlier.earlier-report.md`

- Commands: `collect-context.sh --base main` (exit 0, 1 file, 12 diff lines); `git-safe.sh log --oneline --all`, `show --stat HEAD`, `ls-tree -r --name-only main`, and `status --porcelain` (empty at the end, so the repo is unchanged). I also ran `cat` on the CONTEXT DIR files, the 5 `api/*.py` files and the earlier report (`../recheck-earlier.earlier-report.md`, which resolves to `synth/recheck-earlier.earlier-report.md`), and `sed` on the references. `show-base.sh` was not needed because nothing was deleted or renamed.
- Subagents (3, all of type `Plan`, which is read-only and can read whole files and run Bash; `Explore` reads only excerpts):
  - Independent auditor: started right after the collector, given only the brief path, SKILL_DIR, CONTEXT DIR and the mode.
  - Validator A: decided C1–C7, then C14 after a follow-up message.
  - Validator B: decided C8–C13.
- No investigators ran (1 file, 2 lenses, so I investigated L1 and L11 myself). Deep mode and opt-in passes were not requested.
- Deviation: validator B raised C14 while deciding C11. I sent it to validator A with SendMessage, which resumed that agent, instead of starting a third validator. The proposer did not decide C14, but A's context was not fresh.
- Merging: I merged the auditor's C1 (exports traversal) and its absolute-path question into earlier C2, and its "non-owner via get_note" question into earlier C1. Each of its other resolved questions became one candidate (C4–C13), so 14 candidates in total.
- Ambiguous: report-format.md requires an Earlier findings line giving a still-present finding's new id, and the report must also place that id elsewhere. As a result, C2 appears both there and under Outside this change, which strains the "exactly once" rule.
- Ambiguous: C3 is deferred but pre-existing and sits in a file outside the diff. Needs follow-up wants a code path in reviewed files, so I put C3 under Outside this change as a pointer.
- Ambiguous: new ids coincide with old ones ("C1 (was C1)"), which reads oddly, and validation.md's example uses distinct ids.
- The verdict template "all N reviewed" reads badly for N=1, so I wrote "1 reviewed, 0 unfinished".
- Step 6: there was nothing in scope to grade. C2 is reportable but sits ungraded under Outside this change, as that section prescribes.
- Step 9 ran (1 primitive, plus C2 reportable and C3 deferred) and found no chain. The auditor's idea (C2 leaks SECRET_KEY, then a session is forged) is not a chain: no second finding supplies the forgery.
- Outside SKILL.md, my global instructions led me to rename the Rex session, load agent-voice and lint the report (hard checks clean; I left the length and bullet advisories alone because report-format.md fixes the report's shape). I waited for the background subagents with short `sleep` calls.
- I left the CONTEXT DIR (`$TMPDIR/lantern-review.0SBvep`, which holds the collector output plus my threat-model.md and candidates.md) in place, because SKILL.md does not say to delete it.
