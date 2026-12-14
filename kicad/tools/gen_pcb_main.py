#!/usr/bin/env python3
"""FV1_Main (power / FV-1 / audio board) placement -> FV1_Main.kicad_pcb.

Run with KiCad's bundled python (needs pcbnew):
  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  kicad-cli sch export netlist --format kicadsexpr -o main.net FV1_Main.kicad_sch
  $KPY tools/gen_pcb_main.py main.net

Board: 47 x 100 mm (10HP), at front-board y 8..108 (same x as FV1_Front 0..47), stacked behind it.
No standoffs: J16 (analog, top) and J17 (digital / power, bottom) mate with the front sockets at both ends.
KiCad top view == panel front view (as for the front board): F side faces the front board.
F side: only the B2B pin headers (stock, rotated 180 deg so pin N lands on the front socket's pin N;
checked against FV1_Front.kicad_pcb). Everything else (SMD for SMT assembly, Eurorack header,
trimmers): B side, facing the rear of the case, so the F side stays flat under the front board.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kilib
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.abspath(os.path.join(HERE, ".."))
FPD = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
OUT = os.path.join(PRJ, "FV1_Main.kicad_pcb")
FRONT = os.path.join(PRJ, "FV1_Front.kicad_pcb")
OX, OY = 100.0, 50.0          # board top-left in KiCad page coords
W, H = 47.0, 108.0            # grid extent (local frame shared with FV1_Front)
YT = 8.0                      # board top edge: 47 x 100 mm
PDX, PDY = 1.75, 10.25         # panel -> pcb offset
POWER = {"GND", "+3V3", "+5V", "+12V", "-12V", "+3.3VA", "VBUS"}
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
    comps[kilib.unq(d["ref"][1])] = dict(value=kilib.unq(d["value"][1]), fp=kilib.unq(d["footprint"][1]), dnp="dnp" in props,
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
    if c["dnp"]:
        fp.SetDNP(True)
        fp.SetExcludedFromPosFiles(True)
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


# ---------------------------------------------------------------- B2B headers (F), aligned to the front sockets
fb = pcbnew.LoadBoard(FRONT)
for mref, fref in (("J16", "J14"), ("J17", "J15")):
    fpads = {p.GetNumber(): loc(p.GetPosition()) for p in fb.FindFootprintByReference(fref).Pads()}
    x1, y1 = fpads["1"]
    for deg in (0, 90, 180, 270):   # stock header: the rotation that lands pin N on socket pin N
        fp = place(mref, x1, y1, deg, "F")
        if all(abs(loc(p.GetPosition())[0] - fpads[p.GetNumber()][0]) < 1e-3 and
               abs(loc(p.GetPosition())[1] - fpads[p.GetNumber()][1]) < 1e-3 for p in fp.Pads()):
            break
    for p in fp.Pads():
        lx, ly = loc(p.GetPosition())
        fx, fy = fpads[p.GetNumber()]
        assert abs(lx - fx) < 1e-3 and abs(ly - fy) < 1e-3, (mref, p.GetNumber(), (lx, ly), (fx, fy))
    print("%s pin-for-pin on front %s (%d pins)" % (mref, fref, len(fpads)))

# ---------------------------------------------------------------- major parts (B side, rear)
# front<->main standoffs: SMT M3 nuts (D5.5 x 11) soldered on the front board rear, M3 screws from this board's rear.
# Either side of J1: the nut holes on the front sit between the jack pins (x 9.2..13.0 and 34.2..38.0 keep 4.4 mm from them),
# and the two screw heads (D5.5) clamp J1 (body 20.5 wide) with 0.8 mm each side. Same coordinates in tools/gen_pcb_front.py.
HOLES = [(9.6, 104.3), (37.2, 104.3)]
MAJOR = [  # ref, x, y, rotation  (footprint origin, PCB coords)
    ("RV1", 36.0, 13.0, 0),    # IN L gain trim (adjust from the rear), beside J16 (audio at the top)
    ("RV2", 36.0, 20.0, 0),    # IN R gain trim
    ("U5", 36.0, 32.0, 0),     # TL074: input amps + DRY/WET buffers
    ("U6", 36.0, 46.0, 0),     # TL072: output gain stages
    ("U4", 14.0, 27.0, 0),     # 24LC32A (DNP), below J16
    ("U3", 14.0, 46.0, 0),     # FV-1 SOIC-28W, mid-board between the two B2B headers
    ("U2", 6.0, 64.0, 0),      # ADP150 -> +3.3VA, below the FV-1
    ("U1", 36.0, 84.0, 0),     # L78M05 DPAK (large copper pour for heat), above J1 (J1 is centred between the standoffs)
    ("J1", 28.48, 103.4, 90),  # Eurorack 2x5 shrouded, horizontal, near the bottom edge, centred (body x 13.2..33.6)
]
for ref, x, y, deg in MAJOR:
    place(ref, x, y, deg, "B")
for ref, *_ in MAJOR:
    x0, y0, x1, y1 = crt(FP[ref])
    assert x0 >= 0.4 and y0 >= YT + 0.4 and x1 <= W - 0.4 and y1 <= H - 0.4, (ref, crt(FP[ref]))
    for hr in ("J16", "J17"):   # clear of the B2B header pins (they come through to the rear)
        for p in FP[hr].Pads():
            px, py = loc(p.GetPosition())
            assert not (x0 - 1.2 < px < x1 + 1.2 and y0 - 1.2 < py < y1 + 1.2), (ref, "on", hr, p.GetNumber())
    for hx, hy in HOLES:   # keep the standoff (5.5 mm hex) clear
        assert x1 < hx - 3.0 or x0 > hx + 3.0 or y1 < hy - 3.0 or y0 > hy + 3.0, (ref, "hits hole", hx, hy)
j1 = FP["J1"]
print("J1 courtyard", ["%.1f" % v for v in crt(j1)], "pin1 at", ["%.2f" % v for v in [loc(p.GetPosition()) for p in j1.Pads() if p.GetNumber() == "1"][0]])

# mounting holes (M3, plated, GND pad on both faces): front<->main standoffs (same positions as FV1_Front)
gnd = board.FindNet("GND")
for i, (hx, hy) in enumerate(HOLES):
    h = pcbnew.FootprintLoad(os.path.join(FPD, "MountingHole.pretty"), "MountingHole_3.2mm_M3_Pad")
    h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3_Pad"))
    h.SetReference("H%d" % (i + 1))
    h.SetValue("M3 screw (SMT nut on front)")
    h.SetBoardOnly(True)
    h.SetExcludedFromBOM(True)
    h.SetExcludedFromPosFiles(True)
    board.Add(h)
    h.SetPosition(V(hx, hy))
    for p in h.Pads():
        p.SetNet(gnd)
    FP[h.GetReference()] = h
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName("standoff_H%d" % (i + 1))   # no tracks / vias under the screw head
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for k in range(16):
        a = 2 * math.pi * (k + .5) / 16; R = 3.4 / math.cos(math.pi / 16)
        o.Append(MM(OX + hx + R * math.cos(a)), MM(OY + hy + R * math.sin(a)))
    board.Add(z)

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
    if x0 < EM or y0 < YT + EM or x1 > W - EM or y1 > H - EM:
        return False
    i0, i1 = _span(x0, x1, GW)
    j0, j1 = _span(y0, y1, GH)
    for j in range(j0, j1 + 1):
        if 1 in grid[j * GW + i0: j * GW + i1 + 1]:
            return False
    return True


AUTO = sorted(r for r in comps if FP[r].GetPosition() == pcbnew.VECTOR2I(0, 0))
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
for hx, hy in HOLES:              # M3 screw head (D5.5) on the rear
    mark(hx - 3.3, hy - 3.3, hx + 3.3, hy + 3.3)
TITLE = (W / 2, 77.5)             # rear silkscreen title, in the free band below J17 (J1 now fills the bottom edge)
mark(TITLE[0] - 15, TITLE[1] - 1.0, TITLE[0] + 15, TITLE[1] + 1.0)
mark(*crt(FP["J1"]))                              # keep the shroud / cable latch area free

rel = {}
for r in AUTO:
    fp = FP[r]
    for deg in (0, 90):
        place(r, 0, 0, deg, "B")
        rel[(r, deg)] = crt(fp)


def pads_of(ref, pin):
    return [loc(p.GetPosition()) for p in FP[ref].Pads() if p.GetNumber() == pin]


MAJORREFS = {m[0] for m in MAJOR}


def rank(r2):
    """Anchor preference: IC / trimmer / power header (0) > already placed SMD (1) > B2B header (2)."""
    return 0 if r2 in MAJORREFS else 2 if r2 in PLACED else 1


# supply decoupling / bulk caps: put each one at the pin it serves (power-only parts have no signal anchor)
OVR = {"C1": [("D1", "1")], "C3": [("D1", "1")], "C2": [("D2", "2")], "C4": [("D2", "2")],
       "C5": [("U1", "1")], "C6": [("U1", "3")], "C7": [("U1", "3")], "C8": [("D3", "1")],
       "C9": [("U2", "1")], "C10": [("U2", "5")],
       "C11": [("U3", "6")], "C12": [("U3", "8")], "C13": [("U3", "23")], "C14": [("U3", "23")],
       "C20": [("U4", "8")], "C110": [("U101", "8")], "C31": [("U5", "4")], "C32": [("U5", "11")], "C33": [("U6", "8")], "C34": [("U6", "4")]}
FIRST = {"C11", "C12", "C13", "C14"}   # FV-1 decoupling: placed before the signal parts so they sit at the pins


def anchor(ref, placed):
    """(rank, (x, y)) - mean of the connected pads of the best-ranked placed neighbours."""
    if ref in OVR:
        if not all(r2 in placed for r2, _ in OVR[ref]):
            return None
        pts = [pt for r2, p2 in OVR[ref] for pt in pads_of(r2, p2)]
        return (-1 if ref in FIRST else 0), (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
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
r.SetStart(V(0, YT))
r.SetEnd(V(W, H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(MM(0.1))
board.Add(r)
t = pcbnew.PCB_TEXT(board)
t.SetText("FV-1 FX Adv  MAIN  rev0")
t.SetLayer(pcbnew.B_SilkS)
t.SetMirrored(True)
t.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2)))
t.SetTextThickness(MM(0.18))
t.SetPosition(V(*TITLE))
board.Add(t)
board.GetDesignSettings().SetAuxOrigin(V(0, 0))
board.GetDesignSettings().SetGridOrigin(V(0, 0))
pcbnew.SaveBoard(OUT, board)

# ---------------------------------------------------------------- report
print("\n".join(log))
print("placed", len(FP), "footprints;", len(nets), "nets ->", OUT)
