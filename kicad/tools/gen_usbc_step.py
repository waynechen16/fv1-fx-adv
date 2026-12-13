"""STEP model for J13: vertical USB-C 16P, SMD signal pins, 13.1 mm tall (Taobao 944452747359, 立式贴片 13.1H).
Drawn from the seller's dimension drawing:
  shell (stainless):    obround 8.94 x 3.16 outside, 8.34 x 2.56 inside, top at 13.10 above the board
  base (black):         12.00 x 5.00 with ears, 2.10 high
  tongue (black):       6.69 x 0.70, top 1.30 below the shell rim, 12 gold contacts per side
  shell legs:           four, 0.9 x 0.3, at (+-4.225, +-1.43), 2.2 mm long (0.6 mm out of the back of a 1.6 mm board)
  pegs:                 two D0.70 at (+5.41, +1.43) and (-5.41, -1.43)
Footprint frame (origin = footprint origin, y down, z up from the board), so the model goes on with offset 0, rotation 0.
For the 3D views and the assembly picture, not for mechanical sign-off.
Writes kicad/3d/USB_C_16P_SMD_H13.1.step.  Run: python3 -I tools/gen_usbc_step.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from step_poly import box, tube, cyl, write

OUT = pathlib.Path(__file__).resolve().parent.parent / "3d" / "USB_C_16P_SMD_H13.1.step"
SILVER, BLACK, GOLD = (0.80, 0.80, 0.82), (0.06, 0.06, 0.06), (0.85, 0.68, 0.25)
H = 13.10                                   # shell top above the board
WO, HO, WI, HI = 8.94, 3.16, 8.34, 2.56     # shell outside / inside
RO, RI = HO / 2, HI / 2
XC = (WO - HO) / 2                          # centres of the round ends
Z0 = 1.0                                    # shell starts inside the base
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
# ---- base with ears, and insulator floor inside the shell
S.append(("housing", BLACK, box(-4.9, -2.5, 0, 4.9, 2.5, 2.10)))
for sx in (-1, 1):
    S.append(("housing", BLACK, box(min(sx * 4.9, sx * 6.0), -2.5, 0.3, max(sx * 4.9, sx * 6.0), 2.5, 2.10)))
S.append(("floor", BLACK, box(-XC, -RI, 2.10, XC, RI, 4.0)))
S += [("floor", BLACK, cyl(sx * XC, 0, RI, 2.10, 4.0, N)) for sx in (-1, 1)]
# ---- tongue with contacts
TT = H - 1.30
S.append(("tongue", BLACK, box(-6.69 / 2, -0.35, 4.0, 6.69 / 2, 0.35, TT)))
for i in range(12):
    x = -2.75 + i * 0.5
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 0.35, sy * 0.37))
        S.append(("contact", GOLD, box(x - 0.12, y0, TT - 4.0, x + 0.12, y1, TT - 0.3)))
# ---- shell legs through the SH slots, pegs into the NPTH
for sx in (-1, 1):
    for sy in (-1, 1):
        S.append(("leg", SILVER, box(sx * 4.225 - 0.45, sy * 1.43 - 0.15, -2.2, sx * 4.225 + 0.45, sy * 1.43 + 0.15, 0.3)))
for px, py in ((5.41, 1.43), (-5.41, -1.43)):
    S.append(("peg", BLACK, cyl(px, py, 0.35, -1.0, 0.3, 12)))
# ---- SMD leads (A/B rows), 1.0 mm pitch, out to the pad ends
for x in (-3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5):
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 0.75, sy * 2.0))
        S.append(("lead", GOLD, box(x - 0.125, y0, 0, x + 0.125, y1, 0.15)))

write(OUT, "TYPE-C 16P SMD H13.1", "Vertical USB-C 16P receptacle, SMD, 13.1 mm (Taobao 944452747359), drawn from the seller drawing", S)
print("wrote", OUT)
