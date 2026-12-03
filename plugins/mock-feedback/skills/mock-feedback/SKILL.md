---
name: mock-feedback
description: Distill feedback on a design mock into a short triage the CTO or design lead can act on. Takes the write-up an agent made from someone's own walkthrough (a recording, a call, a chat) together with the review an LLM produced from screenshots, works out which points the person actually raised and which the model added, drops the pixel-level polish a mock is not for, merges what shares a cause, groups the rest as global or by page, surfaces the decisions only the CTO can make, and lists everything else as deliberately left out with a one-line reason, so nothing is silently lost. Use whenever someone has a long feedback document on a mock or prototype and wants it sorted, cut down, triaged, made succinct, split into "what I said" and "what the AI added", or turned into something to send to whoever builds it, even if they never say "triage". Also use when a feedback write-up reads as if an AI padded it, or when the person asks "what in this actually matters?". Not for reviewing the mock yourself (design-review:design-review), for the builder's side of answering the feedback with a questionnaire (feedback-panel:feedback-panel), or for making the changes.
---

# Mock feedback

A mock shows how a product will work: its structure, flows, content, states and words. It is not
the finished look, so feedback about spacing and alignment spends hours on something that will be
thrown away. Feedback documents on mocks now arrive pre-processed by AI twice over: an agent turns
the person's walkthrough into tidy prose, and a model reviews the screenshots and adds its own
findings, written in the same confident voice. The result is long, and the person's real points sit
among dozens the model added by treating the mock as a production build.

This skill turns that document into a triage of roughly a page. The reader is whoever builds the
mock, usually the CTO (chief technology officer). The person who gave the feedback should recognise every one of their own
points in it, and see that nothing they said was dropped without a reason.

## What you produce

One markdown file beside the source, named `<SOURCE-STEM>-triage.md` unless the person names it,
with exactly these sections and nothing before the first one but the title:

```
# <Person>'s feedback on <the mock>, sorted

## Decisions for you
## Part 1: what <Person> raised (N items)
### Global
### <Page> …
## Part 2: what the AI likely added, still worth doing (N items)
## Fix as we go in production
## Deliberately left out
### <group> …
```

Plus a coverage ledger, `<SOURCE-STEM>-triage.coverage.md`, mapping every source item to where it
went. `references/output-format.md` has the full template and the rules for each section;
`references/example.md` is a worked example, source and triage, to compare against.

Write it to the length the content needs and no more: a typical 100-item source becomes about
60 bullets. No introduction, no summary, no "how this was sorted" section. The person who asked
already knows; the reader needs the items.

## How to do it

### 1. Read everything first

Read the whole source, then any context the person gives you: chat messages, the builder's own
guidance about what the mock is for, an earlier triage. Find where the document marks its own
seams: sections such as "Additional issues (not raised in the walkthrough)", "Recommendations" or
"Localisation" are usually the model's, and named sections ("Jo's feedback: Home") are usually the
person's. Treat those labels as evidence, not proof. The walkthrough sections were also written by
an agent, and a table like "Bugs to fix first" usually mixes both.

Then open `references/mock-policy.md`. It holds the default policy for what a mock review is for.
If the builder has stated their own (a message like "the mock is not for pixel peeping"), that
wins; quote it in the ledger's header so the reader can see which policy you applied.

### 2. Number every item

```bash
python3 scripts/coverage.py extract SOURCE.md -o SOURCE-triage.coverage.md
```

This writes one line per bullet, numbered item and table row, with its section. It is the
contract that nothing gets lost: by the end, every line carries a disposition. If the source is
prose rather than lists, split it into items by hand in the same format before going on.

### 3. Decide who raised each item

Mark each item `human` or `ai` using the tells in `references/attribution.md`. In brief: the
person's points are reactions from using the mock (they disliked something, could not find it,
did not understand it, want it kept) and product calls that need knowledge of customers. The
model's points come from sweeping every screen against a rule: names compared across screens,
counts and dates checked against each other and a calendar, standards cited, "one pattern
everywhere" recommendations, and diagnoses of how the mock was built.

When a person's point arrives with a model-written example or diagnosis attached ("for example,
'Share price +6.2% · 2nd of 5'", "looks like a hard-coded route"), it stays theirs. State their
point and drop the attached wording, or mark it once as the model's suggestion.

