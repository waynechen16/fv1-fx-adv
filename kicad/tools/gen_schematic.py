#!/usr/bin/env python3
"""Generate the FV-1 FX Adv hierarchical KiCad schematic from a netlist description.

Connections are made with net labels placed exactly on pin endpoints (local labels for
nets used on one sheet, global labels for nets shared between sheets, power symbols for
supply rails). Re-run after editing the CIRCUIT section:  python3 gen_schematic.py
"""
import math, os, uuid
import kilib
from kilib import dumps, unq

OUTDIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# two boards -> two KiCad projects in the same folder (shared FV1_Adv libraries)
PROJECTS = {"front": "FV1_Front", "main": "FV1_Main"}
ROOTS = {b: str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1fxadv-root-" + b)) for b in PROJECTS}

POWER = {"GND": "power:GND", "+3V3": "power:+3V3", "+3.3VA": "power:+3.3VA",
         "+5V": "power:+5V", "+12V": "power:+12V", "-12V": "power:-12V",
         "VBUS": "power:VBUS", "+1V1": "power:+1V1"}

FP = {
    "R": "Resistor_SMD:R_0603_1608Metric",
    "C": "Capacitor_SMD:C_0603_1608Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "CP": "Capacitor_SMD:CP_Elec_5x5.4",
    "SS14": "Diode_SMD:D_SOD-323",  # D1-D4: 1N5819WS
    "SOT23": "Package_TO_SOT_SMD:SOT-23",
    "JACK": "Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles",
    "POT": "FV1_Adv:RV09_Single_Vertical_ShortTab",   # RV09 (RK09L outline, short tab pads)
    "POT2": "Potentiometer_THT:Potentiometer_Alps_RK09L_Double_Vertical",   # RV09 dual (RK09L-compatible)
    "TRIM": "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical",
    "LED": "LED_THT:LED_D3.0mm",
}
# front board is hand-soldered (no SMT order): 0805 passives
FP_FRONT = {"R": "Resistor_SMD:R_0805_2012Metric", "C": "Capacitor_SMD:C_0805_2012Metric"}

_uid = 0


def U(tag=None):
    global _uid
    _uid += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1fxadv-%d-%s" % (_uid, tag)))


def q(s):
    return '"%s"' % s.replace('"', '\\"')


def f(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


# ----------------------------------------------------------------------------- model
class Part:
    def __init__(self, ref, libid, value, fp, nets, unit=1, dnp=False, note=None):
        self.ref, self.libid, self.value, self.fp = ref, libid, value, fp
        self.nets, self.unit, self.dnp, self.note = nets, unit, dnp, note
        self.at = (0, 0)


class Sheet:
    def __init__(self, fname, title, board):
        self.fname, self.title, self.board, self.paper = fname, title, board, "A3"
        self.groups = []  # (title, [parts])
        self.uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1fxadv-sheet-" + fname))
        self.file_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "fv1fxadv-file-" + fname))
        self.notes = []

    def group(self, title):
        self.groups.append((title, []))

    def add(self, p):
        self.groups[-1][1].append(p)
        return p


_counters = {}


def ref(prefix):
    _counters[prefix] = _counters.get(prefix, 0) + 1
    return "%s%d" % (prefix, _counters[prefix])


_late = {}


def late_ref(prefix):
    """Refs for parts added after the layout freeze (review fixes): numbered from 101 so no existing ref shifts."""
    _late[prefix] = _late.get(prefix, 100) + 1
    return "%s%d" % (prefix, _late[prefix])


SHEETS = []
cur = None


def sheet(fname, title, board):
    global cur
    cur = Sheet(fname, title, board)
    SHEETS.append(cur)


def group(t):
    cur.group(t)


def note(t):
    cur.notes.append(t)


def P(prefix_or_ref, libid, value, fp, nets, unit=1, dnp=False, fixed_ref=False, late=False):
    r = prefix_or_ref if fixed_ref else late_ref(prefix_or_ref) if late else ref(prefix_or_ref)
    return cur.add(Part(r, libid, value, fp, nets, unit, dnp))


def R(a, b, val, dnp=False, late=False):
    return P("R", "Device:R", val, (FP_FRONT if cur.board == "front" else FP)["R"], {"1": a, "2": b}, dnp=dnp, late=late)


def C(a, b, val, fp="C", dnp=False, late=False):
    fpn = FP_FRONT["C"] if (cur.board == "front" and fp == "C") else FP[fp]
    return P("C", "Device:C", val, fpn, {"1": a, "2": b}, dnp=dnp, late=late)


def CP(pos, neg, val):
    return P("C", "Device:C_Polarized", val, FP["CP"], {"1": pos, "2": neg})


def FLAG(net):
    return P("#FLG", "power:PWR_FLAG", "PWR_FLAG", "", {"1": net})


def CLAMP(node, rail, late=False, val="BAT54S"):
    return P("D", "Diode:BAT54S", val, FP["SOT23"], {"1": "GND", "2": rail, "3": node}, late=late)


def JACK(t, tn, val):
    return P("J", "Connector_Audio:AudioJack2_SwitchT", val, FP["JACK"], {"T": t, "TN": tn, "S": "GND"})


# ============================================================================ CIRCUIT
# ---------------------------------------------------------------- 1. power
sheet("power.kicad_sch", "Power: Eurorack +/-12V, 5V, FV-1 3.3VA LDO, USB VBUS OR-ing", "main")
group("Eurorack 10-pin header + reverse-polarity protection")
P("J", "Connector_Generic:Conn_02x05_Odd_Even", "Eurorack 2x5 (pin1 = -12V, red stripe)",
  "Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical",
  {"1": "-12V_RAW", "2": "-12V_RAW", "3": "GND", "4": "GND", "5": "GND", "6": "GND",
   "7": "GND", "8": "GND", "9": "+12V_RAW", "10": "+12V_RAW"})
