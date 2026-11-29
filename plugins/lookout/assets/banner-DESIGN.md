# Lookout Banner Design Receipt (`design-craft`)

## Surface & Visitor Mode
- **Surface:** Plugin repository hero banner (`3200x1040` retina PNG rendered from a `1600x520` layout at `deviceScaleFactor: 2`), seen at 900px in GitHub READMEs, 400px in marketplace cards, and 200px as a thumbnail.
- **Visitor mode:** Read / Browse. The visitor needs to recognize the plugin name, icon, and single-sentence purpose in under a second without marketing chrome or decorative clutter.

## Palette & Light (derived from `plugins/lookout/assets/build_icon.py`)
- **Ground:** Warm porcelain cushion radial gradient (`#FDFDFB` top-left key -> `#F6F0E6` mid -> `#ECE4D6` lower -> `#E2D9C9` edge), directly sharing the house porcelain register of `icon.svg`.
- **Wordmark ink:** `#262930` (derived from `GRAPHITE_MID` / `GRAPHITE_DARK` in `build_icon.py`), >12:1 contrast against the porcelain ground.
- **Essence line ink:** `#595F6B` muted graphite (`>=5.4:1` contrast) with emphasized clause in `#262930` (`font-weight: 500`).
- **Warm accent:** Carried directly from `build_icon.py` (`EMBER_GOLD` `#FFBD36`, `EMBER_MID` `#FF6D14`, `EMBER_RICH` `#E84206`, `FLOOR_GLOW_IN` `#FF862A`).
- **Single light model:** Top-left key light matching the icon's studio radial key (`22% 30%`) and soft warm floor shadow (`rgba(36, 32, 26, 0.14)`).

## Typography
- **Web font:** `Instrument Sans` (`400;500;700`), loaded from `fonts.googleapis.com` (reproducible across environments; shared with `sending` sibling `email-digest` and marketplace peers `atlas-publish` / `app-store-connect`).
- **Wordmark:** `lookout`, `132px`, `weight 700`, `letter-spacing: -0.036em`, `line-height: 1`.
- **Essence line:** `Updates, builds, and alerts on Mac and iPhone.` (`30px`, `weight 400`, zero em dashes).

## Composition
- Left lockup (`left: 140px`, vertically centered): real `icon.png` rendered at `292x292` (embedded as a base64 data URI from `plugins/lookout/assets/icon.png` so `file://` captures match verbatim) + `72px` gap + stacked wordmark and essence line.
- Lower-right architectural signature (`x: 1236..1536`, `y: 344..472`): five horizontal matte-graphite shutter slats echoing the icon's Aldis louver mechanism, with the middle slot glowing in the exact ember gradient and casting a quiet warm floor halo onto the porcelain ground. Low height and rightward anchor guarantee zero collision with the tagline.
