# Tallow web app (new design): feedback for the CTO

Nov 12, 2026 · Jo Park

## Summary

Jo's walkthrough of the new Tallow mock, written up so each point stands alone. Tallow is a maintenance app for property managers: the Assistant drafts replies to tenants and schedules contractors; a manager approves anything sent to a tenant.

**Context**

- **Navigation.** A left rail (Home, Requests, Contractors, Properties, Settings) and a sidebar per area.
- **Jo's direction.** Fewer pages, less text, and a person approves anything a tenant receives.

## Bugs to fix first

| # | Where | What happens now | Expected |
| --- | --- | --- | --- |
| 1 | Requests › a request › "Open job" | Opens a different request's job page with no sidebar. | Opens this request's job, keeping the sidebar. |
| 2 | Home › "Approve 3 replies" | Sends three replies whose text is cut off with "…". | Opens the replies in full before anything is sent. |
| 3 | Home › This week | Shows "Mon 4 March"; 4 March 2027 is a Thursday. | Real weekdays. |
| 4 | Contractors › ratings | Home says "12 contractors", Contractors lists 14. | One count. |
| 5 | Every page | A dark dev toolbar sits bottom right. | Hidden outside development builds. |

## Jo's feedback: Home

- **Greeting line.** It ends "· 3 inspections today". Remove that; This week already lists them.
- **Card buttons.** "Review", "Open" and "See all" use three different styles. Make them match.
- **Gap above the footer.** Too much white space under the last row.
- **"Approve 3 replies".** You can't read what you're approving. It should open Requests with the replies in full.
- **This week card.** Keep it; Jo likes it.

## Jo's feedback: Requests

- **Request cards.** Every card is fully expanded. Collapse them by default so more fit on a screen.
- **Ticks under the reply.** Remove "Tone: friendly · Matches lease clause". Keep the numbered sources.
- **"Auto-replied" group.** The Assistant replied to tenants on its own overnight. Jo doesn't want any tenant reply sent without a manager's approval.
- **Open job.** Lands on a page with no sidebar and Jo couldn't get back.

## Jo's feedback: Contractors and Settings

- **Two contractor pages.** "Contractors" and "Contractor directory" show nearly the same list. Merge them.
- **Preferred contractor rule.** Only suggest a preferred contractor once the company has marked one; today it guesses.
- **Settings › Notifications.** Jo wants the CTO's view on whether SMS alerts belong in the first release.

## Additional issues (not raised in the walkthrough)

- **One thing, two names.** The rail says "Requests" but the page title says "Tickets".
- **Undo wording.** "You can undo this for 30 seconds" and "You can recall it for 30 seconds" both appear.
- **Toast position.** A toast covers the company switcher at the top right.
- **Contrast.** Grey helper text looks below WCAG AA.
- **Real company name.** One demo contractor uses the name of a real plumbing franchise.

## Localisation

- **Date format.** Use the tenant's locale; US clients need MM/DD.
- **Currency.** "$180" carries no currency label.

## UI/UX recommendations

1. **One card anatomy** for every Assistant item, collapsed by default, with sources behind a "Details" toggle.
2. **A Jobs hub** that merges Requests, Contractors and Scheduling into one page with tabs.
3. **Snooze and bulk approve** on suggestions.
