"""Connect GND fill fragments: every F.Cu / B.Cu GND fill-fragment pair that overlaps but shares no GND via
gets one 0.6/0.3 via at a point inside both (0.65 mm margin). Then refill and save.
Usage: KPY stitch_islands.py <board.kicad_pcb> [margin_mm]"""
import sys, math, pcbnew
f = sys.argv[1]
b = pcbnew.LoadBoard(f); MM = pcbnew.FromMM
gnd = b.FindNet("GND")
fills = {}
for z in b.Zones():
    if z.GetNetname() == "GND" and not z.GetIsRuleArea():
        for l in z.GetLayerSet().Seq():
            fills[l] = z.GetFilledPolysList(l)
F, B = fills[pcbnew.F_Cu], fills[pcbnew.B_Cu]
RN = MM(float(sys.argv[2]) if len(sys.argv) > 2 else 0.65)
def ok(o, p):
    if not o.PointInside(p): return False
    return all(o.PointInside(pcbnew.VECTOR2I(int(p.x + RN * math.cos(math.radians(a))), int(p.y + RN * math.sin(math.radians(a)))))
               for a in range(0, 360, 30))
noVia = [z for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]
         if z.GetIsRuleArea() and z.GetDoNotAllowVias()]                    # keepouts (e.g. under the standoff screws)
holes = [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y) / 2) for fp in b.GetFootprints() for p in fp.Pads()
         if p.GetDrillSize().x > 0]
def clear(p):   # outside keepouts, and the via drill 0.5 mm from any pad hole
    return (not any(z.Outline().Collide(p, MM(0.3)) for z in noVia) and
            all(math.hypot(p.x - c.x, p.y - c.y) > r + MM(0.15 + 0.5) for c, r in holes))
vias = [pcbnew.VECTOR2I(v.GetPosition()) for v in b.GetTracks() if isinstance(v, pcbnew.PCB_VIA) and v.GetNetname() == "GND"]
others = [t for t in b.GetTracks() if t.GetNetname() != "GND"]
n = 0
for i in range(F.OutlineCount()):
    fo = F.Outline(i)
    for j in range(B.OutlineCount()):
        bo = B.Outline(j)
        if any(fo.PointInside(v) and bo.PointInside(v) for v in vias): continue
        fb, bb = fo.BBox(), bo.BBox()
        x0, x1 = max(fb.GetLeft(), bb.GetLeft()), min(fb.GetRight(), bb.GetRight())
        y0, y1 = max(fb.GetTop(), bb.GetTop()), min(fb.GetBottom(), bb.GetBottom())
        if x0 >= x1 or y0 >= y1: continue
        best = None
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        pts = [(x, y) for y in range(y0, y1, MM(0.1)) for x in range(x0, x1, MM(0.1))]
        pts.sort(key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
        for x, y in pts:
            p = pcbnew.VECTOR2I(x, y)
            if ok(fo, p) and ok(bo, p) and clear(p):
                best = p; break
        if best:
            v = pcbnew.PCB_VIA(b); v.SetPosition(best); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd); b.Add(v)
            vias.append(best); n += 1
            print("via F%d/B%d at (%.2f, %.2f)" % (i, j, pcbnew.ToMM(best.x) - 100, pcbnew.ToMM(best.y) - 50))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(f, b)
print("island vias", n)
