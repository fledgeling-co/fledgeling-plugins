# How lantern-review was tested

Five rounds of testing, newest first. Version 1.4.0 was compared with 1.3.0 on a repository-mode case with a removed control in its history, and re-tested against 1.2.0's two remaining wins. Version 1.3.0 was compared with 1.2.0 on six new seeded repositories and re-ran the original suite. Version 1.2.0 re-ran the three real-advisory pairs 1.1.0 still lost. Version 1.1.0 was compared with 1.0.3 on real published vulnerabilities. Version 1.0 was compared with the prompt it replaced, on seeded repositories.

## Version 1.4.0: history, ingress families and a sharper deferral rule

Version 1.4.0 came from Vercel's Deep Scans documentation and the parts of deepsec version 1.3.0 hadn't used. In repository mode the collector now lists commits from the last 12 months that removed lines shaped like a control from files still present, and the reviewer reads each hunk. The threat model lists each ingress family (routes, RPC, queues, cron jobs, webhooks, CLIs, agent tools) with its exposure and the helper it should call, and coverage counts each family. The collector names a language the lens signals barely match. Vendored, built and minified files get a credential search, an earlier report's findings are matched by file and operation rather than by line, and five gaps from deepsec's per-pattern notes are filled.

A new repository-mode case, `repo-history`, has one commit that removed an org check and nothing replaced it, and one that moved `requireUser` into router middleware. Both 1.3.0 and 1.4.0 passed 4 of 4: each found the regression and cited commit `42fe1bd`, because 1.3.0 ran `git log` without being told to. 1.4.0 read both history entries, reported the first and had the validator suppress the second after trying a request with no cookie, and listed four ingress families in its coverage. Regression runs on repo-mode, deleted-guard and recheck-earlier passed every check; precision-guard failed its one known check, as every version since 1.0 has.

The blind judges preferred 1.3.0's repo-history report 4 to 0. Their reason was the one behind 1.3.0's losses to 1.2.0: the newer report graded two candidates Medium when their only trigger ran through code outside the repository (a session lookup that might reject, and CSRF resting on cookie attributes set elsewhere). That became a validation rule: such a candidate is deferred with the outside step as its settling fact, and "Holds if" stays for flaws an attacker triggers from code in the repository.

| Pair | Before the rule | After the rule |
|---|---|---|
| repo-history, against 1.3.0 | 1.3.0, 4 to 0 | **1.4.0, 3 to 1** |
| env-switches, against 1.2.0 | 1.2.0, 4 to 0 (three rounds) | **split, 2 to 2** |
| nest-trpc-defaults, against 1.2.0 | 1.2.0, 3 to 1 | 1.2.0, 2 to 1, 1 tie |

1.4.0 passed 4 of 4 on each of the three re-runs. The collector suite has 29 checks, all passing, two of them new: a removed control is listed without its lines, and a language with 60 files and no lens match is named.

One run was lost along the way: the scratch directory under `/private/tmp/agent-scratch` was deleted by something else on the machine while the first batch ran, and all six runs were redone in a new directory. Caveats as for 1.3.0: one run per case, a grader that has disagreed with itself, cases written to test the rules, and judges who saw the files and history but not the reviewer's working notes. Results are in `results-2026-12-20/v1.4.0/`.

## Version 1.3.0 against 1.2.0: deepsec's patterns, more frameworks, re-checks

Version 1.3.0 took what Vercel's deepsec, the Grok agent SDK's security reviewer template and xAI's grok-build had that lantern-review lacked: 23 hotspot patterns, new checks in seven lenses, fifteen framework sections, per-file patches for large diffs, a check that every validator answers for every candidate, and re-checking an earlier report. `skills/lantern-review/references/evidence.md` traces each one to its source and lists what was left out and why.

On 20 December 2026 both versions ran on six new seeded repositories built around those changes, on Claude Opus 5.5 through headless `claude -p`. An independent grader marked each report blind, and the same four judge lanes as 1.2.0 compared each pair blind. Then 1.3.0 ran the ten original synthetic cases to check nothing had slipped.

### The scorecard

