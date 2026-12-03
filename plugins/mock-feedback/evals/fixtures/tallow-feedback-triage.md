# Jo's feedback on the Tallow mock, sorted

## Decisions for you

1. **Should the Assistant ever reply to tenants on its own?** Jo: no tenant reply goes out without a manager's approval. Today Requests shows an "Auto-replied" group of overnight replies. Options: an approval for every tenant reply, or auto-replies only for categories a manager switches on.
2. **Do SMS alerts belong in the first release?** Jo asked for your view (Settings › Notifications).

## Part 1: what Jo raised (8 items)

### Global

- "Open job" on a request opens another request's job page, without the sidebar or a way back. Open this request's job and keep the sidebar.
- Nothing can be approved while its text is cut off: "Approve 3 replies" on Home opens the replies in full in Requests.

### Home

- Remove "· 3 inspections today" from the greeting; This week already lists them.
- Keep the This week card.

### Requests

- Collapse request cards by default.
- Remove the ticks under a reply ("Tone: friendly · Matches lease clause"); keep the numbered sources.

### Contractors

- Merge "Contractors" and "Contractor directory".
- Suggest a preferred contractor only once the company has marked one.

## Part 2: what the AI likely added, still worth doing (2 items)

- One name per thing: the rail says "Requests" and the page title says "Tickets".
- One phrase for reversing an action: "You can undo this for 30 seconds" and "You can recall it for 30 seconds" both appear.

## Fix as we go in production

Matching styles for "Review", "Open" and "See all", and less space above Home's footer (Jo); a toast covering the company switcher (AI).

## Deliberately left out

### Mock tooling and demo data

- The dev toolbar: how reviewers switch states in the mock.
- Weekdays that don't match 2027, a contractor count of 12 on Home and 14 on Contractors, and a demo contractor named after a real franchise: fix in one pass before the mock is shown outside the team.

### Production-only work

- Locale date formats and currency labels: product work for other markets.

### Unsupported claims

- "Grey helper text looks below WCAG AA": no element named; check against the design system's measured values.

### The AI's redesigns

- One card anatomy with a "Details" toggle: Jo's "collapse by default" covers what she asked for.
- A Jobs hub merging Requests, Contractors and Scheduling: goes further than Jo's merge of the two contractor pages.
- Snooze and bulk approve: Jo asked for neither, and bulk approval sits awkwardly with reading what you approve.
