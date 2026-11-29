# Lookout Icon Notes ("The Signal Lamp")

## Direction
- **Concept:** Matte graphite Aldis shutter signal lamp resting on the warm `fledgeling-plugins` porcelain cushion tile.
- **Silhouette:** Bold circular instrument drum with a low-profile top sight collar and a compact right-hand shutter lever lug, optically centered slightly above vertical midpoint.
- **Focal beat:** Five horizontal matte-graphite shutter slats across the recessed lens aperture, with the central slat tilted open so a warm ember-orange signal beam shines out and casts a controlled warm floor bloom onto the porcelain tile below.
- **Scale survival:** At 16px, the icon reduces cleanly to a crisp dark-graphite circle on bright warm porcelain bisected by a single bright ember-orange horizontal slit.

## Step 4 Corpus Exemplar Notes (inspected directly)
- `apple-31.png` (Apple 2026 porcelain tile): Clean bright porcelain ground with gentle bottom shading, generous ~22% breathing margin, bold single-accent geometry with a crisp ~1.5px upper-left specular rim highlight and tight ambient bottom shadow.
- `apple-23.png` (Apple 2026 circular instrument on porcelain): Single centered circular hardware face filling ~74% of tile width, sharp specular top bevel, strong figure-ground contrast between the dark/cool body and warm red-orange indicator accent, soft drop shadow anchored directly beneath.
- `apple-26.png` (Apple 2026 horizontal rhythm on porcelain): Shows clean horizontal bars separated by generous vertical spacing on warm-white porcelain; confirms horizontal geometry remains crisp down to 32px/16px when bar count stays <=5.
- `apple-18.png` (Apple 2026 optical hardware on porcelain): Cylindrical optical casing with a recessed circular lens, clean curved top-left glass reflection, and a grounded floor contact shadow beneath the lower body.
- `plugins/simyard/assets/icon.png` (Marketplace porcelain shelf sibling): Establishes the house porcelain ground (`#FDFDFC` -> `#F5EEE7` -> `#EDE9DF`), top-left radial key light (`cx=0.30, cy=0.12`), deep cool slate-navy hardware ramp, and focused ember accent (`#FF5A22` -> `#F33A08` -> `#DF2700`, floor halo `#F0582A`).

## Palette & Bound Ledger
- Hue families: 2 (cool slate-graphite neutral hardware + warm ember-orange signal beam) on warm porcelain ground.
- Light direction: Single top-left key light (`cx=0.30, cy=0.12`) across ground, bezel bevel, shutter slats, and floor contact shadow; secondary localized warm bounce strictly from the open central shutter onto the lower slats and porcelain floor immediately underneath.
- Structural bounds: exact Apple squircle from `plugins/create-mac-icon/assets/squircle-path.txt`, named groups `bg` / `mid` / `fg` / `highlight`, zero `<image>` embeds, <=400 paths, <=200KB.

## Shelf Check Decision (2026-11-29)
- `shelf_check.py` flagged `lookout` against four icons above 0.80 on 16x16 mean-centred luminance correlation (`mockup-fidelity` 0.853, `tui-craft` 0.843, `better-goal` 0.828, `eli5` 0.824), because all five centre a dark mass on the warm porcelain tile.
- Inspected all four side by side directly: `lookout` (front-facing circular Aldis signal drum with right-hand shutter knob and full-width horizontal glowing ember slit) is visually distinct at every size from `mockup-fidelity` (two offset overlapping squares + crop mark), `tui-craft` (wide rounded-rectangle terminal panel with small central cursor), `better-goal` (stopwatch dial with top-left pusher, orange upper arc, and cream needle), and `eli5` (3D oblique cutaway cylinder with copper pie wedge). All four pairs recorded in `shelf_check.py` `DECIDED`.

