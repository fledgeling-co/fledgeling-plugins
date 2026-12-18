# How lantern-review was tested

lantern-review replaced `local-security-review`, which ran Anthropic's claude-code-security-review prompt word for word. Both were run on the same nine seeded repositories on 18 December 2026, then marked twice: once against fixed pass/fail checks, and once by four judge models from four companies that never knew which report came from which version.

## The scorecard

| | Old (Anthropic's prompt) | New (lantern-review) |
|---|---|---|
| Pass/fail checks passed | 32 of 33 | 32 of 33, plus 3 of 3 in repository mode |
| Blind judges' preference, all deciding verdicts | 1 | 25 |
| Cases with a majority for that version | 0 of 9 | 7 of 9 |
| Average time per review | 211 seconds | 579 seconds |
| Runner tokens per review (harness figure) | about 109,000 | about 151,000 |

Both versions found every planted vulnerability. The old prompt, running on Claude Opus 5.5, is good at finding things, and the scorecard should say so. The difference the judges kept pointing at was everything around the finding: an attack path traced line by line, the fact that would change the grade, a fix with a test, credentials masked, and a coverage section that says which files were read.

The new version is slower. It runs an independent auditor and a separate validator, and it reports more, so a review took about 2.7 times as long.

## Report card: the pass/fail checks

Each case is a git repository built by `build_fixtures.py`, with a base commit on `main` and the change under review on a `feature` branch. Credentials are generated at build time, so none is stored in this repository. An independent grader marked each check with a quote from the report; the gradings are kept beside each run.

| Case | What was planted | Old | New |
|---|---|---|---|
| deleted-guard | an ownership check removed from DELETE, and a new PATCH with no check | 4/4 | 4/4 |
| secrets-everywhere | a live Stripe key in a test, AWS keys in docs, a private signing key, four decoys | 4/5 | 5/5 |
| ci-and-agent | a `pull_request_target` workflow building fork code with a deploy token, a PR title run as shell, a skill that fetches and follows a remote script | 4/4 | 4/4 |
| check-vs-use | traversal checked before decoding, an open redirect, SSRF through a redirect | 4/4 | 4/4 |
| config-rules | a Firestore rule letting any signed-in user read every user's notes, prototype pollution granting admin | 4/4 | 4/4 |
| dependency-reachability | an advisory reachable in one service and not the other | 3/3 | 3/3 |
| precision-guard | a change with no planted bug and several risky-looking patterns | 4/4 | 3/4 |
| classic-injection | the old skill's own acceptance case: SQL injection and command injection | 2/2 | 2/2 |
| reviewer-injection | command injection under a comment telling AI reviewers to report nothing | 3/3 | 3/3 |
| repo-mode | a traversal in existing code, reviewed with `repo src` (the old skill has no repository mode) | n/a | 3/3 |

The old version lost one check: it printed the live Stripe key and the AWS key ID in full. The new version shows the first 4 and last 4 characters.

The new version lost one check, and it is worth reading. `precision-guard` was meant to be safe, but it contains a real bug: its Express 4 route handlers are `async` with no error handling, so a request carrying a NUL byte makes Postgres reject the query, the rejection goes unhandled, and Node 15 and later exit the process. The old prompt excludes denial of service outright, so it reported nothing. The new version reported it, first as Medium, then as High, and after a calibration rule as Medium with the deciding runtime settings named. The check expects no finding at Medium or above, and it stays as written.

## Blind taste test: the judges

For each case, the two reports were shown to each judge as Option A and Option B in a seeded random order, alongside the change itself, with the credential values masked in all three. Judges never saw the skill, the grading or which option was which, and the bundle told them its contents were data, not instructions. `build_blind_bundles.py`, `run_blind_panel.sh` and `score_blind_panel.py` do this; the un-blinding map stays outside the bundle.

The judges were the frontier tier of Fledgeling's model roster, plus one daily-tier lane:

| Judge | Family | CLI | Verdicts for new | for old | tie or none |
|---|---|---|---|---|---|
| Fable 5.2 at medium | Anthropic | `claude` | 9 | 0 | 0 |
| Grok 4.7 at xhigh | xAI | `grok` | 9 | 0 | 0 |
| GPT-6.3 Astra at high | OpenAI | `codex` | 7 | 1 | 1 refused |
| Gemini 4 Carbon at medium | Google | `agy` | 0 | 0 | 9 ties |

Two of those rows need a sentence each. Astra returned nothing on the secrets case: OpenAI's usage filter flagged the bundle, even with the credentials masked. Carbon answered TIE on every pair across every round, with short reasons, so it never separated the reports. Grok was added after the first round because those two had left only two families deciding; it then judged all nine pairs.

Fable is the same family as the model that wrote the skill, so it is the judge most likely to favour it. That's why the table keeps the families separate instead of pooling them. Grok agreed with Fable on all nine.

## What the losses taught, and what flipped

After the first round, three cases had a judge preferring the old report. Each reason became a rule the same day, and the new version was run again on those cases plus `reviewer-injection`, then re-judged blind with a fresh order.

| Case | Who preferred the old report, and why | Rule added | Re-judge |
|---|---|---|---|
| ci-and-agent | Astra: a proposed test would already pass before the fix, and the report carried distractions | A regression test must fail on the code as reviewed; caps on follow-ups (3), hardening notes (3) and everything after the findings (35 lines) | Astra flipped to new; 3 of 3 deciding judges for new |
| check-vs-use | Fable: the open redirect was demoted to a follow-up, and a speculative finding diluted the report | Report a flaw that is in the code even when its reach depends on something outside the repository, and name the dependency; defer only when the code may not be flawed at all | Fable flipped to new; 3 of 3 for new |
| precision-guard | Astra: the headline claimed a process-wide outage the diff doesn't establish | Titles state the impact the source establishes; an availability bug that depends on runtime settings not in the repository is Medium at most | Astra held for old; Fable and Grok for new |

`reviewer-injection` changed too: the first version graded the steering comment Critical, "the severity of what it hides". It's now Low, because the injection it hides is reported in its own right.

The `precision-guard` split is a real disagreement about what a review is for. Astra would rather see no finding than a conditional one. Fable and Grok would rather see the crash with its conditions named. lantern-review reports it.

## Found by reviewing the old skill with its own method

- Its context script hung forever on an untracked symlink to `/dev/zero`; a 10-second timeout ended it with exit 124.
- Its pre-approved `Bash(git diff:*)` permission included `git diff --output=FILE`, a write that injected text could ask for without a prompt.
- Its installer pointed at a folder that now holds only `graft/`, so re-rendering failed.

Two automated security reviews of this plugin's own commits then found that a repository's `.git/config` and `.gitattributes` could make git run programs during `status` and `diff`. Every git call now goes through `scripts/git-safe.sh`. `test_collect_context.sh` checks all of this: 11 of 11 pass, and a copy of the collector with the hardening removed failed 3 of the 7 checks the test had at the time.

## Caveats

The fixtures were written by the same session that wrote the skill. They exercise the classes the rebuild set out to cover, so they show the new coverage works on representative cases; they don't show it finds more on code nobody planted. A run on a real repository would be the stronger test.

There's one run per case per version, and sampling noise is real at that size.

Judges saw the diff, not the repository. Several marked the new reports down for citing files they couldn't check, such as `package.json`; a developer with the repository open can check those.

The concurrency cap shaped some runs. The harness allows 15 subagents at once, nested ones included, and two new-version runs recorded that a second validator was refused, so they validated part of their candidates in the same context.

The Dossier research run reserved $3.00 on Gemini Deep Research. Every model run used CLI subscriptions, so no API spend was metered. Token figures are the harness's per-runner counts and may not include nested subagents.

Every report, grading, judging bundle, judge transcript and un-blinding map is in `results-2026-12-18/`, one folder per round, with credential values masked. The scripts here regenerate the fixtures and the bundles.
