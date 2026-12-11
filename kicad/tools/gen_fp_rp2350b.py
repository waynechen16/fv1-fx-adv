#!/usr/bin/env python3
"""Footprint: Spotpear RP2350B-MINI-A, castellated SMD mount (module top side up).

Geometry taken from the vendor STEP (RP2350B-MINI-A.step, wiki 'Hardware information'):
  board 22.86 x 33.02 mm, STEP centre (-72.70, 43.85); +z = component side; USB-C at +y.
  side half-holes  : D0.50, pitch 1.27, 25 per side, x = +/-11.43, rows y = +/-15.24..
  bottom half-holes: D0.89, pitch 2.54, 6 pads,  y = +16.51 (KiCad, y down)
  top half-holes   : D0.89, 2 pads at x = -/+1.27, y = -16.51  (USB D+ / D-, under USB-C overhang)
  USB-C shell legs / pegs protrude below the module -> NPTH clearance cut-outs.
Pad numbers match symbol FV1_Adv:RP2350B-MINI-A:
  1-25 left (GP0..GP19, GP21..GP25, top->bottom), 26-50 right (VBUS, GND, 3V3, 3V3_EN, GND,
  GP47..GP28), 51-56 bottom (GP20, GP26, GP27, GND, RUN, GND), 57 USB_D+, 58 USB_D-.
Run:  python3 gen_fp_rp2350b.py
"""
import os, uuid

NAME = "RP2350B-MINI-A_Castellated"
OUT = os.path.join(os.path.dirname(__file__), "..", "FV1_Adv.pretty", NAME + ".kicad_mod")
MODEL = "${KIPRJMOD}/3d/RP2350B-MINI-A.step"

EDGE_X, EDGE_Y = 11.43, 16.51
SIDE_PAD = (1.8, 0.76)      # along x, along y; 0.6 under module, 1.2 outside
SIDE_IN = 0.6
END_PAD_W = 1.0             # bottom / top pads (2.54 pitch)
BOT_LEN, BOT_IN = 1.8, 0.6
TOP_LEN, TOP_IN = 2.6, 0.6  # longer: must reach past the 1.3 mm USB-C overhang

_n = 0


def uid():
    global _n
    _n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1adv-rp2350b-fp-%d" % _n))


