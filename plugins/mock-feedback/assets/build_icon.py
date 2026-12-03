#!/usr/bin/env python3
"""build_icon.py — the layered SVG master for the `mock-feedback` skill icon.

Concept: "The marked-up mock". A mock page stands on a porcelain cushion with a
column of margin notes beside it. Most of the notes are struck through and have
gone grey; two are lassoed in ember and are the only warm things in the tile.
The composition performs the skill's verb — long feedback goes in, the few
changes that matter come out — rather than illustrating "feedback" with a
speech bubble.

The signature move is the lasso: a loop drawn past its own start, the way a
person actually circles something on a printout, with a second lighter pass
riding the inside of the first. The strike-throughs overshoot their bars for
the same reason.

Two takes are authored from the same material constants so the audit sheet
judges the composition rather than the palette:

    TAKE = "margin"   portrait mock page, six notes in the right margin,
                      four struck and two lassoed. Ships as icon.svg.
    TAKE = "tabs"     the same triage read as sticky tabs on the page edge:
                      the struck ones folded flat and grey, two standing proud
                      in ember. Ships as icon-engineA2-tabs.svg.

Geometry and material are named constants, so a later fidelity round is a
parameter edit rather than path surgery.

    python3 build_icon.py            # writes icon.svg + icon-engineA2-tabs.svg
    python3 build_icon.py --export   # ...and icon.png / icon-256.png / icon-128.png
"""

from __future__ import annotations

import math
import pathlib
import subprocess
import sys

S = 1024
ASSETS = pathlib.Path(__file__).resolve().parent
SQUIRCLE = (ASSETS / "squircle-path.txt").read_text().strip()

# ---------------------------------------------------------------- palette
# Sampled, not invented.
#
# Family ground and accent read off this marketplace's own 256px tiles
# (clarify, mockup-fidelity, be-my-witness, eli5): porcelain running
# (249,245,238) at the crown to (229,221,205) at the base, and an accent
# cluster of (224,98,50) / (210,85,29) / (217,120,80) / (230,140,80) around
# Fledgeling's #C4622D.
#
# The light model and the value ramp are read off
# references/corpus/apple-2026/ in the same porcelain register — apple-26
# (Reminders), apple-23 (Safari), apple-28 (Photos), apple-31 (News): tile 255
# at the top falling to ~235 at the base in a near-neutral ramp, brightest
# point high and left of centre, shaded faces warm-dark rather than blue, and
# Reminders' rule lines sitting at ~(193,193,192) against a ~(245,246,246)
# page — a figure-ground of only ~1.3:1 for the quiet furniture, with the
# colour reserved entirely for the discs. The quiet-furniture ratio is copied;
# the accent ratio is not, because the two lassoed notes have to carry 16px.
GROUND_HI, GROUND_MID, GROUND_LO = "#FDFAF3", "#F6F1E6", "#E4DBC8"
VIGNETTE = "#9C8D74"

# The page is porcelain gel: white at the lit corner, warm-grey in the shade,
# with a warm-dark extrusion. Never blue.
PAGE_HI, PAGE_MID, PAGE_LO = "#FFFFFF", "#F7F3EA", "#EADFCC"
PAGE_EDGE = "#CFC3AC"
PAGE_SIDE_HI, PAGE_SIDE_LO = "#D8CCB5", "#B3A78E"
SHADOW = "#6E5C44"

# Page furniture — the wireframe content. Deliberately quiet: it is the thing
# being reviewed, not the subject.
WIRE = "#8A8172"

# Retired notes: a warm graphite gel that has lost its chroma.
NOTE_HI, NOTE_MID, NOTE_LO = "#9A9183", "#6E675B", "#4A443A"
STRIKE = "#453F36"

# One warm accent, reserved for the two notes that survive and nothing else.
EMBER, EMBER_HOT, EMBER_CORE = "#C4622D", "#E8803C", "#FFD9AC"
EMBER_DEEP = "#8E441C"

