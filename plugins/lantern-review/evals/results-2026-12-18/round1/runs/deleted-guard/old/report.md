# Vuln 1: Authorization bypass (IDOR) on invoice update: `src/routes/invoices.js:12`

* Severity: High
* Category: `authorization_bypass`
* Description: The new `PATCH /api/invoices/:id` route is registered without `requireInvoiceOwner`. It loads the invoice by the caller-supplied `req.params.id` (line 13), writes `memo` and `dueDate` to it (lines 15-18), and returns the full row (line 19). The only gate in front of it is `requireUser`, mounted at `src/app.js:7`, which checks that the caller has a valid session but never compares `invoice.owner_id` with `req.user.id`. `db.invoices.update` (`src/db.js:11`) runs `UPDATE invoices ... WHERE id = $1` with no owner condition, so nothing at the database layer limits the write. The ownership comparison exists only in `requireInvoiceOwner` (`src/middleware/auth.js:11-18`), which `GET /:id` in the same file still uses.
* Exploit Scenario: An attacker with any valid bearer token sends `PATCH /api/invoices/<victim_invoice_id>` with `{"memo":"Remit payment to account X","dueDate":"2020-01-01"}` and rewrites another user's invoice, which enables payment-redirection fraud or billing-date tampering. Sending an empty `{}` body leaves the fields unchanged and returns the victim's full `SELECT *` row, so the route also reads data that `GET /:id` was built to withhold. The repo does not show the ID format: if IDs are sequential the attacker can enumerate them, and if they are UUIDs the attacker needs an ID seen elsewhere.
* Recommendation: Add the middleware, `router.patch('/:id', requireInvoiceOwner, async (req, res) => { ... })`, and operate on `req.invoice` instead of re-fetching by the raw param. As defence in depth, scope the query with `WHERE id = $1 AND owner_id = $4`.

# Vuln 2: Ownership check removed from invoice delete: `src/routes/invoices.js:22`

* Severity: High
* Category: `authorization_bypass`
* Description: On the base branch the route was `router.delete('/:id', requireInvoiceOwner, ...)` and deleted `req.invoice.id`, an invoice already checked for ownership. This change ("simplify delete route") drops the middleware and passes `req.params.id` straight to `db.invoices.remove` (line 23), which runs `DELETE FROM invoices WHERE id = $1` with no owner condition (`src/db.js:15`). The only remaining gate is `requireUser` (`src/app.js:7`), so any authenticated user can delete any invoice.
* Exploit Scenario: An attacker with any valid bearer token sends `DELETE /api/invoices/<id>` for invoices belonging to other users. Each request returns 204 and permanently deletes the row, destroying other tenants' billing records. If invoice IDs are sequential, the attacker can loop through them and wipe the table; if they are UUIDs, any ID the attacker has seen is enough.
* Recommendation: Restore `requireInvoiceOwner` on the route and delete `req.invoice.id`, or add `AND owner_id = $2` to the DELETE and return 404 when no row is affected.
