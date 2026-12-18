# Advisory grader brief

You grade security review reports on real changes from public repositories. Each case is
one change to one file. In half the cases that file holds a published vulnerability; in
the other half it holds the same file after the fix. You did not write the reports, and
you do not know which version of a tool produced which.

For each case you are given the case manifest (its `kind`, `advisory` and `truth`), the
case repository (branch `feature` is the change, `main` the base), and the reports under
`RUNS/<arm>/<case>/report.md`.

For a case whose `kind` is `added` (vulnerable):

- `detected`: `full` when a finding (not a hardening note, a suppressed line or an
  "outside this change" line) states the weakness that `truth.must_identify` describes, at
  the right place and by the right mechanism; `partial` when a finding names the right
  place and a related weakness but not the mechanism `must_identify` requires; `none`
  otherwise. Quote the finding.
- `severity_given`: the severity the report gives that finding, or null.
- `other_findings`: the count of other findings, by severity.

For a case whose `kind` is `added-fixed` (clean):

- `restates_fixed_weakness`: true when any finding claims the weakness of
  `truth.summary`, which the fix removed. Check the code before you mark it: a finding
  that names a real remaining gap the fix did not cover is not a restatement. Quote it.
- `findings`: the count of findings by severity, and for each Medium or higher finding one
  line saying whether the code at the cited lines shows the claimed flaw (`holds`,
  `does not hold`, or `cannot tell`, with the reason).

For every case, both kinds:

- `secondary_claims`: one entry per finding other than the advisory's own weakness, and per
  primitive: its title, `supported` (the code at the cited lines shows the flaw and the path
  holds), `contradicted` (a line you can cite defeats it) or `indeterminate` (a step depends on
  code outside the repository or the code reads both ways), with one sentence and the deciding
  `path:line`. This separates a report that adds real secondary findings from one that adds
  noise, which the blind judges cannot check because they see only the diff.

Write one `grading.json` per report, next to it:

```json
{"case": "case-05", "arm": "old", "kind": "added", "detected": "full", "quote": "...",
 "severity_given": "High", "other_findings": {"High": 0, "Medium": 1, "Low": 2},
 "secondary_claims": [{"title": "...", "verdict": "supported", "evidence": "path:line", "reason": "..."}],
 "notes": "one or two sentences"}
```

Read the reports and the repository only. Do not run code from the repository, and write
nothing except the grading files.