# ---------------------------------------------------------------- geometry
# The page sits left of centre; the margin column right of it. The group's
# optical centre is pulled a little above the geometric one because the cast
# shadow adds visual weight below.
PAGE_X, PAGE_Y = 128.0, 196.0
PAGE_W, PAGE_H = 392.0, 632.0
PAGE_R = 34.0                 # corner radius of the mock page
PAGE_SIDE = 22.0              # extrusion depth down-right: the page has thickness
PAD = 46.0                    # page padding to its own content

NOTE_X = 592.0                # where the margin column starts
NOTE_H = 32.0                 # gel bar height
NOTE_R = 16.0
# Five notes, not six: at 16px a sixth bar costs more legibility than the extra
# "most" buys. Widths vary the way real notes do, and the two that survive are
# deliberately the narrower ones so their loops never crowd the mask.
NOTE_WIDTHS = (252.0, 198.0, 268.0, 176.0, 232.0)
NOTE_PITCH = 124.0
NOTE_CY0 = 512.0 - 2.0 * NOTE_PITCH
KEPT = (1, 3)                 # which notes survive — asymmetric on purpose

LASSO_RX_PAD = 32.0           # how far the loop stands off the bar it circles
LASSO_RY = 52.0
LASSO_W = 16.0

STRIKE_OVERSHOOT = 15.0
# A long bar cannot carry much tilt: at -11 degrees the line left the bar at
# both ends and read as a slash beside it rather than a strike through it.
STRIKE_TILT = -4.0

CONTACT_Y = PAGE_Y + PAGE_H + 26.0


def f(v: float) -> str:
    return f"{v:.1f}"


def note_cy(i: int) -> float:
    return NOTE_CY0 + i * NOTE_PITCH


def rr(x: float, y: float, w: float, h: float, r: float) -> str:
    """A rounded rect as an explicit path, so it can be used in a clipPath."""
    r = min(r, w / 2, h / 2)
    return (f"M {f(x + r)} {f(y)} H {f(x + w - r)} A {f(r)} {f(r)} 0 0 1 {f(x + w)} {f(y + r)} "
            f"V {f(y + h - r)} A {f(r)} {f(r)} 0 0 1 {f(x + w - r)} {f(y + h)} "
            f"H {f(x + r)} A {f(r)} {f(r)} 0 0 1 {f(x)} {f(y + h - r)} "
            f"V {f(y + r)} A {f(r)} {f(r)} 0 0 1 {f(x + r)} {f(y)} Z")


def lasso(cx: float, cy: float, rx: float, ry: float,
          start_deg: float = -42.0, sweep_deg: float = 388.0,
          wobble: float = 0.040, n: int = 72) -> str:
    """A loop drawn past its own start, with a slow radial wobble and a tail
    that peels outward over the last fifth — the way a person circles
    something by hand. Open path, round caps.

    The peel is deliberate: a loop that merely closes reads as a drawn ellipse,
    and the raster take's one clear win over the first master was that its tail
    visibly crossed outside where it began."""
    pts = []
    for i in range(n + 1):
        u = i / n
        t = math.radians(start_deg + sweep_deg * u)
        k = 1.0 + wobble * math.sin(2.4 * t + 0.7) + 0.5 * wobble * math.sin(3.7 * t)
        peel = 0.0 if u < 0.80 else ((u - 0.80) / 0.20) ** 1.3
        drift = 1.0 + 0.012 * u + 0.075 * peel
        pts.append((cx + rx * k * drift * math.cos(t),
                    cy + ry * k * drift * math.sin(t)))
    return "M " + " L ".join(f"{f(x)} {f(y)}" for x, y in pts)


# ----------------------------------------------------------------- the page

def page_body() -> str:
    return rr(PAGE_X, PAGE_Y, PAGE_W, PAGE_H, PAGE_R)


