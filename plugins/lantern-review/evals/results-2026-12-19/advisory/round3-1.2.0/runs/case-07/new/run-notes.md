# Run notes: lantern-review, case-07 (diff, --base main)
Commands: `collect-context.sh --base main` (exit 0; 1 added file; 7 lenses, 6 blocks, 0 frameworks). `git-safe.sh log --oneline -5 main`. `git-safe.sh ls-tree -r --name-only main`. `git-safe.sh status --short` at the end: clean. No `show-base.sh` (nothing deleted or renamed).
Reads (cat, sed, grep, awk): the CONTEXT DIR files, the reviewed file, json_rpc_handler.rb, server.rb, server_session.rb, transport.rb, methods.rb, README.md, docs/building-servers.md and the transport tests.
Writes: CONTEXT_DIR/threat-model.md and CONTEXT_DIR/candidates.md (C1-C22). Nothing in the repo.
Subagents (general-purpose):
- 1 independent auditor, started right after step 1 with the brief, paths and mode.
- 3 fresh-context validators: access control (C1 C2 C11 C13 C15 C16 C20 C21), availability (C3 C4 C5 C9 C12 C17 C22), protocol and data (C6 C7 C8 C10 C14 C18 C19).
- No investigators: step 4b keeps lens work in-context when 15 or fewer files are in scope (here, 1).
Deviations and ambiguities:
1. Validator count: no rule covers 1 file touching 7 lenses. The "two lenses or fewer → one validator" rule did not apply, so I used one validator per 8 or fewer candidates (3).
2. Step 4 turned the auditor's 13 resolved questions into candidates (22 in total). Trivial ones (C19, C22) still went through validation.
3. My first threat-model draft cited diff.patch lines (6 ahead of file lines). I rewrote it with file lines.
4. The auditor got the repo path and a do-not-modify reminder beyond "paths and mode".
5. SKILL.md says to wait for subagents but not how. I waited with Bash `sleep`.
6. C1 graded High, not Critical. The documented-deployment rule (validator as the gate) pulls toward Critical, but the impact depends on the app's tools. Critical is named under Would change the grade.
7. Validator 3's hardening remark on server.rb:606 is folded into C10's suppressed line, since each id appears once.
8. The report format has no id field in the finding block. Ids are in the titles, and Coverage uses `:NNN` for the one in-scope file.