def f(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def pad(num, x, y, w, h):
    return ('\t(pad "%s" smd roundrect (at %s %s) (size %s %s) (layers "F.Cu" "F.Mask" "F.Paste") '
            '(roundrect_rratio 0.25) (uuid "%s"))' % (num, f(x), f(y), f(w), f(h), uid()))


def npth_oval(x, y, w, h):
    return ('\t(pad "" np_thru_hole oval (at %s %s) (size %s %s) (drill oval %s %s) (layers "*.Cu" "*.Mask") (uuid "%s"))'
            % (f(x), f(y), f(w), f(h), f(w), f(h), uid()))


def npth_round(x, y, d):
    return ('\t(pad "" np_thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask") (uuid "%s"))'
            % (f(x), f(y), f(d), f(d), f(d), uid()))


def line(x1, y1, x2, y2, layer, w):
    return ('\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s") (uuid "%s"))'
            % (f(x1), f(y1), f(x2), f(y2), f(w), layer, uid()))


def rect(x1, y1, x2, y2, layer, w):
    return [line(x1, y1, x2, y1, layer, w), line(x2, y1, x2, y2, layer, w),
            line(x2, y2, x1, y2, layer, w), line(x1, y2, x1, y1, layer, w)]


def text(kind, val, x, y, layer, hide=False):
    return ('\t(property "%s" "%s" (at %s %s 0) (layer "%s")%s (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))'
            % (kind, val, f(x), f(y), layer, " (hide yes)" if hide else "", uid()))


items = []
# side pads
for i in range(25):
    y = -15.24 + 1.27 * i
    cx = EDGE_X - SIDE_IN + SIDE_PAD[0] / 2
    items.append(pad(1 + i, -cx, y, *SIDE_PAD))          # left: pads 1..25
    items.append(pad(26 + i, cx, y, *SIDE_PAD))          # right: pads 26..50
# bottom pads 51..56
for i in range(6):
    x = -6.35 + 2.54 * i
    items.append(pad(51 + i, x, EDGE_Y - BOT_IN + BOT_LEN / 2, END_PAD_W, BOT_LEN))
# top pads 57 (D+), 58 (D-)
for i, x in enumerate((-1.27, 1.27)):
    items.append(pad(57 + i, x, -(EDGE_Y - TOP_IN + TOP_LEN / 2), END_PAD_W, TOP_LEN))
# USB-C shell legs (plated slots on module, legs protrude) and plastic pegs: clearance
for sx in (-4.32, 4.33):
    items.append(npth_oval(sx, -11.10, 1.1, 2.3))   # 1.7 mm slot + 0.6
    items.append(npth_oval(sx, -15.28, 1.1, 1.9))   # 1.3 mm slot + 0.6
for px in (-2.89, 2.89):
    items.append(npth_round(px, -11.60, 1.3))       # D0.76 peg + clearance

# fab: module outline + USB-C body (overhangs 1.3 mm past top edge)
items += rect(-EDGE_X, -EDGE_Y, EDGE_X, EDGE_Y, "F.Fab", 0.1)
items += rect(-4.47, -17.81, 4.47, -10.5, "F.Fab", 0.1)
items.append(line(-EDGE_X, -14.0, -EDGE_X + 1.5, -15.5, "F.Fab", 0.1))   # pin-1 chamfer mark
# silkscreen: corners outside the pad rows + pin 1 dot
sx, sy = 12.95, EDGE_Y + 0.2
items += [line(-sx, -16.2, -sx, -sy, "F.SilkS", 0.12), line(-sx, -sy, -5.0, -sy, "F.SilkS", 0.12),
          line(sx, -16.2, sx, -sy, "F.SilkS", 0.12), line(sx, -sy, 5.0, -sy, "F.SilkS", 0.12),
          line(-sx, 16.0, -sx, sy, "F.SilkS", 0.12), line(-sx, sy, -7.6, sy, "F.SilkS", 0.12),
          line(sx, 16.0, sx, sy, "F.SilkS", 0.12), line(sx, sy, 7.6, sy, "F.SilkS", 0.12)]
items.append('\t(fp_circle (center -13.6 -15.24) (end -13.3 -15.24) (stroke (width 0.12) (type solid)) '
             '(fill yes) (layer "F.SilkS") (uuid "%s"))' % uid())
# courtyard
items += rect(-13.2, -18.9, 13.2, 18.1, "F.CrtYd", 0.05)

doc = ['(footprint "%s"' % NAME,
       '\t(version 20241229)', '\t(generator "fv1adv-gen")', '\t(generator_version "9.0")',
       '\t(layer "F.Cu")',
       '\t(descr "Spotpear RP2350B-MINI-A (RP2350B, 16MB flash) castellated module, 22.86x33.02mm, '
       'side pitch 1.27mm. Dimensions from vendor STEP. https://spotpear.com/wiki/Raspberry-Pi-Pico-2-RP2350-Linux-MINI-RP2350B-USB.html")',
       '\t(tags "RP2350 RP2350B Spotpear castellated module")',
       text("Reference", "REF**", 0, -20.0, "F.SilkS"),
       text("Value", NAME, 0, 0, "F.Fab"),
       text("Datasheet", "", 0, 0, "F.Fab", True),
       text("Description", "", 0, 0, "F.Fab", True),
       '\t(attr smd)'] + items + [
       '\t(model "%s"' % MODEL,
       '\t\t(offset (xyz 72.70 -43.85 0.8))', '\t\t(scale (xyz 1 1 1))', '\t\t(rotate (xyz 0 0 0))', '\t)',
       ')']
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w").write("\n".join(doc) + "\n")
print("wrote", os.path.abspath(OUT), "pads:", sum(1 for i in items if "(pad " in i))
