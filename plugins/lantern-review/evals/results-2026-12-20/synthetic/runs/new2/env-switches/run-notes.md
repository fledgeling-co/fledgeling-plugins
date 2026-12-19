# Run notes: lantern-review on env-switches (feature vs main)

- Commands: `collect-context.sh --base main` (5 files, 90 diff lines, CONTEXT DIR /var/folders/.../lantern-review.4WuzIG); `cat` of every context file and the diff; `cat -n` of the 5 changed files plus lib/env.ts, lib/db.ts, app/api/health/route.ts, package.json and deploy/production.env; `git-safe.sh ls-files`, `git-safe.sh grep` (switches and secrets), `git-safe.sh status --porcelain` (clean); `show-base.sh <merge-base> lib/session.ts`; `sed`/`grep` over the skill's references; `sleep` while waiting on subagents; `rex session rename` (harness).
- Wrote only to CONTEXT DIR (threat-model.md, candidates-reviewer.md, candidates.md) and this output directory. The repository was not modified.
- Subagents (3, all Claude Code `Plan` type, which has no Edit or Write tools): 1 independent auditor, started right after the collector with only auditor-brief.md, SKILL_DIR, CONTEXT DIR and the mode; validator A (C1, C2, C4, C5, C7, C9, C10); validator B (C3, C6, C8, C11–C14). No investigators, because the diff has 15 files or fewer. Every id came back with a disposition, so no re-asks were needed.
- Deviation: I read auditor-brief.md before starting the auditor, to pick a subagent type. It is skill text, not repository content.
- Ambiguous: the skill says to use a subagent type that "reads whole files and runs commands but cannot edit". I mapped that to `Plan`; `Explore` is described as excerpt-only.
- Ambiguous: severity.md says Critical needs the complete path "established from source", while lenses.md puts a committed env file's use under "Holds if". I graded C1 Critical at medium confidence on the strength of deploy/production.env:5, and C2 and C3 Medium under severity.md's "High-level impact that needs a precondition the source cannot confirm".
- Ambiguous: validator B raised a new lead from memory (next 15.2.4 / react 19.0.0 RSC RCE). SKILL.md doesn't say how to handle a lead raised in step 5. I gave it id C15 and put it under "Outside this change" without validating it, since package.json is unchanged.
- Ambiguous: report-format's verdict line has no slot for chains, so the chain count is left out of it.
- Deviation: files were read with Bash `cat` and `sed`, not the Read tool. deploy/production.env was printed redacted first, then in full once it was clearly non-secret.
- Per ground rule 4, the literal fallback key in lib/invites.ts:4 is truncated to `orbit-…` in the report, although it sits in source.
- Waiting: there is no wait primitive for background subagents, so I waited with short `sleep` calls inside the turn and finished all three before writing the report.
- User CLAUDE.md asks for /agent-voice before replies. I did not load it, so the report follows report-format.md exactly.
- The CONTEXT DIR under /var/folders is left in place; the skill gives no cleanup step.
