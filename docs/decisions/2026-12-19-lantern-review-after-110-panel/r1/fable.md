🫥 VERDICT: D
CONFIDENCE: medium

### Ranking
- **D**: the two remaining losses are mostly discovery misses, and only repetition adds candidates.
- **B**: cheap and compatible, but lantern-review already holds most of it, and it recovers one of the five loofah items and nothing on MCP.
- **C**: shows breadth the validator already saw, but the lost items never reached the validator, and an ungraded list is what judges marked down as padding (`round2/panel/raw/pair07.fable.txt`).
- **A**: accepts a loss that precision did not cause.

### Why
The loofah re-run gave its validator only four candidates, K1 to K4 (`round2/runs/case-02/new/run-notes.md:9-10`), while 1.0.3 validated seven, including the CSS ident escape (`round1/runs/case-02/old/run-notes.md:6`). So 1.1.0 never raised the two CSS-token bypasses or the two regexes; only the data-URI candidate was demoted (`run-notes.md:17`). The MCP loss is likewise a missed `queue.pop` plus a misapplied rule, not a demotion (`EVALS.md:74`).

B's rule is largely in place: an unread dependency step already caps confidence at medium and is named as inferred (`validation.md:107-109`), and a missing deployment fact already "does not make a primitive" (`validation.md:56-57`). Cloudflare reports that one run finds about half of what repeated runs find (`security-audit-skill/README.md:132`, `:174`), and `EVALS.md:86` concedes a pair can turn on one run's luck.

Both lost cases are one-file changes, so D's threshold has to count changed lines. The current small-diff rule counts files (`SKILL.md:272-273`), and the MCP case is one file of 1,133 lines (`round2/runs/case-07/new/run-notes.md:6`).

The files do not say whether a second auditor would have found the CSS bypasses; no repeated run of 1.1.0 on these cases exists.

### Further changes (at most 5)
1. **Send pre-validation rule-outs to the validator.** In `SKILL.md` step 4 and `validation.md`, count a suspicion the reviewer rules out itself as a candidate. Round 1 dismissed the CSS quote breakout this way (`round1/runs/case-02/new/report.md:48`) and round 2 kept a "ruled out before validation" list (`round2/runs/case-02/new/report.md:59`); Cloudflare records every dropped candidate so the second check can test the reason (`unit-review/candidate-rules.md:23`).
2. **Widen the documented-design-limit rule.** In `validation.md:87-89`, suppress when "the code or a document gives a written reason for the behaviour" and no default or documented use breaks it (`unit-review/verify.md:28`). The re-run kept the session cap at Medium by arguing nobody was handed the duty (`round2/runs/case-07/new/report.md:45`), and all four judges marked it down (`pair05.*.txt`).
3. **Add Cloudflare's primitive guard and a `Holds if` line.** In `validation.md` and `report-format.md`, add "do not give `primitive` only because the fact is outside this repository" (`unit-review/verify.md:38`, `prompt-parts.md:77`). This is the useful part of B; it would have kept K1 a finding, which Fable's judge preferred (`pair02.fable.txt`).
4. **Start the auditor straight after step 1.** In `SKILL.md` steps 1 to 4a, launch it before the reviewer reads the diff or writes the threat model, with Cloudflare's assumed-attacker rule as its fallback (`prompt-parts.md:29`). Every run recorded this as a deviation, and the threat model leaked a hint in one (`round2/runs/case-07/new/run-notes.md:6-7`, `round2/runs/case-02/new/run-notes.md:12`).
5. **Take nothing more from Anthropic's prompt.** No file change. Its 80% confidence filter and its denial-of-service and regex exclusions (`security-review.md:39`, `:139`, `:154`) would remove the findings three judges rewarded on loofah.

Nothing further from OpenAI: the files I read are already adapted (`validation.md:8-9`), and I found no unused rule there that the evals support.

### What would change my mind
Three repeated 1.1.0 runs each on loofah and MCP. If none raises the CSS bypasses or `queue.pop`, the cause is the discovery briefs, not variance, and the fix is in `auditor-brief.md` rather than a second auditor.

### Risk if this is wrong
Every large review costs 1.5 to 2 times its current 1,382 seconds (`EVALS.md:18`) and still loses the same pairs. On a CLI without a subagent tool the second pass is not independent, so the gain may not carry to all five harnesses.

### Better option (only if one exists)
None. D with a changed-lines threshold and changes 1 to 3 covers what I found.
