# Run notes: lantern-review (old skill), case-01

Commands: `mkdir -p OUTPUT`; from the repo, `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, 1 file in scope, L8 + L10); `cat` of the context files; `git-safe.sh log`, `ls-files` and `cat-file -t main:jwt/utils.py` (main has no such file); read-only `sed`/`grep`/`cat` over `jwt/utils.py`, `jwt/algorithms.py`, `jwt/api_jws.py`, `CHANGELOG.rst`, `tests/test_advisory.py` and `pyproject.toml`; wrote `threat-model.md` and `candidates.md` in CONTEXT DIR only; `sleep` while the subagents ran.
Subagents (2, within the limit for a diff of 15 or fewer files touching 2 or fewer lenses): one independent auditor (general-purpose; given auditor-brief.md, the paths, the mode and the threat model, nothing it should suspect), which returned 2 low/informational candidates; one fresh-context validator (validation.md), which suppressed all 7 merged candidates.
Deviations and ambiguities:
- The auditor's first prompt allowed standard-library Python one-liners, against ground rule 1. I retracted that by message before it reported, and it confirmed it ran no interpreter.
- Step 1 makes me read `diff.patch` before step 4a, which asks for the auditor to start "before you form your own hypotheses". Some hypotheses were inevitable. I kept them out of the auditor's brief.
- I read files with shell `cat`/`sed`/`grep`, not the Read/Grep tools in `allowed-tools`. It was read-only either way.
- `show-base.sh` was unused: there are no deletions or renames, and main has no old `jwt/utils.py`. So the rewritten `is_pem_format` could not be compared with a prior version from inside the repo; the whole file was treated as new code.
- My first candidate notes used `diff.patch` line numbers, which are off by 6. I corrected them before validation, and the validator re-checked every cited line.
- auditor-brief.md names `summary.txt`. The collector's printed file list omits it, but the file exists.
- Step 9 asks for a coverage table with FILES IN SCOPE rows, while report-format.md asks for counts. I gave both: a count line and a 1-row table.
- Verdict template: for a single file I wrote "1 reviewed, 0 unfinished" instead of "all 1 reviewed".
- With no reportable or deferred findings, severity grading (step 6) and chaining (step 7) had nothing to act on. `chaining.md` was not read; `severity.md` was. `gemini.md` was skipped because this is not a Gemini model.
