#!/usr/bin/env python3
"""Generate Lookout's macOS app icon takes ("The Signal Lamp").

Direction (user-approved): matte graphite Aldis shutter signal lamp resting on
the warm fledgeling-plugins porcelain cushion tile, with horizontal slats over
a recessed optical lens and one central slat tilted open so an ember-orange
beam glows out across the lower louver and porcelain floor.

Takes emitted by this script:
  icon.svg         Take A1: circular matte-graphite Aldis shutter drum with
                   right-hand shutter knob and glowing central ember aperture.
  icon-hooded.svg  Take A2: chamfered rectangular hooded beacon frame (second
                   hand-authored vector take compensating for Arrow 1.1
                   AI Gateway budget exhaustion).

Material and light tokens are anchored to the four Apple 2026 porcelain
exemplars (apple-31, apple-23, apple-26, apple-18), the house porcelain tile
(simyard / mac-doctor), and the corpus-referenced GPT Image 2 render
(icon-raster-05fb2a.png).

Round 2 refinements from direct side-by-side visual inspection against Take C:
  - Replaced the flat elliptical glow behind the open bay with a recessed
    circular optical reflector bowl clipped cleanly below Slat 3, eliminating
    the stray orange crescent in Gap 2 and giving authentic barrel depth.
  - Shaped each shutter blade with recessed circular-clearance side chamfers
    and crisp lower machined bevels so louvers read as physical rotating metal
    slats inside the barrel throat.
  - Shifted graphite ramp from cool blue-slate to neutral charcoal-graphite
    for sharper figure-ground warmth against the incandescent ember core.
  - Enriched the lower porcelain floor spill and inner-throat amber bounce.
"""
from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parent
SQUIRCLE = (
    Path(__file__).resolve().parents[2]
    / "create-mac-icon"
    / "assets"
    / "squircle-path.txt"
).read_text(encoding="utf-8").strip()

# ---- canvas & optical geometry (Take A1: Circular Aldis Drum) ----------------
S = 1024
CX = 496                # shifted slightly left so drum + right knob balance
CY = 496                # optical lift above midpoint so floor bloom breathes
R_OUTER = 342           # outer matte-graphite barrel radius (~67% width)
R_CHAMFER = 332         # outer machined bevel face
R_BEZEL_IN = 282        # inner bezel lip before barrel throat
R_THROAT = 266          # recessed inner barrel throat
R_APERTURE = 258        # circular shutter bay radius
R_REFLECTOR = 234       # recessed circular optical reflector bowl radius

KNOB_CX = CX + R_OUTER + 42
KNOB_CY = CY + 4
KNOB_R = 32

# Horizontal louver bands inside aperture (y spans CY - 258 = 238 .. CY + 258 = 754)
SLAT_1 = (234, 322)     # top curved chord
SLAT_2 = (334, 416)     # upper-mid shutter blade
SLAT_3 = (428, 488)     # tilted-open central blade (foreshortened)
OPEN_GAP = (488, 572)   # 84px luminous ember aperture (~16.3% of aperture height)
SLAT_4 = (572, 652)     # lower-mid blade catching warm bounce
SLAT_5 = (664, 758)     # bottom curved chord

# ---- material tokens (2 hue families: neutral charcoal-graphite + ember) -----
GROUND_TOP = "#FDFDFB"
GROUND_MID = "#F6F0E6"
GROUND_BOT = "#ECE4D6"
GROUND_VIGNETTE = "#9E927E"

GRAPHITE_RIM_HI = "#8D9299"
GRAPHITE_HI = "#595E65"
GRAPHITE_MID = "#34373D"
GRAPHITE_DARK = "#1F2126"
GRAPHITE_DEEP = "#121417"
CAVITY_BLACK = "#090A0C"

SLAT_TOP = "#4C5058"
SLAT_BODY = "#35383E"
SLAT_LOW = "#202227"
SLAT_EDGE_HI = "#888D95"
SLAT_EDGE_DIM = "#52565E"

EMBER_CORE = "#FFF29E"
EMBER_GOLD = "#FFBD36"
EMBER_MID = "#FF6D14"
EMBER_RICH = "#E84206"
EMBER_DEEP = "#A32204"
EMBER_RIM_WALL = "#641304"

BOUNCE_BRIGHT = "#FFA640"
BOUNCE_MID = "#CE5214"
BOUNCE_WARM_SLATE = "#523225"

