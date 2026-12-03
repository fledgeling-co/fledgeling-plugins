# What a mock review is for

The default policy, used when the builder has not stated their own. It comes from a CTO's guidance
to a co-founder about a high-fidelity web mock, paraphrased: the mock is there to show how the
product will be implemented, not for pixel peeping. Tweaking it for hours is time spent on
something that gets thrown away, a customer will not notice a footer with slightly too much white
space, and polish gets fixed as the product is built.

If the builder gives their own guidance, quote it at the top of the coverage ledger and apply it
in place of this one.

## Keep (Parts 1 and 2)

| Kind | Examples |
| --- | --- |
| Structure and navigation | Merge two pages; fold one page into another; a detail page that loses the sidebar or the way back |
| Flow and behaviour | What a button opens; what happens after approve; nothing approvable while truncated |
| Content | Remove a sentence, a label, a stamp; add a missing section; what a headline should say |
| States | Empty, loading, error and done states; showing a feature only once it is set up |
| Wording | Plain verbs; one name per thing; past-tense confirmations; no internal jargon |
| Product direction | What the product does on its own versus what waits for a person |
| New capabilities | Scheduled publishing, an invite flow, a live preview: Part 1 changes unless the person handed the call to the builder |

## Fix as we go in production (one paragraph)

Spacing and gaps, alignment between cards, button styles, a colour or icon drawn two ways on two
screens, overlaps and peeking illustrations,
truncated labels, toasts and badges that overlap controls, hover states, small visual glitches.
Keep each one, attributed, so nothing is lost; none is worked on in the mock.

## Deliberately left out (with a reason each)

| Group | What goes here | The usual reason |
| --- | --- | --- |
| Mock tooling | Dev toolbars, state switchers, review bars | How reviewers switch states in a mock |
| Demo data | Weekdays that do not match the year, past dates, figures that disagree between screens, real-world tickers or names | Fix in one pass before the mock is shown outside the team |
| Production-only work | Localisation, other markets' terms, currency labels, time zones, OS-specific shortcuts | Product requirements, not mock design |
| Unsupported claims | "Looks below the contrast ratio", "relies on colour in places", with no element named | No failing element named; check against the design system's measured values |
| Redesigns beyond the ask | A model's restructure of the navigation, a new filter system, snooze and bulk actions | Goes further than the person asked; revisit after the related decision |
| Already in the mock | States or previews the mock already draws | Name where it is |
| Already decided | Something the builder explicitly chose, which the feedback asks to change for taste | "Your decision of <date>" |

## Decisions for you (three or four at most)

A decision is a fork only the builder can settle: a product-direction call from the person that
conflicts with the current design ("investor replies should always wait for a person"), a question
the person put to the builder directly ("she'd like the CTO's view"), or a question already open
elsewhere that the feedback touches (which logo file production uses). Polish is never a decision.
