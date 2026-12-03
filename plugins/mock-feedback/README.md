<p align="center">
  <img src="assets/banner.png" alt="mock-feedback: a mock page with margin notes, three struck through and two circled in orange, beside the wordmark and the line: turns an AI-padded review of a mock into one page the builder can act on" width="100%">
</p>

<h1 align="center"><img src="assets/icon-256.png" alt="" width="34" valign="middle" /> mock-feedback</h1>

<p align="center"><strong>One page from an AI-padded review of a mock.</strong><br />
A skill for Claude Code that separates what you said from what the AI added, parks the polish, and drops nothing silently.</p>

<p align="center">
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-C4622D">
  <img alt="Checks: 27 of 27 with the skill, 17 of 27 without" src="https://img.shields.io/badge/checks-27%2F27_vs_17%2F27-434A55">
  <img alt="Blind panel: 12 of 12 verdicts" src="https://img.shields.io/badge/blind_panel-12%2F12-434A55">
</p>

Feedback on a design mock now tends to arrive written by AI twice. An agent turns someone's walkthrough into tidy prose, then a model reviews the screenshots and adds its own findings in the same confident voice. The result is long, and the person's real points sit among dozens the model added by treating the mock as a finished product: weekdays that don't match the calendar, a contrast ratio it estimated, a toolbar that exists so reviewers can switch states.

This skill turns that document into roughly a page the builder can act on. I built it after triaging a real 248-line review of a high-fidelity mock by hand; it took six rounds of "shorter", "group these", "separate what I said from what the AI added" and "you missed things from the original" to get right, and each of those requests is now a rule.

## What it does

1. **Numbers every item** in the source with `scripts/coverage.py`, so there's a ledger of what has to end up somewhere.
2. **Works out who raised each point** by how it was found, not by how it reads (both halves are machine-written). A person reacts to what they used and knows their customers; a model sweeps every screen against a rule.
3. **Applies a mock policy**: structure, flow, content, states and wording stay; spacing, alignment and visual glitches are parked in one "fix as we go" paragraph; demo data, mock tooling, production-only work and unsupported claims are left out with a reason each. When the builder has said what the mock is for, that wins.
4. **Merges what shares a cause** and groups the rest as global, then by page.
5. **Raises the few decisions** only the builder can make, and only when the person asked or made a call the design contradicts.
6. **Checks itself**: `coverage.py check` fails if any item has no place, a section is missing, a count is wrong or a left-out item has no reason.

The output has five sections and no introduction: decisions, what the person raised, what the AI added that still matters, fix as we go, and deliberately left out.

Invoke it with `/mock-feedback:mock-feedback`, or ask to have mock feedback sorted, cut down or split into what you said and what the AI added.

## What it doesn't do

- Review a mock itself (`design-review:design-review` does that).
- Run the builder's reply loop with questions back to the author (`feedback-panel:feedback-panel`; the decisions section is good input for it).
- Make the changes.

## Does it actually work?

Tested on three fictional feedback documents (one with clearly labelled AI sections, one with everything mashed into a single list, one with the builder's guidance attached), each run with the skill and without any skill.

| | With the skill | No skill |
| --- | --- | --- |
| Checks passed | 25 of 27 (93%), 27 of 27 after two fixes | 17 of 27 (63%) |
| Blind judges preferring it | 12 of 12 verdicts | 0 of 12 |
| Typical length | 230 to 520 words | 250 to 1,545 words |

The judges were four model lanes (Anthropic, two Google, Meta) reading anonymised pairs without knowing either was a baseline; the three outside the Anthropic family split 9 to 0. The OpenAI lane didn't vote because it had hit a usage limit. The skill costs more to run: about 151k tokens and 3 minutes a run against 116k and 2 minutes without it, mostly the ledger and the checks.

Full tables, the two rules the evals added, and what the checks can't see: [EVALS.md](EVALS.md).

## Install

```bash
/plugin marketplace add fledgeling-co/fledgeling-plugins
/plugin install mock-feedback@fledgeling-plugins
```

`scripts/coverage.py` needs Python 3 only.