FLOOR_GLOW_IN = "#FF862A"
FLOOR_GLOW_MID = "#F25D10"
SHADOW_COOL = "#171A20"
SPEC_WHITE = "#F5F7FA"


def layered(groups: dict[str, list[str]]) -> str:
    """Emit the 4 named layer groups expected by fidelity.py structure."""
    return "\n  ".join(
        f'<g id="{name}">\n    ' + "\n    ".join(groups[name]) + "\n  </g>"
        for name in ("bg", "mid", "fg", "highlight")
    )


def chord_half_width(y: float, r: float = R_APERTURE - 6) -> float:
    dy = abs(y - CY)
    if dy >= r:
        return 0.0
    return math.sqrt(r * r - dy * dy)


def slat_blade_path(y0: float, y1: float, inset: float = 10.0, taper: float = 10.0, corner: float = 10.0) -> str:
    """Trapezoidal beveled shutter blade sitting cleanly inside the circular barrel."""
    hw_top = max(chord_half_width(y0) - inset, 40.0)
    hw_bot = max(chord_half_width(y1) - inset, 40.0)
    # Give each tilted blade a subtle trapezoidal widening toward its lower protruding edge
    x_tl = CX - hw_top + taper * 0.35
    x_tr = CX + hw_top - taper * 0.35
    x_bl = CX - hw_bot
    x_br = CX + hw_bot
    c = corner
    return (
        f"M{x_tl + c:.1f},{y0:.1f} "
        f"L{x_tr - c:.1f},{y0:.1f} "
        f"Q{x_tr:.1f},{y0:.1f} {x_tr + (x_br - x_tr) * 0.25:.1f},{y0 + c:.1f} "
        f"L{x_br:.1f},{y1 - c:.1f} "
        f"Q{x_br:.1f},{y1:.1f} {x_br - c:.1f},{y1:.1f} "
        f"L{x_bl + c:.1f},{y1:.1f} "
        f"Q{x_bl:.1f},{y1:.1f} {x_bl:.1f},{y1 - c:.1f} "
        f"L{x_tl - (x_tl - x_bl) * 0.25:.1f},{y0 + c:.1f} "
        f"Q{x_tl:.1f},{y0:.1f} {x_tl + c:.1f},{y0:.1f} Z"
    )


