#!/usr/bin/env python3
"""Footprint + STEP: SMT solder nut (贴片铜螺母) M3, body D5.5 x 11 mm, locating boss D4.0 x 1.5 mm
(Taobao 655855111684, spec "M3X￠5.5X11+￠4X1.5"). Front <-> main standoff: soldered on the front board rear,
an M3 screw from the main board rear goes into it.

The boss sits in a plated D4.1 hole (seller table: B + 0.1) (it is 1.5 long, the board 1.6, so it stays flush with the other face);
the body is soldered to the D6.2 annular pad by filling the plated hole from the other face. Pad = GND.
Origin = nut axis. Drawn for the F side; the generator flips it to the rear.
Run:  python3 gen_fp_smt_nut.py
"""
import os, pathlib, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_poly import tube, write

NAME = "SMT_Nut_M3_D5.5_L11_Boss4.0"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "FV1_Adv.pretty", NAME + ".kicad_mod")
STEP = pathlib.Path(HERE).parent / "3d" / "SMT_Nut_M3_D5.5_L11.step"
D_BODY, L_BODY, D_BOSS, L_BOSS, DRILL, PAD = 5.5, 11.0, 4.0, 1.5, 4.1, 6.2   # hole = B + 0.1 (seller table)
_n = 0


def uid():
    global _n
    _n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1adv-smt-nut-fp-%d" % _n))


def circ(r, layer, w):
    return ('\t(fp_circle (center 0 0) (end %s 0) (stroke (width %s) (type solid)) (fill no) (layer "%s") (uuid "%s"))'
            % (r, w, layer, uid()))


def prop(kind, val, y, layer, hide=False):
    return ('\t(property "%s" "%s" (at 0 %s 0) (layer "%s")%s (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))'
            % (kind, val, y, layer, " (hide yes)" if hide else "", uid()))


doc = ['(footprint "%s"' % NAME, '\t(version 20241229)', '\t(generator "fv1adv")', '\t(layer "F.Cu")',
       '\t(descr "SMT solder nut M3, D5.5 x 11, boss D4 x 1.5 in a plated D4.1 hole (Taobao 655855111684)")',
       '\t(tags "standoff nut M3 SMT")',
       prop("Reference", "REF**", -4.2, "F.SilkS"), prop("Value", NAME, 4.2, "F.Fab"),
       prop("Footprint", "", 0, "F.Fab", True), prop("Datasheet", "", 0, "F.Fab", True), prop("Description", "", 0, "F.Fab", True),
       '\t(attr through_hole exclude_from_pos_files exclude_from_bom)',
       circ(D_BODY / 2, "F.Fab", 0.1), circ(1.25, "F.Fab", 0.1), circ(PAD / 2 + 0.15, "F.SilkS", 0.12),
       circ(PAD / 2 + 0.25, "F.CrtYd", 0.05),
       '\t(pad "1" thru_hole circle (at 0 0) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask") (uuid "%s"))'
       % (PAD, PAD, DRILL, uid()),
       ')']
open(OUT, "w").write("\n".join(doc) + "\n")
print("wrote", os.path.abspath(OUT))

BRASS = (0.80, 0.70, 0.40)
S = [("body", BRASS, p) for p in tube(0, 0, 1.25, D_BODY / 2, 0, L_BODY, 24)]
S += [("boss", BRASS, p) for p in tube(0, 0, 1.25, D_BOSS / 2, -L_BOSS, 0, 24)]
write(STEP, "SMT nut M3 D5.5 L11", "SMT solder nut M3, D5.5 x 11, boss D4 x 1.5", S)
print("wrote", STEP)
