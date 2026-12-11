"""STEP model for J13, SHOU HAN TYPE-C 16PLT-H10.0 (LCSC C3151749), vertical USB-C receptacle, 10.0 mm tall.
No vendor STEP could be found, so it is drawn from the maker's drawing (DWG001-A401, 10/21'21):
  shell (stainless):    obround 8.94 x 3.16 outside, 8.34 x 2.56 inside, top at 10.00 above the board
  housing (black):      9.30 x 4.30 at the foot, 1.62 high (section A-A: 1.37-1.62)
  tongue (black):       6.69 x 0.70, top 1.20 below the shell rim, 12 gold contacts per side
  shell legs:           four, on the SH slots of the footprint (+-2.4, +-2.15), 0.8 mm through the board
Footprint frame (origin = footprint origin, y down, z up from the board), so the model goes on with offset 0, rotation 0.
For the 3D views and the assembly picture, not for mechanical sign-off.
Writes kicad/3d/USB_C_SHOUHAN_TYPE-C-16PLT-H10.0.step.  Run: python3 -I tools/gen_usbc_step.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from step_poly import box, tube, cyl, write

OUT = pathlib.Path(__file__).resolve().parent.parent / "3d" / "USB_C_SHOUHAN_TYPE-C-16PLT-H10.0.step"
SILVER, BLACK, GOLD = (0.80, 0.80, 0.82), (0.06, 0.06, 0.06), (0.85, 0.68, 0.25)
H = 10.00                                   # shell top above the board
WO, HO, WI, HI = 8.94, 3.16, 8.34, 2.56     # shell outside / inside
RO, RI = HO / 2, HI / 2
XC = (WO - HO) / 2                          # centres of the round ends
Z0 = 1.0                                    # shell starts on the housing shoulder
N = 24

S = []
# ---- shell: two flat walls + two half rings
for sy in (-1, 1):
    y0, y1 = sorted((sy * RI, sy * RO))
    S.append(("shell", SILVER, box(-XC, y0, Z0, XC, y1, H)))
ring = lambda cx: tube(cx, 0, RI, RO, Z0, H, N)
right = [p for k, p in enumerate(ring(XC)) if k < N // 4 or k >= 3 * N // 4]       # -90..+90 deg
left = [p for k, p in enumerate(ring(-XC)) if N // 4 <= k < 3 * N // 4]           # +90..+270 deg
S += [("shell", SILVER, p) for p in right + left]
# ---- housing at the foot and insulator floor inside the shell
S.append(("housing", BLACK, box(-4.65, -2.15, 0, 4.65, 2.15, 1.62)))
S.append(("floor", BLACK, box(-XC, -RI, 1.62, XC, RI, 3.0)))
S += [("floor", BLACK, cyl(sx * XC, 0, RI, 1.62, 3.0, N)) for sx in (-1, 1)]
# ---- tongue with contacts
TT = H - 1.20
S.append(("tongue", BLACK, box(-6.69 / 2, -0.35, 3.0, 6.69 / 2, 0.35, TT)))
for i in range(12):
    x = -2.75 + i * 0.5
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 0.35, sy * 0.37))
        S.append(("contact", GOLD, box(x - 0.12, y0, TT - 4.0, x + 0.12, y1, TT - 0.3)))
# ---- shell legs into the SH slots
for sx in (-1, 1):
    for sy in (-1, 1):
        S.append(("leg", SILVER, box(sx * 2.4 - 0.3, sy * 2.15 - 0.15, -0.8, sx * 2.4 + 0.3, sy * 2.15 + 0.15, Z0 + 0.5)))
# ---- SMD leads (A/B rows) just outside the housing foot
for x in (-2.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.75):
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 0.5, sy * 1.3))
        S.append(("lead", GOLD, box(x - 0.15, y0, 0, x + 0.15, y1, 0.15)))

write(OUT, "TYPE-C 16PLT-H10.0", "SHOU HAN TYPE-C 16PLT-H10.0 vertical USB-C receptacle (LCSC C3151749), drawn from DWG001-A401", S)
print("wrote", OUT)