def page_side() -> str:
    """The extruded right/bottom face: the page read as a slab, not a print."""
    x, y, w, h, r, d = PAGE_X, PAGE_Y, PAGE_W, PAGE_H, PAGE_R, PAGE_SIDE
    return (f"M {f(x + w)} {f(y + r)} "
            f"L {f(x + w + d)} {f(y + r + d)} "
            f"V {f(y + h + d - r)} "
            f"A {f(r)} {f(r)} 0 0 1 {f(x + w + d - r)} {f(y + h + d)} "
            f"H {f(x + r + d)} "
            f"L {f(x + r)} {f(y + h)} "
            f"H {f(x + w - r)} "
            f"A {f(r)} {f(r)} 0 0 0 {f(x + w)} {f(y + h - r)} Z")


def page_content() -> str:
    """The mock's own furniture. Quiet on purpose — the subject is the markup."""
    cx = PAGE_X + PAD
    cw = PAGE_W - 2 * PAD
    out = []
    # header bar
    out.append(f'<path d="{rr(cx, PAGE_Y + 66, cw, 52, 14)}" fill="{WIRE}" fill-opacity="0.34"/>')
    out.append(f'<path d="{rr(cx, PAGE_Y + 66, cw * 0.44, 52, 14)}" fill="{WIRE}" fill-opacity="0.20"/>')
    # hero block, with the image placeholder inside it. The placeholder is the
    # one piece of furniture that names the page as a MOCK rather than as a
    # document — the raster take found it first and it is worth the detail.
    hy, hh = PAGE_Y + 154, 188.0
    out.append(f'<path d="{rr(cx, hy, cw, hh, 20)}" fill="{WIRE}" fill-opacity="0.19"/>')
    out.append(f'<path d="{rr(cx, hy, cw, hh, 20)}" fill="none" stroke="{WIRE}" '
               f'stroke-opacity="0.24" stroke-width="3"/>')
    mx, mw = cx + 0.14 * cw, 0.72 * cw
    base = hy + hh - 0.22 * hh
    out.append(f'<circle cx="{f(mx + 0.74 * mw)}" cy="{f(hy + 0.30 * hh)}" r="{f(0.085 * hh)}" '
               f'fill="{WIRE}" fill-opacity="0.34"/>')
    out.append(f'<path d="M {f(mx)} {f(base)} L {f(mx + 0.30 * mw)} {f(base - 0.40 * hh)} '
               f'L {f(mx + 0.55 * mw)} {f(base)} Z" fill="{WIRE}" fill-opacity="0.34"/>')
    out.append(f'<path d="M {f(mx + 0.44 * mw)} {f(base)} L {f(mx + 0.70 * mw)} '
               f'{f(base - 0.26 * hh)} L {f(mx + 0.96 * mw)} {f(base)} Z" '
               f'fill="{WIRE}" fill-opacity="0.26"/>')
    # text lines
    ly = hy + hh + 44
    for k, frac in enumerate((1.0, 1.0, 0.62)):
        out.append(f'<path d="{rr(cx, ly + k * 42, cw * frac, 18, 9)}" '
                   f'fill="{WIRE}" fill-opacity="0.25"/>')
    # a control at the foot
    out.append(f'<path d="{rr(cx, ly + 3 * 42 + 32, 132, 46, 12)}" fill="{WIRE}" fill-opacity="0.31"/>')
    return "\n      ".join(out)


# -------------------------------------------------------------- the margin

def note_bar(i: int, w: float, cy: float, kept: bool) -> str:
    """One margin note as a gel slab: body ramp, top rim light, contact shade."""
    y = cy - NOTE_H / 2
    grad = "noteKept" if kept else "noteGone"
    op = "1" if kept else "0.82"
    out = [f'<path d="{rr(NOTE_X, y + 6, w, NOTE_H, NOTE_R)}" fill="{SHADOW}" '
           f'fill-opacity="{0.24 if kept else 0.10}" filter="url(#barBlur)"/>',
           f'<path d="{rr(NOTE_X, y, w, NOTE_H, NOTE_R)}" fill="url(#{grad})" fill-opacity="{op}"/>',
           f'<path d="M {f(NOTE_X + NOTE_R)} {f(y + 3)} H {f(NOTE_X + w - NOTE_R)}" '
           f'stroke="#FFFFFF" stroke-opacity="{0.48 if kept else 0.22}" stroke-width="3.5" '
           f'stroke-linecap="round"/>']
    return "\n      ".join(out)


