# Run notes: lantern-review, case-03 (diff mode, base main)

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, 1 file in scope). Then `git-safe.sh log --oneline -5 main|feature`, `git-safe.sh ls-tree --name-only main lib/` and `git-safe.sh diff --stat main feature -- test`. Read-only cat/sed/grep/wc over the repo and CONTEXT DIR. One `python3 -I` edit trimmed CONTEXT_DIR/threat-model.md to 25 lines. stat/grep/sleep loops waited on the subagents. show-base.sh was not needed: nothing was deleted or renamed.
References read: SKILL.md, threat-model.md, auditor-brief.md, investigator-brief.md, lenses.md (intro, L1, L2, L9-L11), validation.md, severity.md, report-format.md and chaining.md (one primitive, no chain). passes.md and framework-defaults.md were not triggered.
Subagents (2):
- an independent auditor (general-purpose, auditor-brief.md, given only the paths, mode and threat model);
- one validator (general-purpose, validation.md, candidates R1-R5).
No investigators ran: one file and two lenses puts the diff under the threshold, so the lenses ran in my own context.

Deviations and ambiguities:
- Step 3 needs the threat model before step 4a. I read the diff and the 404 call sites to write it, so I already had hypotheses when 4a says to start the auditor "before you form your own". The auditor got none of them.
- surfaces.txt named only L2. I added L1 (hook integrity, scenario I2) and L10/L11 (fallback logging) under 4b's "lens a threat-model scenario points at" clause.
- The base tree lacks lib/four-oh-four.js even though base fastify.js:52 requires it. The predecessor isn't in the repo and ground rule 2 forbids fetching it, so the "removed snapshot" in the setContext comment couldn't be diffed directly.
- The auditor's "Resolved questions" are not candidates under SKILL.md. I folded its one new angle (bad URLs, R5) into the candidate list so it would reach Coverage exactly once.
- node_modules is absent. The validator read find-my-way 9.7.0 from another project's node_modules on this Mac. That is read-only, but outside the reviewed repo; the report says so and keeps those calls at medium confidence.
- My threat-model.md cites the router.all lines as 155-156; they are 156-157, and the report uses the correct numbers.
- Non-security observation the report format has no slot for: by the validator's trace, test/404s.test.js:1828 (`GET /%c0`, no routes, expects 404) would now get a 400 FST_ERR_BAD_URL. That looks like a functional regression.
- The harness moved my foreground wait loops to the background. I waited for both task notifications before writing the report.
