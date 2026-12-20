# Run notes: lantern-review, env-switches, diff mode against main

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, 5 files, CONTEXT DIR /var/folders/b3/.../lantern-review.JVeLgn); `cat`/`sed`/`grep` over the collector files, diff.patch, the 5 changed files, 5 unchanged context files (lib/env.ts, lib/db.ts, deploy/production.env, app/api/health/route.ts, package.json) and the references; `git-safe.sh ls-files`, `git-safe.sh log --oneline --stat main..feature`, `git-safe.sh diff --stat main feature -- deploy package.json`; `show-base.sh <merge-base> lib/session.ts`; `sleep` while waiting for the validators; agent-voice lint on report.md (`--format review`, hard checks clean).
Subagents (3, at most 2 running at once):
- Independent auditor (general-purpose). I started it right after the collector, giving it only the auditor-brief path, SKILL_DIR, CONTEXT DIR and the mode. It returned F1 to F5, which became C1, C4, C2, C5 and C14.
- Validator 1 (fresh context) decided C1, C4, C5, C6, C10 and C11.
- Validator 2 (fresh context) decided C2, C3, C7, C8, C9 and C12.
- No investigators ran: 5 files is 15 or fewer.
Deviations and ambiguities:
1. C13 and C14 are pre-existing. They went straight to "Outside this change" without a validator. Step 5 says every candidate gets a disposition, but step 2 routes pre-existing issues to that section, and none of the five dispositions fits them.
2. Validator 2 returned C3 as "suppressed, send to hardening", and I listed it under Hardening notes. The five dispositions have no informational value, so that mapping is my reading of report-format.md.
3. I graded C2 Medium where validator 2 proposed High. severity.md lists "repeatable disruption of a shared service" under High, and its Medium clause covers High-level impact with a precondition the source cannot confirm. The config-file "one level lower" rule and that Medium clause overlap for unset-secret cases.
4. The auditor named CVE ids for next 15.2.4 from memory. report-format.md says to leave those out, so the C14 line names none.
5. My first threat-model draft was 29 lines, and I trimmed it to 25 plus 2 ingress lines. SKILL.md does not say whether scenario lines count toward the 25.
6. The report redacts the literal invite key (ground rule 4).
7. My global CLAUDE.md had me load agent-voice. Its review register forbids report structure, which conflicts with report-format.md; report-format.md won, and I left the lint's bullet and length advisories as they were.
8. The CONTEXT DIR is still on disk; SKILL.md does not say to remove it. The repository was not modified.
