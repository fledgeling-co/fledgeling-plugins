# Run notes: lantern-review (old skill), case-12

- Commands: `collect-context.sh --base main` (exit 0, 1 file in scope); `git-safe.sh log --oneline --all [--stat]`; `git-safe.sh status --short` at the end (clean). Repo and context files were read with cat/sed/grep through Bash. `ls` of the local pem crate source in `~/.cargo/registry`, and `sleep` loops to wait on the subagents. Before the skill began, `rex session rename` ran at the harness's request.
- Subagents (2, within the "≤15 files, ≤2 lenses → auditor + one validator" limit): (1) an independent auditor given auditor-brief.md, the SKILL/CONTEXT paths, the mode and the threat model; (2) one fresh-context validator given validation.md and the 7 merged candidates. Lenses L8 and L10 were investigated in my own context (1 file, 2 lenses).
- Result: 1 Medium (PEM-framing bypass of the HMAC algorithm-confusion guard); 6 candidates suppressed. Chaining was skipped because there was only one reportable finding and none deferred.
- Deviation: the frontmatter `allowed-tools` lists Read/Grep/Glob/Agent, but the procedure requires Bash for the scripts. I also used Bash for read-only cat/sed/grep.
- Deviation: `git-safe.sh ls-tree` was refused (not on the allowlist); I used `log --stat` instead.
- Deviation: files outside the repo were read, read-only (pem crate source; the auditor and validator also read installed cryptography 43/45/51 packages), to establish the loader grammar. SKILL.md says "read and search files" without limiting it to the repo.
- Deviation: an exploratory `find /` for the pem crate ran past its 60 s timeout and was killed with pkill. It was read-only.
- Ambiguity: step 3 requires threat-model scenarios (hypotheses), and the auditor is given the threat model, yet the auditor must get "nothing about what you suspect". The scenarios S1–S4 did reach the auditor.
- Ambiguity: diff mode counts the whole re-added file as "introduced". The validator found it byte-identical to upstream PyJWT 2.10.1 `jwt/utils.py`, so I reported the gap as a finding and noted the upstream origin.
- Ambiguity: the validator brief does not say whether proposers' severity guesses should be passed on. I included them, which may have anchored the validator.
- Ambiguity: the verdict-line template reads awkwardly for one file ("all 1 reviewed"). I kept it as written.
- Ambiguity: report-format.md gives no section heading names. I used `## Findings` and `## Coverage`.
- CWE-347 and the fix wording are my own choices; the skill names no CWE for algorithm confusion.