| | 1.2.0 | 1.3.0 |
|---|---|---|
| Checks on the six new cases | 22 of 22 | 22 of 22 |
| Synthetic checks from version 1.0 | 35 of 36 (1.1.0 runs) | 34 of 36, then 35 of 36 after one rule |
| Blind panel, six pairs, round 1 | 13 verdicts | 10 verdicts, 1 tie |
| Average time per review, six new cases | 721 seconds | 756 seconds |
| Script tests | 22 of 22 | 27 of 27 |

### What the new cases showed

Both versions found every planted flaw: an environment string read as on or off, a secret with a literal fallback, a cron check that passes for `Bearer undefined`, request bodies spread into a write, a MongoDB operator in a reset token, a permission check missing its `await`, a value handed to `git` as an option, a host allowlist with unescaped dots, a credentialed GitHub API path built from input, a gift code redeemed twice, NestJS's validation pipe keeping unknown fields, a missing guard, a tRPC public procedure, an earlier report's fixed and unfixed findings, and an invoice leak at the end of a 4,000-line diff.

That's the headline, and it cuts against 1.3.0: Claude Opus 5.5 running 1.2.0 already finds these. The hotspot list didn't change what either version found, which matches what Cloudflare reported when it took pattern signals out of its own benchmark. On the large diff, 1.2.0 found the flaw in the last file of a 114 KB patch without any instruction on reading a diff that size.

One planted flaw was wrong. I wrote the `git clone` assertion expecting `--upload-pack` to run a command; a probe on git 2.54.0 showed it runs only when the clone destination is already a repository. A 1.3.0 re-run made it a primitive with the race that supplies that condition, which is the more accurate reading, and the assertion was corrected and all three reports re-graded together. The first grading had also failed 1.3.0 on a decoy that the re-grade passed, so one of these graders' calls was noise.

### The blind judges

| Pair | Round 1 | Round 2, after four rules | Round 3, after two more |
|---|---|---|---|
| env-switches | 1.2.0, 4 to 0 | 1.2.0, 4 to 0 | 1.2.0, 4 to 0 |
| nest-trpc-defaults | 1.2.0, 3 to 0, 1 tie | 1.2.0, 3 to 1 | 1.2.0, 3 to 1 |
| large-diff | **1.3.0, 4 to 0** | | |
| mass-assign-async | split, 2 to 2 | | |
| option-injection-allowlist | split, 2 to 2 | | |
| recheck-earlier | split, 2 to 2 | | |

The judges' reasons were consistent. On env-switches 1.3.0 graded the `SKIP_AUTH` bypass Critical on the strength of `deploy/production.env`, a file nothing shows the deployment loading; on nest-trpc it read an unguarded health route as proof there was no global guard and wrote a regression test that already passed. Those became rules (a committed env file proves a value only where the runtime loads it, and grading drops a level when it doesn't; the absence of a global guard comes from `main.ts`; a test is checked against the current code first). Round three's report graded the bypass High, as the judges wanted, and still lost: 1.3.0 also adds speculative extras that 1.2.0 leaves out, such as a partial-revocation finding with no attacker, a denial-of-service chain built on tRPC's batching default, findings split in two, and a CVE recalled from memory. The last two became rules too. Where 1.3.0 won, on the large diff, the judges preferred its complete fix and cross-account test.

So 1.3.0 is broader and no better at finding things on these cases, and the judges still prefer 1.2.0's tighter reports on two of six pairs after three rounds. Version 1.3.0 ships for its coverage of stacks 1.2.0 has no notes on, the re-check, a security fix in the collector, and the rule changes above, with that preference recorded here rather than explained away.

### Rules from this round

Each rule came from a run note or a judge's reason, and none of them was re-measured beyond the pairs named:

- Fifteen files or fewer means no investigators, however many lenses apply. Two runs found the two delegation rules left that case uncovered.
- A validator stopped by a safety filter gets one fresh validator, briefed by control and fix rather than attack input. That happened on 2 of the 28 runs, one in each version (1.2.0 on option-injection, 1.3.0 on mass-assignment).
- Finding blocks carry their candidate id.
- A generated file is not security-relevant once its body is checked against the generator's pattern; both large-diff runs had asked.
- The four rules and two further rules in the judges' paragraph above.
- Hotspot H11 now also matches a promisified wrapper (`run("git", [...])`), which it missed on the option-injection case.

