# Run notes: lantern-review, case-04 (diff vs main)

Commands:
- `collect-context.sh --base main` (from the repo): 1 file in scope, L12 OAuth block, CONTEXT DIR /var/folders/.../lantern-review.lBR3ep.
- `git-safe.sh log/ls-files/status --porcelain` (tree clean at the end).
- `show-base.sh <merge-base> src/Providers/Discord.php` (exit 2, file is new).
- `cat`/`sed`/`grep` reads of the context files, the references and repo files.

Subagents: 1 independent auditor (auditor-brief.md; given SKILL_DIR, CONTEXT DIR, mode, threat-model path) and 1 validator (validation.md plus severity.md; 7 candidates from CONTEXT_DIR/candidates.md). No investigators: 1 file and 1 lens, so the small-diff limit applied. Severity and the final scope calls were mine.

Deviations and ambiguities:
- Order: step 3 has you trace inputs to write the threat model, but 4a says to start the auditor before forming hypotheses. My scenario lines S1-S4 reached the auditor through the threat-model path, which partly conflicts with "nothing about what you suspect".
- `allowed-tools` lists Read, Grep, Glob and Agent, but the body tells you to run scripts with bash. I used Bash, plus Write for threat-model.md and candidates.md in the CONTEXT DIR.
- Scope of V1: the root control sits in an unchanged shared job (CheckAndUpdateUserEmail). I reported it as "exposed by the change" under step 2's fourth bullet, and its fix lands outside the file in scope. At the base, `OAuthServiceProvider.php:26` tags a missing Discord class, so one reading has the change re-enable the whole flow. I did not treat older issues (V4) as introduced on that basis.
- V3 is deferred, and the flaw would be in core. I put it under "Needs follow-up", not "Outside this change", because the format gives deferred items that slot.
- The validator rated missing PKCE a primitive, not a hardening note. I kept its call, although UPGRADE.md:21-30 advises false by default.
- The verdict line for 0 unfinished with findings has no template. I wrote "1 reviewed, 0 unfinished".
- Waits used Bash `sleep`. The skill does not say how to hand candidates to a validator, so I wrote them to a file. The CONTEXT DIR was left in place; the skill gives no cleanup step.
- Not read: gemini.md (not Gemini), evidence.md, passes.md (no opt-in passes), framework-defaults.md (no frameworks).
