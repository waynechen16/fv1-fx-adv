#!/usr/bin/env python3
"""BOM + CPL (JLCPCB column format) from a routed board. DNP and exclude-from-BOM parts are left out.
Run with KiCad's python:  export_fab.py <board.kicad_pcb> <out_dir>
CPL lists SMD parts only (THT jacks/pots/headers are hand-soldered); BOM lists everything that is fitted.
Rotations are KiCad's: check them in JLCPCB's placement preview before ordering."""
import sys, os, csv, re, collections, pcbnew
# (Value, Footprint) -> LCSC part, from lcsc_map.csv next to this script (picked from the JLCPCB catalogue:
# Basic / Preferred first, then the most stock)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lcsc_map.csv"), newline="") as _f:
    LCSC = {(r["Value"], r["Footprint"]): r["LCSC"] for r in csv.DictReader(_f)}
brd, out = sys.argv[1], sys.argv[2]
name = os.path.splitext(os.path.basename(brd))[0]
b = pcbnew.LoadBoard(brd)
groups = collections.OrderedDict(); cpl = []
def key(r):
    m = re.match(r"([A-Za-z]+)(\d+)", r); return (m.group(1), int(m.group(2))) if m else (r, 0)
for fp in sorted(b.GetFootprints(), key=lambda f: key(f.GetReference())):
    ref = fp.GetReference()
    if fp.IsDNP() or fp.IsExcludedFromBOM() or ref.startswith(("H", "#")):
        continue
    fpn = fp.GetFPID().GetLibItemName().wx_str()
    smd = bool(fp.GetAttributes() & pcbnew.FP_SMD)
    k = (fp.GetValue(), fpn)
    g = groups.setdefault(k, {"refs": [], "smd": smd})
    g["refs"].append(ref)
    if smd:
        p = fp.GetPosition()
        cpl.append([ref, "%.3fmm" % pcbnew.ToMM(p.x), "%.3fmm" % -pcbnew.ToMM(p.y),
                    "Top" if fp.GetLayer() == pcbnew.F_Cu else "Bottom", "%g" % (fp.GetOrientationDegrees() % 360)])
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, name + "_BOM.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "Qty", "Type", "LCSC Part #"])
    missing = []
    # one line per LCSC part: JLCPCB drops lines that repeat a part number (e.g. "1u" and "1u X7R 25V" -> C28323)
    rows = collections.OrderedDict()
    for (v, fpn), g in groups.items():
        c = LCSC.get((v, fpn), "")
        k = (c, fpn) if c else (v, fpn, "-")
        r = rows.setdefault(k, [v, [], fpn, 0, "SMD" if g["smd"] else "THT", c])
        if v not in r[0].split(" / "):
            r[0] += " / " + v
        r[1] += g["refs"]; r[3] += len(g["refs"])
        if g["smd"] and not c:
            missing.append(",".join(g["refs"]))
    for r in rows.values():
        w.writerow([r[0], ",".join(r[1]), r[2], r[3], r[4], r[5]])
with open(os.path.join(out, name + "_CPL.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]); w.writerows(cpl)
print("SMD without LCSC:", missing)
print(name, "BOM lines", len(groups), "parts", sum(len(g["refs"]) for g in groups.values()), "CPL", len(cpl),
      "top", sum(1 for c in cpl if c[3] == "Top"), "bottom", sum(1 for c in cpl if c[3] == "Bottom"))
