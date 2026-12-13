#!/usr/bin/env python3
"""FV1_Front (control board) placement -> FV1_Front.kicad_pcb.

Run with KiCad's bundled python (needs pcbnew):
  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  kicad-cli sch export netlist --format kicadsexpr -o front.net FV1_Front.kicad_sch
  $KPY tools/gen_pcb_front.py front.net

Board: 50.2 x 108 mm (board x -1.6..48.6), behind a 10HP panel (50.5 x 128.5) at panel x 0.15..50.35, y 10.25..118.25.
The left edge reaches 1.6 mm past the main board so the display's top-left M2 post sits fully on the board.
B2B sockets: J14 (analog) at the top, J15 (digital / power) at the bottom, so the two boards hold each other at
both ends and need no board-to-board standoffs. The display's top edge (opposite its soldered header) sits on
two M2 posts.
F side faces the panel; KiCad top view == panel front view:  pcb = panel - (1.75, 10.25).
Panel fixing: the top row and the bottom row of jacks (4 + 4 nuts) hold the board to the panel.
Panel parts (F): placed so their *shaft* lands on the panel coordinate.
Module, B2B sockets, all SMD (0805 / SOT-23): B side (rear), hand-solderable.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kilib
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.abspath(os.path.join(HERE, ".."))
FPD = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
OUT = os.path.join(PRJ, "FV1_Front.kicad_pcb")
OX, OY = 100.0, 50.0          # board top-left in KiCad page coords
W, H = 48.6, 108.0
XL = -1.6                     # board left edge (local x)
PDX, PDY = 1.75, 10.25        # panel -> pcb offset
POWER = {"GND", "+3V3", "+5V", "+12V", "-12V", "+3.3VA"}
mm, MM = pcbnew.ToMM, pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def loc(v):
    return (mm(v.x) - OX, mm(v.y) - OY)


def rot(x, y, deg):
    """KiCad rotation (y down, +deg = CCW on screen)."""
    a = math.radians(deg)
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


# ---------------------------------------------------------------- netlist
tree = kilib.parse(open(sys.argv[1], encoding="utf-8").read())
sec = {e[0]: e[1:] for e in tree if isinstance(e, list)}
comps = {}
for c in sec["components"]:
    d = {e[0]: e for e in c[1:] if isinstance(e, list)}
    sp = d["sheetpath"]
    sts = kilib.unq([e for e in sp if isinstance(e, list) and e[0] == "tstamps"][0][1])
    props = {kilib.unq(p[1][1]): (kilib.unq(p[2][1]) if len(p) > 2 else "") for p in c if isinstance(p, list) and p[0] == "property"}
    comps[kilib.unq(d["ref"][1])] = dict(value=kilib.unq(d["value"][1]), fp=kilib.unq(d["footprint"][1]),
                                         path=sts + kilib.unq(d["tstamps"][1]),
                                         sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""),
                                         dnp="dnp" in props)
pinnet, netnodes = {}, {}
for n in sec["nets"]:
    name = kilib.unq([e for e in n if isinstance(e, list) and e[0] == "name"][0][1])
    for nd in (e for e in n if isinstance(e, list) and e[0] == "node"):
        dd = {e[0]: kilib.unq(e[1]) for e in nd[1:] if isinstance(e, list)}
        pinnet[(dd["ref"], dd["pin"])] = name
        netnodes.setdefault(name, []).append((dd["ref"], dd["pin"]))

# ---------------------------------------------------------------- board + footprints
board = pcbnew.BOARD()
nets = {}
for name in netnodes:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni

FP = {}
for ref, c in sorted(comps.items()):
    lib, name = c["fp"].split(":")
    path = os.path.join(PRJ, "FV1_Adv.pretty") if lib == "FV1_Adv" else os.path.join(FPD, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, c["fp"]
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH(c["path"]))
    fp.SetSheetname(c["sheetname"])
    fp.SetSheetfile(c["sheetfile"])
    if c["dnp"]:
        fp.SetDNP(True)
    board.Add(fp)
    for pad in fp.Pads():
        n = pinnet.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(nets[n])
    FP[ref] = fp


def flip(fp):
    try:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    except AttributeError:
        fp.Flip(fp.GetPosition(), True)


def place(ref, x, y, deg=0, side="F"):
    fp = FP[ref]
    fp.SetPosition(V(x, y))
    if side == "B" and not fp.IsFlipped():
        flip(fp)
    fp.SetOrientationDegrees(deg)
    return fp


def crt(fp):
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    b = fp.GetCourtyard(layer).BBox()
    return (mm(b.GetLeft()) - OX, mm(b.GetTop()) - OY, mm(b.GetRight()) - OX, mm(b.GetBottom()) - OY)


def place_crt(ref, deg, side, left=None, right=None, top=None, bottom=None):
    """Place so the courtyard bbox edge sits at the given board coordinate."""
    fp = place(ref, 0, 0, deg, side)
    x0, y0, x1, y1 = crt(fp)
    dx = (left - x0) if left is not None else (right - x1) if right is not None else 0
    dy = (top - y0) if top is not None else (bottom - y1) if bottom is not None else 0
    fp.SetPosition(V(dx, dy))
    return fp


# ---------------------------------------------------------------- panel parts (F side)
SHAFT = {"RV09_Single": (7.5, 2.5), "RK09L_Double": (10.0, 2.5), "RK09L_Single": (7.5, 2.5), "Jack": (0, 6.48), "Potentiometer": (7.5, 2.5), "RotaryEncoder": (7.5, 2.5),
         "LED_D3.0mm": (1.27, 0), "SW_PUSH_6mm": (3.25, 2.25), "USB_C": (0, 0), "PinSocket_1x08": (0, 0), "PinHeader_1x08": (0, 0)}
X4 = (6.6, 19.1, 31.6, 44.1)   # both jack rows, even 12.5 mm pitch
PX = (8.3, 20.8, 33.3)          # POT1-3 above CV1-3 (12.5 mm pitch, +1.7 mm: RV09 bodies need x >= 8.3)
CX = 42.6                       # right column (EC11 body must clear the display PCB edge at x 36.25)
PANEL = [  # ref, panel x, panel y, rotation   (10HP v3, layout B)
    ("J2", X4[0], 18.3, 0), ("J3", X4[1], 18.3, 0), ("J4", X4[2], 18.3, 0), ("J5", X4[3], 18.3, 0),   # top row: IN L/R, OUT L/R
    ("J11", 27.14, 85.9, 270), # 2.0" ST7789 module 36.0 x 63.2 (panel x 0.25..36.25, y 24.7..87.9), header row at the bottom
                               # (below U7 and the B2B sockets on the rear), module upside down so pin 1 is on the right
    ("SW1", CX, 33.0, 90),     # SELECT encoder
    ("SW2", CX, 46.4, 90),     # BANK button
    ("RV3", CX, 57.2, 90),     # DRY/WET, RV09 dual
    ("J9", CX, 76.2, 0),       # PROG CV
    ("J13", 43.5, 85.6, 0),    # USB-C vertical, right column below PROG CV
    ("D9", 41.5, 91.2, 0),     # CLIP LED  } below the USB-C, beside POT3
    ("D10", 47.0, 91.2, 0),    # TRIG LED  }
    ("RV4", PX[0], 93.7, 90), ("RV5", PX[1], 93.7, 90), ("RV6", PX[2], 93.7, 90),   # POT1-3 (RV09), above CV1-3
    ("J6", X4[0], 111.75, 0), ("J7", X4[1], 111.75, 0), ("J8", X4[2], 111.75, 0), ("J10", X4[3], 111.75, 0),  # bottom row: CV1-3, TRIG
]
for ref, px, py, deg in PANEL:
    name = comps[ref]["fp"]
    off = next(v for k, v in SHAFT.items() if k in name)
    sx, sy = px - PDX, py - PDY
    ox, oy = rot(off[0], off[1], deg)
    fp = place(ref, sx - ox, sy - oy, deg, "F")
    for pad in fp.Pads():   # self-check of the rotation convention
        lx, ly = loc(pad.GetPosition())
        rp = pad.GetFPRelativePosition()
        ex = rot(mm(rp.x), mm(rp.y), deg)
        assert abs(lx - (sx - ox + ex[0])) < 1e-3 and abs(ly - (sy - oy + ex[1])) < 1e-3, (ref, pad.GetNumber())

# ---------------------------------------------------------------- rear: module, B2B, UART
LCDH = [(1.5, 17.45), (31.5, 17.45)]   # 2.0in module top holes (opposite its soldered header): M2 posts


def place_rows(ref, cx, yrow):
    """2-row B2B socket on the rear, rows horizontal: courtyard centred on x = cx, upper pad row at y = yrow."""
    fp = place_crt(ref, 90, "B", left=0, top=0)
    x0, y0, x1, y1 = crt(fp)
    ys = sorted({round(loc(p.GetPosition())[1], 3) for p in fp.Pads()})
    assert len(ys) == 2, (ref, ys)
    p = fp.GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(p.x + MM(cx - (x0 + x1) / 2), p.y + MM(yrow - ys[0])))
    return fp


# top: J14 between the two display posts, its pads clear of the top jack pins (y <= 14.0)
j14 = place_rows("J14", (LCDH[0][0] + LCDH[1][0]) / 2, 16.0)
# bottom: J15 under the display's lower edge, just above the J11 header (the socket pins come through to the F side,
# so they must sit under the display PCB, 6.6 mm up, not under a pot or jack body)
j15 = place_rows("J15", 12.0, 70.6)
u7 = place("U7", 0, 0, 0, "B")          # behind the display, below J14
x0, y0, x1, y1 = crt(u7)
u7.SetPosition(V(0.6 - x0, crt(j14)[3] + 0.4 - y0))
ux0, uy0, ux1, uy1 = crt(u7)
j12 = place_crt("J12", 90, "B", left=0.8, top=uy1 + 0.4)
for ref in ("J14", "J15"):   # no THT pad of a panel part within 0.3 mm of a socket pad
    for p in FP[ref].Pads():
        for r2, *_ in PANEL:
            for q in FP[r2].Pads():
                d = (p.GetPosition() - q.GetPosition()).EuclideanNorm()
                assert mm(d) > (mm(p.GetSize().x) + mm(q.GetSize().x)) / 2 + 0.3, (ref, p.GetNumber(), r2, q.GetNumber(), mm(d))
for ref in ("J14", "J15"):   # socket pins (F side) not under any panel part body
    for p in FP[ref].Pads():
        for r2, *_ in PANEL:
            if r2 != "J11":
                assert not FP[r2].GetCourtyard(pcbnew.F_CrtYd).Collide(p.GetPosition()), (ref, p.GetNumber(), "under", r2)
for hx, hy in LCDH:          # the M2 screw heads on the rear (3.8 mm) clear the sockets
    for ref in ("J14", "U7"):
        a = crt(FP[ref])
        assert a[2] < hx - 2.0 or a[0] > hx + 2.0 or a[3] < hy - 2.0 or a[1] > hy + 2.0, (ref, "hits LCD post", hx, hy)

# M2 posts (NPTH) for the display's top edge; no front<->main standoffs (the B2B pair holds the main board)
for i, (hx, hy) in enumerate(LCDH):
    h = pcbnew.FootprintLoad(os.path.join(FPD, "MountingHole.pretty"), "MountingHole_2.2mm_M2")
    h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_2.2mm_M2"))
    h.SetReference("H%d" % (i + 1)); h.SetValue("M2 post (LCD)")
    h.SetBoardOnly(True); h.SetExcludedFromBOM(True); h.SetExcludedFromPosFiles(True)
    board.Add(h); h.SetPosition(V(hx, hy)); FP[h.GetReference()] = h
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName("standoff_H%d" % (i + 1))   # no tracks under post / screw head
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for k in range(16):
        a = 2 * math.pi * (k + .5) / 16; R = 2.2 / math.cos(math.pi / 16)
        o.Append(MM(OX + hx + R * math.cos(a)), MM(OY + hy + R * math.sin(a)))
    board.Add(z)

# front<->main standoffs: SMT M3 nuts (D5.5 x 11, boss D4 in a plated D4.1 hole) on the rear, either side of the main
# board's J1; the holes sit between the jack pins (>= 4.4 mm from them). Same coordinates as HOLES in gen_pcb_main.py.
NUTS = [(9.6, 104.3), (37.2, 104.3)]
gnd = board.FindNet("GND")
for i, (hx, hy) in enumerate(NUTS):
    h = pcbnew.FootprintLoad(os.path.join(PRJ, "FV1_Adv.pretty"), "SMT_Nut_M3_D5.5_L11_Boss4.0")
    h.SetFPID(pcbnew.LIB_ID("FV1_Adv", "SMT_Nut_M3_D5.5_L11_Boss4.0"))
    h.SetReference("H%d" % (len(LCDH) + i + 1)); h.SetValue("M3 SMT nut 5.5x11")
    h.SetBoardOnly(True); h.SetExcludedFromBOM(True); h.SetExcludedFromPosFiles(True)
    board.Add(h); h.SetPosition(V(hx, hy)); flip(h)
    for p in h.Pads():
        p.SetNet(gnd)
    FP[h.GetReference()] = h
    for r2, *_ in PANEL:         # plated hole + 6.2 pad clear of every panel-part pin
        for q in FP[r2].Pads():
            d = mm((q.GetPosition() - h.GetPosition()).EuclideanNorm())
            assert d > 3.1 + mm(q.GetSize().x) / 2 + 0.3, ("nut", hx, hy, r2, q.GetNumber(), d)

# ---------------------------------------------------------------- auto-place rear SMD
RES, EM = 0.2, 0.5
GW, GH = int(W / RES) + 2, int(H / RES) + 2
grid = bytearray(GW * GH)


def _span(a0, a1, n):
    return max(0, int(math.floor(a0 / RES))), min(n - 1, int(math.ceil(a1 / RES)))


def mark(x0, y0, x1, y1):
    i0, i1 = _span(x0, x1, GW)
    j0, j1 = _span(y0, y1, GH)
    for j in range(j0, j1 + 1):
        grid[j * GW + i0: j * GW + i1 + 1] = b"\x01" * (i1 - i0 + 1)


def free(x0, y0, x1, y1):
    if x0 < EM or y0 < EM or x1 > W - EM or y1 > H - EM:
        return False
    i0, i1 = _span(x0, x1, GW)
    j0, j1 = _span(y0, y1, GH)
    for j in range(j0, j1 + 1):
        if 1 in grid[j * GW + i0: j * GW + i1 + 1]:
            return False
    return True


# SPI 33R source termination (R109 SCK, R110 MOSI): the rear around U7's GP22/GP23 castellations (x 2.1, y 26-27.5)
# is full, so they sit on the front face straight opposite those pins, under the display module (~6 mm clearance).
# Hand-soldered, before the display goes on.
SPI_R = {"R109": (4.2, 28.6), "R110": (4.2, 25.1)}
for _r, (_x, _y) in SPI_R.items():
    place(_r, _x, _y, 0, "F")
AUTO = sorted(r for r in comps if FP[r].GetPosition() == pcbnew.VECTOR2I(0, 0) and r not in ("U7",) + tuple(SPI_R))
PLACED = set(FP) - set(AUTO)


def block_fp(fp):
    for pad in fp.Pads():
        if pad.IsOnLayer(pcbnew.B_Cu) or pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            b = pad.GetBoundingBox()
            m = 0.35
            mark(mm(b.GetLeft()) - OX - m, mm(b.GetTop()) - OY - m, mm(b.GetRight()) - OX + m, mm(b.GetBottom()) - OY + m)
    if fp.IsFlipped():
        mark(*crt(fp))


for r in PLACED:
    block_fp(FP[r])
for hx, hy in LCDH:               # M2 screw head (3.8 mm) on the rear
    mark(hx - 2.3, hy - 2.3, hx + 2.3, hy + 2.3)
mark(W / 2 - 15, H - 2.6, W / 2 + 15, H - 0.6)   # rear silkscreen title
for hx, hy in NUTS:               # nut pad (D6.2) on the rear
    mark(hx - 3.4, hy - 3.4, hx + 3.4, hy + 3.4)

rel = {}
for r in AUTO:
    fp = FP[r]
    for deg in (0, 90):
        place(r, 0, 0, deg, "B")
        rel[(r, deg)] = crt(fp)


def pads_of(ref, pin):
    return [loc(p.GetPosition()) for p in FP[ref].Pads() if p.GetNumber() == pin]


PANELREFS = {p[0] for p in PANEL}


def rank(r2):
    """Anchor preference: panel part (0) > already placed SMD (1) > module / B2B / header (2)."""
    return 0 if r2 in PANELREFS else 2 if r2 in PLACED else 1


OVR = {"C101": [("J11", "2")], "C102": [("J11", "2")]}   # display supply decoupling: at the J11 pins


def anchor(ref, placed):
    """(rank, (x, y)) - mean of the connected pads of the best-ranked placed neighbours."""
    if ref in OVR:
        pts = [p for r2, p2 in OVR[ref] for p in pads_of(r2, p2)]
        return 0, (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    groups = {}
    for (rr, pin), n in pinnet.items():
        if rr != ref or n in POWER or n.startswith("unconnected"):
            continue
        for (r2, p2) in netnodes[n]:
            if r2 != ref and r2 in placed:
                groups.setdefault(rank(r2), []).extend(pads_of(r2, p2))
    if not groups:   # only power pins: sit next to the major part on the same rail
        for (rr, pin), n in pinnet.items():
            if rr == ref and n in POWER and n != "GND":
                for (r2, p2) in netnodes[n]:
                    if r2 in PLACED and r2 != ref and not r2.startswith("H"):
                        groups.setdefault(3, []).extend(pads_of(r2, p2))
    if not groups:
        return None
    k = min(groups)
    pts = groups[k]
    return k, (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def area(r):
    x0, y0, x1, y1 = rel[(r, 0)]
    return (x1 - x0) * (y1 - y0)


CANDS = sorted(((dx * 0.4, dy * 0.4) for dx in range(-70, 71) for dy in range(-70, 71)),
               key=lambda d: d[0] ** 2 + d[1] ** 2)
FAR = sorted(((dx * 0.4, dy * 0.4) for dx in range(-300, 301, 2) for dy in range(-300, 301, 2)),
             key=lambda d: d[0] ** 2 + d[1] ** 2)
todo = list(AUTO)
done = set(PLACED)
log = []
while todo:
    scored = [(r, anchor(r, done)) for r in todo]
    ready = [(r, a) for r, a in scored if a] or [(scored[0][0], (9, (W / 2, H / 2)))]
    ready.sort(key=lambda ra: (ra[1][0], -area(ra[0])))
    r, (_, (ax, ay)) = ready[0]
    best = None
    for dx, dy in CANDS:
        x, y = ax + dx, ay + dy
        for deg in (0, 90):
            x0, y0, x1, y1 = rel[(r, deg)]
            if free(x + x0, y + y0, x + x1, y + y1):
                best = (x, y, deg)
                break
        if best:
            break
    if not best:   # nothing free near the anchor: nearest free spot anywhere on the board
        for dx, dy in FAR:
            x, y = ax + dx, ay + dy
            for deg in (0, 90):
                x0, y0, x1, y1 = rel[(r, deg)]
                if free(x + x0, y + y0, x + x1, y + y1):
                    best = (x, y, deg)
                    break
            if best:
                break
    assert best, r
    x, y, deg = best
    fp = place(r, x, y, deg, "B")
    block_fp(fp)
    done.add(r)
    todo.remove(r)
    log.append("%-4s %-10s at (%.1f, %.1f) rot %d  anchor (%.1f, %.1f) d=%.1f"
               % (r, comps[r]["value"][:10], x, y, deg, ax, ay, math.hypot(x - ax, y - ay)))

# ---------------------------------------------------------------- outline, text, save
r = pcbnew.PCB_SHAPE(board)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetStart(V(XL, 0))
r.SetEnd(V(W, H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(MM(0.1))
board.Add(r)
t = pcbnew.PCB_TEXT(board)
t.SetText("FV-1 FX Adv  FRONT  rev0")
t.SetLayer(pcbnew.B_SilkS)
t.SetMirrored(True)
t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))   # 1.0: fits between the two standoff nut pads
t.SetTextThickness(MM(0.15))
t.SetPosition(V(W / 2, H - 1.6))
board.Add(t)
for k, line in enumerate(("github.com/waynechen16/fv1-fx-adv", "CERN-OHL-S-2.0")):   # licence notice (CERN-OHL-S asks for it)
    lic = pcbnew.PCB_TEXT(board)                                                          # placed by fix_after_route.py
    lic.SetText(line)
    lic.SetLayer(pcbnew.B_SilkS)
    lic.SetMirrored(True)
    lic.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
    lic.SetTextThickness(MM(0.15))
    lic.SetPosition(V(W / 2, H - 4.6 - 1.6 * k))
    board.Add(lic)
board.GetDesignSettings().SetAuxOrigin(V(0, 0))
board.GetDesignSettings().SetGridOrigin(V(0, 0))
pcbnew.SaveBoard(OUT, board)

# ---------------------------------------------------------------- report
print("\n".join(log))
print("placed", len(FP), "footprints;", len(nets), "nets ->", OUT)
# F-side body (fab) overlap check among panel parts
fab = {}
for ref, *_ in PANEL:
    xs, ys = [], []
    for g in FP[ref].GraphicalItems():
        if g.GetLayer() == pcbnew.F_Fab:
            b = g.GetBoundingBox()
            xs += [mm(b.GetLeft()) - OX, mm(b.GetRight()) - OX]
            ys += [mm(b.GetTop()) - OY, mm(b.GetBottom()) - OY]
    if xs:
        fab[ref] = (min(xs), min(ys), max(xs), max(ys))
refs = sorted(fab)
for i, a in enumerate(refs):
    for b in refs[i + 1:]:
        A, B = fab[a], fab[b]
        ox_ = min(A[2], B[2]) - max(A[0], B[0])
        oy_ = min(A[3], B[3]) - max(A[1], B[1])
        if ox_ > 0 and oy_ > 0:
            print("FAB OVERLAP %s/%s %.2f x %.2f" % (a, b, ox_, oy_))
for ref, f in fab.items():
    if f[0] < XL or f[1] < 0 or f[2] > W or f[3] > H:
        print("FAB past board edge:", ref, ["%.2f" % v for v in f])
print("U7 courtyard", ["%.1f" % v for v in crt(u7)], " J15", ["%.1f" % v for v in crt(j15)],
      " J14", ["%.1f" % v for v in crt(j14)], " J12", ["%.1f" % v for v in crt(j12)])
