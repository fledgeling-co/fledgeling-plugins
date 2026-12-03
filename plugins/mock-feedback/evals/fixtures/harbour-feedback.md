# Harbour clinic booking: notes on the new mock

Sam Lee, 20 Nov 2026. Written up from Sam's call with the design team, with a review of the screenshots added.

## Feedback

1. The Today screen: Sam couldn't find where to see who is running late. It took her three clicks; put lateness on Today.
2. The "Rebook" button on an appointment opens the patient's profile instead of the booking sheet.
3. Patient names are cut off ("Margaret Thornbu…") in the Today list.
4. The schedule grid labels Tuesday 3 December 2026; 3 December 2026 is a Thursday.
5. Sam doesn't want the assistant sending reminder texts without a receptionist approving the wording first.
6. The Waitlist page and the Cancellations page both list people waiting for a slot. Sam asked whether they could be one page.
7. Status uses red and green dots with no labels, which fails WCAG 1.4.1 for colour-blind users.
8. The confirmation reads "Rebook the appointment done." Use "Appointment rebooked."
9. Keep the week view; Sam likes it.
10. The empty state for a new clinic says "No data". Sam wants it to explain how to import existing bookings.
11. "Patients", "Clients" and "Customers" are all used for the same people across screens.
12. The Settings page has both "Integrations" and "Connected apps".
13. Spacing between the appointment cards feels tight.
14. The search shortcut shows "⌘K"; Windows users need "Ctrl K".
15. Prices show "$95" with no currency, and the demo includes a NZ clinic.
16. Recommendation: merge Waitlist, Cancellations and Recalls into a single Demand hub with tabs and saved filters.
17. The dev state switcher at the bottom left overlaps the footer.
18. Sam asked the CTO whether online payments should be in the first release.
19. The Rebook flow asks for the patient's date of birth again even though the profile has it.
20. Recommendation: standardise every toast to one 5-second undo pattern.
