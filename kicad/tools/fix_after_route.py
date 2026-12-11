"""Post-route cleanup: put the rear title text where it touches no pad, footprint or board edge.
Usage: KPY fix_after_route.py <board.kicad_pcb>"""
import sys, pcbnew
f = sys.argv[1]
b = pcbnew.LoadBoard(f)
OX, OY, MM, mm = 100.0, 50.0, pcbnew.FromMM, pcbnew.ToMM
eb = b.GetBoardEdgesBoundingBox()
W, H = mm(eb.GetWidth()), mm(eb.GetHeight())
obst = []
for fp in b.Footprints():
    for p in fp.Pads():
        obst.append(p.GetBoundingBox())
    if fp.IsFlipped():
        obst.append(fp.GetBoundingBox(False, False))
def bad(bb):
    l, t, r, btm = mm(bb.GetLeft()) - OX, mm(bb.GetTop()) - OY, mm(bb.GetRight()) - OX, mm(bb.GetBottom()) - OY
    if l < 0.8 or t < 0.8 or r > W - 0.8 or btm > H - 0.8:
        return True
    for o in obst:
        if not (mm(o.GetRight()) - OX < l - 0.2 or mm(o.GetLeft()) - OX > r + 0.2 or
                mm(o.GetBottom()) - OY < t - 0.2 or mm(o.GetTop()) - OY > btm + 0.2):
            return True
    return False
txt = [d for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT" and "rev0" in d.GetText()][0]
found = None
for rot in (0, 90):
    txt.SetTextAngleDegrees(rot)
    for j in range(int(H * 2)):
        for i in range(int(W * 2)):
            x, y = i * 0.5, H - j * 0.5        # prefer the bottom
            txt.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
            if not bad(txt.GetBoundingBox()):
                found = (x, y, rot); break
        if found: break
    if found: break
print("title at", found)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(f)
