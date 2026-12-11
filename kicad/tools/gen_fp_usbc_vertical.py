#!/usr/bin/env python3
"""Footprint: SHOU HAN TYPE-C 16PLT-H10.0 (LCSC C3151749), vertical (top-entry) USB-C 16P, 10.00 mm tall.

Dimensions from the vendor drawing "RECOMMENDED P.C.B. LAYOUT (T:0.8mm)", tolerance +/-0.05:
  signal pads 16 x 0.30 x 0.87, two rows of 8, outer pad edges at y = +/-1.30 (centres +/-0.865)
  x: outer pads +/-2.75 (5.50 span), inner six at 0.50 pitch (+/-0.25, +/-0.75, +/-1.25)
  row A (y < 0): A1 A4 A5 A6 A7 A8 A9 A12 left->right; row B (y > 0): B12 B9 B8 B7 B6 B5 B4 B1 left->right
  shell legs: 4 plated slots, drill 0.85 x 0.60, pad 1.35 x 1.10, at x +/-2.40 (4.80), y +/-2.15 (4.30)
  pegs: NPTH D0.62 at x -3.75, NPTH slot 0.82 x 0.62 at x +3.75 (7.50 span)
Body: flange 8.94 x 3.80, shell 8.34 x 2.56 (receptacle face), 10.00 mm above the seating plane.
Origin = receptacle centre (= panel hole centre). Pad names match Connector:USB_C_Receptacle_USB2.0_16P.
Run:  python3 gen_fp_usbc_vertical.py
"""
import os, uuid

NAME = "USB_C_Receptacle_SHOUHAN_TYPE-C-16PLT-H10.0_Vertical"
OUT = os.path.join(os.path.dirname(__file__), "..", "FV1_Adv.pretty", NAME + ".kicad_mod")
_n = 0


def uid():
    global _n
    _n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1adv-usbc-vert-fp-%d" % _n))


def f(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def smd(num, x, y, w, h):
    return ('\t(pad "%s" smd roundrect (at %s %s) (size %s %s) (layers "F.Cu" "F.Mask" "F.Paste") '
            '(roundrect_rratio 0.25) (uuid "%s"))' % (num, f(x), f(y), f(w), f(h), uid()))


def slot(num, x, y, pw, ph, dw, dh, plated=True):
    kind = "thru_hole" if plated else "np_thru_hole"
    return ('\t(pad "%s" %s oval (at %s %s) (size %s %s) (drill oval %s %s) (layers "*.Cu" "*.Mask") (uuid "%s"))'
            % (num, kind, f(x), f(y), f(pw), f(ph), f(dw), f(dh), uid()))


def line(x1, y1, x2, y2, layer, w):
    return ('\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s") (uuid "%s"))'
            % (f(x1), f(y1), f(x2), f(y2), f(w), layer, uid()))


def rect(x1, y1, x2, y2, layer, w):
    return [line(x1, y1, x2, y1, layer, w), line(x2, y1, x2, y2, layer, w),
            line(x2, y2, x1, y2, layer, w), line(x1, y2, x1, y1, layer, w)]


def text(kind, val, x, y, layer, hide=False):
    return ('\t(property "%s" "%s" (at %s %s 0) (layer "%s")%s (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))'
            % (kind, val, f(x), f(y), layer, " (hide yes)" if hide else "", uid()))


XS = (-2.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.75)
ROW_A = ("A1", "A4", "A5", "A6", "A7", "A8", "A9", "A12")
ROW_B = ("B12", "B9", "B8", "B7", "B6", "B5", "B4", "B1")
items = []
for x, a, b in zip(XS, ROW_A, ROW_B):
    items.append(smd(a, x, -0.865, 0.30, 0.87))
    items.append(smd(b, x, 0.865, 0.30, 0.87))
for sx in (-2.40, 2.40):
    for sy in (-2.15, 2.15):
        items.append(slot("SH", sx, sy, 1.35, 1.10, 0.85, 0.60))
items.append(slot("", -3.75, 0, 0.62, 0.62, 0.62, 0.62, plated=False))
items.append(slot("", 3.75, 0, 0.82, 0.62, 0.82, 0.62, plated=False))
# fab: flange 8.94 x 3.80 and the receptacle opening 8.34 x 2.56
items += rect(-4.47, -1.90, 4.47, 1.90, "F.Fab", 0.1)
items += rect(-4.17, -1.28, 4.17, 1.28, "F.Fab", 0.1)
# silk: flange corners clear of the shell pads
items += [line(-4.6, -1.0, -4.6, 1.0, "F.SilkS", 0.12), line(4.6, -1.0, 4.6, 1.0, "F.SilkS", 0.12)]
items.append('\t(fp_circle (center -3.3 -2.9) (end -3.1 -2.9) (stroke (width 0.12) (type solid)) '
             '(fill yes) (layer "F.SilkS") (uuid "%s"))' % uid())
items += rect(-4.85, -2.95, 4.85, 2.95, "F.CrtYd", 0.05)

doc = ['(footprint "%s"' % NAME,
       '\t(version 20241229)', '\t(generator "fv1adv-gen")', '\t(generator_version "9.0")',
       '\t(layer "F.Cu")',
       '\t(descr "USB Type-C receptacle, USB 2.0 16P, vertical (top entry), SMT + plated shell slots, 10.0 mm tall. '
       'SHOU HAN TYPE-C 16PLT-H10.0, LCSC C3151749")',
       '\t(tags "USB C Type-C receptacle vertical top-entry 16P SHOU HAN")',
       text("Reference", "REF**", 0, -4.0, "F.SilkS"),
       text("Value", NAME, 0, 4.0, "F.Fab"),
       text("Datasheet", "", 0, 0, "F.Fab", True),
       text("Description", "", 0, 0, "F.Fab", True),
       '\t(attr smd)'] + items + [')']
open(OUT, "w").write("\n".join(doc) + "\n")
print("wrote", os.path.abspath(OUT), "pads:", sum(1 for i in items if "(pad " in i))
