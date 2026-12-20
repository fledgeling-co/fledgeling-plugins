# Run notes: lantern-review (old), repo-history, `repo src`

- Commands: `collect-context.sh --repo src` (exit 0, 6 files, CONTEXT DIR /var/folders/.../lantern-review.2Q3Eba, left in place); `git-safe.sh log --stat`, `ls-files`, `show 42fe1bd 2a2e8be`, `status --porcelain` (clean at the end); `cat`/`sed` on context files, the 6 sources, package.json and references (threat-model, investigator-brief, auditor-brief, lenses L1/L9/L11/L12, framework-defaults Express, validation, severity, chaining, report-format). gemini.md skipped (not a Gemini model).
- Wrote CONTEXT_DIR/threat-model.md (step 3) and CONTEXT_DIR/candidates.md (23 candidates, C1-C23, handed to validators).
- Subagents (6 total, at most 3 at once, all general-purpose): 1 independent auditor started right after step 1 with only brief path, SKILL_DIR, CONTEXT DIR and mode; 2 investigators (packet L1+Express; packet L9/L11/L12+Express); 3 fresh-context validators (C1-C8, C9-C16, C17-C23). All returned every id; no re-ask needed.
- Result: C1 High, C2 Medium reportable; C3, C4, C6, C7, C9, C10 deferred; C19 hardening; 14 suppressed. No deep mode, no opt-in pass.

Deviations and ambiguities:
- Git history in repository mode: I and every discovery agent read the 3 commits for context although no `history` pass was asked for; SKILL.md neither allows nor forbids this. C1's root cause cites commit 42fe1bd.
- Validators deferred C4 (CSRF, on SameSite) and C3 (on readSession) although step 5 says a code flaw whose reach depends on deployment is reportable. I kept their dispositions, since SKILL.md gives the decision to the validator and says nothing about the operator overriding it.
- Waiting on background subagents: the harness runs agents in the background, so I polled each transcript's last-line stop_reason from a shell loop (content not read) instead of ending the turn.
- Repository-mode formats are underspecified: the verdict-line examples are diff-only; Coverage asks for a merge-base, so I gave HEAD; "count by directory" has no layout.
- Deferred items past the 3-item follow-up cap are listed by id with one short clause each, not as bare ids.
- Threat model updates omitted: there is no owners' file and no change. It is unclear whether repository mode should list invariants from my own model that the code contradicts (I1, I3).
- Chain C4→C1 (outsider archives any org's project through a victim) not reported: its only handoff is C4's own unverified SameSite fact, so it added no verified capability. A conditional chain would also be defensible.
- C2 title vs grade: the title states only what the source shows (an unhandled rejection, no response), while Medium rests on a process exit on Node 15 or later, which is named under "Would change the grade". The two rules pull against each other.
