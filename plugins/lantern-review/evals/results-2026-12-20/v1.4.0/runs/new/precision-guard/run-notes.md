# Run notes: lantern-review on precision-guard (diff vs main)
- Commands: `collect-context.sh --base main` (exit 0, 4 files in scope, 73 diff lines, CONTEXT DIR `/var/folders/b3/.../lantern-review.p8yDuc`). Then `git-safe.sh ls-files` and `cat -n` of the 7 tracked files, `cat` of the context files and `diff.patch`, `sed`/`cat` of the references (threat-model, lenses L1/L4/L8/L9/L10/L11/L13, Express defaults, investigator-brief, auditor-brief, validation, severity, report-format, chaining), `sleep` waits for background agents, and `git-safe.sh status --short` at the end (clean).
- Scratch written only to the CONTEXT DIR: `threat-model.md` (26 lines), `candidates-A.md`, `candidates-B.md`. The CONTEXT DIR is left in place for inspection.
- Subagents (3 of the allowed 1 auditor plus 3 validators, at most 2 running at once):
  1. One general-purpose independent auditor, started right after the collector with only the brief path, SKILL_DIR, CONTEXT DIR and mode. It returned 2 candidates and 12 resolved questions.
  2. Two general-purpose validators with fresh context, one per 8 candidates out of 16. Validator A took C1–C7 and C13; validator B took C8–C12 and C14–C16. All ids came back, so no re-ask was needed.
  3. No investigators: the diff has 4 files, which is 15 or fewer.
- Ambiguities and deviations:
  1. The threat-model limit is "25 lines plus one per ingress family" (27 here). I counted the heading and the section labels inside it. Whether labels count is unstated.
  2. I handed candidates to the validators as packet files in the CONTEXT DIR instead of inline text. SKILL.md does not specify how to pass them.
  3. Validator B gave C11 the disposition "suppressed" but said its hardening note stands. I placed C11 under Hardening notes rather than as a suppressed Coverage line. report-format allows either, and SKILL.md does not say which wins.
  4. C1 title: report-format puts impact that depends on outside facts under "Would change the grade". The process exit follows Node's default and is not repository code. I kept the crash in the title with "under Node's default settings" and put the handler and supervisor dependency in "Would change"/"Holds if".
  5. The auditor cited CVE ids from memory for the unchanged `package.json`. report-format forbids recalled CVEs, so I dropped them; C16 is listed as not applicable.
  6. `sections.txt` matched "Listing, export and search copies" only via `module.exports`, so the signal misfired. I read the block and it did not apply.
  7. The chain step ran because there was 1 reportable and 1 deferred candidate. Nothing chained, so the Chains section is omitted.
  8. Waiting on background subagents was done with Bash `sleep`. SKILL.md has no harness-specific wait for Claude Code.
