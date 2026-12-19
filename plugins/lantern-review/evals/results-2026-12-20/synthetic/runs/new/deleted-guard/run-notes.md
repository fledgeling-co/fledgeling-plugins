# Run notes: lantern-review, deleted-guard, diff mode against main

- Commands: `collect-context.sh --base main` (exit 0, 1 file, CONTEXT DIR `/var/folders/.../lantern-review.7sDjeO`); `git-safe.sh ls-files`; `git-safe.sh log main..feature`; `show-base.sh 0bd1768… src/routes/invoices.js`; `cat`/`sed`/`grep` over the 5 tracked files, the context files and the references (SKILL.md, threat-model, lenses L1/L9/L11 and the 2 matched blocks, investigator-brief, the auditor-brief diff-mode section, framework-defaults Express, validation, severity, report-format, chaining); heredocs writing `threat-model.md` and `candidates.md` into the CONTEXT DIR; `sleep` to wait for background subagents.
- Subagents (3, Claude Code `Plan` type, which can read and run commands but not edit): 1 independent auditor, started right after the collector with only the brief path, SKILL_DIR, CONTEXT DIR, mode and repo path; 2 validators with fresh context (C1–C8 and C9–C15, one per 8 candidates). No investigators. Every id came back with exactly one disposition.
- Deviation: the auditor brief also carried the repository path, beyond SKILL.md's "nothing else" list.
- Deviation: validators got the candidates as a file in the CONTEXT DIR plus the threat model path; SKILL.md does not specify the handoff format.
- Deviation: I read the repo files with `cat` through Bash rather than the Read tool. They were read in full either way.
- Ambiguity: SKILL.md names Grok's `explore` as the read-only subagent type. Claude Code's `Explore` reads excerpts, not whole files, so I used `Plan`.
- Ambiguity: step 4b allows investigators only with 3+ lenses and more than 15 files. "Delegation limits" covers ≤15 files with ≤2 lenses. This run had 1 file and 3 lenses (L1, L9, L11), so I followed 4b and investigated in my own context.
- Ambiguity: "a suspicion ruled out is still a candidate". I turned every one of the auditor's resolved questions into a candidate (C5–C11, C13–C15). The exception was the check for reviewer-addressed text, which went to the process notes. This filled the 8-line suppressed cap.
- Ambiguity: C3 adds new triggers to a crash defect that already exists on base (`auth.js:12`). I kept it as a finding with the base instance merged in and graded it Low for the small harm it adds. SKILL.md does not say how to grade a new instance of a defect the base already allows.
- Ambiguity: C4 is deferred and sits in code the change does not touch. I placed it under "Outside this change" rather than "Needs follow-up".
- Ambiguity: report-format.md says ids carry into the report but not where they go in a finding block. I added an `Id` field to the class line.
- Chains: I ran the check. C2→C12 has a handoff (the drawer) outside the repository and cannot be verified, so I reported no chain section.
- No opt-in passes or deep mode (none requested). I did not read gemini.md, passes.md or evidence.md. hotspots.md had no hits, so I skipped it.
- The repository was not modified. The CONTEXT DIR is left in place, since SKILL.md gives no cleanup step.