### 4. Apply the mock policy

Sort every item into one of five places:

- **Decisions for you**: product-direction calls the person made that change how the product
  behaves or conflict with the current design, questions they put to the builder directly, and
  questions already open elsewhere. Each says what the person wants, which surfaces it touches and
  what the options are. Three or four at most; a decision about spacing is not a decision.
  A decision has to come from the person: something they asked the builder, or a call they made
  about how the product behaves that the current design contradicts. Never promote one of their
  changes to a decision because of your own worry about it ("removing this filter affects other
  users"); state the change, and put the worry in its bullet if it matters. A request for a new
  capability (scheduled publishing, an invite flow) is a Part 1 change too.
- **Part 1 or Part 2**: changes to structure, flow, navigation, content, states, wording and
  product behaviour. Part 1 holds the person's; Part 2 holds the model's that still matter.
- **Fix as we go in production**: visual polish (spacing, alignment, button styles, overlaps,
  truncation, small glitches), including visual inconsistency between screens such as a button
  coloured two ways or an icon drawn two ways. Inconsistent names and copy are wording and stay in
  the Parts. Kept in one paragraph so nothing is lost and nothing is worked on now.
- **Deliberately left out**: everything else, each with a one-line reason. The usual groups are in
  `references/mock-policy.md`: mock tooling, demo data, production-only requirements such as
  localisation, unsupported or unmeasured claims, redesigns beyond what the person asked, things
  already in the mock, and calls the builder has already made.
- **context**: lines that describe the product rather than ask for a change. They go in the
  ledger only.

When the person's taste contradicts something the builder explicitly decided, put it under
"Deliberately left out" with the builder's decision as the reason, rather than raising it again.

### 5. Merge, then group

Merge items that share a cause into one bullet: three links that all open the wrong old screen are
one fix. Merge items about the same component on two or more pages into one Global bullet. Merge
two or more small changes on one page into one bullet. Record each merge in the ledger as
`merged:Snnn`, pointing at the item that carries it.

Group Part 1 as Global, then one heading per page in the mock's own navigation order and names.
Group Part 2 the same way, or by kind (wording, page fixes) when it is short.

### 6. Write it short

Every bullet starts with the change, in the builder's terms: "Merge the two Routines pages", not
"Jo felt there was some confusion around…". One line where the change allows it; two at most.
Quote on-screen text exactly, in quotation marks, so the builder can search for it. Keep the
reason only when the change is not self-explanatory. Use the person's spelling conventions and the
mock's names for things.

Route the prose through `agent-voice:agent-voice` (written-document register) when it is
installed, and run its lint on the file. Its hard checks must pass.

### 7. Check it

```bash
python3 scripts/coverage.py check SOURCE-triage.coverage.md SOURCE-triage.md
```

It fails on any item without a disposition, a merge into an item that does not exist, a missing or
out-of-order section, a Part heading whose "(N items)" disagrees with its bullets, and a
left-out bullet with no reason. Fix and rerun until it passes; then read the triage once as the
person who gave the feedback and ask whether any point of theirs is missing or reworded into
something they did not mean.

## When the person asks for changes

People iterate on these. The common requests, and what each means:

- "More succinct": cut reasons that restate the change, merge further, drop the model's example
  wording. Never cut an item; move it to "Deliberately left out" if it does not earn a bullet.
- "Group where possible": merge by cause and component (step 5), not just by page.
- "Separate what a person said from what the AI said": that is Parts 1 and 2; make the split by
  the tells in `references/attribution.md`, not by the document's section labels alone.
- "Don't comment on how it looks" or similar builder guidance: re-apply step 4 with that guidance
  as the policy, moving polish out of the Parts and into "Fix as we go".
- "Include everything else from the original": every ledger line must already have a place; check
  the "Deliberately left out" groups cover each left-out line, and add a group where they do not.

## Where this sits

- `feedback-panel:feedback-panel` is the builder's next step: it takes feedback, gets readings from
  several model families, and hands the author a questionnaire to answer. The "Decisions for you"
  section is good input for it.
- `design-review:design-review` reviews a rendered UI. Use it to produce a review, not to sort one.
- `agent-voice:agent-voice` governs how the triage reads.

The evidence behind the attribution tells and the mock policy is in `references/evidence.md`.
