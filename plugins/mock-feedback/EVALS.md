# mock-feedback: evals

Built on 3 December 2026 through `create-skill:create-skill`, after one real triage of a 248-line review of a high-fidelity web mock (133 items). The real document stays private; every eval here uses fictional products and people.

## How it was tested

Four fictional feedback documents, each run once with the skill and once with no skill, by separate agents on Claude Opus 5.5. An independent grader agent marked every check passed or failed with quoted evidence (`runs/iteration-1/*/*/grading.json`), and a blind panel judged the anonymised pairs.

| Eval | What it tests | Items |
| --- | --- | --- |
| tallow-labelled-seams | AI sections labelled as such | 29 |
| harbour-no-seams | Everything in one numbered list; who said what has to come from the tells | 20 |
| quill-builder-guidance | The builder's own guidance attached, including a decision the feedback asks to reverse | 14 |
| ledgerly-labelled-seams | A fresh labelled source, replacing tallow | 21 |

**Tallow is excluded from the totals.** Its source is the worked example in `references/example.md`, so a run with the skill could copy the answer, and the agent running it said so. Ledgerly replaced it. Tallow's results are still in the table below for the record.

## Checks (iteration 1)

| Eval | With the skill | No skill |
| --- | --- | --- |
| harbour-no-seams | 10/10 | 6/10 |
| ledgerly-labelled-seams | 9/10 | 6/10 |
| quill-builder-guidance | 6/7 | 5/7 |
| **Total, three clean evals** | **25/27 (93%)** | **17/27 (63%)** |
| tallow-labelled-seams (excluded) | 10/10 | 5/10 |

Where the baseline lost points, it was usually by keeping the AI's additions as changes to make: demo-data mismatches, locale and currency notes, the redesign recommendations and visual polish all sat in its action lists. Its triages also ran long: 1,545 words for Ledgerly against 517 with the skill.

### The two misses, and the rules they became

- **Quill: a new feature became a decision.** The run put "add scheduled publishing" under decisions for the builder instead of keeping it as Pat's change. Rule added: a request for a new capability is a change, not a decision. The rerun (iteration 2) fixed that and promoted a different change ("remove the Owner filter") to a decision because of the agent's own worry about shared libraries. Second rule added: a decision has to come from the person, never from the triager's concern. Iteration 3 kept both as Pat's changes and left decisions empty, with one line saying so.
- **Ledgerly: one visual inconsistency kept, another parked.** The run kept "Export icon drawn two ways" as a change while parking "Approve button coloured two ways" right next to it. Rule added: visual inconsistency between screens is polish; inconsistent names and copy are wording. The rerun parked both.

The grader re-scored both reruns on every check: Quill 7 of 7 (iteration 3) and Ledgerly 10 of 10 (iteration 2), which takes the three clean evals to 27 of 27. Its notes on those reruns are worth keeping: Quill's checks don't name the card-height item, which the rerun kept as Pat's "denser list" change (layout or polish is arguable), and two Ledgerly checks would pass weaker output, since "Approve all handled" is satisfied by restating the worry and "all items accounted for" doesn't catch a keep turned into a remove.

### Checks that can't tell the two apart

The grader flagged these as passing in both configurations, so they measure the model rather than the skill: both decision checks in tallow and ledgerly, all three attribution checks in harbour (the source names Sam or cites a WCAG clause on exactly those items, so they're easy), every "all items accounted for" check, the sidebar check in quill and the 400-word cap. The skill's advantage shows on the checks about what stays out of the change list, which is the job it exists for. The harder attribution cases in harbour (two click-only bugs with no marker) carry no check yet, and both configurations handled them differently: the skill gave them to Sam because a screenshot review can't click, and the baseline set them aside as unattributable. That reasoning is now a tell in `references/attribution.md`.

## Blind panel (iteration 1)

`scripts/judge_panel.sh` from create-skill, frontier tier of the Fledgeling model roster, over the three clean pairs (`runs/iteration-1/blind/`). Judges saw the source, the task and two triages labelled A and B in seeded-random order, and were asked which better serves the person sending it to the builder; they weren't told either was a baseline.

| Lane | Model | Harbour | Ledgerly | Quill |
| --- | --- | --- | --- | --- |
| fable (Anthropic) | claude-fable-5-2 | skill | skill | skill |
| argon (Google) | gemini-4-neon-xhigh (fallback) | skill | skill | skill |
| carbon (Google) | gemini-4-carbon-medium | skill | skill | skill |
| wonder-full (Meta) | muse-wonder-full-1.0 | skill | skill | skill |
| astra (OpenAI) | gpt-6.2-astra | failed | failed | failed |

12 of 12 verdicts for the skill. The Anthropic lane shares a family with the model that wrote both triages, so it's recorded and left out of the majority: 9 of 9 from the other families. The OpenAI lane failed on every bundle (one expired session, then a usage limit until 9 December) and is counted as missing, not as a vote.

## Cost

No API money. The runs and judges used subscription quota on the CLIs. Per run, the skill averaged 151,350 tokens and 199 seconds against 115,818 tokens and 118 seconds with no skill (`runs/iteration-1/benchmark.md`); the difference is mostly the ledger, the coverage check and the voice lint. The research for the mock policy used Dossier's free local loop (`docs/deep-research/2026-12-03-fidelity-and-feedback.md`, 7 sources, citations verified) plus two research corpora already in this marketplace; no paid panel was bought.

## What isn't proven

- **Fictional sources.** The fixtures are short (14 to 29 items) and cleaner than a real AI write-up. The one real run, at 133 items, was done by hand while the skill was being designed, not by the skill.
- **One run per configuration.** No repeats, so run-to-run variance isn't measured.
- **The grader is the same family as the writer.** The blind panel is the out-of-family check.
- **Discovery was mostly answered from the conversation the skill came out of.** Only the icon direction was asked; the user picked "a marked-up mock".

The next useful test is a long, messy real document with no labelled seams, triaged by the skill and checked by the person who gave the feedback.
