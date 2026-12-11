"""Add GND stitching vias where the F.Cu and B.Cu GND fills overlap, then refill.
Usage: KPY stitch_gnd.py <board.kicad_pcb> [spacing_mm]"""
import sys, math, pcbnew
f = sys.argv[1]; SP = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
b = pcbnew.LoadBoard(f); MM, mm = pcbnew.FromMM, pcbnew.ToMM
gnd = b.FindNet("GND")
fills = {}
for z in b.Zones():
    if z.GetNetname() == "GND" and not z.GetIsRuleArea():
        for l in z.GetLayerSet().Seq():
            fills[l] = z.GetFilledPolysList(l)
F, B = fills[pcbnew.F_Cu], fills[pcbnew.B_Cu]
bb = b.GetBoardEdgesBoundingBox()
R_NEED = MM(0.3 + 0.35)          # via radius + margin inside the fill
def inside(poly, p):
    if not poly.Contains(p): return False
    for a in range(0, 360, 45):
        q = pcbnew.VECTOR2I(int(p.x + R_NEED * math.cos(math.radians(a))), int(p.y + R_NEED * math.sin(math.radians(a))))
        if not poly.Contains(q): return False
    return True
# rule areas (board or footprint keepouts) that forbid vias
noVia = [z for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]
         if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
def keepout(p):
    return any(z.Outline().Collide(p, R_NEED) for z in noVia)
placed = [pcbnew.VECTOR2I(v.GetPosition()) for v in b.GetTracks() if isinstance(v, pcbnew.PCB_VIA) and v.GetNetname() == "GND"]
n = 0
step = MM(0.5)
for y in range(bb.GetTop() + MM(1), bb.GetBottom() - MM(1), step):
    for x in range(bb.GetLeft() + MM(1), bb.GetRight() - MM(1), step):
        p = pcbnew.VECTOR2I(x, y)
        if any(math.hypot(p.x - q.x, p.y - q.y) < MM(SP) for q in placed): continue
        if inside(F, p) and inside(B, p) and not keepout(p):
            v = pcbnew.PCB_VIA(b); v.SetPosition(p); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd); b.Add(v)
            placed.append(p); n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(f, b)
print("stitch vias", n)