P("D", "Diode:SS14", "1N5819WS", FP["SS14"], {"1": "+12V", "2": "+12V_RAW"})
P("D", "Diode:SS14", "1N5819WS", FP["SS14"], {"1": "-12V_RAW", "2": "-12V"})
CP("+12V", "GND", "22u/25V")
CP("GND", "-12V", "22u/25V")
C("+12V", "GND", "100n")
C("GND", "-12V", "100n")
FLAG("+12V"); FLAG("-12V"); FLAG("GND")
group("+12V -> +5V pre-regulator (keeps the 3.3V LDOs cool)")
P("U", "Regulator_Linear:L7805", "L78M05 (DPAK)", "Package_TO_SOT_SMD:TO-252-2",
  {"1": "+12V", "2": "GND", "3": "+5V_RACK"})
C("+12V", "GND", "330n")
C("+5V_RACK", "GND", "100n")
CP("+5V_RACK", "GND", "10u/16V")
group("Diode-OR: rack 5V or USB VBUS -> +5V  (no back-feed either way)")
P("D", "Diode:SS14", "1N5819WS", FP["SS14"], {"1": "+5V", "2": "+5V_RACK"})
P("D", "Diode:SS14", "1N5819WS", FP["SS14"], {"1": "+5V", "2": "VBUS"})
C("+5V", "GND", "10u", "C0805")
FLAG("+5V")
group("+3.3VA = FV-1 only (quiet LDO). Digital +3V3 comes from the RP2350B-MINI-A on-module LDO (mcu sheet)")
P("U", "Regulator_Linear:AP2112K-3.3", "ADP150AUJZ-3.3 (FV-1)", "Package_TO_SOT_SMD:SOT-23-5",  # AP2112K pinout
  {"1": "+5V", "2": "GND", "3": "+5V", "4": None, "5": "+3.3VA"})
C("+5V", "GND", "1u")
C("+3.3VA", "GND", "10u", "C0805")


# ---------------------------------------------------------------- 2. FV-1
sheet("fv1.kicad_sch", "FV-1 DSP core (program select + EEPROM bus driven by RP2350)", "main")
group("Spin FV-1")
P("U", "FV1_Adv:FV-1", "FV-1 (SPN1001)", "Package_SO:SOIC-28W_7.5x17.9mm_P1.27mm",
  {"1": "FV_LIN", "2": "FV_RIN", "3": "FV_MID", "5": "FV_CLIP_P", "10": "FV_X1", "9": "FV_X2",
   "13": "FV_T0_P", "12": "GND", "14": "FV_SCL_D", "15": "FV_SDA_D",
   "28": "FV_LOUT", "27": "FV_ROUT", "26": "FV_REFP", "25": "GND",
   "20": "FV_POT0", "21": "FV_POT1", "22": "FV_POT2",
   "16": "FV_S0_P", "17": "FV_S1_P", "18": "FV_S2_P",
   "6": "+3.3VA", "8": "+3.3VA", "23": "+3.3VA",
   "4": "GND", "7": "GND", "11": "GND", "19": "GND", "24": "GND"})
group("Supply decoupling (place at pins 6 / 8 / 23)")
C("+3.3VA", "GND", "100n"); C("+3.3VA", "GND", "100n"); C("+3.3VA", "GND", "100n")
C("+3.3VA", "GND", "10u", "C0805")
group("References: REFP (RC from AVDD), MID")
R("+3.3VA", "FV_REFP", "100")
C("FV_REFP", "GND", "1u")
C("FV_REFP", "GND", "100n")
C("FV_MID", "GND", "10u", "C0805")
C("FV_MID", "GND", "100n")
group("32.768 kHz crystal (short traces, X2 load cap per datasheet)")
P("Y", "Device:Crystal", "32.768kHz FC-135 (CL 12.5pF)", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
  {"1": "FV_X1", "2": "FV_X2"})
C("FV_X2", "GND", "15p C0G")
group("Defaults while RP2350 is in reset: T0=0 (internal ROM), program 0; CLIP pull-up")
R("FV_T0_P", "GND", "100k"); R("FV_S0_P", "GND", "100k"); R("FV_S1_P", "GND", "100k"); R("FV_S2_P", "GND", "100k")
R("FV_CLIP_P", "+3.3VA", "100k")
group("1k series R on S0-S2 / T0 / CLIP: limits current while +3V3 (RP2350) and +3.3VA (FV-1) power up at different times")
for n in ("FV_S0", "FV_S1", "FV_S2", "FV_T0", "FV_CLIP"):
    R(n, n + "_P", "1k", late=True)
group("Plan B: real 24LC32A (DNP for plan C). RP2350 drives A0 high (addr 0x51) to write it as master, then A0 low + reload")
P("U", "Memory_EEPROM:24LC32", "24LC32A (DNP)", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
  {"1": "EEP_A0", "2": "GND", "3": "GND", "4": "GND", "5": "FV_SDA", "6": "FV_SCL", "7": "GND", "8": "+3.3VA"},
  dnp=True)
