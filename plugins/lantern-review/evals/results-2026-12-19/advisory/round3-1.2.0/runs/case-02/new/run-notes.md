# Run notes: lantern-review, case-02

- Commands: `collect-context.sh --base main` (exit 0, 1 file, CONTEXT DIR in $TMPDIR); `git-safe.sh log --stat` and `git-safe.sh ls-tree -r --name-only 415c55b` (confirmed `scrub.rb` is absent at base); `cat`/`sed`/`grep` reads of the context files, references, `lib/`, `test/`, `CHANGELOG.md`, `loofah.gemspec` and `ci.yml`. No project code, Ruby or tests were run, and the repository was not modified.
- I also ran `rex session rename` (from the session-start hook) and wrote `threat-model.md` in the CONTEXT DIR, then fixed its line references with `sed -i` on that scratch file.
- Subagents: 1 independent auditor (general-purpose), started before I read the diff with only `auditor-brief.md`, SKILL_DIR, CONTEXT DIR and the mode. 1 validator (general-purpose), fresh context, which decided C1-C8 against `validation.md` and `severity.md`. I started no investigators: 1 file and 2 lenses (L8, L10) falls under the auditor-plus-one-validator rule.
- Ambiguity: the validator rule says "one per 8 candidates", but the small-diff limit allows one validator only. I merged my lowercase-name suspicion into C3 (same control and fix) to keep 8 candidates for that one validator.
- Ambiguity: "touching two lenses or fewer" — I counted the lenses in `surfaces.txt` (L8, L10). L8 matched nothing crypto. L13 and L2 applied through the threat model, and I investigated them in my own context.
- Ambiguity: the whole file is new against base (the base deleted it), so I treated every line as in scope. C2 (`javascript:` without a semicolon) may predate the change upstream, but nothing in the repository shows that, so I reported it as a finding, not under "Outside this change", and said so in its root cause.
- Deviation: the validator suppressed C3 and C6 and suggested hardening. I reported both as hardening notes, which the completeness rule allows, not as suppressed Coverage lines.
- Ambiguity: step 4b says to read lenses "a threat-model scenario points at". I read L2 and L13 in addition to the L8 and L10 that `surfaces.txt` named.
- Chaining (step 9): I read `chaining.md`. Primitive C8 needs a JavaScript gadget that no finding supplies, so the Chains section is omitted.
- Deviation (CLAUDE.md, not SKILL.md): the user-level instructions ask for /agent-voice at session start. I did not load it, because SKILL.md fixes the report format and the task asked for the report exactly as the skill sends it.
- Report sections after Findings come to 28 lines (limit 50). Each finding block is at most 15 lines, not counting its snippet.
