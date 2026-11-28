#!/usr/bin/env python3
"""Engine A: the layered SVG master for simyard, and its alternate take.

Direction (user's choice, 29 Nov 2026): "Eight berths, one lit" -- a top-down
yard of eight phones in two rows of four, one glowing in the ember accent. The
pool and a lease in one picture.

Takes written by this script:
  icon.svg        take A, floating gel slabs on the porcelain ground -- SHIPS
  icon-bays.svg   take B, the same eight phones sitting in recessed bays of a tray
  icon-outline.svg take C, the literal reading: seven phone outlines as gel strokes, one filled ember phone

Family values are lifted from plugins/mac-doctor/assets/build_icon.py, which
sampled them from the Apple 2026 corpus and the house icons (create-mac-icon
step 0 and step 4): the warm porcelain ground, the navy gel ramp with a
near-white specular, the ember accent, the cool contact shadow, and the shared
squircle from plugins/create-mac-icon/assets/squircle-path.txt.

media-gen-pro (Engines B and C) was unreachable in this session, so the
deviation is the one the skill names: two hand-authored takes instead of three
engines, and no raster material reference to run the fidelity loop against.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent
SQUIRCLE = (Path(__file__).resolve().parents[2] / "create-mac-icon" / "assets" / "squircle-path.txt").read_text().strip()

S = 1024
# ---- geometry ---------------------------------------------------------------
COLS, ROWS = 4, 2
SLAB_W, SLAB_H = 128, 232      # portrait phone proportions, about 1:1.8
SLAB_R = 30                    # corner radius of a phone body
GAP_X, GAP_Y = 40, 64
LIFT = 10                      # optical centring: the grid sits a little above centre
LIT = (1, 2)                   # (row, col) of the leased phone: bottom row, third -- off-centre on purpose
SCREEN_INSET = 13
SCREEN_R = 19
GRID_W = COLS * SLAB_W + (COLS - 1) * GAP_X
GRID_H = ROWS * SLAB_H + (ROWS - 1) * GAP_Y
X0 = (S - GRID_W) / 2
Y0 = (S - GRID_H) / 2 - LIFT
ISLAND_W, ISLAND_H = 40, 13    # the Dynamic Island pill: the one cue that says "phone" rather than "tile"
ISLAND_TOP = 15                # from the screen's top edge
TRAY_PAD = 34                  # take B only
BAY_PAD = 12

# ---- material (family values) ----------------------------------------------
GROUND_TOP, GROUND_MID, GROUND_BOT = "#FDFDFC", "#F5EEE7", "#EDE9DF"
NAVY_TOP, NAVY_MID, NAVY_BOT = "#505E7C", "#2E3951", "#16283F"
NAVY_WALL = "#132639"
NAVY_SCREEN_TOP, NAVY_SCREEN_BOT = "#33405C", "#1B2B45"
SPEC = "#EEF3FB"
EM_TOP, EM_MID, EM_BOT = "#FF5A22", "#F33A08", "#DF2700"
EM_WALL = "#B82406"
EM_SCREEN_TOP, EM_SCREEN_BOT = "#FFB07A", "#FF5A1E"
EM_SPEC = "#FFE0C4"
ISLAND, EM_ISLAND = "#0B1424", "#7A1A03"
HALO = "#F0582A"
SHADOW_COOL = "#2A2F38"
SHADOW_WARM = "#C0430F"
TRAY_TOP, TRAY_BOT = "#ECE5DA", "#E2D9CB"
BAY_TOP, BAY_BOT = "#D9D0C1", "#E6DED1"


def defs():
    return f"""<defs>
  <clipPath id="tile"><path d="{SQUIRCLE}"/></clipPath>
  <linearGradient id="ground" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GROUND_TOP}"/><stop offset="0.55" stop-color="{GROUND_MID}"/><stop offset="1" stop-color="{GROUND_BOT}"/>
  </linearGradient>
  <radialGradient id="key" cx="0.30" cy="0.12" r="0.75">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.55"/><stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/>
    <stop offset="1" stop-color="#8C8577" stop-opacity="0.16"/>
  </radialGradient>
  <linearGradient id="navy" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{NAVY_TOP}"/><stop offset="0.42" stop-color="{NAVY_MID}"/><stop offset="1" stop-color="{NAVY_BOT}"/>
  </linearGradient>
  <linearGradient id="navyScreen" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{NAVY_SCREEN_TOP}"/><stop offset="1" stop-color="{NAVY_SCREEN_BOT}"/>
  </linearGradient>
  <linearGradient id="ember" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{EM_TOP}"/><stop offset="0.45" stop-color="{EM_MID}"/><stop offset="1" stop-color="{EM_BOT}"/>
  </linearGradient>
  <linearGradient id="emberScreen" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{EM_SCREEN_TOP}"/><stop offset="1" stop-color="{EM_SCREEN_BOT}"/>
  </linearGradient>
  <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.22"/><stop offset="0.45" stop-color="#FFFFFF" stop-opacity="0.04"/>
    <stop offset="0.46" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="rimSpec" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{SPEC}" stop-opacity="0.85"/><stop offset="0.18" stop-color="{SPEC}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="rimSpecEm" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{EM_SPEC}" stop-opacity="0.95"/><stop offset="0.2" stop-color="{EM_SPEC}" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="{HALO}" stop-opacity="0.46"/><stop offset="0.5" stop-color="{HALO}" stop-opacity="0.16"/>
    <stop offset="1" stop-color="{HALO}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="tray" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{TRAY_TOP}"/><stop offset="1" stop-color="{TRAY_BOT}"/>
  </linearGradient>
  <linearGradient id="bay" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{BAY_TOP}"/><stop offset="1" stop-color="{BAY_BOT}"/>
  </linearGradient>
  <filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>
  <filter id="softer" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="16"/></filter>