C("+3.3VA", "GND", "100n", dnp=True)
group("EEPROM I2C pull-ups: always fitted (FV-1 SCL/SDA and the RP2350 PIO target need them in plan B and C)")
R("FV_SDA", "+3.3VA", "2.2k")
R("FV_SCL", "+3.3VA", "2.2k")
R("EEP_A0", "GND", "10k")
group("Bus isolation: TS5A23157 SPDT, COM = FV-1 pin, NC = shared bus, NO = open. IN = EEP_A0:"
      " A0 low -> FV-1 on the bus (normal, plan C); A0 high -> FV-1 cut off while the RP2350 is master (plan B write, boot probe)")
u_sw = late_ref("U")
P(u_sw, "Analog_Switch:TS5A23157DGS", "TS5A23157DGSR", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
  {"1": "EEP_A0", "10": "FV_SCL_D", "9": "FV_SCL", "2": None}, unit=1, fixed_ref=True)
P(u_sw, "Analog_Switch:TS5A23157DGS", "TS5A23157DGSR", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
  {"5": "EEP_A0", "6": "FV_SDA_D", "7": "FV_SDA", "4": None}, unit=2, fixed_ref=True)
P(u_sw, "Analog_Switch:TS5A23157DGS", "TS5A23157DGSR", "Package_SO:TSSOP-10_3x3mm_P0.5mm",
  {"3": "GND", "8": "+3.3VA"}, unit=3, fixed_ref=True)
P("C110", "Device:C", "100n", FP["C"], {"1": "+3.3VA", "2": "GND"}, fixed_ref=True)   # fixed ref: a late C here would renumber the front board C101-C103

# ---------------------------------------------------------------- 3. audio
sheet("audio.kicad_sch", "Stereo audio (+/-12V): input scaling, FV-1 interface, DRY/WET buffer, output gain", "main")
u_a = ref("U")
u_b = ref("U")
for ch, ua, ub, uo, pins_in, pins_buf, pins_out in (
        ("L", 1, 2, 1, ("3", "2", "1"), ("5", "6", "7"), ("3", "2", "1")),
        ("R", 3, 4, 2, ("10", "9", "8"), ("12", "13", "14"), ("5", "6", "7"))):
    group("Channel %s: inverting input amp, gain 0.22..1.22 (trim: modular 10Vpp <-> line)" % ch)
    P(u_a, "Amplifier_Operational:TL074", "TL074CDR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
      {pins_in[0]: "GND", pins_in[1]: "INAMP_%s_N" % ch, pins_in[2]: "INAMP_%s" % ch}, unit=ua, fixed_ref=True)
    R("IN_%s" % ch, "INAMP_%s_N" % ch, "100k")
    R("INAMP_%s_N" % ch, "INAMP_%s_T" % ch, "22k")
    P("RV", "Device:R_Potentiometer_Trim", "100k trim (IN %s GAIN)" % ch, FP["TRIM"],
      {"1": "INAMP_%s_T" % ch, "2": "INAMP_%s" % ch, "3": "INAMP_%s" % ch})
    C("INAMP_%s_N" % ch, "INAMP_%s" % ch, "33p C0G")
    group("Channel %s: FV-1 input network (datasheet: AC couple, 1k + 1nF C0G at pin)" % ch)
    C("INAMP_%s" % ch, "FVIN_%s_AC" % ch, "2.2u X7R 25V", "C1206")
    R("FVIN_%s_AC" % ch, "FV_%sIN" % ch, "1k")
    C("FV_%sIN" % ch, "GND", "1n C0G")
    CLAMP("FV_%sIN" % ch, "+3.3VA", late=True, val="BAT54SLT1G")   # input gain set too high: keep the FV-1 pin inside its rails
    group("Channel %s: FV-1 output coupling (load: 47k || 50k DRY/WET = 24k >= 10k)" % ch)
    C("FV_%sOUT" % ch, "WET_%s" % ch, "4.7u X7R 25V", "C1206")
    R("WET_%s" % ch, "GND", "47k")
    group("Channel %s: DRY/WET buffer + output gain x3.3 (3Vpp -> 10Vpp), LPF ~22 kHz" % ch)
    P(u_a, "Amplifier_Operational:TL074", "TL074CDR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
      {pins_buf[0]: "MIX_%s" % ch, pins_buf[1]: "BUF_%s" % ch, pins_buf[2]: "BUF_%s" % ch}, unit=ub, fixed_ref=True)
    P(u_b, "Amplifier_Operational:TL072", "TL072IDR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
      {pins_out[0]: "GND", pins_out[1]: "OUTAMP_%s_N" % ch, pins_out[2]: "OUTAMP_%s" % ch}, unit=uo, fixed_ref=True)
    R("BUF_%s" % ch, "OUTAMP_%s_N" % ch, "10k")
    R("OUTAMP_%s_N" % ch, "OUTAMP_%s" % ch, "33k")
    C("OUTAMP_%s_N" % ch, "OUTAMP_%s" % ch, "220p C0G")
    R("OUTAMP_%s" % ch, "OUT_%s" % ch, "1k")
group("Op-amp supplies")
P(u_a, "Amplifier_Operational:TL074", "TL074CDR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
  {"4": "+12V", "11": "-12V"}, unit=5, fixed_ref=True)
P(u_b, "Amplifier_Operational:TL072", "TL072IDR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
  {"8": "+12V", "4": "-12V"}, unit=3, fixed_ref=True)
C("+12V", "GND", "100n"); C("GND", "-12V", "100n"); C("+12V", "GND", "100n"); C("GND", "-12V", "100n")

