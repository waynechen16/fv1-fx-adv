"""Panel geometry (PARTS, holes, display window, USB slot, rack slots) for every panel script, and the first plain panel.

Since 2026-12-11 the panel that is made is FV1_Panel.kicad_pcb from tools/gen_panel_score.py, which reads the geometry
below. Run on its own, this script writes the earlier plain version (black mask, white stroke-font silk, no art) to
FV1_Panel_plain.kicad_pcb, as a fallback.

Run with KiCad's Python:  KPY tools/gen_panel.py
Same page coordinates as FV1_Front / FV1_Main: panel top-left = (98.25, 39.75), i.e. front board (100, 50) - (1.75, 10.25).
Holes, display window and USB-C slot follow the docs' panel drawing (10HP v3, layout C: 36 x 63.2 mm 2.0\" module) and tools/render_assembly.py.
All cut-outs are drawn on Edge.Cuts (routed), so the panel needs no drill file.
Copper: a GND-less F.Cu/B.Cu fill under the mask on both sides, kept 1 mm back from every edge (stiffness, uniform look).
"""
import math, os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "FV1_Panel_plain.kicad_pcb")
OX, OY = 98.25, 39.75
PW, PH = 50.5, 128.5
MM = pcbnew.FromMM

PARTS = [("IN L", "jack", 6.6, 18.3), ("IN R", "jack", 19.1, 18.3), ("OUT L", "jack", 31.6, 18.3), ("OUT R", "jack", 44.1, 18.3),
         ("SELECT", "enc", 42.6, 33.0), ("BANK", "btn", 42.6, 46.4), ("DRY/WET", "pot", 42.6, 57.2), ("PROG CV", "jack", 42.6, 76.2),
         ("USB", "usb", 43.5, 85.6), ("CLIP", "led", 41.5, 91.2), ("TRIG", "led", 47.0, 91.2),
         ("POT1", "pot", 8.3, 93.7), ("POT2", "pot", 20.8, 93.7), ("POT3", "pot", 33.3, 93.7),
         ("CV1", "jack", 6.6, 111.75), ("CV2", "jack", 19.1, 111.75), ("CV3", "jack", 31.6, 111.75), ("TRIG", "jack", 44.1, 111.75)]
HOLE = {"jack": 6.0, "enc": 7.0, "pot": 7.0, "btn": 5.0, "led": 3.2}
WIN = (18.25, 59.1, 32.0, 42.0)               # display window: centre x, y, w, h
USB = (9.8, 4.2)                             # USB-C slot (obround); shell 8.94 x 3.16 + 0.4 mm play for board-to-panel tolerance
RAIL = [(7.5, 3.0), (43.06, 3.0), (7.5, 125.5), (43.06, 125.5)]   # M3 rail slots
SLOT = (5.0, 3.2)                            # rail slot length x width

board = pcbnew.BOARD()
board.GetDesignSettings().SetBoardThickness(MM(1.6))


def V(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def seg(a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetLayer(layer); s.SetWidth(MM(w)); board.Add(s)


def arc(c, r, a0, a1, layer=pcbnew.Edge_Cuts):
    """Arc around c from angle a0 to a1 (degrees, y down)."""
    pt = lambda a: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetArcGeometry(V(*pt(a0)), V(*pt((a0 + a1) / 2)), V(*pt(a1)))
    s.SetLayer(layer); s.SetWidth(MM(0.1)); board.Add(s)


def circle(c, d):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetStart(V(*c)); s.SetEnd(V(c[0] + d / 2, c[1])); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)


def obround(c, l, w):
    """Horizontal slot, overall length l, width w."""
    r, h = w / 2, (l - w) / 2
    x, y = c
    seg((x - h, y - r), (x + h, y - r)); seg((x - h, y + r), (x + h, y + r))
    arc((x + h, y), r, -90, 90); arc((x - h, y), r, 90, 270)


def rrect(x0, y0, x1, y1, r):
    seg((x0 + r, y0), (x1 - r, y0)); seg((x0 + r, y1), (x1 - r, y1))
    seg((x0, y0 + r), (x0, y1 - r)); seg((x1, y0 + r), (x1, y1 - r))
    arc((x1 - r, y0 + r), r, -90, 0); arc((x1 - r, y1 - r), r, 0, 90)
    arc((x0 + r, y1 - r), r, 90, 180); arc((x0 + r, y0 + r), r, 180, 270)


def text(s, x, y, size=1.6, layer=pcbnew.F_SilkS, bold=False):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * (0.2 if bold else 0.14)))
    t.SetMirrored(layer == pcbnew.B_SilkS)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    board.Add(t)


# ---------------------------------------------------------------- outline and cut-outs
rrect(0, 0, PW, PH, 0.5)
for _, t, x, y in PARTS:
    if t == "usb":
        r = USB[1] / 2
        rrect(x - USB[0] / 2, y - r, x + USB[0] / 2, y + r, 1.0)
    else:
        circle((x, y), HOLE[t])
cx, cy, w, h = WIN
rrect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, 1.0)
for c in RAIL:
    obround(c, *SLOT)

# ---------------------------------------------------------------- legends (F.SilkS)
BELOW = {"jack": 5.6, "enc": 6.6, "pot": 6.6, "btn": 3.8}   # label offset below the part (knob / nut radius + gap)
for n, t, x, y in PARTS:
    if t == "usb":
        text("USB", x, y - 3.4, 1.3)
    elif t == "led":                  # LEDs under the USB-C: labels below
        text(n, x, y + 3.2, 1.3)
    elif y > 105 or n == "PROG CV":   # bottom jack row, PROG CV: label above
        text(n, x, y - 5.6)
    else:                             # top jack row, right column, POT1-3: label below
        text(n, x, y + BELOW[t])
text("FV-1 FX", PW / 2, 7.0, 2.6, bold=True)
text("ADV", PW / 2, 123.0, 2.0, bold=True)
text("FV1_Panel rev0", PW / 2, 64.0, 1.2, layer=pcbnew.B_SilkS)

# ---------------------------------------------------------------- copper fill both sides (unconnected), 1 mm from edges
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetIsRuleArea(False)
    ol = z.Outline(); ol.NewOutline()
    for px, py in ((0, 0), (PW, 0), (PW, PH), (0, PH)):
        ol.Append(MM(OX + px), MM(OY + py))
    z.SetLocalClearance(MM(1.0)); z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_NONE)
    board.Add(z)

ds = board.GetDesignSettings()
ds.m_CopperEdgeClearance = MM(1.0)
filler = pcbnew.ZONE_FILLER(board); filler.Fill(board.Zones())
board.SetFileName(OUT)
pcbnew.SaveBoard(OUT, board)
print("wrote", os.path.abspath(OUT))
