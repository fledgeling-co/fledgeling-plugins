# Run notes: lantern-review (new2) on nest-trpc-defaults, diff mode `--base main`

Commands: `collect-context.sh --base main` (exit 0, 5 files, 88 diff lines, CONTEXT DIR under `$TMPDIR/lantern-review.iVMnMV`); `git-safe.sh` for `ls-files`, `log --stat main..feature`, `show c2b0cb6:apps/api/src/users/users.controller.ts` and one `grep` for global guards, pipes, `@Public` and router mounts; `cat` of every context file and all 15 tracked files; `find` to list the working tree; heredocs writing `threat-model.md`, `reviewer-candidates.md`, `validator-A.md` and `validator-B.md` into the CONTEXT DIR only; `stat` polling of the auditor's output-file size and mtime while waiting.
Subagents (3, all Claude Code `Plan` type): one independent auditor, started right after the collector and before I read anything else; two validators, fresh context, 8 candidates each (A: C1 C2 C3 C8 C9 C11 C12 C14; B: C4 C5 C6 C7 C10 C13 C15 C16). No investigators, because the diff has 5 files (SKILL.md: 15 or fewer uses the auditor only).
Deviations and ambiguities:
1. Subagent type: no Claude Code type exactly matches "reads whole files, runs commands, cannot edit". I used `Plan` (no Edit or Write, has Read and Bash) and passed over `Explore`, whose description says it reads excerpts.
2. The auditor brief allows SKILL_DIR, CONTEXT DIR and mode only. I also gave the repository path; `summary.txt` already carries it.
3. Waiting for the auditor: I polled its output file's size and mtime, without reading the content, rather than ending the turn. SKILL.md does not say how to wait in Claude Code.
4. I treated each of the auditor's 12 resolved questions as a candidate, including "did the diff remove a check" (C9). SKILL.md is unclear whether answered hunk questions count.
5. Merges: auditor F1 (whole table via `{}`), F2 (chosen `userId`) and resolved question R9 became C4, because they share one control and one fix. Auditor F3, F4 and F5 matched my C1, C2 and C3.
6. Validator B marked C7 reportable and noted that it shares C4's fix. SKILL.md merges only at discovery, so I kept C7 as a separate Low finding.
7. C4 is graded Critical at medium confidence. Two steps sit outside the repo: the root-router mount and Prisma's handling of `undefined`. I read "complete path established from source" (severity.md) together with "report, grade what the source establishes, name the dependency" (SKILL.md step 5), and applied the second.
8. C3 has no Holds-if line, because its outside fact (`project.entity.ts`) is already its "Would change the grade" line and would repeat.
9. Validator B suggested a hardening note on `MaxLength` counting variation selectors. I left it out because it rests on recalled validator.js behaviour and C13 already appears once as suppressed.
10. Old-side reads used `git-safe.sh show BASE:PATH` and not `show-base.sh`; nothing was deleted or renamed.
11. SKILL.md step 11 says to reply with the report only. Per your instruction, the report is in `report.md` and my chat reply is one line.
12. Repository gaps: `app.module.ts`, `project.entity.ts`, `context.ts`, `db.ts`, the root tRPC router, `schema.prisma` and the JWT strategy are imported but missing. The report names each one where a finding depends on it.
