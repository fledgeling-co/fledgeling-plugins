<p align="center">
  <img src="assets/banner.png" alt="lantern-review: a porcelain icon of a storm lantern whose beam lands on a removed line of code, beside the wordmark lantern review" width="100%" />
</p>

<h1 align="center"><img src="assets/icon-256.png" alt="" width="34" valign="middle" /> lantern-review</h1>

<p align="center"><strong>A security review that reads what your change took away, not only what it added.</strong><br />
Runs locally in Claude Code, Codex, Antigravity, Grok and Muse, on a branch's pending changes or on a whole repository.</p>

<p align="center">
  <img alt="Version 1.0.3" src="https://img.shields.io/badge/version-1.0.3-C4622D">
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

**It reads the deletions.** A removed `requireOwner` middleware is a finding at the line where it used to be, with the removed lines quoted. When a change touches a shared control, it checks the control's other callers too.

**It looks in eleven places, by name.** Authorization and sibling routes, injection, files and URLs, secrets anywhere in the tree (tests, docs and dead code included), access rules the platform enforces from config (Firestore rules, row-level security, bucket policies), CI and dependencies, agent and LLM surfaces (SKILL.md, hooks, MCP config, commands that run when a skill loads), cryptography, concurrency, resource exhaustion and data exposure. A collector script sorts the changed files under those lenses before the model starts, so the model works from a list.

**Finding and deciding are separate jobs.** A fresh auditor subagent starts with none of the reviewer's hunches. Every candidate then goes to a validator with fresh context and gets one of four outcomes: **reportable**, **suppressed** (with the line that defeats it), **not applicable**, or **deferred** (with the single fact that would settle it). Nothing is dropped for being uncertain, and nothing is suppressed because a test file name looked harmless.

**Severity comes from who can do it and what they get.** Critical down to Informational, from the attacker's starting access, the boundary crossed and the evidence, with confidence stated separately. A real low-impact bug stays in the report at Low.

**Every report ends with coverage.** Files reviewed, not security-relevant, or unfinished, adding up to the number the collector printed; candidates ruled out, each with its evidence; and whether the independent auditor and validator actually ran. It never says "no vulnerabilities" while a file is unfinished.

**It doesn't trust the repository it's reading.** Comments telling AI reviewers a file is approved become a Low finding. Every git call goes through `scripts/git-safe.sh`, because a repository's own `.git/config` and `.gitattributes` can make plain git run programs. Credentials in a report show their first and last four characters only.

## Running it

In Claude Code:

```bash
/plugin marketplace add fledgeling-co/fledgeling-plugins
/plugin install lantern-review@fledgeling-plugins
/lantern-review:lantern-review                  # pending changes against the default base
/lantern-review:lantern-review origin/develop   # against a base you name
/lantern-review:lantern-review repo src api     # repository mode over chosen paths
/lantern-review:lantern-review deep main        # up to three independent passes
```

In Codex and Muse it's `$lantern-review`; in Antigravity and Grok, type a slash and the skill's name. The arguments are the same. Give it the path of a SARIF report or an advisory and it checks whether your code actually reaches the vulnerable function with the affected options.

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
| Credentials in the report | printed in full | first and last four characters |
| Average time per review | 211 seconds | 579 seconds |

## Does it actually work?

Both versions ran on the same nine seeded repositories, and both found every planted vulnerability, so the report card is level: 32 of 33 checks each. The old version lost one for printing a live Stripe key in full. The new one lost one by reporting a real availability bug in a fixture that was meant to be safe.

In the blind taste test, four judges from four AI companies compared the reports without knowing which was which. Across every verdict that picked a side, they preferred lantern-review 25 times and the old prompt once. Gemini Carbon called every pair a tie. Two cases that a judge gave to the old version flipped after the rules their objections pointed at were added.

It's slower, about 2.7 times on these runs, because it does more and reports more. The full tables, the judges, the flips, the one case that didn't flip and the caveats are in [`evals/EVALS.md`](evals/EVALS.md).

## What it won't do

It won't fix anything, run your tests, build a working exploit, use a credential it finds, or claim a check it didn't run.

## Credit

The false-positive precedents it keeps, such as React's escaping and the unguessability of UUIDs, come from Anthropic's [claude-code-security-review](https://github.com/anthropics/claude-code-security-review) (MIT). The method (threat model first, an independent auditor, four-way validation, the severity rubric, chaining and coverage accounting) is adapted from OpenAI's [codex-security](https://github.com/openai/codex-security) (Apache-2.0). [`NOTICE`](NOTICE) lists every adapted file.

MIT licensed, except for the adapted material listed in `NOTICE`.