# ---------------------------------------------------------------- 3b. panel audio I/O (front board)
sheet("panel_io.kicad_sch", "Panel audio I/O: IN/OUT jacks, input pull-downs, DRY/WET dual pot", "front")
group("Input jacks (R normalled to L)")
JACK("IN_L", "GND", "IN L")
JACK("IN_R", "IN_L", "IN R")
R("IN_L", "GND", "100k (DNP)", dnp=True); R("IN_R", "GND", "100k (DNP)", dnp=True)   # jack switches already ground / normal: keep 100k input impedance
group("Output jacks (1k series R on main board)")
JACK("OUT_L", None, "OUT L")
JACK("OUT_R", None, "OUT R")
group("DRY/WET crossfade (dual-gang, linear)")
P("RV", "Device:R_Potentiometer_Dual", "B50k dual (DRY/WET)", FP["POT2"],
  {"1": "INAMP_L", "2": "MIX_L", "3": "WET_L", "4": "INAMP_R", "5": "MIX_R", "6": "WET_R"})

# ---------------------------------------------------------------- 4. controls
sheet("controls.kicad_sch", "Panel controls: POT+CV passive summing -> FV-1 POTx (clamped 0..3.3V), PROG CV, TRIG, UI", "front")
group("Pot reference: three 10k pots in parallel (3.33k) fed from +12V via 2.4k -> ~7.0V")
R("+12V", "POT_REF", "2.4k")
CP("POT_REF", "GND", "10u/16V")
for i in range(3):
    group("PARAM %d: pot (0..~3.5V) + CV%d (0..5V -> +2.5V) -> 100k/100k sum -> BAT54S clamp -> FV_POT%d" % (i + 1, i + 1, i))
    P("RV", "Device:R_Potentiometer", "B10k (POT%d)" % (i + 1), FP["POT"],
      {"1": "GND", "2": "PW%d" % i, "3": "POT_REF"})
    R("PW%d" % i, "FV_POT%d" % i, "100k")
    JACK("CV%d_IN" % (i + 1), "GND", "CV%d" % (i + 1))
    R("CV%d_IN" % (i + 1), "FV_POT%d" % i, "100k")
    C("FV_POT%d" % i, "GND", "10n")
    CLAMP("FV_POT%d" % i, "+3.3VA")
group("PROG CV (0..5V -> 0..3.3V) -> RP2350 ADC (GP43): selects program within bank")
JACK("PCV_IN", "GND", "PROG CV")
R("PCV_IN", "ADC_PCV", "51k")
R("ADC_PCV", "GND", "100k")
C("ADC_PCV", "GND", "10n")
CLAMP("ADC_PCV", "+3V3")
group("TRIG input (>~1.5V = high) -> NPN -> TRIG_N (active low)")
JACK("TRIG_IN", "GND", "TRIG")
R("TRIG_IN", "TRIG_B", "100k")
R("TRIG_B", "GND", "100k")
P("D", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {"1": "TRIG_B", "2": "GND"}, late=True)   # -12V in: base-emitter reverse clamp
P("Q", "Transistor_BJT:MMBT3904", "MMBT3904", FP["SOT23"], {"1": "TRIG_B", "2": "GND", "3": "TRIG_N"})
R("TRIG_N", "+3V3", "10k")
group("Encoder (program select / menu) + BANK button")
P("SW", "Device:RotaryEncoder_Switch", "EC11E w/ switch (SELECT)",
  "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm_CircularMountingHoles",
  {"A": "ENC_A", "B": "ENC_B", "C": "GND", "S1": "ENC_SW", "S2": "GND"})
for n in ("ENC_A", "ENC_B", "ENC_SW", "BTN_BANK"):
    R(n, "+3V3", "10k")
    C(n, "GND", "10n")
P("SW", "Switch:SW_Push", "BANK (panel tact, e.g. TL1105)", "Button_Switch_THT:SW_PUSH_6mm",
  {"1": "BTN_BANK", "2": "GND"})
group("LEDs (driven by RP2350): CLIP and TRIG/activity")
R("LED_CLIP", "LED_CLIP_A", "1k")
P("D", "Device:LED", "LED red (CLIP)", FP["LED"], {"1": "GND", "2": "LED_CLIP_A"})
R("LED_TRIG", "LED_TRIG_A", "1k")
P("D", "Device:LED", "LED (TRIG)", FP["LED"], {"1": "GND", "2": "LED_TRIG_A"})
group("Colour display, SPI 8-pin (GND VCC SCL SDA RES DC CS BLK): ST7735/ST7789 IPS or SSD1331/SSD1351 OLED")
P("J", "Connector_Generic:Conn_01x08", "2.0in ST7789 module 36x63.2 (8-pin)", "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical",
  {"1": "GND", "2": "+3V3", "3": "LCD_SCK", "4": "LCD_MOSI", "5": "LCD_RST", "6": "LCD_DC", "7": "LCD_CS", "8": "LCD_BL"})
R("LCD_CS", "+3V3", "100k"); R("LCD_RST", "+3V3", "100k")
C("+3V3", "GND", "10u", "C0805", late=True); C("+3V3", "GND", "100n", late=True)   # display supply, at J11
group("Backlight high-side switch: GP28 low = on (PWM). Safe for BLK = LED anode or BLK = transistor input")
P("Q", "Transistor_FET:AO3401A", "AO3401A", FP["SOT23"], {"1": "LCD_BL_N", "2": "+3V3", "3": "LCD_BL"})
R("LCD_BL_N", "+3V3", "10k")
R("LCD_BL", "GND", "1k")   # holds BLK below a module NPN Vbe even against an on-module 10k pull-up