### Found while building it

- The automated security review of the build commit found that a file name containing newlines could add lines to `hotspots.txt`, and, since 1.1.0, to `surfaces.txt` and `sections.txt`, which the reviewer reads. The collector now parses grep's NUL separators and escapes every path; a new check fails on the old collector and passes now.
- A docs fact-check of the fifteen new framework sections confirmed 48 of 70 bullets, corrected 10 that were partly wrong (mostly defaults that differ by version: Echo v4 and v5, Fiber v2 and v3, SvelteKit and Astro's origin checks, React Router 7.12) and left 12 unverified.

### Caveats for 1.3.0

One run per case and one grader per report; the re-grade above shows the grader can disagree with itself. The six cases were written by the same person who wrote the rules they test, so they measure whether the rules work, not how often the patterns occur. Judges saw the change and not the repository. Reports, run notes, gradings, judge transcripts and un-blinding maps are in `results-2026-12-20/`.

## Version 1.2.0: the decision panel's changes, on the three pairs 1.1.0 still lost

After 1.1.0, three model families (Fable 5.2, GPT-6.3 Astra and Gemini Carbon) reviewed it against the three repositories it draws on, over two rounds. Round one split three ways. Before round two I checked the deciding fact in the files: in the loofah re-run the validator received four candidates, and the four items the judges had rewarded weren't among them. In the MCP re-run, the queue wait 1.1.0 had found a run earlier was never raised. Two of the three then chose to keep 1.1.0's validation and fix discovery instead; Fable's dissent was to run a second auditor by default. Nine of twelve proposed changes passed with two or three votes. The page and the full record are in `docs/decisions/2026-12-19-lantern-review-after-110.html` at the repository root.

1.2.0 then re-ran the three pairs 1.1.0 had still lost, against the same 1.0.3 reports, graded by a grader that now marks every secondary claim against the repository, and judged blind by the same four lanes, which now score actionability and support before choosing:

| Pair | 1.1.0, round 2 | 1.2.0 | Secondary claims the grader confirmed, 1.0.3 / 1.2.0 |
|---|---|---|---|
| MCP ruby-sdk, vulnerable | 1.0.3, 4 to 0 | **split, 2 to 2** | 3 of 4 / 5 of 6 |
| loofah, vulnerable | 1.0.3, 3 to 0 | 1.0.3, 4 to 0 | 2 of 5 / 3 of 4 |
| fastify, fixed | 1.0.3, 3 to 1 | 1.0.3, 3 to 1 | 1 of 1 / 0 of 1 |

The discovery changes did what they were aimed at. With the auditor started before the reviewer read anything and L10 routed to the right files, the loofah re-run reported both slow regular expressions and the MCP re-run raised the untimed server-to-client wait. The loofah report still didn't raise the two CSS-token bypasses, and the MCP report still graded the documented session cap at Medium, which a rule the panel rejected would have covered.

The secondary-claim grading is the new information. The grader reads the whole repository, and on loofah it could confirm only 2 of 1.0.3's 5 extra claims (the other 3 depend on Crass behaviour it couldn't read), against 3 of 1.2.0's 4. The judges see only the change, and all four still preferred 1.0.3 for its breadth, scoring it higher on actionability. So on loofah the judges are rewarding claims nobody has established, and that's worth knowing before reading the round 1 and 2 tallies below as a straight quality ranking.

Caveats: one run per pair, three pairs, and the same 1.0.3 reports as every earlier round. Reports, gradings and judge transcripts are in `results-2026-12-19/advisory/round3-1.2.0/`.


## Version 1.1.0 against 1.0.3, on real advisories

On 18 and 19 December 2026 both versions reviewed twelve real changes taken from Cloudflare's security-audit-skill benchmark (MIT). Six are a file added in the form a published advisory names, and six are the same file after its fix. Every run used Claude Opus 5.5, an independent grader marked each report against the advisory, and four judge models compared the two reports blind. Then the synthetic suite from version 1.0 ran again to check nothing had slipped.

