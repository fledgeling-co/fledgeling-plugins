---
title: "Matching design feedback to a mock's fidelity"
run_id: dr_758fbeb064edcfe1
question: "What does the evidence say about matching design feedback to a prototype's fidelity: does high-fidelity or polished-looking prototyping draw reviewers toward surface visual details (spacing, colour, alignment) rather than structure, flow and content, and what do design-critique practices recommend for scoping feedback on a mock that shows intended behaviour rather than final visuals?"
provider: local
tier: fast
archetype: academic
sources: 7
estimated_cost_usd: 0.00
completed: 2026-12-03T06:20:45.251Z
---
# Matching design feedback to a mock's fidelity

## Executive Summary

- (Medium confidence, dated source) Low- and high-fidelity web prototypes uncovered usability issues equally well in a 2x2 study (Walker, Takayama and Landay, HFES 2002) [https://leilatakayama.org/downloads/Takayama.Prototypes_HFES2002_prepress.pdf]. The study is from 2002, so treat it as foundational rather than current.
- (Low confidence, practitioner sources) Polished screens pull reviewers toward tactical comments (colour, spacing) and away from flow and structure [https://miro.com/wireframe/low-fidelity-vs-high-fidelity-wireframes]; practitioners recommend stating the fidelity and the feedback wanted before a review [https://uxmagic.ai/blog/low-fidelity-vs-high-fidelity]. No controlled study measuring that shift was found.
- (Medium confidence) Generative AI has made high fidelity cheap, which reopens the old fidelity guidance [https://doi.org/10.1145/3815553].

## Detailed Findings

Rudd, Stern and Isensee framed the debate in 1996: low fidelity depicts concepts, alternatives and layouts and suits early qualitative evaluation, while high fidelity models interaction [https://dl.acm.org/doi/abs/10.1145/223500.223514]. The source is 30 years old and is cited here for the framing only.

Walker, Takayama and Landay found no difference in the number of usability issues found by fidelity [https://leilatakayama.org/downloads/Takayama.Prototypes_HFES2002_prepress.pdf]. A practitioner reading of the same study reports 1,270 comments and 169 distinct issues, and reads it as both levels finding about as many problems, not the same ones [https://ulric.studio/insights/wireframes-that-survive] (undated source).

Practitioner guidance, undated, says high fidelity shown early draws stakeholders to what they see rather than what matters [https://miro.com/wireframe/low-fidelity-vs-high-fidelity-wireframes], that each shared design should carry its fidelity and the feedback wanted [https://uxmagic.ai/blog/low-fidelity-vs-high-fidelity], and that structural reviews look at hierarchy, content, navigation, components, states and task logic [https://usability.yale.edu/ux/build/design-documentation/wireframes].

<INFERENCE from="https://leilatakayama.org/downloads/Takayama.Prototypes_HFES2002_prepress.pdf, https://miro.com/wireframe/low-fidelity-vs-high-fidelity-wireframes, https://usability.yale.edu/ux/build/design-documentation/wireframes">For a high-fidelity mock whose purpose is to show intended behaviour, a feedback filter that keeps structure, flow, content, states and wording, and parks spacing and polish, loses little: the issue-finding power does not depend on visual polish, and the polish is where reviewers' attention drifts.</INFERENCE>

## Evidence Table

| Claim | Source | Date | Type |
|---|---|---|---|
| Fidelity did not change issue count | https://leilatakayama.org/downloads/Takayama.Prototypes_HFES2002_prepress.pdf | 2002 | Peer-reviewed |
| Low vs high fidelity framing | https://dl.acm.org/doi/abs/10.1145/223500.223514 | 1996 | Magazine article |
| AI makes high fidelity cheap | https://doi.org/10.1145/3815553 | 2026 | Magazine article |
| Polish draws tactical feedback | https://miro.com/wireframe/low-fidelity-vs-high-fidelity-wireframes | undated | Practitioner |
| State fidelity and feedback wanted | https://uxmagic.ai/blog/low-fidelity-vs-high-fidelity | undated | Practitioner |
| What a structural review covers | https://usability.yale.edu/ux/build/design-documentation/wireframes | undated | University guide |
| 1,270 comments, 169 issues | https://ulric.studio/insights/wireframes-that-survive | undated | Practitioner |

## Knowledge Gaps

No controlled study was found that measures reviewers shifting to cosmetic comments on higher-fidelity prototypes; that claim rests on practitioner guidance. The Rudd paper's body was not read in full.

## Recommended Next Steps

Read Rudd et al.'s Table 1 in full, and look for recent work on feedback from AI-generated high-fidelity prototypes following Hundhausen 2026.