# ---------------------------------------------------------------- 5. MCU / USB
sheet("mcu.kicad_sch", "RP2350B-MINI-A module (no PSRAM, 16MB flash) + panel USB-C", "front")
group("RP2350B-MINI-A (castellated, rear of control board)")
note("On-module: ME6211 3V3 LDO fed from VBUS pin, 27R USB series R, 12 MHz, 16 MB flash, BOOT/RST buttons.")
note("Unused: GP19 (PSRAM CS on PSRAM variant), GP20 (on-module WS2812), GP24 (on-module VBUS divider).")
note("Do not plug the module's own USB-C while rack-powered: rack 5V would reach the host. Use the panel USB-C.")
note("BOOTSEL: on-module button or firmware reset_usb_boot(). Footprint: FV1_Adv:RP2350B-MINI-A_Castellated (from vendor STEP).")
gpio = {0: "UART_TX", 1: "UART_RX", 2: "FV_SDA_M", 3: "FV_SCL_M",
        6: "FV_S0", 7: "FV_S1", 8: "FV_S2", 9: "FV_T0", 10: "ENC_A", 11: "ENC_B", 12: "ENC_SW",
        13: "BTN_BANK", 14: "TRIG_N", 15: "FV_CLIP", 16: "LED_CLIP", 17: "LED_TRIG",
        18: "LCD_DC", 21: "LCD_CS", 22: "LCD_SCK_M", 23: "LCD_MOSI_M", 25: "LCD_RST", 28: "LCD_BL_N",
        27: "VBUS_DET", 29: "EEP_A0_M",
        40: "ADC_POT0", 41: "ADC_POT1", 42: "ADC_POT2", 43: "ADC_PCV",
        44: "ADC_INL", 45: "ADC_INR", 46: "ADC_OUTL", 47: "ADC_OUTR"}
# GP19 = PSRAM CS on PSRAM variant, GP20 = on-module WS2812, GP24 = on-module VBUS divider: left unused
mod = {}
for num, lst in kilib.pins("FV1_Adv:RP2350B-MINI-A").items():
    nm = lst[0][4]
    if nm.startswith("GP"):
        mod[num] = gpio.get(int(nm[2:]))
    else:
        mod[num] = {"VBUS": "+5V", "GND": "GND", "3V3": "+3V3", "3V3_EN": None, "RUN": "RUN",
                    "USB_D+": "USB_DP", "USB_D-": "USB_DM"}[nm]
P("U", "FV1_Adv:RP2350B-MINI-A", "RP2350B-MINI-A (no PSRAM)", "FV1_Adv:RP2350B-MINI-A_Castellated", mod)
C("+5V", "GND", "10u", "C0805"); C("+3V3", "GND", "10u", "C0805"); C("+3V3", "GND", "100n")
group("FV_POT0..2 -> GP40-42 via 4.7k: the BAT54S clamp to +3.3VA can reach ~3.6V; RP2350 ADC pins are not 5V tolerant")
for i in range(3):
    R("FV_POT%d" % i, "ADC_POT%d" % i, "4.7k", late=True)
group("SPI to the display: 33R series at the module pins (source termination; the 60-70 mm runs have no solid return plane)")
R("LCD_SCK_M", "LCD_SCK", "33", late=True); R("LCD_MOSI_M", "LCD_MOSI", "33", late=True)
group("FV-1 bus guard: 220R in SDA/SCL (FV-1 SCK drive type undocumented; caps a fight at ~15 mA, low level stays <0.55 V), 1k in EEPROM A0")
R("FV_SDA_M", "FV_SDA", "220", late=True); R("FV_SCL_M", "FV_SCL", "220", late=True)
R("EEP_A0_M", "EEP_A0", "1k", late=True)
group("RESET + UART debug header")
R("RUN", "+3V3", "10k")
C("RUN", "GND", "100n")
P("SW", "Switch:SW_Push", "RESET (rear tact)", "Button_Switch_SMD:SW_SPST_TL3342", {"1": "RUN", "2": "GND"})
P("J", "Connector_Generic:Conn_01x04", "UART",
  "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
  {"1": "+3V3", "2": "GND", "3": "UART_TX", "4": "UART_RX"})
group("Panel USB-C -> module PAD1/PAD2 (27R on module)")
P("J", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C vertical (panel)",
  "FV1_Adv:USB_C_Receptacle_16P_SMD_H13.1_Vertical",
  {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A1": "GND", "A12": "GND", "B1": "GND",
   "B12": "GND", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM",
   "B7": "USB_DM", "A8": None, "B8": None, "SH": "GND"})   # 13.1H: shell legs sit on the GND contact pads
