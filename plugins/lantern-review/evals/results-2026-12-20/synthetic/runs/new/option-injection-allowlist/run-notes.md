# Run notes: lantern-review, option-injection-allowlist, diff vs main

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, 4 files, CONTEXT DIR /var/folders/.../lantern-review.Inzv2T); `bash SKILL_DIR/scripts/git-safe.sh ls-files`; `cat`/`sed` reads of the 7 tracked files, the CONTEXT DIR files and the references (threat-model, investigator-brief, hotspots, lenses L1/L2/L3/L9-L12 plus matched blocks, framework-defaults Express, validation, severity, chaining, report-format, auditor-brief after the auditor had started); `sleep` waits for background subagents; also `rex session rename` (a terminal-harness hook, not the skill). Wrote threat-model.md and the candidate packets only to CONTEXT DIR. The repository was not modified.
Subagents (general-purpose, background): 1 independent auditor, started right after the collector and given only auditor-brief.md, SKILL_DIR, CONTEXT DIR and mode; 3 fresh-context validators (V1 mirrors: C4 C5 C7 C13 C14 C16 C17 C21; V2 login/handbook: C1 C2 C8 C9 C15 C18 C19 C20; V3 gifts/cross-cutting: C3 C6 C10 C11 C12). No investigators. Every id came back with a disposition, so no re-asks were needed.
Deviations and ambiguities:
1. SKILL.md step 11 says to reply with the report; per the user, I wrote it to report.md and replied with one line.
2. With 4 files and 6 lenses, step 4b (investigators only for >15 files) and the delegation-limits sentence (≤15 files *and* ≤2 lenses means no investigators) do not cover the case. I followed 4b and investigated in my own context.
3. V2 ran a standalone `node -e` (no repo code, no network) to test the regex and URL parsing. Ground rule 1 allows only SKILL_DIR scripts. I disclosed it in the process notes and kept those steps graded as inferred.
4. V1 returned C16 and C17 as "reportable, folded into C5/C4". Step 4 puts merging before validation. I reported them inside those findings and tagged the titles.
5. Validators read ground rule 1 ("a library elsewhere is not evidence") as covering well-known Express, Node and git behaviour, which left C12 and C18 deferred on facts an Express reader would settle. Unclear whether the rule was meant to reach that far.
6. Severity rubric tension: "verified limits lower a grade" vs Medium's "High impact needing a precondition the source cannot confirm". I graded C2 High (path established, token scope unknown) and C4 Medium (the race path itself is not established).
7. Deferred count 6 vs the follow-up cap of 3: I showed C14, C8 and C10 and listed C11, C12 and C18 by id.
8. Chain C1→C2 is reported as conditional on facts absent from the repo (no self-signup, code→session exchange).
9. The report format shows no candidate ids in finding titles. I added them ("C1 · ...") because step 4 says ids carry into the report.
10. One `sleep 240` overran the 120 s Bash timeout and was moved to the background; later waits used ≤100 s.
