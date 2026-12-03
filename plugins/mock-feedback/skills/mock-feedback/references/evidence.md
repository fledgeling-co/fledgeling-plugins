# Evidence

What each rule in this skill rests on. Sources are the research exported to
`docs/deep-research/` in this plugin, two research corpora already in this marketplace, and one
real triage run whose details stay private.

## Why the model's review gets filtered rather than trusted

- **LLM feedback on UI mockups is roughly 40% wrong.** In a CHI 2024 study of heuristic feedback on
  UI mockups, GPT-4 reached precision 0.603, recall 0.380 and F1 0.466 against a constructed issue
  set, against precision 0.829 for an average human evaluator; human raters' agreement on whether
  feedback was accurate was Fleiss' κ = 0.112. (Duan et al., CHI 2024, as cited in
  `plugins/design-review/docs/deep-research/panel-openai-gpt56.md`.) This is why Part 2 keeps only
  the model's points that still change the mock, and why unsupported claims are left out with a
  reason rather than kept on trust.
- **Model judges inflate and bias.** LLM judges show position, verbosity and self-enhancement
  biases (Zheng et al., NeurIPS 2023), and one root cause can produce many reported findings
  (ReDeCheck's report inflation), both cited in the same design-review corpus. This is why step 5
  merges by cause before counting anything.
- **Multimodal judges accept claims the image contradicts** (perceptual judgment bias, cited in the
  design-review corpus). This is why "looks below the contrast ratio" with no element named is left
  out.

## Why polish is parked

- **Fidelity does not change how many issues a prototype surfaces.** Walker, Takayama and Landay
  (HFES 2002) found low- and high-fidelity web prototypes equally good at uncovering usability
  issues. The study is dated; it is cited as foundational, not current.
  (`docs/deep-research/2026-12-03-fidelity-and-feedback.md`)
- **Polish pulls reviewers toward surface.** Practitioner guidance says high fidelity draws
  stakeholders to what they see rather than what matters, and recommends stating the fidelity and
  the feedback wanted before a review. No controlled study measuring that shift was found, so this
  is practitioner evidence. (Same report.)
- **AI has made high fidelity cheap** (Hundhausen, Interactions 2026, same report), which is how a
  mock built to show behaviour ends up reviewed as if it were the finished look.
- **A builder's own guidance.** The default policy paraphrases a CTO telling a co-founder that a
  mock "is not for pixel peeping", because tweaking it spends hours on something that will be
  thrown away and polish is fixed as the product is built.

## Why the person's points are told apart by how they were found

- **Voice is not the tell.** Both halves of the source are machine-written, and the tells of AI
  writing (inflated significance, rule of three, uniform structure) describe how text is written,
  not who noticed a problem. (`plugins/agent-voice/skills/agent-voice/references/ai-writing-signs.md`)
  The attribution tells therefore look at discovery: reaction from use and customer knowledge for a
  person, rule-based sweeps across screens for a model.

## What the real run showed

On 3 December 2026 a 248-line feedback document on a high-fidelity web mock (133 items by
`coverage.py extract`) was triaged by hand, and the person who asked iterated on it six times. Each
request became a rule here:

| Request | Rule |
| --- | --- |
| "Find the items that actually matter and group as global or by page" | Steps 4 and 5; the section shape |
| "Separate what an LLM would raise from what a human would" | Parts 1 and 2; `attribution.md` |
| "More succinct wherever possible" and "group issues where possible" | Step 6; merge by cause and component |
| The builder's "not for pixel peeping" message | `mock-policy.md`; the fix-as-we-go paragraph |
| "Remove the section before Decisions" | No introduction |
| "Incorporate everything else that was in the original" | The coverage ledger and its check |

The first draft also asserted that the mock's navigation could already show labels; it could not,
because the builder had removed that control. That is why "already decided" and "already in the
mock" items name the decision or the place, and why claims about the mock get checked against the
mock rather than recalled.