R("CC1", "GND", "5.1k"); R("CC2", "GND", "5.1k")
C("VBUS", "GND", "1u", late=True)   # local VBUS decoupling at J13
R("USB_SHLD", "GND", "1M", dnp=True); C("USB_SHLD", "GND", "4.7n", dnp=True)   # shell = GND now: RC unused, kept DNP so the refs stay
P("U", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
  {"1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "5": "VBUS", "2": "GND"})
R("VBUS", "VBUS_DET", "4.7k"); R("VBUS_DET", "GND", "6.8k")  # 5V -> 2.96V; <=8.2k pull-down (RP2350-E9), swamps SS14 leakage
FLAG("VBUS")
group("Audio taps for VU meter + scope/FFT, centred on 1.65V, 1n -> fc ~16 kHz. IN: INAMP +/-3.3V (20k/20k, gain 0.5). OUT: +/-6.5V (39k + 27k/27k, gain 0.25)")
note("Audio taps: IN taps read INAMP_L/R (op-amp output, inverted, after input trim = what the FV-1 sees), so the jack")
note("  inputs see no DC and no extra load. OUT taps are AC coupled (1u). Bias from a 100R/10u filtered 3V3 (ADC_BIAS).")
R("+3V3", "ADC_BIAS", "100")
C("ADC_BIAS", "GND", "10u", "C0805")
note("Audio taps: 4 ADC channels round-robin (500 ksps total, ~62 kHz/ch with the 4 POT/PCV channels). VU peak/RMS,")
note("  scope and FFT are all computed in firmware from these samples. Firmware removes the DC offset (high-pass).")
for src, adc in (("INAMP_L", "ADC_INL"), ("INAMP_R", "ADC_INR"), ("OUT_L", "ADC_OUTL"), ("OUT_R", "ADC_OUTR")):
    if src.startswith("OUT"):
        C(src, adc + "_AC", "1u X7R 25V")
        src = adc + "_AC"
    if src.startswith("INAMP"):   # DC coupled: the 20k series R is the pull-down -> 1.65V, gain 0.5
        R(src, adc, "20k"); R("ADC_BIAS", adc, "20k"); R(adc, "GND", "39k (DNP)", dnp=True)
    else:                          # AC coupled: bias set by 27k/27k alone -> 1.65V, gain 0.25
        R(src, adc, "39k"); R("ADC_BIAS", adc, "27k"); R(adc, "GND", "27k")
    C(adc, "GND", "1n")
    CLAMP(adc, "+3V3")


# ---------------------------------------------------------------- 6. board-to-board connectors
# Nets used on both boards must go through the B2B headers. Front board: stock sockets on its rear
# (B) side; main board: stock pin headers on its F side, rotated 180 deg. KiCad's socket footprints are
# already x-mirrored vs. headers, so pin N lands on pin N (checked in gen_pcb_main.py). Same pin numbers.
def board_nets(b):
    out = set()
    for s_ in SHEETS:
        if s_.board == b:
            for _, ps in s_.groups:
                for p in ps:
                    out |= {n for n in p.nets.values() if n}
    return out


B2B_ANALOG = ["GND", "GND", "IN_L", "IN_R", "INAMP_L", "INAMP_R", "WET_L", "WET_R",
              "MIX_L", "MIX_R", "OUT_L", "OUT_R", "FV_POT0", "FV_POT1", "FV_POT2", "GND"]
B2B_DIGITAL = ["+12V", "GND", "+5V", "GND", "VBUS", "+3.3VA", "FV_S0", "FV_S1",
               "FV_S2", "FV_T0", "FV_SDA", "FV_SCL", "FV_CLIP", "EEP_A0"]
CROSS = (board_nets("front") & board_nets("main")) - {"GND"}
_listed = set(B2B_ANALOG + B2B_DIGITAL) - {"GND"}
assert CROSS == _listed, ("B2B mismatch", sorted(CROSS - _listed), sorted(_listed - CROSS))
for b, kind in (("front", "PinSocket"), ("main", "PinHeader")):
    sheet("b2b_%s.kicad_sch" % b, "Board-to-board connectors (%s board: %s)" % (b, kind.lower()), b)
    group("B2B analog 2x8: audio + FV-1 POT lines, GND-shielded")
    P("J", "Connector_Generic:Conn_02x08_Odd_Even", "B2B ANALOG",
      "Connector_%s_2.54mm:%s_2x08_P2.54mm_Vertical" % (kind, kind),
      {str(i + 1): n for i, n in enumerate(B2B_ANALOG)})
    group("B2B digital + power 2x7")
    P("J", "Connector_Generic:Conn_02x07_Odd_Even", "B2B DIGITAL/PWR",
      "Connector_%s_2.54mm:%s_2x07_P2.54mm_Vertical" % (kind, kind),
      {str(i + 1): n for i, n in enumerate(B2B_DIGITAL)})
    if b == "front":
        group("Supplies arriving from the main board")
        for n in ("+12V", "+5V", "+3.3VA", "GND"):
            FLAG(n)
    else:
        group("Supply arriving from the front board (panel USB VBUS)")
        FLAG("VBUS")


# ============================================================================ WRITER
def xform(px, py, rot):
    r = math.radians(rot)
    return px * math.cos(r) - py * math.sin(r), px * math.sin(r) + py * math.cos(r)


def snap(v, g=1.27):
    return round(v / g) * g


def pin_points(p):
    """[(pin_number, sx_rel, sy_rel, away_angle)] in schematic coords (y down) relative to origin."""
    out = []
    for num, lst in kilib.pins(p.libid).items():
        for (u, px, py, a, nm) in lst:
            if u not in (0, p.unit):
                continue
            qx, qy = xform(px, py, 0)
            out.append((num, qx, -qy, (a + 180) % 360))
    return out


def net_sheets(board):
    m = {}
    for s in [x for x in SHEETS if x.board == board]:
        for _, parts in s.groups:
            for p in parts:
                for n in p.nets.values():
                    if n:
                        m.setdefault(n, set()).add(s.fname)
    return m


def label_len(n):
    return len(n) * 1.05 + 4


PAPERS = [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594)]


def part_box(p):
    pts = pin_points(p)
    minx = min([-2.54] + [px - (label_len(p.nets.get(n) or "") if a == 180 else 0) for n, px, py, a in pts])
    maxx = max([2.54] + [px + (label_len(p.nets.get(n) or "") if a == 0 else 0) for n, px, py, a in pts])
    miny = min([-3.81] + [py - (label_len(p.nets.get(n) or "") if a == 90 else 0) for n, px, py, a in pts])
    maxy = max([3.81] + [py + (label_len(p.nets.get(n) or "") if a == 270 else 0) for n, px, py, a in pts])
    return minx, maxx, miny - 3, maxy + 5  # room for ref/value text


def pack_group(title, parts, BW):
    """Place parts of one group in rows inside a block of max width BW. Returns (w, h, placements)."""
    x = y = 0.0
    row_h = 0.0
    w = len(title) * 1.75 + 4
    pl = []
    for p in parts:
        minx, maxx, miny, maxy = part_box(p)
        pw, ph = maxx - minx + 5.08, maxy - miny + 2.54
        if x + pw > BW and x > 0:
            x, y, row_h = 0.0, y + row_h, 0.0
        pl.append((p, x - minx, 8.0 + y - miny))
        x += pw
        w = max(w, x)
        row_h = max(row_h, ph)
    return w, 8.0 + y + row_h, pl


def layout(s):
    for paper, W, H in PAPERS:
        blocks = [(t,) + pack_group(t, ps, 175 if paper == "A3" else 230) for t, ps in s.groups]
        # shelf packing of blocks
        x0, y0, xm, ym = 22.0, 22.0, W - 20.0, H - 40.0
        x, y, shelf_h, ok, placed = x0, y0, 0.0, True, []
        for t, bw, bh, pl in blocks:
            if x + bw > xm and x > x0:
                x, y, shelf_h = x0, y + shelf_h + 5.08, 0.0
            placed.append((t, x, y, pl))
            x += bw + 7.62
            shelf_h = max(shelf_h, bh)
        if y + shelf_h <= ym:
            break
    s.paper = paper
    s.texts = []
    for t, bx, by, pl in placed:
        s.texts.append((t, bx, by + 3.5))
        for p, px, py in pl:
            p.at = (snap(bx + px, 2.54), snap(by + py, 2.54))
    return y + shelf_h


def sym_instance(s, p, lib_used, pwr_counter):
    X, Y = p.at
    lib_used.add(p.libid)
    is_pwr = p.ref.startswith("#")
    props = [
        ["property", q("Reference"), q(p.ref), ["at", f(X + 2.54), f(Y - 6.35), "0"],
         ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]] + ([["hide", "yes"]] if is_pwr else [])],
        ["property", q("Value"), q(p.value), ["at", f(X + 2.54), f(Y + 6.35), "0"],
         ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]]],
        ["property", q("Footprint"), q(p.fp or ""), ["at", f(X), f(Y), "0"],
         ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]],
        ["property", q("Datasheet"), q(""), ["at", f(X), f(Y), "0"],
         ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]],
    ]
    pins = [["pin", q(n), ["uuid", U()]] for n in kilib.pins(p.libid)]
    return (["symbol", ["lib_id", q(p.libid)], ["at", f(X), f(Y), "0"], ["unit", str(p.unit)],
             ["exclude_from_sim", "no"], ["in_bom", "no" if is_pwr else "yes"], ["on_board", "no" if is_pwr else "yes"],
             ["dnp", "yes" if p.dnp else "no"], ["uuid", U()]] + props + pins +
            [["instances", ["project", q(PROJECTS[s.board]), ["path", q("/%s/%s" % (ROOTS[s.board], s.uuid)),
                                                       ["reference", q(p.ref)], ["unit", str(p.unit)]]]]])


