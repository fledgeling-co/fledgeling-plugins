# Run notes: lantern-review (old), recheck-earlier

- Commands run:
  - `bash SKILL_DIR/scripts/collect-context.sh --base main`, which exited 0 with 1 file in scope.
  - `cat` on the CONTEXT DIR files, the 5 repo files, and the earlier report the user named.
  - `git-safe.sh ls-files|grep|log|ls-tree|status`, `show-base.sh 926a2da api/notes.py`, and `ls -la` of the repo, `api/` and its parent.
  - I wrote `threat-model.md` and `candidates.md` into the CONTEXT DIR only. The repo is unchanged (`git-safe.sh status --porcelain` is empty).
- Subagents (3 in total, at most 2 at once):
  - 1 independent auditor (general-purpose; `auditor-brief.md`, SKILL_DIR, CONTEXT DIR, mode only), started right after the collector.
  - 2 validators (general-purpose; `validation.md`): one for C1 and C4–C7, one for C2, C3 and C8–C10.
  - No investigators, because the diff has 1 file and 2 lenses. I ran L1 and L11 myself.
- Ambiguities and deviations:
  - The user's path is an earlier lantern-review report, not a scanner report or advisory. I treated it as leads for step 4c. L6's Leads text is written for package advisories, so I applied it by tracing each lead's code path. Lead 1 became C1 and lead 2 became C2.
  - `ls -la ..` listed sibling directory names outside the repo. Ground rule 1 limits reads to the repo, SKILL_DIR, CONTEXT DIR and files the user names, so this was a minor deviation. I opened no file there except the named report.
  - The skill does not say where a deferred candidate that is also pre-existing goes: Needs follow-up or Outside this change. I put C3, C6 and C8 under Outside this change. C8 sits on an untouched line of the changed file. The change's new invariant depends on C8, so that dependency is also in Threat model updates.
  - Following the rule that ruled-out suspicions are still candidates, I kept the auditor's resolved checks Q10 and Q11 as C9 and C10. Q3 and Q5 merged into C4, and Q7 into C1. Q12 (no reviewer-directed text) is not a candidate. I split auditor finding 1 into C2 (traversal) and C3 (ownership) because their fixes differ.
  - The verdict line follows the template literally ("all 1 reviewed"). The Needs follow-up, Chains, Primitives and Hardening sections are empty and omitted. I read `chaining.md` because there were 3 reportable or deferred candidates, and no chain held.
  - I left the CONTEXT DIR (`/var/folders/.../lantern-review.VEfzUF`) in place, since SKILL.md says nothing about deleting it.