def build_drum_svg() -> str:
    """Take A1: Circular Aldis Signal Lamp Drum (shipping master)."""
    defs = f"""<defs>
  <clipPath id="tile"><path d="{SQUIRCLE}"/></clipPath>
  <clipPath id="aperture"><circle cx="{CX}" cy="{CY}" r="{R_APERTURE}"/></clipPath>
  <clipPath id="openBayClip"><rect x="{CX - R_APERTURE}" y="{OPEN_GAP[0] - 8}" width="{R_APERTURE * 2}" height="{OPEN_GAP[1] - OPEN_GAP[0] + 18}"/></clipPath>

  <linearGradient id="groundGrad" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GROUND_TOP}"/>
    <stop offset="0.56" stop-color="{GROUND_MID}"/>
    <stop offset="1" stop-color="{GROUND_BOT}"/>
  </linearGradient>

  <radialGradient id="studioKey" cx="0.28" cy="0.14" r="0.78">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.62"/>
    <stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/>
    <stop offset="1" stop-color="{GROUND_VIGNETTE}" stop-opacity="0.14"/>
  </radialGradient>

  <radialGradient id="floorBloom" cx="0.5" cy="0.30" r="0.58">
    <stop offset="0" stop-color="{FLOOR_GLOW_IN}" stop-opacity="0.64"/>
    <stop offset="0.46" stop-color="{FLOOR_GLOW_MID}" stop-opacity="0.28"/>
    <stop offset="1" stop-color="{FLOOR_GLOW_MID}" stop-opacity="0"/>
  </radialGradient>

  <linearGradient id="outerWall" x1="0.18" y1="0.08" x2="0.82" y2="0.92">
    <stop offset="0" stop-color="{GRAPHITE_HI}"/>
    <stop offset="0.38" stop-color="{GRAPHITE_MID}"/>
    <stop offset="0.76" stop-color="{GRAPHITE_DARK}"/>
    <stop offset="1" stop-color="{GRAPHITE_DEEP}"/>
  </linearGradient>

  <linearGradient id="bezelFace" x1="0.14" y1="0.08" x2="0.84" y2="0.92">
    <stop offset="0" stop-color="{GRAPHITE_RIM_HI}"/>
    <stop offset="0.18" stop-color="{GRAPHITE_HI}"/>
    <stop offset="0.48" stop-color="{GRAPHITE_MID}"/>
    <stop offset="0.82" stop-color="{GRAPHITE_DARK}"/>
    <stop offset="1" stop-color="{GRAPHITE_DEEP}"/>
  </linearGradient>

  <linearGradient id="innerThroat" x1="0.2" y1="0.1" x2="0.8" y2="0.95">
    <stop offset="0" stop-color="{CAVITY_BLACK}"/>
    <stop offset="0.45" stop-color="{GRAPHITE_DEEP}"/>
    <stop offset="0.85" stop-color="{GRAPHITE_DARK}"/>
    <stop offset="1" stop-color="{GRAPHITE_MID}"/>
  </linearGradient>

  <linearGradient id="knobEar" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GRAPHITE_HI}"/>
    <stop offset="0.5" stop-color="{GRAPHITE_MID}"/>
    <stop offset="1" stop-color="{GRAPHITE_DEEP}"/>
  </linearGradient>

  <radialGradient id="knobSphere" cx="0.34" cy="0.28" r="0.72">
    <stop offset="0" stop-color="{GRAPHITE_RIM_HI}"/>
    <stop offset="0.32" stop-color="{GRAPHITE_HI}"/>
    <stop offset="0.68" stop-color="{GRAPHITE_DARK}"/>
    <stop offset="1" stop-color="{CAVITY_BLACK}"/>
  </radialGradient>

  <radialGradient id="emberLens" cx="0.5" cy="0.46" r="0.56">
    <stop offset="0" stop-color="{EMBER_CORE}"/>
    <stop offset="0.24" stop-color="{EMBER_GOLD}"/>
    <stop offset="0.56" stop-color="{EMBER_MID}"/>
    <stop offset="0.84" stop-color="{EMBER_RICH}"/>
    <stop offset="1" stop-color="{EMBER_DEEP}"/>
  </radialGradient>

  <linearGradient id="emberGlare" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{EMBER_CORE}" stop-opacity="0.76"/>
    <stop offset="0.42" stop-color="{EMBER_GOLD}" stop-opacity="0.26"/>
    <stop offset="1" stop-color="{EMBER_RICH}" stop-opacity="0"/>
  </linearGradient>

  <linearGradient id="slatCool" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GRAPHITE_DEEP}"/>
    <stop offset="0.20" stop-color="{SLAT_LOW}"/>
    <stop offset="0.62" stop-color="{SLAT_BODY}"/>
    <stop offset="0.90" stop-color="{SLAT_TOP}"/>
    <stop offset="1" stop-color="{SLAT_EDGE_HI}"/>
  </linearGradient>

  <linearGradient id="slatUpperMid" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GRAPHITE_DEEP}"/>
    <stop offset="0.16" stop-color="{SLAT_LOW}"/>
    <stop offset="0.58" stop-color="{SLAT_BODY}"/>
    <stop offset="0.88" stop-color="{SLAT_TOP}"/>
    <stop offset="1" stop-color="{SLAT_EDGE_HI}"/>
  </linearGradient>

  <linearGradient id="slatTilted" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{CAVITY_BLACK}"/>
    <stop offset="0.22" stop-color="{SLAT_LOW}"/>
    <stop offset="0.68" stop-color="{SLAT_BODY}"/>
    <stop offset="0.86" stop-color="{BOUNCE_MID}"/>
    <stop offset="0.95" stop-color="{BOUNCE_BRIGHT}"/>
    <stop offset="1" stop-color="{EMBER_CORE}"/>
  </linearGradient>

  <linearGradient id="slatBounce" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{BOUNCE_BRIGHT}"/>
    <stop offset="0.15" stop-color="{BOUNCE_MID}"/>
    <stop offset="0.46" stop-color="{BOUNCE_WARM_SLATE}"/>
    <stop offset="0.78" stop-color="{SLAT_BODY}"/>
    <stop offset="0.93" stop-color="{SLAT_TOP}"/>
    <stop offset="1" stop-color="{SLAT_EDGE_DIM}"/>
  </linearGradient>

  <radialGradient id="slatBounceCenter" cx="0.5" cy="0.0" r="0.64">
    <stop offset="0" stop-color="{EMBER_GOLD}" stop-opacity="0.78"/>
    <stop offset="0.38" stop-color="{EMBER_MID}" stop-opacity="0.42"/>
    <stop offset="0.78" stop-color="{EMBER_RICH}" stop-opacity="0.10"/>
    <stop offset="1" stop-color="{EMBER_RICH}" stop-opacity="0"/>
  </radialGradient>

  <linearGradient id="slatBottom" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{BOUNCE_WARM_SLATE}"/>
    <stop offset="0.18" stop-color="{SLAT_BODY}"/>
    <stop offset="0.65" stop-color="{SLAT_LOW}"/>
    <stop offset="1" stop-color="{GRAPHITE_DEEP}"/>
  </linearGradient>

  <linearGradient id="bezelSpecArc" x1="0.1" y1="0.05" x2="0.75" y2="0.75">
    <stop offset="0" stop-color="{SPEC_WHITE}" stop-opacity="0.80"/>
    <stop offset="0.35" stop-color="{SPEC_WHITE}" stop-opacity="0.22"/>
    <stop offset="0.65" stop-color="{SPEC_WHITE}" stop-opacity="0"/>
  </linearGradient>

  <linearGradient id="warmInnerRim" x1="0.5" y1="0" x2="0.5" y2="1">
    <stop offset="0" stop-color="{EMBER_MID}" stop-opacity="0"/>
    <stop offset="0.48" stop-color="{EMBER_MID}" stop-opacity="0"/>
    <stop offset="0.78" stop-color="{EMBER_MID}" stop-opacity="0.62"/>
    <stop offset="1" stop-color="{EMBER_GOLD}" stop-opacity="0.95"/>
  </linearGradient>

  <radialGradient id="apertureAO" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0.76" stop-color="{CAVITY_BLACK}" stop-opacity="0"/>
    <stop offset="0.92" stop-color="{CAVITY_BLACK}" stop-opacity="0.48"/>
    <stop offset="1" stop-color="{CAVITY_BLACK}" stop-opacity="0.88"/>
  </radialGradient>

  <filter id="blurFloor" x="-35%" y="-35%" width="170%" height="170%">
    <feGaussianBlur stdDeviation="32"/>
  </filter>
  <filter id="blurShadow" x="-25%" y="-25%" width="150%" height="150%">
    <feGaussianBlur stdDeviation="16"/>
  </filter>
  <filter id="blurTight" x="-25%" y="-25%" width="150%" height="150%">
    <feGaussianBlur stdDeviation="7"/>
  </filter>
  <filter id="blurGlow" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="15"/>
  </filter>
</defs>"""

    x_left = CX - R_APERTURE - 10
    w_full = (R_APERTURE + 10) * 2
    gap_y, gap_h = OPEN_GAP[0], OPEN_GAP[1] - OPEN_GAP[0]

    # Top and bottom chord blades hug the circular throat cleanly; middle 3 blades use
    # beveled trapezoidal clearance chamfers so louvers read as physical rotating metal slats.
    p_slat2 = slat_blade_path(SLAT_2[0], SLAT_2[1], inset=7, taper=8, corner=10)
    p_slat3 = slat_blade_path(SLAT_3[0], SLAT_3[1], inset=6, taper=10, corner=9)
    p_slat4 = slat_blade_path(SLAT_4[0], SLAT_4[1], inset=8, taper=8, corner=10)

    hw_lip = chord_half_width(SLAT_3[1]) - 10

    groups = {
        "bg": [
            f'<rect width="{S}" height="{S}" fill="url(#groundGrad)"/>',
            f'<rect width="{S}" height="{S}" fill="url(#studioKey)"/>',
        ],
        "mid": [
            # Rich warm ember spill blooming onto the warm porcelain floor below the drum
            f'<ellipse cx="{CX}" cy="{CY + R_OUTER - 4}" rx="304" ry="128" fill="url(#floorBloom)" filter="url(#blurFloor)"/>',
            # Grounded cool ambient contact shadows beneath drum & right lever knob
            f'<ellipse cx="{CX + 4}" cy="{CY + 24}" rx="{R_OUTER - 4}" ry="{R_OUTER - 6}" fill="{SHADOW_COOL}" opacity="0.22" filter="url(#blurShadow)"/>',
            f'<ellipse cx="{CX + 2}" cy="{CY + 14}" rx="{R_OUTER - 12}" ry="{R_OUTER - 14}" fill="{SHADOW_COOL}" opacity="0.27" filter="url(#blurTight)"/>',
            f'<ellipse cx="{KNOB_CX + 3}" cy="{KNOB_CY + 14}" rx="34" ry="28" fill="{SHADOW_COOL}" opacity="0.22" filter="url(#blurTight)"/>',
            # Right-hand Aldis shutter trigger lug & spherical knob
            f'<path d="M{CX + R_OUTER - 26},{CY - 52} Q{CX + R_OUTER + 18},{CY - 32} {CX + R_OUTER + 28},{CY - 10} L{CX + R_OUTER + 28},{CY + 18} Q{CX + R_OUTER + 18},{CY + 38} {CX + R_OUTER - 26},{CY + 58} Z" fill="url(#knobEar)"/>',
            f'<rect x="{CX + R_OUTER + 6}" y="{CY - 9}" width="32" height="22" rx="8" fill="{GRAPHITE_DARK}"/>',
            f'<circle cx="{KNOB_CX}" cy="{KNOB_CY}" r="{KNOB_R}" fill="url(#knobSphere)"/>',
            # Outer matte-graphite drum housing & stepped machined bezel
            f'<circle cx="{CX}" cy="{CY}" r="{R_OUTER}" fill="url(#outerWall)"/>',
            f'<circle cx="{CX}" cy="{CY}" r="{R_CHAMFER}" fill="url(#bezelFace)"/>',
            f'<circle cx="{CX}" cy="{CY}" r="{R_BEZEL_IN + 5}" fill="{GRAPHITE_DARK}"/>',
            f'<circle cx="{CX}" cy="{CY}" r="{R_BEZEL_IN}" fill="url(#innerThroat)"/>',
            f'<circle cx="{CX}" cy="{CY}" r="{R_THROAT}" fill="{CAVITY_BLACK}"/>',
        ],
        "fg": [
            '<g clip-path="url(#aperture)">',
            # Deep black interior optical housing
            f'  <rect x="{x_left}" y="{CY - R_APERTURE}" width="{w_full}" height="{R_APERTURE * 2}" fill="{CAVITY_BLACK}"/>',
            # Recessed circular optical reflector bowl strictly inside open bay
            '  <g clip-path="url(#openBayClip)">',
            f'    <circle cx="{CX}" cy="{CY + 16}" r="{R_REFLECTOR}" fill="{EMBER_RIM_WALL}"/>',
            f'    <circle cx="{CX}" cy="{CY + 16}" r="{R_REFLECTOR - 14}" fill="url(#emberLens)"/>',
            # Crisp concave circular glass-reflector side wall arcs (key depth cue from Engine C)
            f'    <circle cx="{CX}" cy="{CY + 16}" r="{R_REFLECTOR - 14}" fill="none" stroke="{EMBER_GOLD}" stroke-opacity="0.38" stroke-width="5"/>',
            # Soft incandescent bloom centered in the open aperture
            f'    <ellipse cx="{CX}" cy="{gap_y + gap_h * 0.45:.1f}" rx="190" ry="52" fill="{EMBER_MID}" opacity="0.46" filter="url(#blurGlow)"/>',
            f'    <rect x="{CX - 220}" y="{gap_y}" width="440" height="32" fill="url(#emberGlare)"/>',
            "  </g>",
            # Subtle warm whisper inside Gap 2 (pure soft atmospheric glow, no hard shape!)
            f'  <rect x="{CX - 150}" y="{SLAT_2[1] + 2}" width="300" height="8" fill="{EMBER_RICH}" opacity="0.22" filter="url(#blurTight)"/>',
            # 5 physical horizontal beveled shutter blades
            f'  <rect x="{x_left}" y="{SLAT_1[0]}" width="{w_full}" height="{SLAT_1[1] - SLAT_1[0]}" rx="10" fill="url(#slatCool)"/>',
            f'  <path d="{p_slat2}" fill="url(#slatUpperMid)"/>',
            f'  <path d="{p_slat3}" fill="url(#slatTilted)"/>',
            # Slat 4: catches intense central ember bounce across its upper bevel
            f'  <path d="{p_slat4}" fill="url(#slatBounce)"/>',
            f'  <path d="{p_slat4}" fill="url(#slatBounceCenter)"/>',
            # Slat 5: bottom chord hugging the circular throat rim cleanly
            f'  <rect x="{x_left}" y="{SLAT_5[0]}" width="{w_full}" height="{SLAT_5[1] - SLAT_5[0]}" rx="10" fill="url(#slatBottom)"/>',
            # Crisp machined louver bottom-edge specular lines on cool blades
            f'  <line x1="{CX - chord_half_width(SLAT_1[1]) + 18:.1f}" y1="{SLAT_1[1] - 3}" x2="{CX + chord_half_width(SLAT_1[1]) - 18:.1f}" y2="{SLAT_1[1] - 3}" stroke="{SLAT_EDGE_HI}" stroke-opacity="0.42" stroke-width="3" stroke-linecap="round"/>',
            f'  <line x1="{CX - chord_half_width(SLAT_2[1]) + 18:.1f}" y1="{SLAT_2[1] - 3}" x2="{CX + chord_half_width(SLAT_2[1]) - 18:.1f}" y2="{SLAT_2[1] - 3}" stroke="{SLAT_EDGE_HI}" stroke-opacity="0.52" stroke-width="3" stroke-linecap="round"/>',
            f'  <line x1="{CX - chord_half_width(SLAT_4[1]) + 18:.1f}" y1="{SLAT_4[1] - 3}" x2="{CX + chord_half_width(SLAT_4[1]) - 18:.1f}" y2="{SLAT_4[1] - 3}" stroke="{SLAT_EDGE_HI}" stroke-opacity="0.42" stroke-width="3" stroke-linecap="round"/>',
            # Incandescent razor edge along tilted Slat 3's illuminated underside lip
            f'  <line x1="{CX - hw_lip + 6:.1f}" y1="{SLAT_3[1] - 2}" x2="{CX + hw_lip - 6:.1f}" y2="{SLAT_3[1] - 2}" stroke="{EMBER_CORE}" stroke-width="4.5" stroke-linecap="round" opacity="0.94"/>',
            # Ambient occlusion where slats recess into the cylindrical throat
            f'  <circle cx="{CX}" cy="{CY}" r="{R_APERTURE}" fill="url(#apertureAO)"/>',
            "</g>",
        ],
        "highlight": [
            # Outer drum crisp top-left directional rim specular
            f'<circle cx="{CX}" cy="{CY}" r="{R_OUTER - 2}" fill="none" stroke="url(#bezelSpecArc)" stroke-width="5"/>',
            # Inner stepped bezel crisp rim line + incandescent warm lower-throat arc
            f'<circle cx="{CX}" cy="{CY}" r="{R_BEZEL_IN}" fill="none" stroke="{SPEC_WHITE}" stroke-opacity="0.16" stroke-width="2.5"/>',
            f'<circle cx="{CX}" cy="{CY}" r="{R_THROAT + 2}" fill="none" stroke="url(#warmInnerRim)" stroke-width="5"/>',
            # Focused specular glint on the shutter trigger knob (top-left)
            f'<ellipse cx="{KNOB_CX - 9}" cy="{KNOB_CY - 10}" rx="8.5" ry="5.5" transform="rotate(-28 {KNOB_CX - 9} {KNOB_CY - 10})" fill="{SPEC_WHITE}" opacity="0.50"/>',
            # Porcelain cushion subtle inner rim gleam
            f'<path d="{SQUIRCLE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.52" stroke-width="4"/>',
        ],
    }

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">\n'
        f"{defs}\n"
        f'<g clip-path="url(#tile)">\n'
        f"  {layered(groups)}\n"
        f"</g>\n"
        f"</svg>\n"
    )


