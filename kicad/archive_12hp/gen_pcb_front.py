#!/usr/bin/env python3
"""FV1_Front (control board) placement -> FV1_Front.kicad_pcb.

Run with KiCad's bundled python (needs pcbnew):
  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  kicad-cli sch export netlist --format kicadsexpr -o front.net FV1_Front.kicad_sch
  $KPY tools/gen_pcb_front.py front.net

Board: 57 x 100 mm, sits behind a 12HP panel (60.6 x 128.5) at panel x 1.8..58.8, y 14.25..114.25.
F side faces the panel; KiCad top view == panel front view:  pcb = panel - (1.8, 14.25).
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
W, H = 57.0, 100.0
PDX, PDY = 1.8, 14.25         # panel -> pcb offset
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
    props = {kilib.unq(p[1][1]): kilib.unq(p[2][1]) for p in c if isinstance(p, list) and p[0] == "property"}
    comps[kilib.unq(d["ref"][1])] = dict(value=kilib.unq(d["value"][1]), fp=kilib.unq(d["footprint"][1]),
                                         path=sts + kilib.unq(d["tstamps"][1]),
                                         sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""))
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
SHAFT = {"Jack": (0, 6.48), "Potentiometer": (7.5, 2.5), "RotaryEncoder": (7.5, 2.5),
         "LED_D3.0mm": (1.27, 0), "SW_PUSH_6mm": (3.25, 2.25), "USB_C": (0, 0), "PinSocket_1x08": (0, 0)}
PANEL = [  # ref, panel x, panel y, rotation
    ("SW1", 15.3, 55.0, 0),    # SELECT encoder
    ("SW2", 30.3, 55.0, 90),   # BANK button (between encoder and DRY/WET)
    ("RV3", 45.3, 55.0, 0),    # DRY/WET dual
    ("RV4", 7.3, 72.0, 180),   # POT1 (pins to the right, keeps them on the board)
    ("RV5", 30.3, 72.0, 0),    # POT2
    ("RV6", 53.3, 72.0, 0),    # POT3
    ("J6", 7.3, 86.5, 0), ("J9", 18.8, 86.5, 0), ("J7", 30.3, 86.5, 0), ("J10", 41.8, 86.5, 0), ("J8", 53.3, 86.5, 0),
    ("J2", 7.3, 100.5, 0), ("J3", 18.8, 100.5, 0), ("J4", 41.8, 100.5, 0), ("J5", 53.3, 100.5, 0),
    ("D10", 30.3, 95.0, 0),    # TRIG LED
    ("D9", 30.3, 100.5, 0),    # CLIP LED
    ("J13", 30.3, 108.0, 0),   # USB-C vertical
    ("J11", 3.8, 19.61, 0),    # display header pin 1 (2.0" ST7789, 8 pins centred on window y 28.5)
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
u7 = place("U7", 22.0, 14.6, 90, "B")
# want the module USB end (pads 57/58) toward the left board edge
p57 = [loc(p.GetPosition()) for p in u7.Pads() if p.GetNumber() == "57"][0]
if p57[0] > 22.0:
    u7.SetOrientationDegrees(270)
ux0, uy0, ux1, uy1 = crt(u7)
if ux0 < 3.1:      # keep clear of the display header pins (x = 2.0)
    u7.SetPosition(V(22.0 + 3.1 - ux0, 14.6))
ux0, uy0, ux1, uy1 = crt(u7)
j14 = place_crt("J14", 0, "B", right=W - 0.4, top=0.8)
j15 = place_crt("J15", 0, "B", right=crt(j14)[0] - 0.1, top=0.8)
j12 = place_crt("J12", 90, "B", left=ux0 + 2.0, top=uy1 + 0.4)

# mounting holes (M3, NPTH): front<->main standoffs
HOLES = [(53.5, 35.0), (5.5, 96.4), (51.5, 96.4)]
for i, (hx, hy) in enumerate(HOLES):
    h = pcbnew.FootprintLoad(os.path.join(FPD, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
    h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    h.SetReference("H%d" % (i + 1))
    h.SetValue("M3 standoff")
    h.SetBoardOnly(True)
    h.SetExcludedFromBOM(True)
    h.SetExcludedFromPosFiles(True)
    board.Add(h)
    h.SetPosition(V(hx, hy))
    FP[h.GetReference()] = h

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


AUTO = sorted(r for r in comps if FP[r].GetPosition() == pcbnew.VECTOR2I(0, 0) and r not in ("U7",))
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
for hx, hy in HOLES:              # standoff body (5.5 mm hex) on the rear
    mark(hx - 3.0, hy - 3.0, hx + 3.0, hy + 3.0)
mark(W / 2 - 15, H - 2.6, W / 2 + 15, H - 0.6)   # rear silkscreen title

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


def anchor(ref, placed):
    """(rank, (x, y)) - mean of the connected pads of the best-ranked placed neighbours."""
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
r.SetStart(V(0, 0))
r.SetEnd(V(W, H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(MM(0.1))
board.Add(r)
t = pcbnew.PCB_TEXT(board)
t.SetText("FV-1 FX Adv  FRONT  rev0")
t.SetLayer(pcbnew.B_SilkS)
t.SetMirrored(True)
t.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2)))
t.SetTextThickness(MM(0.18))
t.SetPosition(V(W / 2, H - 1.6))
board.Add(t)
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
    if f[0] < 0 or f[1] < 0 or f[2] > W or f[3] > H:
        print("FAB past board edge:", ref, ["%.2f" % v for v in f])
print("U7 courtyard", ["%.1f" % v for v in crt(u7)], " J15", ["%.1f" % v for v in crt(j15)],
      " J14", ["%.1f" % v for v in crt(j14)], " J12", ["%.1f" % v for v in crt(j12)])
