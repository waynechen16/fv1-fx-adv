"""Write the net classes and DRC rules into FV1_Front.kicad_pro or FV1_Main.kicad_pro (pcbnew's Save can drop them).
Usage: python3 set_rules.py <project.kicad_pro> [front|main]"""
import json, copy, sys
f = sys.argv[1]; p = json.load(open(f))
ns = p['net_settings']; d = next(c for c in ns['classes'] if c['name'] == 'Default')
pw = copy.deepcopy(d); pw.update(name="Power", track_width=0.4, via_diameter=0.8, via_drill=0.4, priority=0)
ns['classes'] = [d, pw]
kind = sys.argv[2] if len(sys.argv) > 2 else ("main" if "Main" in f else "front")
PWR = {"front": ("+12V", "+5V", "VBUS", "+3V3", "+3.3VA", "GND", "/CONTROLS/POT_REF", "/MCU/ADC_BIAS"),
       "main": ("+12V", "-12V", "+5V", "VBUS", "+3.3VA", "GND", "/POWER/+5V_RACK", "/POWER/+12V_RAW", "/POWER/-12V_RAW")}[kind]
ns['netclass_patterns'] = [{"netclass": "Power", "pattern": n} for n in PWR]
rules = p.setdefault('board', {}).setdefault('design_settings', {}).setdefault('rules', {})
rules['min_resolved_spokes'] = 1
# front: Freerouting necks USB_DP / USB_SHLD down to 0.15 mm between the 0.5 mm-pitch USB-C pads (fab min 0.1)
rules['min_track_width'] = 0.15 if kind == 'front' else 0.2
json.dump(p, open(f, 'w'), indent=2)
print("rules written to", f)
