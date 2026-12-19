# Run notes: lantern-review (old), option-injection-allowlist, diff vs main

Commands: `collect-context.sh --base main` (exit 0, 4 files in scope, CONTEXT DIR `/var/folders/b3/hwz3nk4d1kz8x6mzk7qrbpsc0000gn/T//lantern-review.PCs2pM`, left in place); `git-safe.sh ls-files`, then cat of the 7 tracked files and the context files; `git-safe.sh status --porcelain` at the end (empty). I wrote threat-model.md and three candidate files only into the CONTEXT DIR. The agent-voice lint (`--format review`) on report.md exited 0 with only advisory warnings.
Subagents (5 started, at most 3 running at once): 1 independent auditor, started right after the collector and before I read anything, with only the brief path, SKILL_DIR, CONTEXT DIR and mode. Then 3 validators in parallel: mirrors (C1, C2, C6, C7, C9, C14-C16), handbook/login (C3, C4, C10, C13, C18-C20) and gifts/cross-cutting (C5, C8, C11, C12, C17). Last, 1 replacement mirrors validator. I started no investigators.
Deviations and ambiguities:
1. API safeguards stopped the mirrors validator (cyber flag). SKILL.md says to do a refused role yourself, but the harness said not to and to retry once with a narrower prompt. I followed the harness: a neutral candidates-mirrors.md and a defensive-only brief. That made 4 validator starts against the "at most three" limit, though never more than 3 ran at once.
2. Step 4b packets lenses only above 15 files, while the delegation-limits sentence covers only 15 files or fewer with two lenses or fewer. Six lenses applied across 4 files, so I read 4b as "investigate in own context".
3. I added an `**ID**: Cn` field to each finding block. report-format.md has no id slot, but step 4 says ids carry into the report and the completeness count needs them.
4. Grading judgement: severity.md says High-level impact behind an unconfirmable precondition is Medium. I graded C1 High because its precondition (a same-millisecond collision) is a race the attacker drives and can retry, with git's behaviour marked as an inferred step. C3 is Medium because the token's scope is outside the repository.
5. Validators marked C11 (no gift-code attempt limit) deferred. SKILL.md's "missing rate limit goes in hardening notes" could also apply; I kept the validator's call and put it under Needs follow-up.
6. Validators marked C12 deferred. It covers unchanged lines, so I put it under Outside this change rather than Needs follow-up.
7. I investigated L10 although surfaces.txt listed 0 files for it, as SKILL.md allows.
8. I reported one chain as conditional (C4 then C3) because the repository does not show whether sign-up is open.
9. Global user instructions required loading agent-voice. Its advisories about bullet density conflict with the fixed report format, and I kept report-format.md's shape.
10. The auditor said a missing body throws at gifts.js:9. A validator corrected this (body-parser sets `{}`), and the report uses the `{"code":{"toString":1}}` trigger instead.