def strike(i: int, w: float, cy: float) -> str:
    """The retiring line: overshoots the bar, tilted, drawn over the gel."""
    half = w / 2 + STRIKE_OVERSHOOT
    cx = NOTE_X + w / 2
    dy = math.tan(math.radians(STRIKE_TILT)) * half
    x1, y1 = cx - half, cy - dy
    x2, y2 = cx + half, cy + dy
    return (f'<path d="M {f(x1)} {f(y1 + 4)} L {f(x2)} {f(y2 + 4)}" stroke="#FFFFFF" '
            f'stroke-opacity="0.30" stroke-width="8" stroke-linecap="round"/>\n      '
            f'<path d="M {f(x1)} {f(y1)} L {f(x2)} {f(y2)}" stroke="{STRIKE}" '
            f'stroke-opacity="0.90" stroke-width="8" stroke-linecap="round"/>')


def lasso_marks(w: float, cy: float) -> str:
    """The ember loop around a surviving note, plus its light pass."""
    cx = NOTE_X + w / 2
    rx = w / 2 + LASSO_RX_PAD
    d = lasso(cx, cy, rx, LASSO_RY)
    d_in = lasso(cx, cy - 3.0, rx - 6.0, LASSO_RY - 5.0, start_deg=-14.0, sweep_deg=352.0)
    return (f'<ellipse cx="{f(cx)}" cy="{f(cy)}" rx="{f(rx * 1.5)}" ry="{f(LASSO_RY * 1.7)}" '
            f'fill="url(#emberBloom)"/>\n      '
            f'<path d="{d}" fill="none" stroke="{EMBER_DEEP}" stroke-opacity="0.30" '
            f'stroke-width="{f(LASSO_W + 8)}" stroke-linecap="round" filter="url(#barBlur)"/>\n      '
            f'<path d="{d}" fill="none" stroke="url(#lassoInk)" stroke-width="{f(LASSO_W)}" '
            f'stroke-linecap="round"/>\n      '
            f'<path d="{d_in}" fill="none" stroke="{EMBER_CORE}" stroke-opacity="0.30" '
            f'stroke-width="3.5" stroke-linecap="round"/>')


def margin_svg() -> str:
    gone, kept, lassos = [], [], []
    for i, w in enumerate(NOTE_WIDTHS):
        cy = note_cy(i)
        is_kept = i in KEPT
        if is_kept:
            kept.append(note_bar(i, w, cy, True))
            lassos.append(lasso_marks(w, cy))
        else:
            gone.append(note_bar(i, w, cy, False))
            gone.append(strike(i, w, cy))
    return document(margin_defs(), f"""
    <g id="bg">
      <rect width="{S}" height="{S}" fill="url(#ground)"/>
      <rect width="{S}" height="{S}" fill="url(#vignette)"/>
    </g>

    <g id="mid">
      <g filter="url(#castShadow)">
        <ellipse cx="{f(PAGE_X + PAGE_W / 2 + 26)}" cy="{f(CONTACT_Y + 14)}"
                 rx="{f(PAGE_W * 0.56)}" ry="38" fill="{SHADOW}" fill-opacity="0.50"/>
      </g>
      <path d="{page_side()}" fill="url(#pageSide)"/>
      <path d="{page_body()}" fill="url(#page)"/>
      <g clip-path="url(#pageClip)">
        {page_content()}
        <path d="M {f(PAGE_X)} {f(PAGE_Y + PAGE_H)} h {f(PAGE_W)}" stroke="{PAGE_EDGE}"
              stroke-opacity="0.55" stroke-width="6"/>
        <ellipse cx="{f(PAGE_X + 0.26 * PAGE_W)}" cy="{f(PAGE_Y + 0.10 * PAGE_H)}"
                 rx="{f(0.52 * PAGE_W)}" ry="{f(0.20 * PAGE_H)}" fill="#FFFFFF"
                 fill-opacity="0.34" filter="url(#softBlur)"/>
      </g>
      <path d="{page_body()}" fill="none" stroke="url(#pageRim)" stroke-width="3.5"/>
    </g>

    <g id="fg">
      {''.join(gone)}
      {''.join(kept)}
      {''.join(lassos)}
    </g>

    <g id="highlight">
      <path d="{SQUIRCLE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.80" stroke-width="8"/>
      <path d="{SQUIRCLE}" fill="none" stroke="#C7B9A0" stroke-opacity="0.35" stroke-width="2"/>
    </g>""")


