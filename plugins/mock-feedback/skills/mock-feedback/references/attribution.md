# Who raised it: the person or the model

The source document was written by AI twice: once when an agent turned the person's walkthrough
into prose, and once when a model reviewed screenshots. Both write in the same voice, so voice is
not the tell. What differs is how each point was found.

## Tells that a person raised it

A person reacts to what they used, in the order they used it, and judges from what they know
about their customers.

- **A reaction from use.** They disliked it, could not find it, did not understand it, or got
  lost: "didn't know where she was", "couldn't find how to close it", "doesn't make sense to her".
- **Keep it.** "Jo likes it", "keep this". A model reviewing a build rarely asks for something to
  stay as it is.
- **Taste with no rule behind it.** "Doesn't like the button", "looks awkward", "too much text".
  These are the person's even when they are polish (and polish then goes to "Fix as we go").
- **A product call that needs customer knowledge.** "Only show the playbook once a company has set
  one up", "users need to see compliance rules are in there", "investor replies should always wait
  for me". A model reviewing screenshots does not know what customers have configured.
- **Spoken precision.** "About 20 seconds", "probably drop the timeline", "try smaller tiles":
  hedged, rounded or provisional the way speech is.
- **A question to the builder.** "She'd like the CTO's view on this."
- **It needed clicking.** When the model's half is a review of static screenshots, a defect that
  only shows on interaction (a button that opens the wrong page, a flow that asks again for data it
  already has) came from someone using the mock. Check how the document says the review was done:
  a model that drove a browser can find these too.
- **It appears in a named section** of the write-up ("Jo's feedback: Home"). Supporting evidence
  only; the agent that wrote the section may have padded it.

## Tells that the model added it

A model sweeps every screen against a rule and reports each place the rule fails.

- **Comparison across screens.** The same thing named two ways ("Inbox" here, "Questions" there),
  a count that differs between pages, a time on one card and another time on another.
- **Checked against a calendar or the world.** Weekdays that do not match the year, dates in the
  past, a ticker that belongs to a real company, a time zone that does not suit the venue.
- **Standards cited.** WCAG ratios, locale formats, platform shortcuts ("⌘K on Windows").
- **"One pattern everywhere."** Standardise the undo wording, one filter pattern, one card
  anatomy, a copy glossary, a button hierarchy.
- **Diagnosis of how the mock was built.** "Looks like a hard-coded route", "the dev toolbar sits
  over the content", "hidden outside development builds".
- **Treating the mock as production.** Demo data hygiene, localisation for other markets,
  accessibility audits, "hide in demo builds".
- **Exhaustive corners.** A toast clipped at the top edge, a hover state covering a badge, a
  tooltip showing a URL: things found by inspecting every element rather than by using the flow.
- **Root-cause framing.** "Most comments trace back to three causes", followed by a numbered
  redesign. The recommendations section of a write-up is almost always the model's.
- **Unmeasured claims.** "Looks below the contrast ratio", "relies on colour in places", with no
  element named.
- **It appears in a section the document itself labels** as not from the walkthrough.

## Mixed items

The most common case: the person raised the point and the model attached the fix, an example
wording or a diagnosis. Keep the item as the person's and state their point. Drop the attached
wording, or mark it once as the model's suggestion if the builder would find it useful.

Some items in a "bugs" table were hit by the person during the walkthrough and then written up by
the model. If a named section mentions the same problem ("it also opens the wrong record; see bug
1"), it is the person's. If no named section mentions it, it is the model's.

## When the tells disagree

Go by how the point was found, not by where it sits. A cross-screen count mismatch inside a named
section is still the model's; a "keep this" inside a recommendations section is still the
person's. Where you genuinely cannot tell, mark it `ai` and keep it in Part 2 if it still matters:
the person can move it to Part 1 in seconds, and attributing a model's point to them puts words in
their mouth.
