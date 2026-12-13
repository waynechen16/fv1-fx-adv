#!/usr/bin/env python3
"""Footprint: vertical (top-entry) USB-C 16P, SMD signal pins, 13.1 mm tall ("TYPE-C 16P 立式贴片 13.1H",
Huayuanxin / 华源芯 Taobao item 944452747359; no LCSC equivalent, hand-soldered).

From the seller's "贴片-尺寸图" recommended layout (read off the picture, tolerance about +/-0.05):
  signal pads 16 x 0.60 x 1.59, two rows of 8 at 1.00 pitch; rows: inner edges 1.14 apart, outer 4.32 (centres +/-1.365)
  x: -3.5 .. +3.5 step 1.0; row A (y < 0): A1 A4 A5 A6 A7 A8 A9 A12 left->right; row B (y > 0): B12 B9 .. B1
  shell legs: 4, 0.9 x 0.3 mm, 2.2 mm long, at x +/-4.225 (8.45), y +/-1.43 (2.86) -> plated slots 1.10 x 0.50
  The drawing puts each leg on the end of the A1/A12/B1/B12 pad: the shell is bonded to the GND contacts, so the
  leg slots are numbered SH and SH is GND in the schematic.
  pegs: 2 x D0.70, diagonal at (+5.41, +1.43) and (-5.41, -1.43) (10.82 apart) -> NPTH D0.80
Body: base 12.00 x 5.00 x 2.10 with ears, shell 8.94 x 3.16 outside / 8.34 x 2.56 inside, 13.10 mm above the board.
Origin = receptacle centre (= panel hole centre). Pad names match Connector:USB_C_Receptacle_USB2.0_16P.
Run:  python3 gen_fp_usbc_vertical.py
"""
import os, uuid

NAME = "USB_C_Receptacle_16P_SMD_H13.1_Vertical"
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


XS = (-3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5)
ROW_A = ("A1", "A4", "A5", "A6", "A7", "A8", "A9", "A12")
ROW_B = ("B12", "B9", "B8", "B7", "B6", "B5", "B4", "B1")
items = []
for x, a, b in zip(XS, ROW_A, ROW_B):
    items.append(smd(a, x, -1.365, 0.60, 1.59))
    items.append(smd(b, x, 1.365, 0.60, 1.59))
# Leg slots: drill 1.10 x 0.50 on the leg centre; the pad is pulled 0.05 mm inward (0.10 annulus at the outer end, 0.20 inner)
# because the peg hole is in line with the leg, 1.18 mm further out: hole web 0.235 mm, copper to peg hole 0.125 mm
# (the seller's own layout is tighter). FV1_Front.kicad_dru relaxes hole clearance for J13 only (tools/set_rules.py).
for sx in (-4.225, 4.225):
    for sy in (-1.43, 1.43):
        d = -0.05 if sx > 0 else 0.05            # pad position = hole; (offset) moves the copper inward
        items.append('\t(pad "SH" thru_hole oval (at %s %s) (size 1.42 0.8) (drill oval 1.1 0.5 (offset %s 0)) '
                     '(layers "*.Cu" "*.Mask") (uuid "%s"))' % (f(sx), f(sy), f(d), uid()))
for px, py in ((5.41, 1.43), (-5.41, -1.43)):
    items.append(slot("", px, py, 0.8, 0.8, 0.8, 0.8, plated=False))
# fab: base 12 x 5 and the receptacle opening 8.34 x 2.56
items += rect(-6.0, -2.5, 6.0, 2.5, "F.Fab", 0.1)
items += rect(-4.17, -1.28, 4.17, 1.28, "F.Fab", 0.1)
# silk: base outline ends, clear of pads and pegs; pin-A1 dot
items += [line(-6.1, 0.0, -6.1, 2.6, "F.SilkS", 0.12), line(6.1, -2.6, 6.1, 0.0, "F.SilkS", 0.12)]
items.append('\t(fp_circle (center -3.5 -2.75) (end -3.3 -2.75) (stroke (width 0.12) (type solid)) '
             '(fill yes) (layer "F.SilkS") (uuid "%s"))' % uid())
items += rect(-6.25, -2.75, 6.25, 2.75, "F.CrtYd", 0.05)
# back: the shell legs and pegs come through; keep B-side parts off them (and room for the iron)
for sx in (-4.225, 4.225):
    for sy in (-1.43, 1.43):
        items += rect(sx - 1.0, sy - 0.65, sx + 1.0, sy + 0.65, "B.CrtYd", 0.05)
for px, py in ((5.41, 1.43), (-5.41, -1.43)):
    items += rect(px - 0.7, py - 0.7, px + 0.7, py + 0.7, "B.CrtYd", 0.05)

doc = ['(footprint "%s"' % NAME,
       '\t(version 20241229)', '\t(generator "fv1adv-gen")', '\t(generator_version "9.0")',
       '\t(layer "F.Cu")',
       '\t(descr "USB Type-C receptacle, USB 2.0 16P, vertical (top entry), SMT 1.0 mm pitch + plated shell slots, 13.1 mm tall. '
       'Taobao 944452747359 (立式贴片 13.1H)")',
       '\t(tags "USB C Type-C receptacle vertical top-entry 16P 13.1mm")',
       text("Reference", "REF**", 0, -3.6, "F.SilkS"),
       text("Value", NAME, 0, 3.6, "F.Fab"),
       text("Datasheet", "", 0, 0, "F.Fab", True),
       text("Description", "", 0, 0, "F.Fab", True),
       '\t(attr smd)'] + items + [')']
open(OUT, "w").write("\n".join(doc) + "\n")
print("wrote", os.path.abspath(OUT), "pads:", sum(1 for i in items if "(pad " in i))
