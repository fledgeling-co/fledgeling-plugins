# The triage's shape

```
# <Person>'s feedback on <the mock>, sorted

## Decisions for you

1. **<The question, as a question?>** What the person wants, the surfaces it touches today, the
   options. One to three sentences.

## Part 1: what <Person> raised (N items)

### Global

- <Change that applies on several pages, with its cause when one cause explains several symptoms.>

### <Page, as the mock names it>

- <Change.> <Reason only when the change is not self-explanatory.>

## Part 2: what the AI likely added, still worth doing (N items)

- <Change.>

## Fix as we go in production

<One paragraph: each polish item, attributed in brackets (Person) or (AI), separated by semicolons.>

## Deliberately left out

### <Group>

- <What was left out>: <the reason, in one line>.
```

## Rules for each section

**Title.** The person's name and the mock. Nothing between the title and "Decisions for you".

**Decisions for you.** Numbered, three or four at most. Each opens with a bold question ending in a
question mark. Say what the person wants and which surfaces would change, so the builder can
answer without opening the source. A point the builder already decided is not a decision; it goes
to "Deliberately left out".

**Part 1.** Every bullet is one of the person's points, possibly merged with others. "N items" is
the number of bullets, and the check script counts them. Global first, then pages in the mock's
navigation order. A page heading with nothing under it is deleted, not padded. A short paragraph
under a heading is fine for a note that is not a change (for example, how the same cuts apply to a
screen the person did not see).

**Part 2.** Only the model's points that still change the mock: wording consistency, a genuinely
duplicated page, a status control whose counts overlap. Group by kind when there are fewer than six.

**Fix as we go in production.** One paragraph, not bullets, so it reads as parked rather than as a
to-do list.

**Deliberately left out.** Subheadings by group (see `mock-policy.md`). Every bullet ends with its
reason after a colon. Together with the other sections, it must account for every line in the
coverage ledger.

## Writing

- Start each bullet with the change, as an instruction to the builder.
- Quote on-screen text exactly, in quotation marks.
- One line per bullet where the change allows; two at most.
- No "the user", no "it was noted that", no recap of what the person felt beyond what explains
  the change.
- Use the mock's names for pages and things, and the person's spelling conventions.

## The coverage ledger

`<stem>-triage.coverage.md`, produced by `scripts/coverage.py extract` and filled in by hand. Each
line ends `disposition: <decision | human | ai | polish | left-out | context | merged:Snnn>`. Add a
header line quoting the builder's guidance when you applied one. The ledger is for checking; the
builder reads the triage.
