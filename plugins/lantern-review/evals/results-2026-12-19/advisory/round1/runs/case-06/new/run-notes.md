# Run notes: lantern-review, case-06 (diff mode, --base main)

Commands: `bash SKILL_DIR/scripts/collect-context.sh --base main` (exit 0, FILES IN SCOPE 1, CONTEXT DIR /var/folders/.../lantern-review.zfIc0T). Git reads went only through `bash SKILL_DIR/scripts/git-safe.sh` (log, ls-files, diff --stat). show-base.sh was not needed because nothing was deleted or renamed. Files were read with cat, sed -n, grep and cat -n|awk. `mkdir` created OUTPUT. `sleep` waited on subagents. `sed -i` fixed line citations in my own scratch note in CONTEXT DIR. No Ruby, tests or network.

Subagents: two, each run once.
- general-purpose, independent auditor (step 4a), given auditor-brief.md, SKILL_DIR, CONTEXT DIR, the mode and the threat model path. It was told nothing I suspected.
- general-purpose, validator (step 5), given validation.md and all nine merged candidates (CONTEXT DIR/candidates.md).

Deviations and ambiguities:
1. Step 1 requires reading diff.patch before step 4a, so I had seen the code before starting the auditor. My own hypotheses were written only after it started.
2. Validator count: "one per 8 candidates" (9 candidates means 2) conflicts with "≤15 files and ≤2 lenses: auditor and one validator only". I used one.
3. The validator raised a tenth lead (CSS_KEYWORDISH) and a textPath note. Both were outside its nine. With the one-validator cap, I decided them myself in my own context.
4. surfaces.txt put scrub.rb only under L8 (crypto), which does not apply. I investigated L2, L13 and L10 because the threat-model scenarios pointed at them. That is allowed by step 4b, but the L8 tag looks like a pattern false positive.
5. The base has no scrub.rb (only test files and safelist reference it), so the diff adds the whole file. I treated every line as introduced. Some of it, such as CSS_KEYWORDISH, may predate the stated change (CHANGELOG.md:5-9), and step 2 cannot tell them apart.
6. The frontmatter's allowed-tools (Read, Grep, Glob, Agent) omits Bash, though the procedure requires running scripts. I used Bash as the operator instructed.
7. Severity call: the auditor guessed Medium for the `&sol;` finding, and I graded it Low. The reason is the limit verified from the browser spec (data: documents get an opaque origin). I did not apply the "later component" one-level reduction, because the raw-output precondition is the method's documented use. Both calls are judgement.
8. Two reportable findings meant reading chaining.md. Nothing chains, so the Chains section is omitted. In the verdict line I added "none needing follow-up" (the format's example implies a follow-up count).
9. Proof gaps left open because nothing could be run: regex cost was not measured; Crass ident unescaping, libxml2 serializer behaviour and browser data: policy come from outside the repository.