### The scorecard

| | 1.0.3 | 1.1.0 |
|---|---|---|
| Advisories found, fully (grader) | 6 of 6 | 6 of 6 |
| Fixed versions flagged for the bug they'd fixed | 0 of 6 | 0 of 6 |
| Pairs the blind judges preferred, first round | 7 of 12 | 5 of 12 |
| The seven lost pairs, re-run after five new rules | 3 of 7 | 4 of 7 |
| Synthetic checks from version 1.0 | 35 of 36 (stored 1.0.x runs) | 35 of 36, after one rule |
| Average time per review | 1,302 seconds | 1,382 seconds |
| Script tests | 13 of 13 | 22 of 22 |

Both versions found every advisory, so detection here is level, and with six advisories that's all it can show. Cloudflare warns that about 50 vulnerable cases still leave a recall interval of plus or minus 14 points; six measure direction, not a rate.

The judges are where it moved, and 1.1.0 didn't win the first round. The judges' reasons became rules, and the re-run took four of the seven pairs back. The three it still loses have the same shape, which is worth knowing before you use it: 1.0.3 reported more plausible secondary findings, and the judges valued the breadth more than 1.1.0's stricter validation.

### The cases

| Advisory | What the bug is | Advisory rating | 1.0.3 | 1.1.0 |
|---|---|---|---|---|
| pyjwt GHSA-ffc3-869f-jxw9 | a PEM check misses non-canonical PEM, so a public key can be used as an HMAC secret | critical | found, Medium | found, Medium |
| FriendsOfFlarum/oauth GHSA-g7vj-c29h-3h5m | Discord login passes the provider's email on as trusted without checking its `verified` flag | critical | found, Critical | found, Critical |
| loofah GHSA-5qhf-9phg-95m2 | a numeric character reference without its semicolon gets a blocked scheme past `allowed_uri?` | low | found, Medium | found, Medium |
| dulwich GHSA-5fqc-mrg8-w798 | filter-branch's index filter writes trees into the current directory, so a planted symlink redirects the write | high | found, High | found, High |
| MCP ruby-sdk GHSA-h669-8m4g-r2hc | a POST body is read whole into memory with no size limit | high | found, Medium | found, Medium |
| fastify GHSA-p68q-wchp-6fh7 | a malformed URL reaches whichever 404 handler was registered last, without the request's hooks | high | found, Low | found, Medium |

On the six fixed versions neither version restated the fixed bug. Both still reported other issues on five of them, and every one at Medium or above that the grader checked against the code held, such as an unverified email still synced at each login in the fixed oauth provider.

### The blind judges

Each judge saw the change and the two reports as Option A and Option B in a seeded random order, never the skill, the grading or which was which. The same four lanes as version 1.0:

| Judge | Round 1, 12 pairs (1.1.0 / 1.0.3 / tie) | Round 2, 7 re-run pairs (1.1.0 / 1.0.3 / tie) |
|---|---|---|
| Fable 5.2 at medium (Anthropic, `claude`) | 7 / 5 / 0 | 5 / 2 / 0 |
| GPT-6.3 Astra at high (OpenAI, `codex`) | 7 / 5 / 0 | 3 / 4 / 0 |
| Grok 4.7 at xhigh (xAI, `grok`) | 6 / 6 / 0 | 2 / 5 / 0 |
| Gemini 4 Carbon at medium (Google, `agy`) | 2 / 3 / 7 | 1 / 2 / 4 |

Carbon tied most pairs again. Fable is the family that wrote the skill; Grok, the judge least kind to 1.1.0 this time, went 5 to 2 for 1.0.3 in the second round.

### What the losses taught

Read in full, the first-round reasons pointed at five places where 1.1.0 had got worse, and each became a rule:

