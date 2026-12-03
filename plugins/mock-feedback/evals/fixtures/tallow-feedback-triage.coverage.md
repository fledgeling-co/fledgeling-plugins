# Coverage ledger

Policy applied: the default in references/mock-policy.md (no builder guidance supplied).

One line per item in the source. Fill each `disposition:` with one of decision, human, ai, polish, left-out, context, or `merged:Snnn` for an item folded into another.

S001 | Summary › Context | **Navigation.** A left rail (Home, Requests, Contractors, Properties, Settings) and a sidebar per area. | disposition: context
S002 | Summary › Context | **Jo's direction.** Fewer pages, less text, and a person approves anything a tenant receives. | disposition: context
S003 | Bugs to fix first | 1 · Requests › a request › "Open job" · Opens a different request's job page with no sidebar. · Opens this request's job, keeping the sideba | disposition: human
S004 | Bugs to fix first | 2 · Home › "Approve 3 replies" · Sends three replies whose text is cut off with "…". · Opens the replies in full before anything is sent. | disposition: human
S005 | Bugs to fix first | 3 · Home › This week · Shows "Mon 4 March"; 4 March 2027 is a Thursday. · Real weekdays. | disposition: left-out
S006 | Bugs to fix first | 4 · Contractors › ratings · Home says "12 contractors", Contractors lists 14. · One count. | disposition: left-out
S007 | Bugs to fix first | 5 · Every page · A dark dev toolbar sits bottom right. · Hidden outside development builds. | disposition: left-out
S008 | Jo's feedback: Home | **Greeting line.** It ends "· 3 inspections today". Remove that; This week already lists them. | disposition: human
S009 | Jo's feedback: Home | **Card buttons.** "Review", "Open" and "See all" use three different styles. Make them match. | disposition: polish
S010 | Jo's feedback: Home | **Gap above the footer.** Too much white space under the last row. | disposition: polish
S011 | Jo's feedback: Home | **"Approve 3 replies".** You can't read what you're approving. It should open Requests with the replies in full. | disposition: merged:S004
S012 | Jo's feedback: Home | **This week card.** Keep it; Jo likes it. | disposition: human
S013 | Jo's feedback: Requests | **Request cards.** Every card is fully expanded. Collapse them by default so more fit on a screen. | disposition: human
S014 | Jo's feedback: Requests | **Ticks under the reply.** Remove "Tone: friendly · Matches lease clause". Keep the numbered sources. | disposition: human
S015 | Jo's feedback: Requests | **"Auto-replied" group.** The Assistant replied to tenants on its own overnight. Jo doesn't want any tenant reply sent without a manager's a | disposition: decision
S016 | Jo's feedback: Requests | **Open job.** Lands on a page with no sidebar and Jo couldn't get back. | disposition: merged:S003
S017 | Jo's feedback: Contractors and Settings | **Two contractor pages.** "Contractors" and "Contractor directory" show nearly the same list. Merge them. | disposition: human
S018 | Jo's feedback: Contractors and Settings | **Preferred contractor rule.** Only suggest a preferred contractor once the company has marked one; today it guesses. | disposition: human
S019 | Jo's feedback: Contractors and Settings | **Settings › Notifications.** Jo wants the CTO's view on whether SMS alerts belong in the first release. | disposition: decision
S020 | Additional issues (not raised in the walkthrough) | **One thing, two names.** The rail says "Requests" but the page title says "Tickets". | disposition: ai
S021 | Additional issues (not raised in the walkthrough) | **Undo wording.** "You can undo this for 30 seconds" and "You can recall it for 30 seconds" both appear. | disposition: ai
S022 | Additional issues (not raised in the walkthrough) | **Toast position.** A toast covers the company switcher at the top right. | disposition: polish
S023 | Additional issues (not raised in the walkthrough) | **Contrast.** Grey helper text looks below WCAG AA. | disposition: left-out
S024 | Additional issues (not raised in the walkthrough) | **Real company name.** One demo contractor uses the name of a real plumbing franchise. | disposition: left-out
S025 | Localisation | **Date format.** Use the tenant's locale; US clients need MM/DD. | disposition: left-out
S026 | Localisation | **Currency.** "$180" carries no currency label. | disposition: left-out
S027 | UI/UX recommendations | **One card anatomy** for every Assistant item, collapsed by default, with sources behind a "Details" toggle. | disposition: left-out
S028 | UI/UX recommendations | **A Jobs hub** that merges Requests, Contractors and Scheduling into one page with tabs. | disposition: left-out
S029 | UI/UX recommendations | **Snooze and bulk approve** on suggestions. | disposition: left-out
