# Ledgerly expenses mock: review for engineering

Written up by Rana's assistant from her walkthrough on 25 Nov 2026, followed by an automated review of the screenshots.

## Rana's walkthrough

**Dashboard**

- **Spend chart.** Rana couldn't tell whether the chart shows this month or the year. Label the period in the chart title.
- **Pending approvals card.** Keep it; Rana says it's the first thing a finance lead wants.
- **Greeting.** "Good morning, Rana. 4 things need you today." is fine, but drop the weather line under it.
- **Card corners.** The cards look too rounded to Rana.

**Approvals**

- **Approve all.** Approving 12 expenses at once without opening any worries Rana. She wants each one visible before it's approved, or at least the receipts.
- **Auto-approve under $50.** Rana isn't sure the product should approve small claims on its own. She wants engineering's view before deciding.
- **Receipt preview.** Clicking a receipt opens it in a new tab; Rana lost the approval she was on. Open it beside the claim instead.
- **Reject reason.** Rana wants a required reason when rejecting a claim, so staff know what to fix.

**Cards and policies**

- **Two policy pages.** "Policies" and "Spend rules" seem to be the same thing. Merge them.
- **Card freeze.** Rana couldn't find how to freeze a lost card. Put it on the card's own page.
- **Policy empty state.** A new company sees "No policies". Rana wants it to offer the standard policy as a starting point.

## Automated screenshot review

1. The "Approve" button on the claim page is green on one screen and blue on another.
2. The dashboard says "18 pending", the Approvals page lists 16.
3. Dates show "Mon 2 December 2026", but 2 December 2026 is a Wednesday.
4. The left nav calls it "Claims"; page titles say "Expenses".
5. Body text in the claim table is 12px, below the 14px minimum in most design systems.
6. The currency symbol "$" is ambiguous for multi-currency companies; show AUD or USD.
7. A dev "state" switcher sits over the bottom-right corner of every screen.
8. Recommendation: replace the Approvals page with an inbox-style triage view with keyboard shortcuts and bulk actions.
9. Recommendation: unify all confirmation toasts into one component with a 10-second undo.
10. The "Export" icon is a cloud on the dashboard and a download arrow on the reports page.