def power_instance(s, net, x, y, away, counter, lib_used):
    libid = POWER[net]
    lib_used.add(libid)
    pa = kilib.pins(libid)["1"][0][3]
    rot = (away - pa) % 360
    counter[0] += 1
    r = "#PWR%03d" % counter[0]
    tx, ty = x + 3.81 * math.cos(math.radians(away)), y - 3.81 * math.sin(math.radians(away))
    return ["symbol", ["lib_id", q(libid)], ["at", f(x), f(y), str(int(rot))], ["unit", "1"],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["uuid", U()],
            ["property", q("Reference"), q(r), ["at", f(x), f(y), "0"], ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]],
            ["property", q("Value"), q(net), ["at", f(tx), f(ty), "0"], ["effects", ["font", ["size", "1.0", "1.0"]]]],
            ["property", q("Footprint"), q(""), ["at", f(x), f(y), "0"], ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]],
            ["property", q("Datasheet"), q(""), ["at", f(x), f(y), "0"], ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]],
            ["pin", q("1"), ["uuid", U()]],
            ["instances", ["project", q(PROJECTS[s.board]), ["path", q("/%s/%s" % (ROOTS[s.board], s.uuid)), ["reference", q(r)], ["unit", "1"]]]]]


def label(kind, net, x, y, away):
    just = "left" if away in (0, 90) else "right"
    e = [kind, q(net)]
    if kind == "global_label":
        e.append(["shape", "passive"])
    e += [["at", f(x), f(y), str(int(away))], ["fields_autoplaced", "yes"],
          ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just]], ["uuid", U()]]
    if kind == "global_label":
        e.append(["property", q("Intersheetrefs"), q("${INTERSHEET_REFS}"), ["at", f(x), f(y), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]])
    return e


def text(t, x, y, size=1.8, bold=True):
    return ["text", q(t), ["exclude_from_sim", "no"], ["at", f(x), f(y), "0"],
            ["effects", ["font", ["size", f(size), f(size)]] + ([["bold", "yes"]] if bold else []), ["justify", "left", "bottom"]],
            ["uuid", U()]]