def build_hooded_svg() -> str:
    """Take A2: Chamfered rectangular hooded signal-lamp housing (alternate take)."""
    bx, by, bw, bh, br = 192, 202, 640, 608, 128
    in_x, in_y, in_w, in_h, in_r = 258, 268, 508, 476, 86
    defs = f"""<defs>
  <clipPath id="tileH"><path d="{SQUIRCLE}"/></clipPath>
  <clipPath id="bayH"><rect x="{in_x}" y="{in_y}" width="{in_w}" height="{in_h}" rx="{in_r}"/></clipPath>
  <linearGradient id="groundH" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{GROUND_TOP}"/>
    <stop offset="0.56" stop-color="{GROUND_MID}"/>
    <stop offset="1" stop-color="{GROUND_BOT}"/>
  </linearGradient>
  <radialGradient id="floorH" cx="0.5" cy="0.3" r="0.55">
    <stop offset="0" stop-color="{FLOOR_GLOW_IN}" stop-opacity="0.48"/>
    <stop offset="0.5" stop-color="{FLOOR_GLOW_MID}" stop-opacity="0.18"/>
    <stop offset="1" stop-color="{FLOOR_GLOW_MID}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="boxGrad" x1="0.12" y1="0.06" x2="0.88" y2="0.94">
    <stop offset="0" stop-color="{GRAPHITE_HI}"/>
    <stop offset="0.45" stop-color="{GRAPHITE_MID}"/>
    <stop offset="1" stop-color="{GRAPHITE_DEEP}"/>
  </linearGradient>
  <linearGradient id="slatH" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{SLAT_LOW}"/>
    <stop offset="0.7" stop-color="{SLAT_BODY}"/>
    <stop offset="1" stop-color="{SLAT_EDGE_HI}"/>
  </linearGradient>
  <radialGradient id="emberH" cx="0.5" cy="0.5" r="0.55">
    <stop offset="0" stop-color="{EMBER_CORE}"/>
    <stop offset="0.32" stop-color="{EMBER_GOLD}"/>
    <stop offset="0.68" stop-color="{EMBER_MID}"/>
    <stop offset="1" stop-color="{EMBER_DEEP}"/>
  </radialGradient>
  <filter id="blurH" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="22"/>
  </filter>
</defs>"""

    groups = {
        "bg": [
            f'<rect width="{S}" height="{S}" fill="url(#groundH)"/>',
        ],
        "mid": [
            f'<ellipse cx="512" cy="816" rx="280" ry="96" fill="url(#floorH)" filter="url(#blurH)"/>',
            f'<rect x="{bx}" y="{by + 20}" width="{bw}" height="{bh}" rx="{br}" fill="{SHADOW_COOL}" opacity="0.24" filter="url(#blurH)"/>',
            f'<rect x="424" y="156" width="176" height="58" rx="26" fill="{GRAPHITE_MID}"/>',
            f'<rect x="454" y="176" width="116" height="26" rx="12" fill="{GROUND_TOP}"/>',
            f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="{br}" fill="url(#boxGrad)"/>',
            f'<rect x="{in_x - 10}" y="{in_y - 10}" width="{in_w + 20}" height="{in_h + 20}" rx="{in_r + 8}" fill="{GRAPHITE_DEEP}"/>',
        ],
        "fg": [
            '<g clip-path="url(#bayH)">',
            f'  <rect x="{in_x}" y="{in_y}" width="{in_w}" height="{in_h}" fill="{CAVITY_BLACK}"/>',
            f'  <ellipse cx="512" cy="528" rx="240" ry="110" fill="url(#emberH)"/>',
            f'  <rect x="{in_x}" y="274" width="{in_w}" height="82" rx="10" fill="url(#slatH)"/>',
            f'  <rect x="{in_x}" y="370" width="{in_w}" height="82" rx="10" fill="url(#slatH)"/>',
            f'  <rect x="{in_x}" y="572" width="{in_w}" height="78" rx="10" fill="url(#slatH)"/>',
            f'  <rect x="{in_x}" y="664" width="{in_w}" height="80" rx="10" fill="url(#slatH)"/>',
            "</g>",
        ],
        "highlight": [
            f'<rect x="{bx + 3}" y="{by + 3}" width="{bw - 6}" height="{bh - 6}" rx="{br - 2}" fill="none" stroke="{SPEC_WHITE}" stroke-opacity="0.28" stroke-width="4"/>',
            f'<line x1="{in_x + 24}" y1="452" x2="{in_x + in_w - 24}" y2="452" stroke="{EMBER_CORE}" stroke-width="4" stroke-linecap="round"/>',
            f'<path d="{SQUIRCLE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="4"/>',
        ],
    }

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">\n'
        f"{defs}\n"
        f'<g clip-path="url(#tileH)">\n'
        f"  {layered(groups)}\n"
        f"</g>\n"
        f"</svg>\n"
    )


def main() -> None:
    (OUT / "icon.svg").write_text(build_drum_svg(), encoding="utf-8")
    (OUT / "icon-hooded.svg").write_text(build_hooded_svg(), encoding="utf-8")
    print(f"Wrote {OUT / 'icon.svg'} and {OUT / 'icon-hooded.svg'}")


if __name__ == "__main__":
    main()
