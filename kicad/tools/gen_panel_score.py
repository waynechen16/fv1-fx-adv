"""FV1_Panel.kicad_pcb: the 10HP panel in the "score" style of the author's Buchla Historic series
(black mask, ENIG gold art, white silk; see tools/panel_art.py). Chosen 2026-12-11 over the plain panel.

Run python3 tools/panel_ink.py first (lettering), then with KiCad's python:  KPY tools/gen_panel_score.py
Cut-outs are the same as gen_panel.py (PARTS, WIN, USB, RAIL, SLOT are read from it).

Art, theme "echo": a five-line staff enters from the left above the display, throws off a pulse and its fading
repeats (the FV-1's delays), and pinches into SELECT, where the rays are. Gold rings round SELECT, DRY/WET and the
three POTs; a gold frame round the display; tone ripples from the display and from SELECT; gold lands under every
jack nut; gold dust. Back: copper without a net, a fab note and the licence notice."""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import panel_art as A_  # noqa: E402

OUT = os.path.join(HERE, "..", "FV1_Panel.kicad_pcb")
g = {}
src = open(os.path.join(HERE, "gen_panel.py")).read()
g["pcbnew"] = pcbnew
exec(src[src.index("PW, PH ="):src.index("board = pcbnew.BOARD()")], g)   # PW, PH, PARTS, HOLE, WIN, USB, RAIL, SLOT
PW, PH, PARTS, HOLED, WIN, USB, RAIL, SLOTL = g["PW"], g["PH"], g["PARTS"], g["HOLE"], g["WIN"], g["USB"], g["RAIL"], g["SLOT"]
INK = json.load(open(os.path.join(HERE, "..", "panel_ink.json")))
THICK, REV = 1.6, "rev 0.1"
mm = pcbnew.FromMM
V = A_.V

b = pcbnew.CreateEmptyBoard()
ds = b.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.SetBoardThickness(mm(THICK))


def shape(kind, layer, w=.1):
    s = pcbnew.PCB_SHAPE(b, kind); s.SetLayer(layer); s.SetWidth(mm(w)); b.Add(s)
    return s


def seg(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, w=.1):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, w); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))


def arc(c, r, a0, a1):
    pt = lambda a: V(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
    s = shape(pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts); s.SetArcGeometry(pt(a0), pt((a0 + a1) / 2), pt(a1))


def rrect_edge(x0, y0, x1, y1, r):
    seg(x0 + r, y0, x1 - r, y0); seg(x0 + r, y1, x1 - r, y1); seg(x0, y0 + r, x0, y1 - r); seg(x1, y0 + r, x1, y1 - r)
    arc((x1 - r, y0 + r), r, -90, 0); arc((x1 - r, y1 - r), r, 0, 90); arc((x0 + r, y1 - r), r, 90, 180); arc((x0 + r, y0 + r), r, 180, 270)


def rrect_pts(x0, y0, x1, y1, r, n=8):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return pts


def poly(pts):
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    for x, y in pts:
        q = V(x, y); p.Append(q.x, q.y)
    return p


# ---------------------------------------------------------------- outline and cut-outs (as gen_panel.py)
rrect_edge(0, 0, PW, PH, .5)
HOLES, CUTS, POS = [], [], {}
for n, t, x, y in PARTS:
    POS.setdefault(n, []).append((x, y))
    if t == "usb":
        r = USB[1] / 2
        rrect_edge(x - USB[0] / 2, y - r, x + USB[0] / 2, y + r, 1.0)
        CUTS.append(poly(rrect_pts(x - USB[0] / 2, y - r, x + USB[0] / 2, y + r, 1.0)))
    else:
        s = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts); s.SetCenter(V(x, y)); s.SetEnd(V(x + HOLED[t] / 2, y))
        HOLES.append((x, y, HOLED[t] / 2))
wx, wy, ww, wh = WIN
WX0, WY0, WX1, WY1 = wx - ww / 2, wy - wh / 2, wx + ww / 2, wy + wh / 2
rrect_edge(WX0, WY0, WX1, WY1, 1.0)
CUTS.append(poly(rrect_pts(WX0, WY0, WX1, WY1, 1.0)))
SLOTS = []
h, r = (SLOTL[0] - SLOTL[1]) / 2, SLOTL[1] / 2
for x, y in RAIL:
    seg(x - h, y - r, x + h, y - r); seg(x - h, y + r, x + h, y + r); arc((x + h, y), r, -90, 90); arc((x - h, y), r, 90, 270)
    SLOTS.append((x - h, y, x + h, y, r))

# ---------------------------------------------------------------- silkscreen: glyph outlines and rules


def inside(pt, c):
    x, y = pt; n_ = False
    for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            n_ = not n_
    return n_


