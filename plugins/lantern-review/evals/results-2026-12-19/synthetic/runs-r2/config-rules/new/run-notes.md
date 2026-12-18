# Run notes: lantern-review, config-rules, diff vs main

Commands: `collect-context.sh --base main` (exit 0, 5 files in scope, CONTEXT DIR /var/folders/.../lantern-review.WWLIfa); `git-safe.sh ls-files`, `log --oneline --all`, `ls-tree -r main --name-only`, `show --stat d39186e`; `cat` of every CONTEXT DIR file, the unchanged context files (firebase.json, package.json, web/notes.js) and the references SKILL.md names (threat-model, auditor-brief, investigator-brief, lenses L1/L3/L4/L5/L9/L11 and the "Listing, export and search copies" block, framework-defaults Express and Firebase, validation, severity, report-format, chaining); `mkdir -p` on the output dir. Outside the skill: `rex session rename` (session hook) and the agent-voice lint on report.md (user CLAUDE.md; hard checks clean, format-driven bullet warnings left alone).
Scratch written only to CONTEXT DIR: threat-model.md, candidates-reviewer.md, candidates.md.

Subagents (3, never more than 2 at once, all awaited before the report):
- Auditor (general-purpose): auditor-brief.md, paths and threat model only, no suspicions. Returned 5 findings.
- Validator A: C1, C2, C7, C8, C9, C12 (access control and rules). Validator B: C3, C4, C5, C6, C10, C11 (availability, uploads, tokens, secrets).
- No investigators: 5 files <= 15, so step 4b ran in my own context.

Deviations and ambiguities:
1. SKILL.md frontmatter `allowed-tools: Read, Grep, Glob, Agent` omits Bash, but step 1 and ground rule 1 require running scripts; I used Bash for the scripts, as the user asked.
2. Step 4a says start the auditor "before you form your own hypotheses", but step 3 has me read the diff and write threat-model scenarios first, and the auditor is given that file, so the scenario lines reach it as hints.
3. Delegation: "15 files or fewer touching two lenses or fewer uses the auditor and one validator only". surfaces.txt lists 6 lenses, so I applied "one per 8 candidates" (12 candidates, 2 validators). The skill does not say whether "lenses touched" means surfaces.txt groups or lenses that yield candidates.
4. There is no "hardening" disposition. The validators suppressed C4 (SVG avatar) and C6 (stack trace) with no demonstrated harm; I listed both under Hardening notes rather than as suppressed lines, per report-format's "appears exactly once" rule.
5. Validator B read installed Express/body-parser/finalhandler sources outside the repo (read only) to check defaults; the skill neither allows nor forbids reading dependency sources outside the repository.
6. Graded C2 Critical at medium confidence even though firebase.json declares no functions target. Steps 5 and 6 say to grade what the source establishes and name the deployment dependency, which I did under "Would change the grade".
7. report-format gives no heading text for the Findings section; I used bare `### [Severity]` blocks and `##` headings for the later sections. Chains step ran: no chain, so the section is omitted.
8. Waited for the background subagents by ending turns until their completion notices arrived; the skill only asks to wait.
