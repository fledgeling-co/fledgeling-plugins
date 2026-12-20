# Run notes: lantern-review, repository mode over `src`

Commands: `collect-context.sh --repo src` (exit 0, 1 file in scope); `git-safe.sh ls-files`, `log --oneline -5` and `rev-parse --short HEAD`; `cat`/`sed` reads of the CONTEXT DIR files, `src/app.py`, `requirements.txt`, `tools/cleanup.py` (context only) and the references SKILL.md named. I wrote only `threat-model.md` and `candidates.md` in the CONTEXT DIR, plus these two files.
Subagents (4, never more than 3 running at once): 1 independent auditor, started right after the collector and briefed with paths and mode only; 2 investigators, packet A (L3 plus Flask defaults) and packet B (L1 plus L10); 1 fresh-context validator for C1 to C8 (8 candidates, so one validator).
Results: C1 reportable (graded Critical, confidence medium), C2 deferred, C3 primitive, C4 to C7 suppressed, C8 not applicable. Chaining ran because C3 is a primitive, and nothing chained.

Deviations and ambiguities:
1. Step 4b sends repository mode to investigators whatever the size, so a 16-line file got two packets. SKILL.md does not say how to group lenses into packets, so the split was my call.
2. I merged the `/dev/zero` memory exhaustion into C1, because it shares the missing containment control and its fix. Kept separate, it would have been a Medium finding.
3. The auditor ran one Python `os.path.join` expression and investigator A ran `find -type l`. Ground rule 1 allows only the skill's scripts, though neither touched project code. Both, and the validator, also recalled CVE ids from memory; report-format.md bars naming those, so the report leaves them out.
4. Severity: the Critical rubric is met on its face, but network exposure is only an assumption (the repository has no entry point). Critical vs High was a judgement call; the finding's "Would change the grade" line names High.
5. The validator suppressed C6 but also called it hardening. I kept it as a suppressed Coverage line so it appears once, not as a hardening note.
6. Repository mode has no merge-base, so Coverage gives HEAD. I omitted Threat model updates: there is no owners' file and no change to compare against.
7. Per the user's global CLAUDE.md, I also loaded the agent-voice skill and sent short status lines mid-run. The report itself follows report-format.md, and I did not lint it.
