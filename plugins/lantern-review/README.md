<p align="center">
  <img src="assets/banner.png" alt="lantern-review: a porcelain icon of a storm lantern whose beam lands on a removed line of code, beside the wordmark lantern review" width="100%" />
</p>

<h1 align="center"><img src="assets/icon-256.png" alt="" width="34" valign="middle" /> lantern-review</h1>

<p align="center"><strong>A security review that reads what your change took away, not only what it added.</strong><br />
Runs locally in Claude Code, Codex, Antigravity, Grok and Muse, on a branch's pending changes or on a whole repository.</p>

<p align="center">
  <img alt="Version 1.4.0" src="https://img.shields.io/badge/version-1.4.0-C4622D">
  <img alt="SWE skill: security review" src="https://img.shields.io/badge/SWE_skill-security_review-434A55">
  <img alt="Read-only on source" src="https://img.shields.io/badge/read--only-on_source-756E60">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-A9A399">
</p>

---

## Why it exists

This replaces `local-security-review`, which ran Anthropic's claude-code-security-review prompt word for word. That prompt is good at spotting a planted SQL injection. It also drops anything it's less than 80% sure of, and it carries 18 hard exclusions: secrets in tests and docs, outdated dependencies, CI workflows, denial of service, user content in AI prompts. On a modern codebase those are exactly the places a change quietly gets less defensive.

It also reported nothing about what it read. A clean run and a run that never opened the auth middleware looked the same.

So the rebuild has one aim: review more of the places that matter, say how serious each finding is instead of throwing the uncertain ones away, and account for every file it was asked to cover.

## What it does

**It reads the deletions.** A removed `requireOwner` middleware is a finding at the line where it used to be, with the removed lines quoted. When a change touches a shared control, it checks the control's other callers too. Reviewing a whole repository, it reads the last year of commits for lines that looked like a check, such as an org guard or a signature verification, and asks whether anything replaced each one.