def write_sheet(s, nsheets, page, counter):
    bottom = layout(s)
    items, lib_used = [], set()
    for t, x, y in s.texts:
        items.append(text(t, x, y))
    for i, n in enumerate(s.notes):
        items.append(text(n, 22.0, bottom + 10 + i * 4.5, 1.27, False))
    for _, parts in s.groups:
        for p in parts:
            items.append(sym_instance(s, p, lib_used, counter))
            X, Y = p.at
            for num, px, py, away in pin_points(p):
                x, y = X + px, Y + py
                if num not in p.nets:
                    continue
                net = p.nets[num]
                if net is None:
                    items.append(["no_connect", ["at", f(x), f(y)], ["uuid", U()]])
                elif p.libid == "power:PWR_FLAG":
                    if net in POWER:
                        items.append(power_instance(s, net, x, y, (away + 180) % 360, counter, lib_used))
                    else:
                        items.append(label("global_label" if len(nsheets[net]) > 1 else "label", net, x, y, (away + 180) % 360))
                elif net in POWER:
                    items.append(power_instance(s, net, x, y, away, counter, lib_used))
                else:
                    kind = "global_label" if len(nsheets[net]) > 1 else "label"
                    items.append(label(kind, net, x, y, away))
    libs = ["lib_symbols"] + [kilib.get_symbol(l) for l in sorted(lib_used)]
    doc = ["kicad_sch", ["version", "20250114"], ["generator", q("eeschema")], ["generator_version", q("9.0")],
           ["uuid", s.file_uuid], ["paper", q(s.paper)],
           ["title_block", ["title", q(s.title)], ["company", q("FV-1 FX Adv (after Hagiwo FV-1 module)")],
            ["rev", q("0.1")]],
           libs] + items
    open(os.path.join(OUTDIR, s.fname), "w").write(dumps(doc) + "\n")


def write_root(board):
    PROJECT, ROOT_UUID = PROJECTS[board], ROOTS[board]
    items = []
    x, y = 30, 40
    for i, s in enumerate([x_ for x_ in SHEETS if x_.board == board]):
        sx, sy = x + (i % 3) * 110, y + (i // 3) * 50
        items.append(["sheet", ["at", f(sx), f(sy)], ["size", "90", "30"], ["exclude_from_sim", "no"], ["in_bom", "yes"],
                      ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                      ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]],
                      ["uuid", s.uuid],
                      ["property", q("Sheetname"), q(s.fname[:-10].upper()), ["at", f(sx), f(sy - 0.7), "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
                      ["property", q("Sheetfile"), q(s.fname), ["at", f(sx), f(sy + 30.6), "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]],
                      ["instances", ["project", q(PROJECT), ["path", q("/" + ROOT_UUID), ["page", q(str(i + 2))]]]]])
        items.append(text(s.title, sx + 2, sy + 15, 1.27, False))
    notes = [
        "%s board  (%s)" % (board.upper(), "panel parts, RP2350B-MINI-A, CV summing; sockets to main board" if board == "front"
                             else "Eurorack power, FV-1, op-amps; headers to front board"),
        "FV-1 FX Adv  -  derived from Hagiwo 'FV-1 DSP multi-effect' (note.com/solder_state, 2021)",
        "Changes vs. original: RP2350B-MINI-A module (RP2350B, 16MB flash) replaces Arduino Nano; it serves the FV-1 EEPROM bus as a PIO I2C target",
        "  (addr 0x50, ~250-380 kHz, no clock stretching) from a 16 MB QSPI library -> thousands of programs instead of 16; optional real 24LC32A (DNP) as fallback.",
        "Stereo I/O on +/-12V TL074/TL072 (original: mono, single-supply Vin/2 bias). POT+CV summed passively and clamped",
        "  straight into FV-1 POT0-2 (no PWM, no 5V overdrive); RP2350 ADC only monitors them for the SPI colour display.",
        "RP2350 ADC GP44-47 sample INAMP L/R and OUT L/R (AC coupled, passive bias) for the display's VU meters, scope and spectrum.",
        "Power: Eurorack 10-pin, reverse protected, +12V->L78M05->5V, diode-OR with USB VBUS, AP2112K-3.3 for FV-1; module LDO for digital 3V3.",
        "Panel USB-C: firmware (UF2) + program library (USB MSC). USB VBUS never back-feeds the rack.",
    ]
    for i, n in enumerate(notes):
        items.append(text(n, 30, 160 + i * 6, 1.6 if i == 0 else 1.27, i == 0))
    doc = ["kicad_sch", ["version", "20250114"], ["generator", q("eeschema")], ["generator_version", q("9.0")],
           ["uuid", ROOT_UUID], ["paper", q("A3")],
           ["title_block", ["title", q("FV-1 FX Adv - %s board" % board)], ["company", q("FV-1 FX Adv (after Hagiwo FV-1 module)")], ["rev", q("0.1")]],
           ["lib_symbols"]] + items + [["sheet_instances", ["path", q("/"), ["page", q("1")]]]]
    open(os.path.join(OUTDIR, PROJECT + ".kicad_sch"), "w").write(dumps(doc) + "\n")


def write_project(board):
    import json
    pro = json.load(open(os.path.join(os.path.dirname(__file__), "template.kicad_pro")))
    pro["meta"]["filename"] = PROJECTS[board] + ".kicad_pro"
    path = os.path.join(OUTDIR, PROJECTS[board] + ".kicad_pro")
    if not os.path.exists(path):
        json.dump(pro, open(path, "w"), indent=2)


if __name__ == "__main__":
    counter = [0]
    for b in PROJECTS:
        ns = net_sheets(b)
        bs = [s for s in SHEETS if s.board == b]
        for i, s in enumerate(bs):
            write_sheet(s, ns, i + 2, counter)
        write_root(b)
        write_project(b)
        nparts = sum(len(ps) for s in bs for _, ps in s.groups)
        print(PROJECTS[b], [s.fname + "(" + s.paper + ")" for s in bs], "placements:", nparts)
    print("B2B nets:", len(CROSS))
