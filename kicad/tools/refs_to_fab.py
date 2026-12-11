"""Move every footprint's reference text from silkscreen to the Fab layer of its side (0.7 mm),
centred on the part (panel parts keep their text position). Usage: KPY refs_to_fab.py <board.kicad_pcb>"""
import sys, pcbnew
f = sys.argv[1]
b = pcbnew.LoadBoard(f)
for fp in b.GetFootprints():
    r = fp.Reference()
    r.SetLayer(pcbnew.B_Fab if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_Fab)
    r.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.7), pcbnew.FromMM(0.7)))
    r.SetTextThickness(pcbnew.FromMM(0.1))
    if not fp.GetFPID().GetLibItemName().wx_str().startswith(("Jack", "Potentiometer_Alpha", "RotaryEncoder")):
        r.SetPosition(fp.GetPosition())
b.Save(f)
