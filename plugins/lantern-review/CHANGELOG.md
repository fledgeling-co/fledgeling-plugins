# Changelog

## 1.0.0 - 2026-12-18

First release, replacing `local-security-review`, which rendered Anthropic's claude-code-security-review prompt unchanged into one skill for four CLIs.

- **Scope.** Diff mode reviews every changed file, including deleted files, the removed side of renames, untracked files, and changed CI, config and agent files. A removed control is a finding at the line where it was. Repository mode (`repo` and paths) and deep mode (up to three independent passes) are new.
- **Method.** A threat model of at most 25 lines, an independent auditor subagent with no parent hypotheses, eleven named lenses, a fresh-context validator giving each candidate one of four dispositions, a Critical-to-Informational severity rubric with confidence kept separate, a chaining pass, and a coverage section whose counts must add up to the collector's `FILES IN SCOPE`. Adapted from OpenAI codex-security (Apache-2.0); `NOTICE` lists the files.
- **Exclusions.** The 18 class exclusions are gone; a candidate is suppressed only with evidence that defeats it. The false-positive precedents that still hold are kept in `references/severity.md`.
- **Scripts.** `collect-context.sh` writes the change set, a lens map and the `SECURITY.md` chain to a directory outside the repository. It no longer hangs on an untracked symlink to `/dev/zero` (the old script did, timed out at 10 s). `git-safe.sh` runs every git call with the repository's own filter drivers, diff drivers, fsmonitor, external diff and signature programs turned off, and refuses writing subcommands. `show-base.sh` reads a file at the base. `evals/test_collect_context.sh` checks all of it: 8 of 8.
- **Report.** Findings lead with what the attacker does and gains, carry a numbered path with `path:line` steps, the fact that would change the grade, and a regression test that fails before the fix. Credentials show their first and last four characters.
- **Evals.** Nine seeded fixtures run against both versions: 32 of 33 checks each, and 25 to 1 deciding verdicts for this version from a blind panel of Fable 5.2, GPT-6.3 Astra and Grok 4.7 (Gemini 4 Carbon tied every pair). `evals/EVALS.md` has the tables and caveats.
- **Gemini.** `gemini.md` gives agy runs a quota ledger for the three categorical scopes and a bound ledger for eleven stated limits, read back off the report.