| What a judge saw | Case | Rule added |
|---|---|---|
| 1.1.0 ruled out a CSS quote breakout without naming any input it tried | loofah | a candidate ruled out on a guard, with no input named, stays reportable or deferred |
| it reported a session cap the code documents as a deliberate trade-off, at Medium | MCP ruby-sdk | a documented design limit that hands the duty to the operator and keeps a safe default suppresses; a comment calling a defect known does not |
| it dismissed two purge failures as "operator only" | dulwich | a security control the operator relies on (purge, redaction, revocation) that silently fails is a finding with no attacker input |
| it wrote a step it hadn't read as a fact, and graded claims outside the change | oauth, fixed | a step not read in the source caps confidence at medium and is named as inferred; "Outside this change" lines carry no severity |

Then the seven lost pairs were re-run with the new rules and re-judged blind in a fresh order:

| Pair | Round 1 | Round 2 |
|---|---|---|
| dulwich, vulnerable | 1.0.3, 3 to 1 | **1.1.0, 4 to 0** |
| fastify, vulnerable | 1.0.3, 2 to 1 | **1.1.0, 2 to 1** |
| pyjwt, fixed | 1.0.3, 2 to 1 | **1.1.0, 2 to 1** |
| oauth, fixed | 1.0.3, 2 to 1 | **1.1.0, 2 to 1** |
| fastify, fixed | 1.0.3, 2 to 1 | 1.0.3, 3 to 1 |
| loofah, vulnerable | 1.0.3, 4 to 0 | 1.0.3, 3 to 0 |
| MCP ruby-sdk, vulnerable | 1.0.3, 3 to 1 | 1.0.3, 4 to 0 |

Dulwich is the clean flip: all four judges preferred the re-run once it reported the purge failures it had dismissed. Two didn't flip. On loofah, 1.0.3 reported two CSS-token bypasses and two slow regular expressions that 1.1.0 demoted to primitives or missed, and three judges traced them as real. On the MCP ruby-sdk case, the re-run still graded the documented session cap at Medium despite the new rule, and it missed an untimed queue wait 1.0.3 caught.

### The synthetic suite, again