</defs>"""


OUTLINE_W = 15                 # take C: the gel stroke width of an empty phone outline


def layered(groups):
    """Emit the layer plan the structure gate expects: bg / mid / fg / highlight."""
    return "\n  ".join('<g id="%s">\n    %s\n  </g>' % (k, "\n    ".join(groups[k])) for k in ("bg", "mid", "fg", "highlight"))


def slab_layers(x, y, lit, outline=False):
    """One phone seen from above, split by layer: halo and contact shadow (mid), body and
    screen (fg), sheen, island and rim specular (highlight)."""
    body, wall, screen, rim = ("ember", EM_WALL, "emberScreen", "rimSpecEm") if lit else ("navy", NAVY_WALL, "navyScreen", "rimSpec")
    shadow = SHADOW_WARM if lit else SHADOW_COOL
    sx, sy = x + SCREEN_INSET, y + SCREEN_INSET
    sw, sh = SLAB_W - 2 * SCREEN_INSET, SLAB_H - 2 * SCREEN_INSET
    mid, fg, hi = [], [], []
    if lit:
        mid.append(f'<ellipse cx="{x + SLAB_W / 2}" cy="{y + SLAB_H / 2 + 8}" rx="{SLAB_W * 1.35}" ry="{SLAB_H * 0.95}" fill="url(#halo)"/>')
    mid.append(f'<rect x="{x + 6}" y="{y + 16}" width="{SLAB_W - 12}" height="{SLAB_H - 6}" rx="{SLAB_R}" '
               f'fill="{shadow}" opacity="{0.26 if lit else (0.16 if outline else 0.30)}" filter="url(#soft)"/>')
    if outline and not lit:
        o = OUTLINE_W / 2
        fg.append(f'<rect x="{x + o}" y="{y + o}" width="{SLAB_W - OUTLINE_W}" height="{SLAB_H - OUTLINE_W}" rx="{SLAB_R - o}" '
                  f'fill="none" stroke="url(#navy)" stroke-width="{OUTLINE_W}"/>')
        hi.append(f'<rect x="{x + 1.5}" y="{y + 1.5}" width="{SLAB_W - 3}" height="{SLAB_H - 3}" rx="{SLAB_R - 1.5}" fill="none" stroke="url(#{rim})" stroke-width="3"/>')
        hi.append(f'<rect x="{x + SLAB_W / 2 - ISLAND_W / 2}" y="{sy + ISLAND_TOP}" width="{ISLAND_W}" height="{ISLAND_H}" rx="{ISLAND_H / 2}" fill="{NAVY_MID}"/>')
        return mid, fg, hi
    fg += [
        f'<rect x="{x}" y="{y}" width="{SLAB_W}" height="{SLAB_H}" rx="{SLAB_R}" fill="url(#{body})"/>',
        f'<rect x="{x + 2}" y="{y + 2}" width="{SLAB_W - 4}" height="{SLAB_H - 4}" rx="{SLAB_R - 2}" fill="none" stroke="{wall}" stroke-opacity="0.55" stroke-width="3"/>',
        f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="{SCREEN_R}" fill="url(#{screen})"/>',
    ]
    hi += [
        f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="{SCREEN_R}" fill="url(#sheen)"/>',
        f'<rect x="{x + SLAB_W / 2 - ISLAND_W / 2}" y="{sy + ISLAND_TOP}" width="{ISLAND_W}" height="{ISLAND_H}" rx="{ISLAND_H / 2}" fill="{EM_ISLAND if lit else ISLAND}"/>',
        f'<rect x="{x + 1.5}" y="{y + 1.5}" width="{SLAB_W - 3}" height="{SLAB_H - 3}" rx="{SLAB_R - 1.5}" fill="none" stroke="url(#{rim})" stroke-width="3"/>',
    ]
    return mid, fg, hi


def positions():
    for r in range(ROWS):
        for c in range(COLS):
            yield r, c, X0 + c * (SLAB_W + GAP_X), Y0 + r * (SLAB_H + GAP_Y)


def ground():
    return (f'<path d="{SQUIRCLE}" fill="url(#ground)"/>\n  <path d="{SQUIRCLE}" fill="url(#key)"/>')


def rim():
    return f'<path d="{SQUIRCLE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="3"/>'


def take_slabs(outline=False):
    groups = {"bg": [ground()], "mid": [], "fg": [], "highlight": []}
    # the lit phone draws last so its halo is not covered by a neighbour's shadow
    for r, c, x, y in sorted(positions(), key=lambda p: (p[0], p[1]) == LIT):
        mid, fg, hi = slab_layers(x, y, (r, c) == LIT, outline)
        groups["mid"] += mid; groups["fg"] += fg; groups["highlight"] += hi
    return layered(groups)


def take_bays():
    tx, ty = X0 - TRAY_PAD, Y0 - TRAY_PAD
    tw, th = GRID_W + 2 * TRAY_PAD, GRID_H + 2 * TRAY_PAD
    out = [ground(),
           f'<rect x="{tx + 4}" y="{ty + 18}" width="{tw - 8}" height="{th - 8}" rx="54" fill="{SHADOW_COOL}" opacity="0.16" filter="url(#softer)"/>',
           f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="54" fill="url(#tray)"/>',
           f'<rect x="{tx + 1.5}" y="{ty + 1.5}" width="{tw - 3}" height="{th - 3}" rx="52.5" fill="none" stroke="#FFFFFF" stroke-opacity="0.7" stroke-width="3"/>']
    for r, c, x, y in positions():
        bx, by = x - BAY_PAD + 6, y - BAY_PAD + 6
        bw, bh = SLAB_W + 2 * BAY_PAD - 12, SLAB_H + 2 * BAY_PAD - 12
        out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="{SLAB_R + 8}" fill="url(#bay)"/>')
        out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="{SLAB_R + 8}" fill="none" stroke="#9E9483" stroke-opacity="0.35" stroke-width="2"/>')
    shrink = 0.86
    groups = {"bg": out, "mid": [], "fg": [], "highlight": []}
    for r, c, x, y in sorted(positions(), key=lambda p: (p[0], p[1]) == LIT):
        cx, cy = x + SLAB_W / 2, y + SLAB_H / 2
        t = f'translate({cx} {cy}) scale({shrink}) translate({-cx} {-cy})'
        for k, parts in zip(("mid", "fg", "highlight"), slab_layers(x, y, (r, c) == LIT)):
            groups[k].append(f'<g transform="{t}">' + "".join(parts) + "</g>")
    return layered(groups)


def svg(body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">\n'
            f'{defs()}\n<g clip-path="url(#tile)">\n  {body}\n</g>\n{rim()}\n</svg>\n')


if __name__ == "__main__":
    (OUT / "icon.svg").write_text(svg(take_slabs()))
    (OUT / "icon-bays.svg").write_text(svg(take_bays()))
    (OUT / "icon-outline.svg").write_text(svg(take_slabs(outline=True)))
    print("wrote icon.svg, icon-bays.svg, icon-outline.svg")
