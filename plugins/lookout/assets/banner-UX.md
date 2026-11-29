# Lookout Banner UX Receipt (`ux-craft`)

## Scanning Hierarchy
1. **Primary anchor:** High-contrast circular dark-graphite Aldis lamp icon on warm porcelain paired immediately to its right with the bold lowercase `lookout` wordmark (`132px`). Both establish identity immediately even at 400px and 200px widths.
2. **Secondary line:** One concise, plain-English essence sentence (`Updates, builds, and alerts on Mac and iPhone.`) naming concrete deliverables and target devices with zero jargon, zero em dashes, and bold emphasis on `Mac and iPhone`.
3. **Subordinate visual anchor:** Quiet right-corner shutter louver motif echoing the icon's single ember breach, placed well below the tagline baseline (`y >= 352`) and right of `x = 1236` so it balances the 1600px frame without competing with the lockup.

## Multi-Width Legibility & Contrast Checks
- **1600px (1:1 layout):** Generous left/right margins (`140px` left, `64px` right); zero horizontal crowding between the tagline end (`x ~ 1150`) and the right louver motif (`x = 1236`).
- **900px (GitHub README column):** Wordmark renders at ~74px effective height; essence line renders at ~17px effective height in high-contrast `#595F6B` / `#262930` (>=5.4:1 on porcelain), comfortably readable without squinting.
- **400px (catalogue card):** Wordmark renders at ~33px effective height next to the 73px icon; icon's circular dark silhouette and glowing ember slit remain unmistakable.
- **200px (thumbnail):** Icon + wordmark silhouette stay cleanly separated with zero overlapping chrome or tiny unreadable pill badges.

## Copy Constraints
- Zero em dashes in visible copy.
- Single factual sentence; no promotional fluff, no version chips, no redundant "MCP / CLI" clutter that shrinks unreadably on cards.