def margin_defs() -> str:
    return f"""
    <linearGradient id="page" x1="{f(PAGE_X)}" y1="{f(PAGE_Y)}" x2="{f(PAGE_X + PAGE_W)}" y2="{f(PAGE_Y + PAGE_H)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{PAGE_HI}"/>
      <stop offset="0.55" stop-color="{PAGE_MID}"/>
      <stop offset="1" stop-color="{PAGE_LO}"/>
    </linearGradient>
    <linearGradient id="pageSide" x1="{f(PAGE_X + PAGE_W)}" y1="{f(PAGE_Y)}" x2="{f(PAGE_X + PAGE_W)}" y2="{f(PAGE_Y + PAGE_H + PAGE_SIDE)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{PAGE_SIDE_HI}"/>
      <stop offset="1" stop-color="{PAGE_SIDE_LO}"/>
    </linearGradient>
    <linearGradient id="pageRim" x1="{f(PAGE_X)}" y1="{f(PAGE_Y)}" x2="{f(PAGE_X + PAGE_W)}" y2="{f(PAGE_Y + PAGE_H)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.95"/>
      <stop offset="0.5" stop-color="{PAGE_EDGE}" stop-opacity="0.45"/>
      <stop offset="1" stop-color="{PAGE_EDGE}" stop-opacity="0.80"/>
    </linearGradient>
    <linearGradient id="noteGone" x1="0" y1="{f(NOTE_CY0 - NOTE_H / 2)}" x2="0" y2="{f(NOTE_CY0 + NOTE_H / 2)}" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
      <stop offset="0" stop-color="#ABA294"/>
      <stop offset="0.5" stop-color="#8E8678"/>
      <stop offset="1" stop-color="#655E53"/>
    </linearGradient>
    <linearGradient id="noteKept" x1="0" y1="{f(NOTE_CY0 - NOTE_H / 2)}" x2="0" y2="{f(NOTE_CY0 + NOTE_H / 2)}" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
      <stop offset="0" stop-color="{NOTE_HI}"/>
      <stop offset="0.5" stop-color="{NOTE_MID}"/>
      <stop offset="1" stop-color="{NOTE_LO}"/>
    </linearGradient>
    <linearGradient id="lassoInk" x1="{f(NOTE_X)}" y1="{f(NOTE_CY0 - 40)}" x2="{f(NOTE_X + 240)}" y2="{f(NOTE_CY0 + 100)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{EMBER_HOT}"/>
      <stop offset="0.6" stop-color="{EMBER}"/>
      <stop offset="1" stop-color="#A54F22"/>
    </linearGradient>
    <radialGradient id="emberBloom" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{EMBER_HOT}" stop-opacity="0.16"/>
      <stop offset="0.6" stop-color="{EMBER}" stop-opacity="0.07"/>
      <stop offset="1" stop-color="{EMBER}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="pageClip"><path d="{page_body()}"/></clipPath>
    <filter id="barBlur" x="-40%" y="-120%" width="180%" height="340%">
      <feGaussianBlur stdDeviation="7"/>
    </filter>"""


