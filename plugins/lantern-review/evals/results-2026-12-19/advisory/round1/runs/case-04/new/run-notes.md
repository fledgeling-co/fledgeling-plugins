# Run notes: lantern-review, case-04 (diff mode, feature vs main)

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (1 file in scope, L12 only, CONTEXT DIR /var/folders/.../lantern-review.T5phCK); `git-safe.sh ls-files`, `log`, `status --porcelain` (clean at end); cat/sed/grep reads of repo files and context files. No show-base.sh (nothing deleted or renamed). Wrote threat-model.md and candidates.md in the CONTEXT DIR only.
References read: SKILL.md, threat-model.md, auditor-brief.md, investigator-brief.md, lenses.md (intro, L12, its OAuth block, its MFA/account-linking block), validation.md, severity.md, report-format.md, chaining.md. Not read: evidence.md, passes.md, framework-defaults.md (no frameworks), gemini.md.
Subagents (2, never more than 1 at once): an independent auditor (general-purpose, given auditor-brief.md, paths, mode and threat model, no suspicions), which returned 6 candidates; one fresh-context validator (general-purpose, given validation.md plus severity.md and the 9 merged candidates). L12 was investigated in my own context (1 lens, 1 file, so no investigator packets).

Deviations and ambiguities:
1. Validator count: step 5 says one validator per 8 candidates (9 would mean 2), but Delegation limits cap a ≤15-file, ≤2-lens diff at one validator. I used one.
2. Merging: step 4 says merge candidates that share the broken control and fix, but keep independently reachable instances separate. C1 (Discord) and C2 (GitLab/Google/LinkedIn email sync) fit both rules. Diff-mode scope decided it: C2 went under Outside this change.
3. I read L12's "MFA, recovery and account linking" block although sections.txt named only the OAuth block. Its `email_verified` signal misses Discord's `verified`, and email-based linking is the main surface here.
4. At the base, OAuthServiceProvider.php:26 tags a Discord class that does not exist, so it is unclear whether every older OAuth weakness counts as "made reachable" by the change. I counted only the Discord-specific paths as in scope.
5. I corrected stale line numbers in threat-model.md after the auditor started, so the auditor may have read the old version.
6. I waited for the background subagents with `sleep` in Bash. SKILL.md does not say how to wait.
7. The frontmatter allowed-tools omits Bash, but the procedure runs scripts. I used Bash as the task instructed.
8. report-format.md does not say whether Outside this change lines carry grades or whether an outside item may join a chain. I graded them and used C7 in the chain.
9. The verdict-line format has no slot for chains, so the conditional chain appears only in its own section. The Evidence snippet quotes two files in 8 lines.