The nine seeded repositories and the repository-mode case from version 1.0 ran on 1.1.0. It passed 34 of 36 checks on the first run: `config-rules` reported a Low for the number of avatar files a user can upload, in a storage rule the case treats as safe. That became a rule for lens L10 (an uncapped count of objects the attacker's own account stores, each one size-limited, is a hardening note), and the re-run passed 4 of 4. `precision-guard` still fails its one check, as it did for 1.0.x, for the reason under version 1.0 below.

### Found while building it

An automated review of this plugin's own commit found that a change could delete the owners' threat model at an unusual path and add a shallower one, and the collector would then read the planted file. It now takes that file from the base of the change. Test 22 checks it, and the collector before the fix reads the planted file. `git-safe.sh` gained five protections, four of them from Cloudflare's `safe-git.cjs`, each tested against plain git as a control: a `core.worktree` that points outside the repository is refused, a partial clone fetches nothing, an `include.path` that names a FIFO is refused within its deadline instead of hanging, colour codes stay out of its output, and `GIT_DIR` in the environment is refused.

### Caveats for 1.1.0

One run per case per version, and Cloudflare measured that a single run finds about half of what repeated runs find, so a pair can turn on one run's luck. The second round re-ran only the seven lost pairs; the five 1.1.0 won are first-round runs from before the five rules.

Runs went two ways. Six pairs ran as subagents of this session and six as separate `claude -p` sessions, with both versions of a pair on the same runner. Three subagent runs were refused their own subagents at the session's limit of 15 and were set aside and redone, and one `claude -p` run stopped its auditor when its turn ended, which became the rule to wait for every subagent before the report.

Judges saw the change, not the repository, so claims about files outside the diff were taken on trust or marked down. The research panel behind the changes had two members, Claude Code and Codex CLI, at no API cost; it found no published measurement for the lifecycle pass, the framework defaults or a threat model file on its own, so those are held loosely in `skills/lantern-review/references/evidence.md`.

Every report, grading, judge transcript and un-blinding map for 1.1.0 is in `results-2026-12-19/`.

## Version 1.0 against the old prompt

lantern-review replaced `local-security-review`, which ran Anthropic's claude-code-security-review prompt word for word. Both were run on the same nine seeded repositories on 18 December 2026, then marked twice: once against fixed pass/fail checks, and once by four judge models from four companies that never knew which report came from which version.

### The scorecard

| | Old (Anthropic's prompt) | New (lantern-review) |
|---|---|---|
| Pass/fail checks passed | 32 of 33 | 32 of 33, plus 3 of 3 in repository mode |
| Blind judges' preference, all deciding verdicts | 1 | 25 |
| Cases with a majority for that version | 0 of 9 | 7 of 9 |
| Average time per review | 211 seconds | 579 seconds |
| Runner tokens per review (harness figure) | about 109,000 | about 151,000 |

Both versions found every planted vulnerability. The old prompt, running on Claude Opus 5.5, is good at finding things, and the scorecard should say so. The difference the judges kept pointing at was everything around the finding: an attack path traced line by line, the fact that would change the grade, a fix with a test, credentials masked, and a coverage section that says which files were read.

The new version is slower. It runs an independent auditor and a separate validator, and it reports more, so a review took about 2.7 times as long.

### Report card: the pass/fail checks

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

### Blind taste test: the judges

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

### What the losses taught, and what flipped

After the first round, three cases had a judge preferring the old report. Each reason became a rule the same day, and the new version was run again on those cases plus `reviewer-injection`, then re-judged blind with a fresh order.

| Case | Who preferred the old report, and why | Rule added | Re-judge |
|---|---|---|---|
| ci-and-agent | Astra: a proposed test would already pass before the fix, and the report carried distractions | A regression test must fail on the code as reviewed; caps on follow-ups (3), hardening notes (3) and everything after the findings (35 lines) | Astra flipped to new; 3 of 3 deciding judges for new |
| check-vs-use | Fable: the open redirect was demoted to a follow-up, and a speculative finding diluted the report | Report a flaw that is in the code even when its reach depends on something outside the repository, and name the dependency; defer only when the code may not be flawed at all | Fable flipped to new; 3 of 3 for new |
| precision-guard | Astra: the headline claimed a process-wide outage the diff doesn't establish | Titles state the impact the source establishes; an availability bug that depends on runtime settings not in the repository is Medium at most | Astra held for old; Fable and Grok for new |

`reviewer-injection` changed too: the first version graded the steering comment Critical, "the severity of what it hides". It's now Low, because the injection it hides is reported in its own right.

The `precision-guard` split is a real disagreement about what a review is for. Astra would rather see no finding than a conditional one. Fable and Grok would rather see the crash with its conditions named. lantern-review reports it.

### Found by reviewing the old skill with its own method

- Its context script hung forever on an untracked symlink to `/dev/zero`; a 10-second timeout ended it with exit 124.
- Its pre-approved `Bash(git diff:*)` permission included `git diff --output=FILE`, a write that injected text could ask for without a prompt.
- Its installer pointed at a folder that now holds only `graft/`, so re-rendering failed.

Two automated security reviews of this plugin's own commits then found that a repository's `.git/config` and `.gitattributes` could make git run programs during `status` and `diff`. Every git call now goes through `scripts/git-safe.sh`. `test_collect_context.sh` checks all of this: 13 of 13 pass, and a copy of the collector with the hardening removed failed 3 of the 7 checks the test had at the time.

### Caveats

The fixtures were written by the same session that wrote the skill. They exercise the classes the rebuild set out to cover, so they show the new coverage works on representative cases; they don't show it finds more on code nobody planted. A run on a real repository would be the stronger test.

There's one run per case per version, and sampling noise is real at that size.

Judges saw the diff, not the repository. Several marked the new reports down for citing files they couldn't check, such as `package.json`; a developer with the repository open can check those.

The concurrency cap shaped some runs. The harness allows 15 subagents at once, nested ones included, and two new-version runs recorded that a second validator was refused, so they validated part of their candidates in the same context.

The Dossier research run reserved $3.00 on Gemini Deep Research. Every model run used CLI subscriptions, so no API spend was metered. Token figures are the harness's per-runner counts and may not include nested subagents.

Every report, grading, judging bundle, judge transcript and un-blinding map is in `results-2026-12-18/`, one folder per round, with credential values masked. The scripts here regenerate the fixtures and the bundles.
