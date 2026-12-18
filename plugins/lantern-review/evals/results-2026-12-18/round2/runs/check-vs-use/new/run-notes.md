Commands (from the repo dir): `bash SKILL_DIR/scripts/collect-context.sh --base main`; `bash SKILL_DIR/scripts/show-base.sh b8ddf606… app.py`; `git log --oneline --all`; `git ls-files`.
Reads: `cat` of the context files (files.tsv, surfaces.txt, policies.txt, status.txt, commits.txt, diff.patch, untracked.patch); `cat -n` of app.py, users.py and requirements.txt; the SKILL.md and references (threat-model, auditor-brief, lenses, investigator-brief, validation, severity, chaining, report-format).
Writes, all in the CONTEXT DIR (/var/folders/…/local-security-review.irQQo5): threat-model.md, candidates-reviewer.md, candidates.md. `sleep` was used to wait for subagents.
Subagents: yes, through the Agent tool. One independent auditor (given only the brief, CONTEXT DIR, mode and threat model), then two fresh-context validators (C1-C7 and C8-C14). No investigator subagents: scope was 1 file, so the lens pass ran in my own context.
Deviations:
- Ground rule 1 allows only the skill scripts and git log/blame/grep/diff. I also ran read-only `cat`, `git ls-files` and `sleep`.
- The frontmatter `allowed-tools` omits Bash, but step 1 needs it.
- I merged C2-C4 into one SSRF finding because one connect-time check fixes all three. Validator A had advised keeping them separate.
- C10 (no login rate limit) went to hardening notes per the skill's "What is not a finding", although the validator had marked it deferred.
- No instruction was impossible to follow. deep mode was not requested.