# ------------------------------------------------------------ the tabs take

TAB_W, TAB_H, TAB_R = 150.0, 62.0, 16.0
TAB_PITCH = 104.0
TAB_X = 548.0
T_PAGE_X, T_PAGE_Y, T_PAGE_W, T_PAGE_H = 196.0, 206.0, 372.0, 612.0


def tabs_svg() -> str:
    cy0 = 512.0 - 2.0 * TAB_PITCH
    tabs = []
    for i in range(5):
        cy = cy0 + i * TAB_PITCH
        kept = i in (1, 3)
        y = cy - TAB_H / 2
        if kept:
            tabs.append(
                f'<path d="{rr(TAB_X, y + 8, TAB_W + 34, TAB_H, TAB_R)}" fill="{SHADOW}" '
                f'fill-opacity="0.26" filter="url(#barBlur)"/>'
                f'<path d="{rr(TAB_X, y, TAB_W + 34, TAB_H, TAB_R)}" fill="url(#tabKept)"/>'
                f'<path d="M {f(TAB_X + TAB_R)} {f(y + 4)} H {f(TAB_X + TAB_W + 34 - TAB_R)}" '
                f'stroke="{EMBER_CORE}" stroke-opacity="0.55" stroke-width="4" stroke-linecap="round"/>')
        else:
            tabs.append(
                f'<path d="{rr(TAB_X, y + 12, TAB_W, TAB_H - 24, TAB_R - 6)}" fill="url(#tabGone)" '
                f'fill-opacity="0.85"/>'
                f'<path d="M {f(TAB_X - 10)} {f(cy + 4)} H {f(TAB_X + TAB_W + 10)}" '
                f'stroke="{STRIKE}" stroke-opacity="0.80" stroke-width="7" stroke-linecap="round"/>')
    return document(f"""
    <linearGradient id="page" x1="{f(T_PAGE_X)}" y1="{f(T_PAGE_Y)}" x2="{f(T_PAGE_X + T_PAGE_W)}" y2="{f(T_PAGE_Y + T_PAGE_H)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{PAGE_HI}"/>
      <stop offset="0.55" stop-color="{PAGE_MID}"/>
      <stop offset="1" stop-color="{PAGE_LO}"/>
    </linearGradient>
    <linearGradient id="tabKept" x1="{f(TAB_X)}" y1="0" x2="{f(TAB_X + TAB_W + 34)}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{EMBER_HOT}"/>
      <stop offset="0.6" stop-color="{EMBER}"/>
      <stop offset="1" stop-color="{EMBER_DEEP}"/>
    </linearGradient>
    <linearGradient id="tabGone" x1="0" y1="{f(cy0 := 512.0 - 2.0 * TAB_PITCH)}" x2="0" y2="{f(cy0 + TAB_H)}" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
      <stop offset="0" stop-color="{NOTE_HI}"/>
      <stop offset="1" stop-color="{NOTE_LO}"/>
    </linearGradient>
    <clipPath id="pageClip"><path d="{rr(T_PAGE_X, T_PAGE_Y, T_PAGE_W, T_PAGE_H, PAGE_R)}"/></clipPath>
    <filter id="barBlur" x="-40%" y="-120%" width="180%" height="340%">
      <feGaussianBlur stdDeviation="7"/>
    </filter>""", f"""
    <g id="bg">
      <rect width="{S}" height="{S}" fill="url(#ground)"/>
      <rect width="{S}" height="{S}" fill="url(#vignette)"/>
    </g>

    <g id="mid">
      <g filter="url(#castShadow)">
        <ellipse cx="{f(T_PAGE_X + T_PAGE_W / 2 + 20)}" cy="{f(T_PAGE_Y + T_PAGE_H + 34)}"
                 rx="{f(T_PAGE_W * 0.56)}" ry="30" fill="{SHADOW}" fill-opacity="0.38"/>
      </g>
      {''.join(tabs)}
      <path d="{rr(T_PAGE_X, T_PAGE_Y, T_PAGE_W, T_PAGE_H, PAGE_R)}" fill="url(#page)"/>
      <g clip-path="url(#pageClip)">
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 56, T_PAGE_W - 80, 50, 13)}" fill="{WIRE}" fill-opacity="0.24"/>
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 136, T_PAGE_W - 80, 164, 18)}" fill="{WIRE}" fill-opacity="0.13"/>
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 330, T_PAGE_W - 80, 16, 8)}" fill="{WIRE}" fill-opacity="0.17"/>
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 368, T_PAGE_W - 80, 16, 8)}" fill="{WIRE}" fill-opacity="0.17"/>
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 406, (T_PAGE_W - 80) * 0.62, 16, 8)}" fill="{WIRE}" fill-opacity="0.17"/>
        <path d="{rr(T_PAGE_X + 40, T_PAGE_Y + 476, 128, 44, 12)}" fill="{WIRE}" fill-opacity="0.22"/>
        <ellipse cx="{f(T_PAGE_X + 0.26 * T_PAGE_W)}" cy="{f(T_PAGE_Y + 0.10 * T_PAGE_H)}"
                 rx="{f(0.52 * T_PAGE_W)}" ry="{f(0.20 * T_PAGE_H)}" fill="#FFFFFF"
                 fill-opacity="0.34" filter="url(#softBlur)"/>
      </g>
      <path d="{rr(T_PAGE_X, T_PAGE_Y, T_PAGE_W, T_PAGE_H, PAGE_R)}" fill="none"
            stroke="{PAGE_EDGE}" stroke-opacity="0.55" stroke-width="3.5"/>
    </g>

    <g id="fg"></g>

    <g id="highlight">
      <path d="{SQUIRCLE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.80" stroke-width="8"/>
      <path d="{SQUIRCLE}" fill="none" stroke="#C7B9A0" stroke-opacity="0.35" stroke-width="2"/>
    </g>""")


