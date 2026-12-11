"""STEP model for J11's 2.0" ST7789 module, drawn from the seller's structure drawing.
Seller: 深圳市旺泓显示 (Taobao item 977724473553), "2.0英寸TFT LCD模块 ST7789V2 240*320 SPI", 8-pin variant.
Drawing (front view, header at the top):
  PCBA 36.00 x 63.20, 1.20 thick       LCM 35.70 x 51.20, 2.20 thick, 0.15 from the side edges, 5.85 below the header edge
  AA 30.60 x 40.80, 2.70 from the sides; top of AA ~8.4 below the header edge (not dimensioned: read off the drawing)
  header: 8 pins GND VCC SCL SDA RES DC CS BLK, pin 1 9.11 from the left edge, row 2.00 below the header edge
  holes: 4, 30.00 x 57.20 apart, 3.00 from the edges; FPC folded round the far (bottom) edge of the LCM
Placed so the glass touches the panel back, 10.0 mm above the front board: PCB z 6.6..7.8, LCM 7.8..10.0.
Header pins (plastic on the module's back) run down through J11's holes.
Footprint frame of J11 (PinHeader 1x08, pin 1 at the origin, pins along +y): with u from the module's left edge and v from
its header edge (drawing's front view), local x = 2.0 - v, local y = u - 9.11. Model offset 0, rotation 0. On the board J11
is rotated 270, so the module sits upside down (header at the bottom, pin 1 on the right).
Writes kicad/3d/LCD_2.0in_ST7789_36x63.2.step.  Run: python3 -I tools/gen_lcd_step.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from step_poly import box, cyl, write

OUT = pathlib.Path(__file__).resolve().parent.parent / "3d" / "LCD_2.0in_ST7789_36x63.2.step"
BLUE, WHITE, BLACK, DARK, GOLD, BROWN = (0.0, 0.35, 0.75), (0.92, 0.92, 0.92), (0.03, 0.03, 0.03), (0.05, 0.07, 0.12), (0.85, 0.68, 0.25), (0.55, 0.32, 0.18)
Z0 = 6.6            # PCB bottom above the front board


def B(u0, v0, u1, v1, z0, z1):
    return box(2.0 - v1, u0 - 9.11, z0, 2.0 - v0, u1 - 9.11, z1)


def C(u, v, r, z0, z1, n=20):
    return cyl(2.0 - v, u - 9.11, r, z0, z1, n)


S = [("pcb", BLUE, B(0, 0, 36.0, 63.2, Z0, Z0 + 1.2))]
for u, v in ((3.0, 3.0), (33.0, 3.0), (3.0, 60.2), (33.0, 60.2)):        # hole pads (holes not cut)
    S += [("pad", GOLD, C(u, v, 2.75, Z0 + 1.2, Z0 + 1.25)), ("pad", GOLD, C(u, v, 2.75, Z0 - 0.05, Z0))]
L0 = Z0 + 1.2
S.append(("lcm", WHITE, B(0.15, 5.85, 35.85, 57.05, L0, L0 + 1.8)))
S.append(("glass", BLACK, B(0.45, 6.15, 35.55, 55.0, L0 + 1.8, L0 + 2.2)))
S.append(("aa", DARK, B(2.7, 8.4, 33.3, 49.2, L0 + 2.2, L0 + 2.22)))
S.append(("fpc", BROWN, B(7.0, 55.0, 29.0, 57.4, L0 + 1.7, L0 + 2.1)))
S.append(("fpc", BROWN, B(7.0, 57.05, 29.0, 57.45, L0 - 1.0, L0 + 2.1)))
S.append(("header", BLACK, B(9.11 - 1.27, 0.73, 9.11 + 7 * 2.54 + 1.27, 3.27, Z0 - 2.5, Z0)))
for i in range(8):
    u = 9.11 + i * 2.54
    S.append(("pin", GOLD, B(u - 0.32, 1.68, u + 0.32, 2.32, -2.4, L0 + 1.0)))

write(OUT, "LCD 2.0in ST7789 36x63.2", "2.0in ST7789V2 240x320 SPI module, 36.0 x 63.2 mm (WangHong / Taobao 977724473553), drawn from the seller's drawing", S)
