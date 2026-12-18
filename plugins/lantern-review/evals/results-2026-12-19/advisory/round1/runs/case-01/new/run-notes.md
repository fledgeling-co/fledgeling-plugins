# Run notes: lantern-review, case-01

- Commands: `collect-context.sh --base main` (exit 0, 1 file in scope, CONTEXT DIR `/var/folders/.../lantern-review.FA07Xw`). Git reads used `git-safe.sh`: log, ls-files, cat-file and grep at the merge-base. File reads used `cat`, `sed`, `grep`, `nl` and `od` on the context files, `jwt/*.py`, the tests, `CHANGELOG.rst` and `pyproject.toml`. `sleep` was used while waiting on subagents.
- No `show-base.sh` call: there were no deleted or renamed files. Nothing was written to the repository.
- Steps run: 1, 2, 3 (threat model written to CONTEXT_DIR/threat-model.md), 4a, 4b, 5, 10 and 11. Steps 6, 9 and the opt-in passes were skipped: no reportable findings, no primitives, and no `deep`/opt-in arguments.
- Subagents (2 in total, never more than 1 at a time):
  - (1) The independent auditor, briefed with auditor-brief.md, the paths and the mode, and nothing about my suspicions. It returned 1 candidate.
  - (2) One fresh-context validator, given validation.md and 6 candidates (5 mine, 1 from the auditor). It suppressed all 6.
- Ambiguity: the base has no `jwt/utils.py`, yet base code imports it (`jwt/algorithms.py:23`). SKILL.md does not cover an added file that unchanged callers already depend on. I treated every line as new code, so there were no removed lines to quote.
- Ambiguity: the delegation rules overlap. surfaces.txt lists 3 lenses (L8, L10, L12) for 1 file, so the "≤15 files, ≤2 lenses → auditor + one validator" rule does not strictly apply. Step 4b's "≤15 files → investigate in your own context" did apply, and I used one validator because there were fewer than 8 candidates.
- Deviation (auditor): it read installed PyJWT copies outside the repository (`~/.local/share/uv/tools/...`) to compare upstream versions. The brief does not forbid this, but it is not repository evidence. The report relies on none of it, and the validator was told to use repository evidence only.
- Auditor error I corrected: its line numbers were offset by 6, apparently read from diff.patch, and it said the threat model's line numbers had "drifted". `nl` on the file confirmed the threat model's numbers (`is_pem_format` at 123, `is_ssh_key` at 145).
- Not run: the regex behaviour was settled by reasoning only (ground rule 1 forbids running code), so no Python was executed. cryptography's PEM parser is outside the repository; this is recorded as a proof gap in the report.
- Report judgement: I added one "Outside this change" line from the validator's robustness lead (`jwt/api_jwk.py:150-157`). That lead was not validated as a separate candidate.
- Template fit: the verdict template "all N reviewed" reads oddly for one file, so I used "1 reviewed, 0 unfinished".
- SKILL.md does not say to remove the CONTEXT DIR in /var/folders, so it is left in place.
- SKILL.md's frontmatter `allowed-tools` (Read, Grep, Glob, Agent) omits Bash, which the procedure itself requires for its scripts. I used Bash as the operator instruction said to.
