#!/usr/bin/env python3
"""Generate lantern-review's macOS app icon takes ("Lantern on the diff").

Direction (owner-chosen): a ship's hand storm lantern throws its warm beam
across a code diff, and the line the beam lands on is a REMOVED line, glowing
ember. The signature move is that the light falls on what a change took away.
Tahoe gel-glass sub-register (a): the fledgeling porcelain cushion tile, a
graphite object, one ember accent spent only on the flame and the removed line.

Takes emitted by this script:
  icon.svg          Take A1 "beside": the lantern stands left of a front-facing
                    porcelain code card; a cream beam crosses the gap and lands
                    on the struck-through ember line at flame height. SHIPS.
  icon-overlap.svg  Take A2 "overlap": the lantern stands in front of the
                    card's lower-left, its glass globe over the card so the code
                    lines read through the glass; the light washes up onto the
                    removed line. Second hand-authored take, written because
                    the Arrow vector engine (Engine B) was unavailable.

Values are sampled, not assumed: ground and graphite from the family siblings
(lookout, improve-skill) and the porcelain corpus exemplars (apple-26/18/06:
ground v1.00 top -> v0.93 bottom; apple-27 matte barrel darkest #141314,
median #232322, i.e. warm-neutral, never blue); flame, beam, ember bar and
glow from the winning raster take icon-engineC-330cfa.png (bar core #F4741C,
ends #C85A17, strike #A04B1A, glow on card #FCE6CE, beam #FEF6DF, flame core
#FCF2C7). The raster's ground is beige (#E6DDD4); the master deliberately keeps
the family's porcelain instead.

    python3 build_icon.py            # write icon.svg + icon-overlap.svg
    python3 build_icon.py --png      # also render icon.png (1024), icon-256.png, icon-128.png
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
SQUIRCLE = (
    Path(__file__).resolve().parents[2]
    / "create-mac-icon"
    / "assets"
    / "squircle-path.txt"
).read_text(encoding="utf-8").strip()

S = 1024

# ---- ground: family porcelain, kept neutral-leaning (owner: no beige) --------
GROUND_TOP = "#FDFCFA"
GROUND_MID = "#F5F2ED"
GROUND_BOT = "#EAE5DD"
GROUND_VIGNETTE = "#8F8476"
GROUND_VIGNETTE_A = 0.13
RIM_LIGHT = "#FFFFFF"
RIM_LIGHT_A = 0.85

# ---- graphite (warm-neutral, from apple-27 + the raster's lantern faces) -----
GRAPHITE_LIT = "#8A8580"
GRAPHITE_HI = "#6F6A66"
GRAPHITE_MID = "#4A4642"
GRAPHITE_DARK = "#2C2A27"
GRAPHITE_DEEP = "#191816"
GRAPHITE_RIM = "#B3ADA6"
CAP_LIT = "#A39D97"           # lit top of the cap dome (raster cap top v0.44-0.58)      # lit arris on graphite: scene rim scatter, never #FFF
VENT_BLACK = "#0E0D0C"
BOUNCE_PORCELAIN = "#F3EEE6"  # porcelain bounce up into a dark body's lower edge
BOUNCE_A = 0.22

# ---- card -------------------------------------------------------------------
CARD_TOP = "#FFFEFC"
CARD_MID = "#F8F5F0"
CARD_BOT = "#EEE9E1"
CARD_LIP = "#D6CDC1"          # the card's seat edge (raster: #D2C6B9)
CARD_SHADOW = "#4E4339"
CARD_SHADOW_A = 0.20

CODE_TOP = "#716C68"
CODE_MID = "#5F5A57"          # raster code bar #605B58
CODE_BOT = "#4C4845"
CODE_EDGE = "#97918B"

# ---- the one accent: ember (flame + removed line only) ----------------------
EMBER_CORE = "#FFF3D6"
EMBER_GOLD = "#FFC45E"
EMBER_HI = "#FF9A4A"
EMBER = "#F4741C"             # raster bar core
EMBER_LOW = "#D2591A"
EMBER_END = "#C85A17"         # raster bar ends
EMBER_STRIKE = "#8E3A12"      # raster strike #A04B1A, one step deeper for 32px
EMBER_GLOW = "#FF8A3D"
EMBER_GLOW_A = 0.42
CARD_WARM = "#FCE3C6"         # raster glow on card #FCE6CE

FLAME_CORE = "#FFFDF2"
FLAME_IN = "#FFE08A"
FLAME_MID = "#FFAE34"
FLAME_OUT = "#F06A1C"     # raster flame: white core, gold body, amber skirt

GLOBE_GLOW_IN = "#FFF7E4"
GLOBE_GLOW_MID = "#FBDDA6"
GLOBE_GLOW_OUT = "#D9A563"
GLASS_EDGE = "#A8998A"        # raster globe's dim refracting side, v0.69
GLASS_RIM = "#FFF6E8"

BEAM = "#FFEDCB"              # raster beam #FEF6DF on a v0.90 ground; warmed so it reads on v0.97 porcelain. Light, NOT the accent (s~0.25)
BEAM_A = 0.95
BEAM_POOL = "#FFE2B8"
BEAM_POOL_A = 0.70

CONTACT = "#3A322B"
CONTACT_A = 0.42


# =============================================================================
# helpers
# =============================================================================
def rr(x: float, y: float, w: float, h: float, r: float) -> str:
    """Rounded-rect path; radius clamped so a grow parameter can never go negative."""
    r = max(1.0, min(r, w / 2, h / 2))
    return (f"M{x + r:.1f},{y:.1f} H{x + w - r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + w:.1f},{y + r:.1f} "
            f"V{y + h - r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + w - r:.1f},{y + h:.1f} "
            f"H{x + r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x:.1f},{y + h - r:.1f} "
            f"V{y + r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + r:.1f},{y:.1f} Z")


def lin(id_: str, x1, y1, x2, y2, stops, units="userSpaceOnUse") -> str:
    s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    return (f'<linearGradient id="{id_}" gradientUnits="{units}" x1="{x1}" y1="{y1}" '
            f'x2="{x2}" y2="{y2}">{s}</linearGradient>')


def rad(id_: str, cx, cy, r, stops, fx=None, fy=None, units="userSpaceOnUse", tf="") -> str:
    s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    f = f' fx="{fx}" fy="{fy}"' if fx is not None else ""
    t = f' gradientTransform="{tf}"' if tf else ""
    return (f'<radialGradient id="{id_}" gradientUnits="{units}" cx="{cx}" cy="{cy}" r="{r}"{f}{t}>'
            f"{s}</radialGradient>")


def blur(id_: str, sd: float) -> str:
    return (f'<filter id="{id_}" filterUnits="userSpaceOnUse" x="-200" y="-200" width="1424" height="1424">'
            f'<feGaussianBlur stdDeviation="{sd}"/></filter>')


# =============================================================================
# layout: everything that differs between the two takes
# =============================================================================
BESIDE = dict(
    name="beside",
    LX=250, BASE=822, K=1.0,                 # lantern centre x, base y, scale
    CARD=(460, 232, 456, 566, 46),          # x, y, w, h, r
    GUTTER_X=505,
    # (y_centre, x_start, width, removed?) -- indented like code; removed line at flame height
    LINES=[(326, 546, 262, False), (424, 600, 222, False), (540, 600, 282, True),
           (642, 654, 176, False), (724, 546, 100, False)],
    BAR_H=34, REMOVED_H=58,
    # beam: from the globe's right side across the gap, landing on the removed line
    BEAM_SRC=((344, 492), (344, 608)), BEAM_DST=((780, 404), (780, 680)),
    POOL=(620, 540, 250, 150),
)

OVERLAP = dict(
    name="overlap",
    LX=356, BASE=890, K=0.86,
    CARD=(352, 164, 566, 600, 48),
    GUTTER_X=402,
    LINES=[(256, 444, 300, False), (338, 496, 250, False), (432, 496, 330, True),
           (530, 548, 220, False), (614, 548, 270, False), (694, 444, 120, False)],
    BAR_H=34, REMOVED_H=58,
    BEAM_SRC=((430, 520), (330, 500)), BEAM_DST=((900, 360), (520, 380)),
    POOL=(580, 450, 300, 170),
)


# =============================================================================
# the lantern, in local coordinates: centre x = 0, base y = 0 (grows upward)
# =============================================================================
def lantern(defs: list[str], L: dict) -> tuple[list[str], list[str]]:
    """A hurricane storm lantern, in local coordinates: centre x = 0, base y = 0.

    Part heights are measured off the winning raster (local y = raster y - 822):
    bail apex 153, cap finial 232, vented cap 240-306, funnel ring 306-418,
    globe 418-626, burner collar 618-652, bell fount 652-822. The side tubes
    bow OUT around the globe and back in to the funnel ring; that bow, the bell
    fount and the two-tier chimney are what make it a storm lantern rather than
    a box-frame camping lamp (the r00-r02 master read as the latter).
    """
    LX, BASE, K = L["LX"], L["BASE"], L["K"]
    tf = f"translate({LX},{BASE}) scale({K})"
    BAIL_APEX = -669
    FINIAL_Y = -588
    DOME_Y0, DOME_Y1 = -584, -560          # cap dome
    BRIM_Y0, BRIM_Y1 = -562, -550
    VENT_Y0, VENT_Y1 = -550, -518          # vented cap band
    LIP_Y0, LIP_Y1 = -518, -506
    FUNNEL_Y0, FUNNEL_Y1 = -506, -436      # funnel ring with round holes
    FUNNEL_TOP_W, FUNNEL_BOT_W = 46, 74
    COLLAR_Y0, COLLAR_Y1 = -438, -404
    GLOBE_Y0, GLOBE_Y1 = -404, -196
    RING_Y0, RING_Y1 = -206, -170          # burner collar
    FOUNT_TOP, FOUNT_BOT = -172, 0
    GLOBE_W, GLOBE_TOP_W, GLOBE_BOT_W = 98, 70, 78
    TUBE_FOOT, TUBE_BOW, TUBE_HEAD = 106, 140, 112   # half-widths of the bowed tubes
    HINGE_Y = -496
    TUBE_W = 26                            # r08: 22 -> 26 so the bow survives 16px
    FLAME_Y = -262
    FLAME_SCALE = 1.2
    p: list[str] = []
    h: list[str] = []

    defs += [
        lin("gFount", -126, 0, 126, 0, [(0, GRAPHITE_HI, 1), (0.25, GRAPHITE_MID, 1), (0.62, GRAPHITE_DARK, 1), (0.9, GRAPHITE_DEEP, 1), (1, GRAPHITE_HI, 1)]),
        lin("gFountV", 0, FOUNT_TOP, 0, FOUNT_BOT, [(0, "#FFFFFF", 0.10), (0.25, "#000", 0), (0.7, "#000", 0), (1, "#000", 0.30)]),
        lin("gBounce", 0, FOUNT_BOT, 0, FOUNT_BOT - 70, [(0, BOUNCE_PORCELAIN, BOUNCE_A), (1, BOUNCE_PORCELAIN, 0)]),
        lin("gMetalH", -110, 0, 110, 0, [(0, GRAPHITE_LIT, 1), (0.22, GRAPHITE_HI, 1), (0.6, GRAPHITE_MID, 1), (1, GRAPHITE_DARK, 1)]),
        lin("gTubeL", -TUBE_BOW - 12, 0, -TUBE_FOOT + 12, 0, [(0, GRAPHITE_LIT, 1), (0.45, GRAPHITE_HI, 1), (1, GRAPHITE_DARK, 1)]),
        lin("gTubeR", TUBE_FOOT - 12, 0, TUBE_BOW + 12, 0, [(0, "#B39274", 1), (0.4, GRAPHITE_MID, 1), (1, GRAPHITE_DEEP, 1)]),
        lin("gCap", 0, DOME_Y0, 0, DOME_Y1, [(0, CAP_LIT, 1), (0.5, GRAPHITE_LIT, 1), (1, GRAPHITE_HI, 1)]),
        lin("gCapH", -90, 0, 90, 0, [(0, "#FFFFFF", 0.10), (0.4, "#FFFFFF", 0), (1, "#000", 0.32)]),
        lin("gFunnel", 0, FUNNEL_Y0, 0, FUNNEL_Y1, [(0, GRAPHITE_LIT, 1), (0.5, GRAPHITE_HI, 1), (1, GRAPHITE_MID, 1)]),
        lin("gBail", -140, 0, 140, 0, [(0, GRAPHITE_LIT, 1), (0.5, GRAPHITE_HI, 1), (1, GRAPHITE_MID, 1)]),
        rad("gGlobeGlow", 0, FLAME_Y + 6, 168, [(0, "#FFE6AA", 1), (0.38, GLOBE_GLOW_MID, 0.94), (0.75, GLOBE_GLOW_OUT, 0.52), (1, GLOBE_GLOW_OUT, 0.22)]),
        lin("gGlassEdge", -GLOBE_W - 10, 0, GLOBE_W + 10, 0, [(0, GLASS_EDGE, 0.9), (0.12, GLASS_EDGE, 0.35), (0.3, GLASS_EDGE, 0), (0.84, "#FFE6BC", 0), (1, "#FFE6BC", 0.6)]),
        lin("gGlassTop", 0, GLOBE_Y0, 0, GLOBE_Y0 + 90, [(0, GLASS_EDGE, 0.40), (1, GLASS_EDGE, 0)]),
        lin("gFlame", 0, FLAME_Y - 66, 0, FLAME_Y + 44, [(0, FLAME_OUT, 0.0), (0.14, FLAME_MID, 0.95), (0.42, FLAME_IN, 1), (0.78, FLAME_MID, 1), (1, FLAME_OUT, 1)]),
        rad("gFlameCore", 0, FLAME_Y + 6, 20, [(0, "#FFFFFF", 1), (0.6, FLAME_CORE, 0.95), (1, FLAME_IN, 0)]),
        rad("gBloom", 0, FLAME_Y, 120, [(0, "#FFD98C", 0.62), (0.4, "#FFC163", 0.22), (1, "#FFC163", 0)]),
        lin("gBurner", -40, 0, 40, 0, [(0, GRAPHITE_MID, 0.8), (0.5, GRAPHITE_DARK, 0.85), (1, GRAPHITE_DEEP, 0.85)]),
        lin("gRim", -120, GLOBE_Y0, 60, GLOBE_Y0 + 140, [(0, GLASS_RIM, 0.95), (0.6, GLASS_RIM, 0.4), (1, GLASS_RIM, 0)]),
        blur("fContact", 14), blur("fContactCore", 5), blur("fSoft3", 3), blur("fSoft6", 6), blur("fBloom", 18),
    ]

    p.append(f'<g transform="{tf}">')
    # --- contact shadow (ground plane, drawn before the body) ---
    p.append(f'<ellipse cx="10" cy="2" rx="170" ry="26" fill="{CONTACT}" opacity="{CONTACT_A * 0.7:.2f}" filter="url(#fContact)"/>')
    p.append(f'<ellipse cx="4" cy="-2" rx="124" ry="11" fill="{CONTACT}" opacity="{CONTACT_A:.2f}" filter="url(#fContactCore)"/>')

    # --- bail handle (behind the cap), hinged on the tube heads ---
    bail = (f"M{-TUBE_HEAD},{HINGE_Y} C{-TUBE_HEAD - 18},{BAIL_APEX + 110} {-84},{BAIL_APEX + 8} {-26},{BAIL_APEX + 4} "
            f"Q0,{BAIL_APEX - 6} 26,{BAIL_APEX + 4} "
            f"C84,{BAIL_APEX + 8} {TUBE_HEAD + 18},{BAIL_APEX + 110} {TUBE_HEAD},{HINGE_Y}")
    p.append(f'<path d="{bail}" fill="none" stroke="url(#gBail)" stroke-width="11" stroke-linecap="round"/>')
    p.append(f'<path d="{bail}" fill="none" stroke="{GRAPHITE_RIM}" stroke-width="3" stroke-linecap="round" opacity="0.55" transform="translate(-2,-4)"/>')

    # --- bowed side tubes: fount shoulder -> out around the globe -> funnel ring ---
    for sx, g in ((-1, "gTubeL"), (1, "gTubeR")):
        d = (f"M{sx * TUBE_FOOT},{FOUNT_TOP + 26} C{sx * (TUBE_BOW + 6)},{FOUNT_TOP - 70} "
             f"{sx * (TUBE_BOW + 6)},{HINGE_Y + 90} {sx * TUBE_HEAD},{HINGE_Y + 6}")
        p.append(f'<path d="{d}" fill="none" stroke="{GRAPHITE_DEEP}" stroke-width="{TUBE_W + 6}" stroke-linecap="round"/>')
        p.append(f'<path d="{d}" fill="none" stroke="url(#{g})" stroke-width="{TUBE_W}" stroke-linecap="round"/>')
        p.append(f'<circle cx="{sx * TUBE_HEAD}" cy="{HINGE_Y}" r="9" fill="none" stroke="{GRAPHITE_MID}" stroke-width="5"/>')

    # --- bell fount with a flared foot ---
    fount = (f"M{-66},{FOUNT_TOP} H66 C{100},{FOUNT_TOP + 2} {116},{FOUNT_TOP + 22} {116},{FOUNT_TOP + 56} "
             f"V-40 C116,-22 {124},-14 {128},-6 Q{130},0 {122},0 H{-122} Q{-130},0 {-128},-6 "
             f"C{-124},-14 -116,-22 -116,-40 V{FOUNT_TOP + 52} "
             f"C{-116},{FOUNT_TOP + 22} {-100},{FOUNT_TOP + 2} {-66},{FOUNT_TOP} Z")
    p.append(f'<path d="{fount}" fill="url(#gFount)"/>')
    p.append(f'<path d="{fount}" fill="url(#gFountV)"/>')
    p.append(f'<path d="{fount}" fill="url(#gBounce)"/>')
    # shoulder catch, body seam above the foot, foot rim
    p.append(f'<path d="M{-98},{FOUNT_TOP + 10} C{-70},{FOUNT_TOP} 40,{FOUNT_TOP} 92,{FOUNT_TOP + 10}" fill="none" stroke="{GRAPHITE_RIM}" stroke-width="5" opacity="0.55" filter="url(#fSoft3)"/>')
    p.append(f'<path d="M{-116},-40 C{-70},-30 70,-30 116,-40" fill="none" stroke="{GRAPHITE_DEEP}" stroke-width="4" opacity="0.6"/>')
    p.append(f'<path d="M{-114},-45 C{-70},-35 70,-35 114,-45" fill="none" stroke="{GRAPHITE_RIM}" stroke-width="2.5" opacity="0.35"/>')
    p.append(f'<path d="M{-124},-6 C{-70},4 70,4 124,-6" fill="none" stroke="{GRAPHITE_RIM}" stroke-width="2.5" opacity="0.3"/>')
    # wick-adjuster knob on the fount front
    p.append(f'<circle cx="16" cy="{FOUNT_TOP + 42}" r="17" fill="url(#gMetalH)" stroke="{GRAPHITE_DEEP}" stroke-width="3"/>')
    p.append(f'<circle cx="12" cy="{FOUNT_TOP + 37}" r="6" fill="{GRAPHITE_RIM}" opacity="0.5" filter="url(#fSoft3)"/>')

    # --- burner collar under the globe ---
    p.append(f'<path d="{rr(-92, RING_Y0, 184, RING_Y1 - RING_Y0, 12)}" fill="url(#gMetalH)"/>')
    p.append(f'<path d="M{-84},{RING_Y0 + 3} H84" stroke="{GRAPHITE_RIM}" stroke-width="3" opacity="0.5"/>')

    # --- globe: clear glass, lit only near the flame ---
    globe = (f"M{-GLOBE_TOP_W},{GLOBE_Y0} C{-GLOBE_W - 8},{GLOBE_Y0 + 46} {-GLOBE_W - 10},{GLOBE_Y1 - 60} {-GLOBE_BOT_W},{GLOBE_Y1} "
             f"H{GLOBE_BOT_W} C{GLOBE_W + 10},{GLOBE_Y1 - 60} {GLOBE_W + 8},{GLOBE_Y0 + 46} {GLOBE_TOP_W},{GLOBE_Y0} Z")
    defs.append(f'<clipPath id="cGlobe{L["name"]}" clipPathUnits="userSpaceOnUse"><path d="{globe}"/></clipPath>')
    p.append(f'<path d="{globe}" fill="#FFFBF4" opacity="0.62"/>')
    p.append(f'<g clip-path="url(#cGlobe{L["name"]})">')
    p.append(f'<path d="{globe}" fill="url(#gGlobeGlow)"/>')
    # far-side tubes seen through the glass, faint (authored translucency)
    for sx in (-1, 1):
        p.append(f'<path d="M{sx * 60},{GLOBE_Y0} C{sx * 72},{GLOBE_Y0 + 70} {sx * 72},{GLOBE_Y1 - 70} {sx * 62},{GLOBE_Y1}" fill="none" stroke="{GLASS_EDGE}" stroke-width="5" opacity="0.28"/>')
    # burner + wick holder, seen through the glass
    p.append(f'<path d="M{-40},{GLOBE_Y1 + 2} C{-36},{FLAME_Y + 74} {-20},{FLAME_Y + 56} {-14},{FLAME_Y + 50} H14 C20,{FLAME_Y + 56} 36,{FLAME_Y + 74} 40,{GLOBE_Y1 + 2} Z" fill="url(#gBurner)" opacity="0.6"/>')
    p.append(f'<path d="{rr(-9, FLAME_Y + 38, 18, 16, 4)}" fill="{GRAPHITE_MID}" opacity="0.75"/>')
    p.append(f'<path d="{globe}" fill="url(#gGlassEdge)"/>')
    p.append(f'<path d="{globe}" fill="url(#gGlassTop)"/>')
    p.append("</g>")
    p.append(f'<path d="{globe}" fill="none" stroke="{GLASS_EDGE}" stroke-width="3" opacity="0.55"/>')

    # --- flame ---
    flame = (f"M0,{FLAME_Y - 64} C10,{FLAME_Y - 36} 26,{FLAME_Y - 4} 24,{FLAME_Y + 18} "
             f"C22,{FLAME_Y + 38} 10,{FLAME_Y + 46} 0,{FLAME_Y + 46} "
             f"C-10,{FLAME_Y + 46} -22,{FLAME_Y + 38} -24,{FLAME_Y + 18} "
             f"C-26,{FLAME_Y - 4} -10,{FLAME_Y - 36} 0,{FLAME_Y - 64} Z")
    p.append(f'<g transform="translate(0,{FLAME_Y + 46}) scale({FLAME_SCALE}) translate(0,{-(FLAME_Y + 46)})">')
    p.append(f'<path d="{flame}" fill="url(#gFlame)"/>')
    p.append(f'<ellipse cx="0" cy="{FLAME_Y + 12}" rx="12" ry="22" fill="url(#gFlameCore)"/>')
    p.append("</g>")

    # --- guard wires: an X plus one ring, bowed over the glass ---
    for sx in (-1, 1):
        w = (f"M{sx * -(GLOBE_W + 4)},{GLOBE_Y0 + 104} C{sx * -40},{GLOBE_Y0 + 124} {sx * 58},{GLOBE_Y1 - 56} {sx * (GLOBE_W - 4)},{GLOBE_Y1 - 14}")
        p.append(f'<path d="{w}" fill="none" stroke="{GRAPHITE_DARK}" stroke-width="6.5" stroke-linecap="round" opacity="0.9"/>')
    ry = GLOBE_Y1 - 52
    p.append(f'<path d="M{-GLOBE_W - 6},{ry} C{-50},{ry + 22} 50,{ry + 22} {GLOBE_W + 6},{ry}" fill="none" stroke="{GRAPHITE_DARK}" stroke-width="6" opacity="0.85"/>')

    # --- collar above the globe ---
    p.append(f'<path d="{rr(-84, COLLAR_Y0, 168, COLLAR_Y1 - COLLAR_Y0, 10)}" fill="url(#gMetalH)"/>')
    p.append(f'<path d="M{-76},{COLLAR_Y0 + 3} H76" stroke="{GRAPHITE_RIM}" stroke-width="3" opacity="0.45"/>')
    # --- funnel ring: narrow at the top, flaring to the collar, one row of holes ---
    funnel = (f"M{-FUNNEL_TOP_W},{FUNNEL_Y0} H{FUNNEL_TOP_W} C{FUNNEL_TOP_W + 10},{FUNNEL_Y0 + 24} {FUNNEL_BOT_W - 4},{FUNNEL_Y1 - 24} {FUNNEL_BOT_W},{FUNNEL_Y1} "
              f"H{-FUNNEL_BOT_W} C{-FUNNEL_BOT_W + 4},{FUNNEL_Y1 - 24} {-FUNNEL_TOP_W - 10},{FUNNEL_Y0 + 24} {-FUNNEL_TOP_W},{FUNNEL_Y0} Z")
    p.append(f'<path d="{funnel}" fill="url(#gFunnel)"/>')
    p.append(f'<path d="{funnel}" fill="url(#gCapH)"/>')
    for hx in (-44, -22, 0, 22, 44):
        p.append(f'<ellipse cx="{hx}" cy="{FUNNEL_Y1 - 16}" rx="6" ry="5.5" fill="{VENT_BLACK}" opacity="0.88"/>')
    # --- lip, vented cap band, brim, dome, finial ---
    p.append(f'<path d="{rr(-74, LIP_Y0, 148, LIP_Y1 - LIP_Y0, 6)}" fill="url(#gMetalH)"/>')
    p.append(f'<path d="{rr(-54, VENT_Y0, 108, VENT_Y1 - VENT_Y0, 6)}" fill="url(#gMetalH)"/>')
    p.append(f'<path d="{rr(-54, VENT_Y0, 108, VENT_Y1 - VENT_Y0, 6)}" fill="url(#gCapH)"/>')
    for vx in (-33, -11, 11, 33):
        p.append(f'<path d="{rr(vx - 7, VENT_Y0 + 8, 14, 17, 5)}" fill="{VENT_BLACK}" opacity="0.9"/>')
        p.append(f'<path d="{rr(vx - 4, VENT_Y0 + 18, 8, 6, 3)}" fill="#E7A15A" opacity="0.5"/>')  # glow inside vents
    p.append(f'<path d="{rr(-80, BRIM_Y0, 160, BRIM_Y1 - BRIM_Y0, 6)}" fill="url(#gMetalH)"/>')
    cap = (f"M{-70},{DOME_Y1} C{-64},{DOME_Y0 + 8} {-36},{DOME_Y0} 0,{DOME_Y0 - 1} "
           f"C36,{DOME_Y0} 64,{DOME_Y0 + 8} 70,{DOME_Y1} Z")
    p.append(f'<path d="{cap}" fill="url(#gCap)"/>')
    p.append(f'<path d="{cap}" fill="url(#gCapH)"/>')
    p.append(f'<path d="M{-52},{DOME_Y0 + 12} C{-34},{DOME_Y0 + 2} -8,{DOME_Y0} 18,{DOME_Y0 + 1}" fill="none" stroke="{GRAPHITE_RIM}" stroke-width="4" stroke-linecap="round" opacity="0.6" filter="url(#fSoft3)"/>')
    p.append(f'<ellipse cx="0" cy="{FINIAL_Y}" rx="13" ry="8" fill="url(#gMetalH)"/>')
    p.append("</g>")

    # --- highlights (above everything in this take) ---
    h.append(f'<g transform="{tf}">')
    h.append(f'<circle cx="0" cy="{FLAME_Y}" r="130" fill="url(#gBloom)"/>')
    # soft glass rim catch on the upper left, warm, never pure white (grammar #6)
    h.append(f'<path d="M{-62},{GLOBE_Y0 + 16} C{-92},{GLOBE_Y0 + 50} {-100},{GLOBE_Y0 + 110} {-94},{GLOBE_Y0 + 160}" '
             f'fill="none" stroke="url(#gRim)" stroke-width="9" stroke-linecap="round" filter="url(#fSoft3)"/>')
    h.append(f'<path d="M{-50},{GLOBE_Y0 + 26} C{-66},{GLOBE_Y0 + 48} {-72},{GLOBE_Y0 + 76} {-72},{GLOBE_Y0 + 100}" '
             f'fill="none" stroke="{GLASS_RIM}" stroke-width="4" stroke-linecap="round" opacity="0.7"/>')
    h.append(f'<path d="M{GLOBE_W - 6},{GLOBE_Y0 + 60} C{GLOBE_W + 2},{GLOBE_Y0 + 100} {GLOBE_W + 2},{GLOBE_Y1 - 80} {GLOBE_W - 8},{GLOBE_Y1 - 40}" '
             f'fill="none" stroke="{GLASS_RIM}" stroke-width="3" stroke-linecap="round" opacity="0.45"/>')
    h.append("</g>")
    return p, h


# =============================================================================
# the code card and its removed line
# =============================================================================
def card(defs: list[str], L: dict) -> list[str]:
    x, y, w, h, r = L["CARD"]
    n = L["name"]
    out: list[str] = []
    defs += [
        lin(f"gCard{n}", 0, y, 0, y + h, [(0, CARD_TOP, 1), (0.55, CARD_MID, 1), (1, CARD_BOT, 1)]),
        lin(f"gCardRim{n}", x, y, x + w * 0.6, y + h * 0.6, [(0, "#FFFFFF", 0.95), (0.5, "#FFFFFF", 0.4), (1, "#FFFFFF", 0)]),
        lin("gCode", 0, -1, 0, 1, [(0, CODE_TOP, 1), (0.5, CODE_MID, 1), (1, CODE_BOT, 1)], units="objectBoundingBox"),
        lin("gEmber", 0, 0, 0, 1, [(0, EMBER_HI, 1), (0.42, EMBER, 1), (1, EMBER_LOW, 1)], units="objectBoundingBox"),
        lin("gEmberEnds", 0, 0, 1, 0, [(0, EMBER_END, 0.55), (0.12, EMBER_END, 0), (0.88, EMBER_END, 0), (1, EMBER_END, 0.6)], units="objectBoundingBox"),
        lin("gEmberGel", 0, 0, 0, 1, [(0, EMBER_CORE, 0.85), (1, EMBER_GOLD, 0)], units="objectBoundingBox"),
        blur("fCardShadow", 22), blur("fCardShadowCore", 7), blur("fGlow", 14), blur("fPool", 40),
        blur("fBar", 2.2),
    ]
    # cast shadow + seat
    out.append(f'<path d="{rr(x + 14, y + 30, w - 10, h, r)}" fill="{CARD_SHADOW}" opacity="{CARD_SHADOW_A}" filter="url(#fCardShadow)"/>')
    out.append(f'<path d="{rr(x + 6, y + h - 30, w - 8, 44, 18)}" fill="{CARD_SHADOW}" opacity="{CARD_SHADOW_A * 1.2:.2f}" filter="url(#fCardShadowCore)"/>')
    # thickness lip (seat edge) then face
    out.append(f'<path d="{rr(x, y + 12, w, h, r)}" fill="{CARD_LIP}"/>')
    out.append(f'<path d="{rr(x, y, w, h, r)}" fill="url(#gCard{n})"/>')
    out.append(f'<path d="{rr(x + 1.5, y + 1.5, w - 3, h - 3, r - 1.5)}" fill="none" stroke="url(#gCardRim{n})" stroke-width="3"/>')
    # the beam's pool on the card, centred where it lands
    px, py, prx, pry = L["POOL"]
    defs.append(f'<clipPath id="cCard{n}" clipPathUnits="userSpaceOnUse"><path d="{rr(x, y, w, h, r)}"/></clipPath>')
    out.append(f'<g clip-path="url(#cCard{n})">')
    out.append(f'<ellipse cx="{px}" cy="{py}" rx="{prx}" ry="{pry}" fill="{BEAM_POOL}" opacity="{BEAM_POOL_A}" filter="url(#fPool)"/>')
    out.append("</g>")
    return out


def card_lines(L: dict) -> list[str]:
    """Bars are printed on the card, so they are painted AFTER the beam lights the face."""
    out: list[str] = []
    for (cy, lx, lw, removed) in L["LINES"]:
        if removed:
            continue
        bh = L["BAR_H"]
        out.append(f'<path d="{rr(lx, cy - bh / 2 + 3, lw, bh, bh / 2)}" fill="#3A332D" opacity="0.16" filter="url(#fBar)"/>')
        out.append(f'<path d="{rr(lx, cy - bh / 2, lw, bh, bh / 2)}" fill="url(#gCode)"/>')
        out.append(f'<path d="M{lx + bh / 2},{cy - bh / 2 + 2.5} H{lx + lw - bh / 2}" stroke="{CODE_EDGE}" stroke-width="2.5" stroke-linecap="round" opacity="0.6"/>')
    # the removed line: ember gel bar, struck through, minus in the gutter
    for (cy, lx, lw, removed) in L["LINES"]:
        if not removed:
            continue
        bh = L["REMOVED_H"]
        out.append(f'<ellipse cx="{lx + lw / 2}" cy="{cy}" rx="{lw / 2 + 40}" ry="{bh / 2 + 34}" fill="{CARD_WARM}" opacity="0.9" filter="url(#fGlow)"/>')
        out.append(f'<path d="{rr(lx - 6, cy - bh / 2 + 2, lw + 12, bh + 6, bh / 2)}" fill="{EMBER_GLOW}" opacity="{EMBER_GLOW_A}" filter="url(#fGlow)"/>')
        out.append(f'<path d="{rr(lx, cy - bh / 2, lw, bh, bh / 2)}" fill="url(#gEmber)"/>')
        out.append(f'<path d="{rr(lx, cy - bh / 2, lw, bh, bh / 2)}" fill="url(#gEmberEnds)"/>')
        # gel top highlight inset (translucent body, not a specular)
        out.append(f'<path d="{rr(lx + 16, cy - bh / 2 + 6, lw - 32, bh * 0.34, bh * 0.17)}" fill="url(#gEmberGel)" opacity="0.75"/>')
        # inner lower shade
        out.append(f'<path d="M{lx + bh / 2},{cy + bh / 2 - 3} H{lx + lw - bh / 2}" stroke="{EMBER_STRIKE}" stroke-width="3" stroke-linecap="round" opacity="0.25"/>')
        # strike-through
        out.append(f'<path d="M{lx + 22},{cy + 1} H{lx + lw - 22}" stroke="{EMBER_STRIKE}" stroke-width="7" stroke-linecap="round" opacity="0.9"/>')
        # minus in the gutter
        gx = L["GUTTER_X"]
        out.append(f'<path d="{rr(gx - 18, cy - 6, 36, 12, 6)}" fill="{EMBER_STRIKE}"/>')
    return out


def beam(defs: list[str], L: dict) -> list[str]:
    (sx1, sy1), (sx2, sy2) = L["BEAM_SRC"]
    (dx1, dy1), (dx2, dy2) = L["BEAM_DST"]
    n = L["name"]
    cx0, cy0 = (sx1 + sx2) / 2, (sy1 + sy2) / 2
    cx1, cy1 = (dx1 + dx2) / 2, (dy1 + dy2) / 2
    defs += [
        lin(f"gBeam{n}", cx0, cy0, cx1, cy1, [(0, BEAM, BEAM_A), (0.45, BEAM, BEAM_A * 0.72), (1, BEAM, 0)]),
        blur("fBeam", 12),
    ]
    d = f"M{sx1},{sy1} L{dx1},{dy1} L{dx2},{dy2} L{sx2},{sy2} Z"
    return [f'<path d="{d}" fill="url(#gBeam{n})" filter="url(#fBeam)"/>']


def ground(defs: list[str]) -> tuple[list[str], list[str]]:
    defs += [
        lin("gGround", 0, 0, 0, S, [(0, GROUND_TOP, 1), (0.5, GROUND_MID, 1), (1, GROUND_BOT, 1)]),
        rad("gGroundHi", 360, 140, 620, [(0, "#FFFFFF", 0.7), (1, "#FFFFFF", 0)]),
        rad("gVignette", 512, 470, 720, [(0, GROUND_VIGNETTE, 0), (0.72, GROUND_VIGNETTE, 0), (1, GROUND_VIGNETTE, GROUND_VIGNETTE_A)]),
        lin("gRimLight", 0, 0, 0, S, [(0, RIM_LIGHT, RIM_LIGHT_A), (0.45, RIM_LIGHT, 0.35), (1, RIM_LIGHT, 0.15)]),
    ]
    bg = [
        f'<rect width="{S}" height="{S}" fill="url(#gGround)"/>',
        f'<rect width="{S}" height="{S}" fill="url(#gGroundHi)"/>',
        f'<rect width="{S}" height="{S}" fill="url(#gVignette)"/>',
    ]
    rim = [f'<path d="{SQUIRCLE}" fill="none" stroke="url(#gRimLight)" stroke-width="7"/>']
    return bg, rim


def build(L: dict) -> str:
    defs: list[str] = [f'<clipPath id="tile"><path d="{SQUIRCLE}"/></clipPath>']
    bg, rim = ground(defs)
    # paint order: card face -> beam (lights the gap and the face) -> printed bars
    mid = card(defs, L) + beam(defs, L) + card_lines(L)
    body, hi = lantern(defs, L)
    groups = {"bg": bg, "mid": mid, "fg": body, "highlight": hi + rim}
    inner = "\n  ".join(
        f'<g id="{k}">\n    ' + "\n    ".join(v) + "\n  </g>" for k, v in groups.items()
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}">\n'
        f"<defs>\n  " + "\n  ".join(dict.fromkeys(defs)) + "\n</defs>\n"
        f'<g clip-path="url(#tile)">\n  {inner}\n</g>\n</svg>\n'
    )


def render(svg: Path, png: Path, px: int) -> None:
    subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), str(svg), "-o", str(png)], check=True)


def main() -> None:
    (OUT / "icon.svg").write_text(build(BESIDE), encoding="utf-8")
    (OUT / "icon-overlap.svg").write_text(build(OVERLAP), encoding="utf-8")
    if "--png" in sys.argv:
        render(OUT / "icon.svg", OUT / "icon.png", 1024)
        render(OUT / "icon.svg", OUT / "icon-256.png", 256)
        render(OUT / "icon.svg", OUT / "icon-128.png", 128)
    print("wrote icon.svg, icon-overlap.svg" + (" + icon.png/256/128" if "--png" in sys.argv else ""))


if __name__ == "__main__":
    main()
