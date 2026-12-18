# Run notes: lantern-review, case-08 (diff, base main)

- Commands: `collect-context.sh --base main` (from the repo; exit 0, 1 file, CONTEXT DIR `/var/folders/.../lantern-review.yPLuVH`). `git-safe.sh log` and `git-safe.sh ls-tree <merge-base> dulwich/` (the module is absent at base). Read-only `cat`/`grep`/`sed`/`awk` over the context files, `dulwich/{filter_branch,cli,index,objects,refs,file,repo}.py`, `dulwich/porcelain/__init__.py` and `tests/`.
- Writes: only `threat-model.md`, `candidates-reviewer.md` and `candidates.md` in the CONTEXT DIR, plus the two output files. The repository was not modified.
- References read: threat-model, auditor-brief, lenses (L3, L8, L10 text), investigator-brief, validation, severity, report-format, chaining. Skipped as not called for: gemini.md (not Gemini), evidence, passes, framework-defaults (none found).
- Subagents (all general-purpose, run in the background, waited for):
  1. The independent auditor (step 4a): 10 candidates.
  2. Validator A: C1-C6.
  3. Validator B: C7-C12.
  - No investigators: one file in scope, below 4b's packet threshold.
- Deviation: SKILL.md's frontmatter allows Read/Grep/Glob/Agent, but I read files through Bash (cat/grep/sed), as the operator task asked me to use Bash.
- Deviation: step 4a starts the auditor before the reviewer forms hypotheses. Steps 1 and 3 had already made me read the diff and write scenario lines, and the threat model handed to the auditor carries those scenarios, so the auditor was not blind to them.
- Ambiguous: surfaces.txt and sections.txt matched 0 lenses. I chose lenses from the threat-model scenarios (L3, L8, L10), and added L11 for scrub integrity because of validation.md's purge rule.
- Ambiguous: the delegation rule allows only one validator for "15 files or fewer touching two lenses or fewer", and lens count is unclear when surfaces.txt is empty. I counted 4 lenses and used one validator per 8 candidates (2 for 12).
- Gap: validator B raised 2 new leads (commit-filter gating, the broad KeyError handler). SKILL.md does not say who validates leads found during step 5. I decided them myself, since I did not propose them, rather than starting a third validator.
- Ambiguous: step 2's "existing weakness the change makes reachable from a new entry point". The CLI entry point is old but was dead at base (ImportError). I treated cli.py weaknesses reached through the new module (tree-filter traversal, ignored --env-filter) as in-change.
- Judgement: severity.md grades by attacker access, but four findings are no-attacker purge failures, reportable under validation.md's operator-purge rule. I graded them by the concrete damage: --tag-name-filter cat is Medium, the rest are Low.
- Report-format friction: the ignored --env-filter has no flawed line in the in-scope file, so its title cites `filter_branch.py:378`, where the no-op maps each commit to itself.
- The single "Outside this change" line rests on the auditor's unverified case-insensitive variant, and is labelled that way.
- Waiting: I used foreground `sleep` calls to keep the session alive until each background subagent reported, so that none was cut off at turn end.