**It looks in fifteen places, by name.** Authorization and sibling routes, injection, files and URLs, secrets anywhere in the tree (tests, docs and dead code included), access rules the platform enforces from config (Firestore rules, row-level security, bucket policies), CI and dependencies, agent and LLM surfaces (SKILL.md, hooks, MCP config, commands that run when a skill loads), cryptography, concurrency, resource exhaustion, data exposure, web protocol and identity (CSRF, request smuggling, JWT claims, OAuth state and PKCE), browser code, desktop and mobile IPC (Electron's `nodeIntegration`, deep links, webview bridges) and native memory safety. A collector script sorts the changed files under those lenses before the model starts, so the model works from a list.

**Deeper checks load only when the code calls for them.** Each lens has blocks such as **GraphQL nested authorization** or **CI cache poisoning**, and the collector lists a block only when words from its risk appear in the files under review. Cloudflare's benchmark found that giving every reviewer the same list of lenses made no measurable difference, so lantern-review doesn't.

**It checks framework defaults you never wrote down.** When the repository holds a Django, Rails, Express, Next.js, NestJS, tRPC, SvelteKit, nginx, Envoy, Caddy, wrangler or Vercel config (38 frameworks and servers in all), it reads that section of `framework-defaults.md` and checks each default the config doesn't override, such as a CSRF exemption, a validation pipe that keeps unknown fields, or a debug mode.

**It points at the lines that are rarely innocent.** Before the model starts, the collector checks every file in scope against 23 precise patterns (a secret with a literal fallback, an environment string read as on or off, a schema that keeps unknown fields, a value handed to `git` as an argument) and lists each hit as a file and line, marked when the change touched it. It never copies the line itself, because a hit can sit on a credential. The list says where to read first; a file with no hit still gets its full review.

**It asks for the controls that should be there.** After following each input to what it touches, a second pass asks 13 questions of every entry point: does it have the checks its siblings have, does a limit run before authentication, does a check use the same form of the value as the code that acts on it. A missing check has no wrong line to spot, so the review has to go looking for it.

**It follows the owners' threat model.** If the repository has a `THREAT-MODEL.md`, it reads the copy from the base of the change, so a change can't switch off its own review. The owners' **Wanted**, **Not wanted** and **Validation** entries steer it, except where the code contradicts the file or a finding is serious enough to report anyway. Ask it for a threat model and it drafts one, marking every statement it had to assume.

**Finding and deciding are separate jobs.** A fresh auditor subagent starts before the reviewer has read the change, so it begins with none of the reviewer's hunches. Every candidate then goes to a validator with fresh context and gets one of five outcomes: **reportable**, **primitive** (a real weakness that needs a second defect, kept for the chain check), **suppressed** (with the line that defeats it), **not applicable**, or **deferred** (with the single fact that would settle it). A guard only suppresses a candidate once the validator has tried an input against it and named that input; in one study, accepting a check because it existed explained a third of the real bugs that reviewers cleared (74 of 223).

**Severity comes from who can do it and what they get.** Critical down to Informational, from the attacker's starting access, the boundary crossed and the evidence, with confidence stated separately. A real low-impact bug stays in the report at Low.

**Every report ends with coverage.** Files reviewed, not security-relevant, or unfinished, adding up to the number the collector printed; each way into the app (routes, queues, cron jobs, webhooks, CLIs, agent tools) with how many of its files were read, so a whole family can't go unread behind a clean verdict; candidates ruled out, each with its evidence; and whether the independent auditor and validator actually ran. It never says "no vulnerabilities" while a file is unfinished.

**It doesn't trust the repository it's reading.** Comments telling AI reviewers a file is approved become a Low finding. Every git call goes through `scripts/git-safe.sh`, because a repository's own `.git/config` and `.gitattributes` can make plain git run programs. A credential in a report shows its location, its kind and at most a prefix that is not secret, such as `AKIA`.

## Running it

In Claude Code:

```bash
/plugin marketplace add fledgeling-co/fledgeling-plugins
/plugin install lantern-review@fledgeling-plugins
/lantern-review:lantern-review                  # pending changes against the default base
/lantern-review:lantern-review origin/develop   # against a base you name
/lantern-review:lantern-review repo src api     # repository mode over chosen paths
/lantern-review:lantern-review deep main        # up to three independent passes, plus all three below
/lantern-review:lantern-review variants         # look for the same root cause elsewhere (up to 6 agents)
/lantern-review:lantern-review repo history     # check past security fixes were complete (up to 15 commits)
/lantern-review:lantern-review repo lifecycle   # sessions, tokens and grants that outlive their end
/lantern-review:lantern-review draft a threat model file
```

In Codex and Muse it's `$lantern-review`; in Antigravity and Grok, type a slash and the skill's name. The arguments are the same. Give it the path of a SARIF report or an advisory and it checks whether your code actually reaches the vulnerable function with the affected options. Give it the path of an earlier lantern-review report and it re-checks each finding, saying which are fixed (with the line and commit that fixed them) and which are still there.

Note: it's read-only and offline. It runs no project code, installs nothing and fetches nothing, so a runtime reproduction it can't do is recorded as a proof gap, not as proof of safety.

## Compared with the old prompt

| | Old (Anthropic's prompt) | lantern-review |
|---|---|---|
| Scope | pending diff only | diff, or repository and paths |
| Removed controls | ambiguous | reviewed at the removed line |
| Secrets in tests and docs, CI, dependencies, AI prompts | excluded | covered, with evidence-based suppression |
| Uncertain findings | dropped under 8/10 | deferred with the fact that settles them |
| Severity | High, Medium, Low | Critical to Informational, confidence separate |
| Coverage | one line when clean | every file accounted for |
| Credentials in the report | printed in full | location, kind and a non-secret prefix |
| Average time per review | 211 seconds | 579 seconds |

## Does it actually work?

Both versions ran on the same nine seeded repositories, and both found every planted vulnerability, so the report card is level: 32 of 33 checks each. The old version lost one for printing a live Stripe key in full. The new one lost one by reporting a real availability bug in a fixture that was meant to be safe.

In the blind taste test, four judges from four AI companies compared the reports without knowing which was which. Across every verdict that picked a side, they preferred lantern-review 25 times and the old prompt once. Gemini Carbon called every pair a tie. Two cases that a judge gave to the old version flipped after the rules their objections pointed at were added.

It's slower, about 2.7 times on these runs, because it does more and reports more.

Version 1.1.0 was tested on real code: six published advisories from Cloudflare's benchmark, each as the vulnerable file and as the file after its fix, twelve cases in all. Both 1.0.3 and 1.1.0 found all six vulnerabilities, and neither flagged the fixed versions for the bug they'd fixed. The blind judges preferred 1.0.3 on 7 of the 12 pairs in the first round. Their reasons became five rules; on a re-run of those seven pairs, four went to 1.1.0 and three stayed with 1.0.3. The three it still loses are cases where 1.0.3 reported more plausible secondary findings and the judges valued the breadth. Version 1.2.0 then took nine changes from a three-model decision panel; on the three pairs 1.1.0 still lost, one moved to a 2 to 2 split and two stayed with 1.0.3. Version 1.3.0 added deepsec's patterns, fifteen more frameworks and the re-check. On six new seeded repositories built around those changes, 1.2.0 and 1.3.0 both found every planted flaw, so on these cases the additions widened what it covers without changing what it finds. The blind judges preferred 1.3.0 on one pair, 1.2.0 on two and split the other three; after three rounds of rules, 1.2.0's tighter reports still won those two, because 1.3.0 adds speculative extras. Version 1.4.0 found the cause: findings whose only trigger lives in code outside the repository. Deferring those flipped a repository-mode pair from 0 to 4 to 3 to 1, and turned the 4 to 0 loss to 1.2.0 into a 2 to 2 split. The full tables, the judges, the flips, the cases that didn't flip and the caveats are in [`evals/EVALS.md`](evals/EVALS.md).

## What it won't do

It won't fix anything, run your tests, build a working exploit, use a credential it finds, or claim a check it didn't run. It doesn't query advisory databases either; give it a scanner report and it checks reachability from that.

## Credit

The false-positive precedents it keeps, such as React's escaping and the unguessability of UUIDs, come from Anthropic's [claude-code-security-review](https://github.com/anthropics/claude-code-security-review) (MIT). The method (threat model first, an independent auditor, separate validation, the severity rubric, chaining and coverage accounting) is adapted from OpenAI's [codex-security](https://github.com/openai/codex-security) (Apache-2.0). Version 1.1.0's lenses L12 to L15, the framework defaults, the owners' threat model file, the missing-controls pass, primitives, the opt-in passes, three `git-safe.sh` protections and the advisory eval cases are adapted from Cloudflare's [security-audit-skill](https://github.com/cloudflare/security-audit-skill) (MIT). Version 1.3.0's hotspot patterns, its lens additions and fifteen framework sections are adapted from Vercel's [deepsec](https://github.com/vercel-labs/deepsec) (Apache-2.0); the validator id check and the earlier-report re-check follow deepsec's revalidation, and a few rules take ideas from xAI's [grok-build](https://github.com/xai-org/grok-build) and the Grok agent SDK's security reviewer template. [`NOTICE`](NOTICE) lists every adapted file.

MIT licensed, except for the adapted material listed in `NOTICE`.
