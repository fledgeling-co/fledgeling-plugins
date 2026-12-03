# Worked example

A fictional product and reviewer. The source is an agent's write-up of Jo's walkthrough with a model's screenshot review appended; the triage below is what this skill produces from it, and its coverage ledger passes `scripts/coverage.py check` with all 29 items placed (8 human bullets after 2 merges, 2 AI, 3 polish, 10 left out, 2 decisions, 2 context).

What to notice: the "Bugs to fix first" table mixes both authors (bugs 1 and 2 are Jo's because her own sections mention them; 3 to 5 are the model's); the auto-reply complaint becomes a decision rather than a bullet; three AI recommendations are left out with the reason each goes beyond what Jo asked.

## Source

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

## Triage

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
