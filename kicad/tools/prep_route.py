"""Add routing keepouts to an unrouted board and export a Specctra DSN for Freerouting.
Keepouts (tracks + vias, pours allowed): 0.55 mm band inside the board edge, and a square around
every NPTH (hole radius + 0.35 mm). Usage: KPY prep_route.py <in.kicad_pcb> <out.kicad_pcb> <out.dsn>"""
import sys, pcbnew
src, dst, dsn = sys.argv[1:4]
b = pcbnew.LoadBoard(src)
M = pcbnew.FromMM
def keepout(x1, y1, x2, y2, name):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)): o.Append(int(x), int(y))
    b.Add(z)
bb = b.GetBoardEdgesBoundingBox(); L, T, R, B = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom(); w = M(0.55)
keepout(L, T, R, T + w, "edge_top"); keepout(L, B - w, R, B, "edge_bot")
keepout(L, T, L + w, B, "edge_left"); keepout(R - w, T, R, B, "edge_right")
n = 0
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            c = p.GetPosition(); d = p.GetDrillSize(); r = max(d.x, d.y) / 2 + M(0.35)
            keepout(c.x - r, c.y - r, c.x + r, c.y + r, "npth_%s_%d" % (fp.GetReference(), n)); n += 1
b.Save(dst)
print("npth keepouts", n, "dsn", pcbnew.ExportSpecctraDSN(b, dsn))
