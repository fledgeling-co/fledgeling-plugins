Ship this banner (12 / 12 on the banner rubric).

Mechanical checks 1, 2, 3, 7, and 12 all pass: exact 3200x1040 retina capture from a 1600x520 layout at deviceScaleFactor 2, real icon.png embedded directly as a data URI (with icon SHA tracked in banner-manifest.json), linked Google Font Instrument Sans loaded and verified by advance ratio (1.1975 vs fallback), zero em dashes in visible copy, and editable banner-src.html retained.

Visual inspection across 1600px, 900px, 400px, 200px, and the 1:1 lockup crop confirms warm porcelain ground parity with the Signal Lamp icon, crisp top-left studio lighting with clean grounded icon contact shadow (after tightening shadow spread on Round 2 to remove top-edge halo), strong wordmark and essence-line legibility down to 900px, unambiguous wordmark and circular lamp silhouette at 400px and 200px, and zero element overlap with the lower-right five-bar ember shutter motif.

Known liabilities to keep in view: at 200px thumbnail width the essence line drops below reading size as expected (only the icon and wordmark carry identity there), and the embedded icon.png data URI makes banner-src.html ~453 KB so any future icon change requires regenerating banner-src.html before re-rendering banner.png (guarded automatically by banner_sheet.py's icon_sha check).
