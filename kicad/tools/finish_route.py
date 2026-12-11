"""Import a Freerouting SES into the keepout-prepared board, add GND pours on F/B, fill, save.
Usage: KPY finish_route.py <board_with_keepouts.kicad_pcb> <in.ses> <out.kicad_pcb>"""
import sys, pcbnew
src, ses, dst = sys.argv[1:4]
b = pcbnew.LoadBoard(src)
print("import", pcbnew.ImportSpecctraSES(b, ses))
M = pcbnew.FromMM
gnd = b.FindNet("GND"); bb = b.GetBoardEdgesBoundingBox()
for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b); z.SetLayer(lay); z.SetNetCode(gnd.GetNetCode()); z.SetZoneName("GND_" + b.GetLayerName(lay))
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(x, y)
    z.SetLocalClearance(M(0.3)); z.SetMinThickness(M(0.25))
    z.SetThermalReliefGap(M(0.35)); z.SetThermalReliefSpokeWidth(M(0.45))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(dst)
tr = list(b.GetTracks()); nv = sum(1 for t in tr if t.GetClass() == "PCB_VIA")
print("tracks", len(tr) - nv, "vias", nv)
