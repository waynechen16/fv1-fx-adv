"""Build kicad/FV1_Assembly.kicad_pcb: the panel PCB with the front and main boards stacked behind it as STEP
models, so the whole module can be looked at in KiCad's 3D viewer (Alt+3).

All three boards share one page frame (panel top-left at page (98.25, 39.75)), so each board is exported to STEP
with that point as origin and hung on one footprint at that point, offset in z:
  panel 1.6 mm | 10 mm | front 1.6 mm | 11 mm (socket 8.5 + header plastic 2.5) | main 1.6 mm
Model z offsets are from the panel's top face; a STEP board's bottom face is its z = 0.

Run from kicad/ (KC = kicad-cli, KPY = KiCad's Python):
  for n in Front Main; do $KC pcb export step --force --no-dnp --subst-models --include-tracks --include-pads \
      --include-zones --include-silkscreen --include-soldermask --user-origin 98.25x39.75mm \
      -o 3d/asm/FV1_$n.step FV1_$n.kicad_pcb; done      # one at a time: parallel runs share a temp file
  $KPY tools/gen_assembly.py
The STEP files hold third-party models, so 3d/asm/ is not committed; regenerate it after any board change."""
import shutil, pcbnew

ORIGIN = (98.25, 39.75)
T, GAP_PF, GAP_FM = 1.6, 10.0, 11.0
BOARDS = [("ASM1", "FV1_Front", -(T + GAP_PF + T)),                    # -13.2
          ("ASM2", "FV1_Main", -(T + GAP_PF + T + GAP_FM + T))]       # -25.8

shutil.copy("FV1_Panel.kicad_pro", "FV1_Assembly.kicad_pro")
b = pcbnew.LoadBoard("FV1_Panel.kicad_pcb")
for ref, name, z in BOARDS:
    fp = pcbnew.FOOTPRINT(b)
    fp.SetFPIDAsString("asm:" + name)
    fp.SetReference(ref); fp.SetValue(name)
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0]), pcbnew.FromMM(ORIGIN[1])))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = "${KIPRJMOD}/3d/asm/%s.step" % name
    m.m_Offset = pcbnew.VECTOR3D(0, 0, z)
    fp.Models().push_back(m)
    b.Add(fp)
    print(ref, name, "z", z)
b.Save("FV1_Assembly.kicad_pcb")
print("wrote FV1_Assembly.kicad_pcb")
