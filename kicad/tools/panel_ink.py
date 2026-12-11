"""Panel lettering for the "score" style panel: writes kicad/panel_ink.json (glyph outlines, rules) for gen_panel_score.py.

Run with a python3 that has fontTools (not KiCad's):  python3 tools/panel_ink.py
Fonts are macOS system fonts: DIN Condensed Bold (labels, 12 degree slant, as on the Buchla Historic series panels) and
Futura (the title strip). Coordinates are panel mm from the top-left, y down.
"""
import json
import math
import os

from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTCollection, TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "panel_ink.json")
SF = "/System/Library/Fonts/Supplemental/"
DIN = TTFont(SF + "DIN Condensed Bold.ttf")
FUT = TTCollection(SF + "Futura.ttc").fonts[0]
W, H = 50.5, 128.5
SKEW = math.tan(math.radians(12))


class Flat(BasePen):
    """glyph outline -> closed polylines (curves cut into 8 pieces)"""

    def __init__(s, gs, out):
        super().__init__(gs)
        s.out, s.c = out, None

    def _moveTo(s, p):
        s.c = [p]; s.out.append(s.c)

    def _lineTo(s, p):
        s.c.append(p)

    def _curveToOne(s, a, b, c):
        p0 = s.c[-1]
        s.c += [tuple((1 - t) ** 3 * p0[i] + 3 * (1 - t) ** 2 * t * a[i] + 3 * (1 - t) * t * t * b[i] + t ** 3 * c[i] for i in (0, 1))
                for t in (k / 8 for k in range(1, 9))]

    def _qCurveToOne(s, a, b):
        p0 = s.c[-1]
        s.c += [tuple((1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * a[i] + t * t * b[i] for i in (0, 1)) for t in (k / 8 for k in range(1, 9))]

    def _closePath(s):
        s.c = None


GLYPHS, LINES, BOXES = [], [], []


def text(s, cx, base, cap, font=DIN, skew=SKEW, bold=.1, track=0.0, hs=1.13, anchor="middle"):
    """outlined text; base = baseline y, cap = cap height (mm). Returns (x0, x1) of the ink."""
    gs, cm = font.getGlyphSet(), font.getBestCmap()
    gl = [cm[ord(c)] for c in s]
    bp = BoundsPen(gs); gs[cm[ord("H")]].draw(bp)
    k = cap / bp.bounds[3]
    q = k * hs
    adv = [gs[g].width * q for g in gl]
    w = sum(adv) + track * (len(s) - 1)
    x = {"middle": cx - w / 2, "start": cx, "end": cx - w}[anchor] - skew * cap / 2
    x0 = x
    for g, a in zip(gl, adv):
        cs = []
        gs[g].draw(TransformPen(Flat(gs, cs), (q, 0, skew * k, -k, x, base)))
        GLYPHS.append((bold, [[(round(u, 4), round(v, 4)) for u, v in c] for c in cs if len(c) > 2]))
        x += a + track
    BOXES.append((s, round(x0, 2), round(x - track, 2), round(base - cap, 2), round(base, 2)))
    return x0, x - track


def label(s, x, yc, cap=1.8, **kw):
    """label centred on (x, yc)"""
    return text(s, x, yc + cap / 2, cap, **kw)


# ---- title strip (between the rack slots) and the rules ----
text("MULTI EFFECT  MODEL FV-1", W / 2, 7.55, 1.45, font=FUT, skew=0, bold=.12, track=.32, hs=1.0)
RULES = (10.3, 27.0, 102.9, 118.2)
for y in RULES:
    LINES.append((0, y, W, y, .3))

# ---- labels (positions from gen_panel.py PARTS) ----
for s, x in (("IN L", 6.6), ("IN R", 19.1), ("OUT L", 31.6), ("OUT R", 44.1)):
    label(s, x, 24.5)
label("SELECT", 42.6, 39.9)
label("BANK", 42.6, 50.4)
label("DRY", 37.6, 63.6, 1.35)
label("WET", 47.6, 63.6, 1.35)
label("MIX", 42.6, 64.6)
label("PROG CV", 42.6, 69.7)
label("USB", 43.5, 82.0, 1.3)
label("CLIP", 41.5, 94.5, 1.3)
label("TRIG", 47.0, 94.5, 1.3)
for s, x in (("POT 1", 8.3), ("POT 2", 20.8), ("POT 3", 33.3)):
    label(s, x, 101.0)
for s, x in (("CV 1", 6.6), ("CV 2", 19.1), ("CV 3", 31.6), ("TRIG", 44.1)):
    label(s, x, 105.4)

json.dump({"W": W, "H": H, "rules": RULES, "glyphs": GLYPHS, "lines": LINES, "boxes": BOXES}, open(OUT, "w"))
print("wrote", os.path.relpath(OUT), len(GLYPHS), "glyphs")
for b in BOXES:
    print("  %-26s x %.2f..%.2f  y %.2f..%.2f" % b)
