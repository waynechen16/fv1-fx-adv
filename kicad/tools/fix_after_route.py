"""Post-route cleanup: put the rear title text, then the licence notice, where they touch no pad,
footprint, other text or board edge.
Usage: KPY fix_after_route.py <board.kicad_pcb>"""
import sys, pcbnew
f = sys.argv[1]
b = pcbnew.LoadBoard(f)
MM, mm = pcbnew.FromMM, pcbnew.ToMM
eb = b.GetBoardEdgesBoundingBox()
OX, OY = mm(eb.GetLeft()), mm(eb.GetTop())   # local frame = board edge top-left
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
def fits(txt, x, y):
    txt.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    return not bad(txt.GetBoundingBox())


def place(txt, near=None):
    """first free spot scanning up from the bottom; with near=(x, y, rot), try just above / below that first"""
    if near:
        x, y, rot = near
        txt.SetTextAngleDegrees(rot)
        dx, dy = (1.6, 0) if rot == 90 else (0, 1.6)
        for s in (-1, 1):
            if fits(txt, x + s * dx, y + s * dy):
                obst.append(txt.GetBoundingBox())
                return (x + s * dx, y + s * dy, rot)
    for rot in (0, 90):
        txt.SetTextAngleDegrees(rot)
        for j in range(int(H * 4)):
            for i in range(int(W * 4)):
                x, y = i * 0.25, H - j * 0.25        # prefer the bottom
                if fits(txt, x, y):
                    obst.append(txt.GetBoundingBox())
                    return (x, y, rot)
    return None


texts = [d for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT"]
pick = lambda key: [d for d in texts if key in d.GetText()]
for txt in pick("rev0"):
    print("title at", place(txt))
url = None
for txt in pick("github.com"):
    url = place(txt); print("url at", url)
for txt in pick("CERN-OHL"):
    print("licence at", place(txt, url))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(f)
