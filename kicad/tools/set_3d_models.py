"""Point the front board's panel parts at project STEP models (KiCad's library has none for them).

Run with KiCad's Python after tools/gen_pcb_front.py:  KPY tools/set_3d_models.py [FV1_Front.kicad_pcb]
Models (kicad/3d/), taken from the Buchla Historic projects:
  PJ398SM_WQP518MA.step          (series/3dshapes; same footprint and placement as 206/258)
  Alpha_RV09AF-40-20K-B10K.step  (281; 9 mm snap-in pot, 20 mm knurled shaft; placement as 281's RV09 footprint)
  EC11-THT-20K-thread-black.step (Libraries/CATs/CAD/Encoder; EC11 with switch, M7 thread, 20 mm knurled shaft)
    origin = shaft axis on the board surface, A/C/B row at model y = -7 -> rotate -90 so it lands on the x = 0 pads
  USB_C_16P_SMD_H13.1.step (drawn by tools/gen_usbc_step.py from the seller drawing; footprint frame)
  LCD_2.0in_ST7789_36x63.2.step (2.0" ST7789 module 36.0 x 63.2, drawn by tools/gen_lcd_step.py from the seller's drawing;
    footprint frame, glass top 10.0 mm above the board) on J11
The RV09 model's origin is the shaft axis, so the x offset is the footprint's shaft position:
RV09_Single 7.5 mm, RK09L_Double (RV3, DRY/WET) 10.0 mm -- RV3 shows the RV09 body as asked, though it is a dual pot.
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "FV1_Front.kicad_pcb")
JACK = ("${KIPRJMOD}/3d/PJ398SM_WQP518MA.step", (0, -6.48, 0), (-90, 0, 180))
RV09 = "${KIPRJMOD}/3d/Alpha_RV09AF-40-20K-B10K.step"
RULES = [  # footprint-name substring -> (model, offset, rotation)
    ("Jack_3.5mm_QingPu_WQP-PJ398SM", JACK),
    ("RV09_Single_Vertical", (RV09, (7.5, -2.5, 20), (0, 0, 90))),
    ("RK09L_Double_Vertical", (RV09, (10.0, -2.5, 20), (0, 0, 90))),
    ("USB_C_Receptacle_16P_SMD_H13.1", ("${KIPRJMOD}/3d/USB_C_16P_SMD_H13.1.step", (0, 0, 0), (0, 0, 0))),
    ("SMT_Nut_M3_D5.5_L11", ("${KIPRJMOD}/3d/SMT_Nut_M3_D5.5_L11.step", (0, 0, 0), (0, 0, 0))),
    ("RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm", ("${KIPRJMOD}/3d/EC11-THT-20K-thread-black.step", (7.5, -2.5, 0), (0, 0, -90))),
]

BY_REF = {  # reference -> (model, offset, rotation)
    "J11": ("${KIPRJMOD}/3d/LCD_2.0in_ST7789_36x63.2.step", (0, 0, 0), (0, 0, 0)),
}

board = pcbnew.LoadBoard(PCB)
done = {}
for fp in board.GetFootprints():
    name = fp.GetFPID().GetLibItemName().wx_str()
    rule = BY_REF.get(fp.GetReference()) or next((r for k, r in RULES if k in name), None)
    if not rule:
        continue
    path, off, rot = rule
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = path
    m.m_Offset = pcbnew.VECTOR3D(*off)
    m.m_Rotation = pcbnew.VECTOR3D(*rot)
    m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
    fp.Models().clear()
    fp.Models().push_back(m)
    done.setdefault(os.path.basename(path), []).append(fp.GetReference())
pcbnew.SaveBoard(PCB, board)
for k, v in done.items():
    print(k, sorted(v))