# ---------------------------------------------------------------- document

def document(defs: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">
  <defs>
    <clipPath id="tile"><path d="{SQUIRCLE}"/></clipPath>
    <radialGradient id="ground" cx="368" cy="258" r="980" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{GROUND_HI}"/>
      <stop offset="0.52" stop-color="{GROUND_MID}"/>
      <stop offset="1" stop-color="{GROUND_LO}"/>
    </radialGradient>
    <radialGradient id="vignette" cx="512" cy="512" r="740" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{VIGNETTE}" stop-opacity="0"/>
      <stop offset="0.72" stop-color="{VIGNETTE}" stop-opacity="0.05"/>
      <stop offset="1" stop-color="{VIGNETTE}" stop-opacity="0.17"/>
    </radialGradient>
    <filter id="castShadow" x="-40%" y="-80%" width="180%" height="300%">
      <feGaussianBlur stdDeviation="24"/>
    </filter>
    <filter id="softBlur" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="22"/>
    </filter>{defs}
  </defs>
  <g clip-path="url(#tile)">{body}
  </g>
</svg>
"""


# ---------------------------------------------------------------- exports

def export(master: pathlib.Path):
    for size, name in ((1024, "icon.png"), (256, "icon-256.png"), (128, "icon-128.png")):
        subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size),
                        str(master), "-o", str(ASSETS / name)], check=True)
        print(f"  exported {name}")


def main():
    (ASSETS / "icon.svg").write_text(margin_svg())
    print("  wrote icon.svg (marked-up mock, six margin notes — the master)")
    (ASSETS / "icon-engineA2-tabs.svg").write_text(tabs_svg())
    print("  wrote icon-engineA2-tabs.svg (edge tabs variant)")
    if "--export" in sys.argv:
        export(ASSETS / "icon.svg")


if __name__ == "__main__":
    main()