for bold, cs in INK["glyphs"]:
    if not cs:
        continue
    solid, holes = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    for i, c in enumerate(cs):                    # even-odd nesting: counters of O, A, R ... are holes
        depth = sum(inside(c[0], o) for j, o in enumerate(cs) if j != i)
        (holes if depth % 2 else solid).BooleanAdd(poly(c))
    if holes.OutlineCount():
        solid.BooleanSubtract(holes)
    solid.Inflate(mm(bold / 2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(.005))
    solid.Fracture()
    s = shape(pcbnew.SHAPE_T_POLY, pcbnew.F_SilkS, 0); s.SetPolyShape(solid); s.SetFilled(True)
for x1, y1, x2, y2, w in INK["lines"]:
    seg(x1 + w / 2, y1, x2 - w / 2, y2, pcbnew.F_SilkS, w)

# ---------------------------------------------------------------- front art
R1, R2, R3, R4 = INK["rules"]
SEL, MIX = POS["SELECT"][0], POS["DRY/WET"][0]
POTS = POS["POT1"] + POS["POT2"] + POS["POT3"]
JACKS = [(x, y) for n, t, x, y in PARTS if t == "jack"]
KNOB_R = 6.0                                       # gold ring round a knob cap
art = A_.Art()

# tone: ripples from the display (the DSP) and from SELECT
A_.ripples(art, wx, wy, 27.5, 2.6, 16)
A_.ripples(art, SEL[0], SEL[1], 10.4, 2.4, 22)
for x, y in POTS + [MIX]:
    for rr in (7.4, 8.8):
        art.ring(x, y, rr, "tone")

# the staff: enters flat, a pulse and its fading echoes, pinches into SELECT
X0, X1, YC = 0.0, SEL[0] - 9.6, 32.4
TAPS = [(5.5, 3.0)] + [(5.5 + 5.6 * k, 3.0 * .62 ** k) for k in range(1, 5)]


def bump(x):
    return sum(a * math.exp(-((x - p) / 1.05) ** 2) for p, a in TAPS)


for j in range(5):
    pts = []
    for i in range(241):
        x = X0 + (X1 - X0) * i / 240
        u = (x - X0) / (X1 - X0)
        gap = 1.05 * (1 - u ** 3) + .05
        pts.append((x, YC + (j - 2) * gap - bump(x) * (1 - .25 * j / 4)))
    pts.append((SEL[0] - 7.2, SEL[1]))            # the five lines meet at the ray circle
    art.line(pts, "gold")
A_.rays(art, SEL[0], SEL[1], 7.6, 10.0, 8.8)
for x, y, rr in ((3.0, 29.2, .5), (14.6, 35.6, .4), (22.8, 29.4, .45), (36.2, 44.0, .4), (36.6, 88.2, .5)):   # notes
    art.dot(x, y, rr)

# gold rings and the display frame
for x, y in [SEL, MIX] + POTS:
    art.ring(x, y, KNOB_R)
art.line(rrect_pts(WX0 - 1.2, WY0 - 1.2, WX1 + 1.2, WY1 + 1.2, 2.2) + [rrect_pts(WX0 - 1.2, WY0 - 1.2, WX1 + 1.2, WY1 + 1.2, 2.2)[0]], "gold")
art.ring(POS["BANK"][0][0], POS["BANK"][0][1], 3.6)

# gold dust
keep = [(x, y, 6.4) for x, y in JACKS] + [(x, y, 7.0) for x, y in [SEL, MIX] + POTS] + [(43.5, 85.6, 5.6), (41.5, 91.2, 2.6), (47.0, 91.2, 2.6)]
keep += [(x, y, 22.5) for x, y in [(wx, wy - 8), (wx, wy + 8)]]
NDUST = A_.dust(art, PW, PH, 140, 101, keep, INK["rules"])

RACK = [(x1, y1, x2, y2, A_.RACK_CLEAR) for x1, y1, x2, y2, _ in SLOTS]
FIG = A_.build(b, PW, PH, HOLES, SLOTS, art, [(R2, R3)], JACKS, clear=RACK, cuts=CUTS)

# ---------------------------------------------------------------- back: copper without a net, notes
cu = poly([(1.0, 7.0), (PW - 1.0, 7.0), (PW - 1.0, PH - 7.0), (1.0, PH - 7.0)])
for x, y, rr in HOLES:
    cu.BooleanSubtract(A_.circle(x, y, rr + .55))
for c in CUTS:
    cu.BooleanSubtract(A_.inflate(c, .55))
cu.Fracture()
s = shape(pcbnew.SHAPE_T_POLY, pcbnew.B_Cu, 0); s.SetPolyShape(cu); s.SetFilled(True)


def note(t_, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(b); t.SetText(t_); t.SetPosition(V(x, y)); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(.15)); b.Add(t)


note(f"FV-1 FX ADV PANEL {REV}", PW / 2, 121.6)
note("CERN-OHL-S-2.0", PW / 2, 123.3)
note("github.com/waynechen16/fv1-fx-adv", PW / 2, 125.0, .9)

ds.m_MinClearance = mm(.2); ds.m_TrackMinWidth = mm(.2); ds.m_CopperEdgeClearance = mm(.5); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25)
pcbnew.SaveBoard(OUT, b)
t = open(OUT).read()
assert "(stackup" not in t and "\t(setup\n" in t
open(OUT, "w").write(t.replace("\t(setup\n", "\t(setup\n" + A_.stackup(THICK), 1))
print(f"wrote {os.path.relpath(OUT)}: front copper {FIG['copper_mm2']:.0f} mm2, gold {FIG['gold_mm2']:.0f} mm2, "
      f"tone {FIG['tone_mm2']:.0f} mm2, {NDUST} dust dots")
