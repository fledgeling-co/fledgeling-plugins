# Run notes: lantern-review, case-10 (diff vs main)

- Commands: `collect-context.sh --base main` (1 file, 0 lenses matched, no owners' TM), `show-base.sh 6b36aff dulwich/filter_branch.py` (absent at base), `git-safe.sh grep` (callers) and `git-safe.sh diff --stat`; file reads with cat/sed/grep via Bash.
- Wrote only to CONTEXT DIR (`threat-model.md`, `candidates.md`) and these two output files; repository untouched. Also ran `rex session rename` (environment hook, not the skill).
- Subagents (2, within the small-diff limit "auditor + one validator"): (1) independent auditor given auditor-brief.md, SKILL_DIR, CONTEXT DIR, mode and TM path, returned 5 candidates; (2) one fresh-context validator given validation.md and the 8 merged candidates (K1 High, K2/K3/K7 Low, K4/K5/K6/K8 suppressed).
- Lenses investigated in own context (no investigators: 1 file): L3, L8, L10, L11, chosen from TM scenarios because surfaces.txt listed 0 files for every lens.
- Deviation: SKILL frontmatter allows Read/Grep/Glob/Agent; I used Bash for reads and searches as the operator brief instructed.
- Ambiguity: step 1 requires reading diff.patch before step 4a says to start the auditor "before you form your own hypotheses"; I had read the diff (and formed initial candidates) first.
- Ambiguity: threat-model.md requires scenario lines, and the auditor gets the TM path, which partly conveys suspicions despite "nothing about what you suspect".
- Gap: the validator raised a new candidate (commit filter skipped for unchanged commits). SKILL.md caps this diff at one validator and doesn't say who decides a candidate the validator itself raises; I decided it myself (reportable Low).
- Ambiguity: the High finding's sink is unchanged cli.py code (out of scope) made reachable by the new module; I anchored it on filter_branch.py:183 and put the fix at cli.py:6361.
- Choice: the validator suppressed K5/K6 but suggested Informational notes; I listed them under Hardening notes (each still appears once).
- Chaining checked (>=2 reportable): nothing chains, so the section is omitted. No deep or opt-in passes were requested.
- Waited for the background subagents via completion notifications, not polling. CONTEXT DIR was left in place; SKILL.md says nothing about cleanup.
