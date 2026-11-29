#!/usr/bin/env python3
"""Generate the SC035HGS bare-sensor board KiCad project (v0).

Sensor: SmartSens SC035HGS-MSMNN00 (32-ball WLCSP, footprint from
gen_footprint.py). Host: Waveshare ESP32-P4-POE-ETH (32088) via its
22-pin 0.5mm MIPI-CSI connector (Raspberry Pi 5 style pinout).

Circuit (see DESIGN.md for the full rationale):
  J1 22-pin FPC -> +3V3 in, MIPI 2-lane, I2C (3.3V side), IO0/IO1
  3x TLV702 LDO (DOVDD 1.8 / DVDD 1.5 / AVDD 2.8) with RC-delayed EN
    chain DOVDD -> DVDD -> AVDD (autonomous power sequence)
  XO 24MHz on board (EXTCLK present before rails), solder-jumper
    selectable with host clock on J1 pin18
  I2C level shift 2x BSS138 (3.3V host <-> 1.8V sensor)
  TRIG / LED STROBE / XSHUTDN via SN74LVC1T45 translators to a 5-pin
    aux header J2 (3.3V side); XSHUTDN source solder-jumper selectable
    between host control (U9) and an autonomous AVDD RC delay node
  6x VREF caps (1.0uF PROVISIONAL - datasheet gives no value, TBD)
  SID0/SID1 = GND (I2C addr 0x30), OTPPGM 4.7k pull-down

Board: 40x40mm, 4-layer. Sensor placed so its OPTICAL centre (footprint
offset -0.039,+0.173) sits at board centre (20,20). M12 holder holes
22mm pitch (provisional) centred on the optical centre.

Run with the KiCad-bundled python, like the P4 carrier script:
  KICAD_SHARE=<share> <kicad python3> build_design.py
"""
import json
import math
import os
import re
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "SC035HGS_sensor"
KICAD_SHARE = os.environ.get("KICAD_SHARE", "/usr/share/kicad")
SYM_DIR = os.path.join(KICAD_SHARE, "symbols")
FP_DIR = os.path.join(KICAD_SHARE, "footprints")


def U():
    return str(uuid.uuid4())


def fmt(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# ---------------------------------------------------------------- symbols
# All symbols are generated boxes: left pins (angle 0) / right pins (180).
# Pin pitch 2.54mm. Returns (block_text, {num: (x, y, angle)}).
def box_symbol(name, ref_prefix, left, right, half_w=7.62):
    out = []
    n = max(len(left), len(right))
    half_h = max(2.54, (n - 1) * 1.27 + 2.54)
    out.append('(symbol "%s" (pin_names (offset 0.254)) (in_bom yes) (on_board yes)' % name)
    out.append('  (property "Reference" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left)))'
               % (ref_prefix, fmt(-half_w), fmt(half_h + 1.27)))
    out.append('  (property "Value" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left)))'
               % (name, fmt(-half_w), fmt(-half_h - 1.27)))
    out.append('  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
    out.append('  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
    out.append('  (symbol "%s_0_1"' % name)
    out.append('    (rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) (fill (type background)))'
               % (fmt(-half_w), fmt(half_h), fmt(half_w), fmt(-half_h)))
    out.append('  )')
    out.append('  (symbol "%s_1_1"' % name)
    pins = {}
    for lst, side in ((left, -1), (right, +1)):
        for i, (num, pname) in enumerate(lst):
            y = ((len(lst) - 1) / 2.0 - i) * 2.54
            x = side * (half_w + 2.54)
            ang = 0 if side < 0 else 180
            pins[str(num)] = (x, y, ang)
            out.append('    (pin passive line (at %s %s %d) (length 2.54) (name "%s" (effects (font (size 1.0 1.0)))) (number "%s" (effects (font (size 1.0 1.0)))))'
                       % (fmt(x), fmt(y), ang, pname, num))
    out.append('  )')
    out.append(')')
    return "\n".join(out), pins


SENSOR_LEFT = [("A2", "OTPPGM"), ("B1", "LEDSTROBE"), ("B3", "TRIG"),
               ("B7", "XSHUTDN"), ("C2", "SDA"), ("D3", "SCL"),
               ("D1", "EXTCLK"), ("A6", "SID1"), ("C6", "SID0"),
               ("H1", "DOVDD"), ("A4", "AVDD"), ("E6", "AVDD"),
               ("C4", "DVDD"), ("E4", "DVDD"), ("F1", "DVDD")]
SENSOR_RIGHT = [("F3", "MD0P"), ("G2", "MD0N"), ("H5", "MD1P"),
                ("F5", "MD1N"), ("G4", "MCP"), ("H3", "MCN"),
                ("C8", "RSTM"), ("D7", "VREFGS"), ("E8", "VREF1"),
                ("F7", "VREFN1"), ("G8", "VREFH"), ("H7", "VREFN"),
                ("A8", "AGND"), ("B5", "AGND"), ("G6", "AGND"),
                ("D5", "DOGND"), ("E2", "DOGND")]

SYMS = {}
SYMS["SC035HGS"], P_SENSOR = box_symbol("SC035HGS", "U", SENSOR_LEFT, SENSOR_RIGHT, 8.89)
SYMS["LDO5"], P_LDO = box_symbol("LDO5", "U", [("1", "IN"), ("3", "EN")],
                                 [("5", "OUT"), ("4", "NC"), ("2", "GND")], 5.08)
SYMS["T45"], P_T45 = box_symbol("T45", "U", [("1", "VCCA"), ("2", "A"), ("3", "DIR")],
                                 [("6", "VCCB"), ("4", "B"), ("5", "GND")], 5.08)
SYMS["NMOS"], P_NMOS = box_symbol("NMOS", "Q", [("1", "G")],
                                   [("3", "D"), ("2", "S")], 5.08)
SYMS["XO4"], P_XO = box_symbol("XO4", "Y", [("1", "OE"), ("2", "GND")],
                               [("4", "VDD"), ("3", "OUT")], 5.08)
SYMS["CONN22"], P_CONN22 = box_symbol(
    "CONN22", "J",
    [(str(k), "P%d" % k) for k in range(1, 12)],
    [(str(k), "P%d" % k) for k in range(12, 23)], 6.35)
SYMS["HDR5"], P_HDR5 = box_symbol("HDR5", "J",
                                  [(str(k), "P%d" % k) for k in range(1, 6)], [], 5.08)
SYMS["RC2"], P_RC2 = box_symbol("RC2", "R", [("1", "1")], [("2", "2")], 2.54)
SYMS["SJ3"], P_SJ3 = box_symbol("SJ3", "SJ", [("1", "A"), ("2", "COM"), ("3", "B")], [], 5.08)
PINS_OF = {"SC035HGS": P_SENSOR, "LDO5": P_LDO, "T45": P_T45, "NMOS": P_NMOS,
           "XO4": P_XO, "CONN22": P_CONN22, "HDR5": P_HDR5, "RC2": P_RC2,
           "SJ3": P_SJ3}

# ---------------------------------------------------------------- parts
# ref: (symbol, value, footprint (lib, name) or ("custom", name))
SOT235 = ("Package_TO_SOT_SMD", "SOT-23-5")
SOT236 = ("Package_TO_SOT_SMD", "SOT-23-6")
SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
R0603 = ("Resistor_SMD", "R_0603_1608Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0402 = ("Capacitor_SMD", "C_0402_1005Metric")
C0201 = ("Capacitor_SMD", "C_0201_0603Metric")
R0402 = ("Resistor_SMD", "R_0402_1005Metric")

PARTS = {
    "U1": ("SC035HGS", "SC035HGS-MSMNN00", ("custom", "SC035HGS_WLCSP32")),
    "J1": ("CONN22", "CSI 22p F32Q (Pi5 style)", ("Connector_FFC-FPC", "Amphenol_F32Q-1A7x1-11022_1x22-1MP_P0.5mm_Horizontal")),
    "U2": ("LDO5", "TLV70228 AVDD", SOT235),
    "U3": ("LDO5", "TLV70218 DOVDD", SOT235),
    "U4": ("LDO5", "TLV70215 DVDD", SOT235),
    "Y1": ("XO4", "XO 24MHz 3225", ("Oscillator", "Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm")),
    "Q1": ("NMOS", "BSS138 SDA", SOT23),
    "Q2": ("NMOS", "BSS138 SCL", SOT23),
    "U7": ("T45", "LVC1T45 TRIG", SOT236),
    "U8": ("T45", "LVC1T45 STROBE", SOT236),
    "U9": ("T45", "LVC1T45 XSHUTDN", SOT236),
    "J2": ("HDR5", "AUX TRIG/STROBE", ("Connector_PinHeader_2.54mm", "PinHeader_1x05_P2.54mm_Vertical")),
    "SJ1": ("SJ3", "EXTCLK SEL", ("custom", "SJ_1x03")),
    "SJ2": ("SJ3", "XSHUTDN SEL", ("custom", "SJ_1x03")),
    "R1": ("RC2", "4.7k OTPPGM PD", R0603),
    "R2": ("RC2", "10k SDA PU 1V8", R0603),
    "R3": ("RC2", "10k SCL PU 1V8", R0603),
    "R4": ("RC2", "10k EN_DVDD", R0603),
    "R5": ("RC2", "10k EN_AVDD", R0603),
    "R6": ("RC2", "18k XS_RC", R0603),
    "R7": ("RC2", "33k XS_RC", R0603),
    "R8": ("RC2", "10k XO OE PU", R0603),
    "R9": ("RC2", "10k XSHUTDN PD", R0603),
    "C1": ("RC2", "1uF EN_DVDD dly", C0603),
    "C2": ("RC2", "1uF EN_AVDD dly", C0603),
    "C3": ("RC2", "1uF XS_RC dly", C0603),
    "C10": ("RC2", "1uF_TBD RSTM", C0201),
    "C11": ("RC2", "1uF_TBD VREFGS", C0201),
    "C12": ("RC2", "1uF_TBD VREF1", C0201),
    "C13": ("RC2", "1uF_TBD VREFN1", C0201),
    "C14": ("RC2", "1uF_TBD VREFH", C0201),
    "C15": ("RC2", "1uF_TBD VREFN", C0201),
    "C20": ("RC2", "10uF AVDD", C0603),
    "C21": ("RC2", "0.1uF AVDD", C0402),
    "C22": ("RC2", "10uF DVDD", C0603),
    "C23": ("RC2", "0.1uF DOVDD", C0402),
    "C24": ("RC2", "10uF DOVDD", C0603),
    "C30": ("RC2", "1uF LDO IN", C0603),
    "C31": ("RC2", "1uF AVDD OUT", C0603),
    "C32": ("RC2", "1uF DOVDD OUT", C0603),
    "C33": ("RC2", "1uF DVDD OUT", C0603),
    "C40": ("RC2", "0.1uF XO", C0603),
    "C41": ("RC2", "10uF 3V3 IN", C0603),
}
VAL_OF = {r: v[1] for r, v in PARTS.items()}

# ---------------------------------------------------------------- nets
# ref -> {pin number (footprint pad number / ball) : net}
NETMAP = {
    "U1": {"A2": "OTPPGM", "A4": "AVDD", "A6": "GND", "A8": "GND",
           "B1": "STROBE_1V8", "B3": "TRIG_1V8", "B5": "GND", "B7": "XSHUTDN",
           "C2": "SDA_1V8", "C4": "DVDD", "C6": "GND", "C8": "RSTM",
           "D1": "EXTCLK", "D3": "SCL_1V8", "D5": "GND", "D7": "VREFGS",
           "E2": "GND", "E4": "DVDD", "E6": "AVDD", "E8": "VREF1",
           "F1": "DVDD", "F3": "MD0P", "F5": "MD1N", "F7": "VREFN1",
           "G2": "MD0N", "G4": "MCP", "G6": "GND", "G8": "VREFH",
           "H1": "DOVDD", "H3": "MCN", "H5": "MD1P", "H7": "VREFN"},
    "J1": {"1": "GND", "2": "MD0N", "3": "MD0P", "4": "GND", "5": "MD1N",
           "6": "MD1P", "7": "GND", "8": "MCN", "9": "MCP", "10": "GND",
           "13": "GND", "16": "GND", "17": "XS_IN_3V3", "18": "IO1_CLK",
           "19": "GND", "20": "SCL_3V3", "21": "SDA_3V3", "22": "+3V3"},
    "U2": {"1": "+3V3", "2": "GND", "3": "EN_AVDD", "5": "AVDD"},
    "U3": {"1": "+3V3", "2": "GND", "3": "+3V3", "5": "DOVDD"},
    "U4": {"1": "+3V3", "2": "GND", "3": "EN_DVDD", "5": "DVDD"},
    "Y1": {"1": "XO_OE", "2": "GND", "3": "XO_OUT", "4": "+3V3"},
    "Q1": {"1": "DOVDD", "2": "SDA_1V8", "3": "SDA_3V3"},
    "Q2": {"1": "DOVDD", "2": "SCL_1V8", "3": "SCL_3V3"},
    "U7": {"1": "+3V3", "2": "TRIG_3V3", "3": "+3V3", "4": "TRIG_1V8",
           "5": "GND", "6": "DOVDD"},
    "U8": {"1": "DOVDD", "2": "STROBE_1V8", "3": "DOVDD", "4": "STROBE_3V3",
           "5": "GND", "6": "+3V3"},
    "U9": {"1": "+3V3", "2": "XS_IN_3V3", "3": "+3V3", "4": "XS_T45",
           "5": "GND", "6": "DOVDD"},
    "J2": {"1": "+3V3", "2": "GND", "3": "TRIG_3V3", "4": "STROBE_3V3",
           "5": "XS_IN_3V3"},
    "SJ1": {"1": "XO_OUT", "2": "EXTCLK", "3": "IO1_CLK"},
    "SJ2": {"1": "XS_T45", "2": "XSHUTDN", "3": "XS_RC"},
    "R1": {"1": "OTPPGM", "2": "GND"},
    "R2": {"1": "DOVDD", "2": "SDA_1V8"},
    "R3": {"1": "DOVDD", "2": "SCL_1V8"},
    "R4": {"1": "DOVDD", "2": "EN_DVDD"},
    "R5": {"1": "DVDD", "2": "EN_AVDD"},
    "R6": {"1": "AVDD", "2": "XS_RC"},
    "R7": {"1": "XS_RC", "2": "GND"},
    "R8": {"1": "+3V3", "2": "XO_OE"},
    "R9": {"1": "XSHUTDN", "2": "GND"},
    "C1": {"1": "EN_DVDD", "2": "GND"},
    "C2": {"1": "EN_AVDD", "2": "GND"},
    "C3": {"1": "XS_RC", "2": "GND"},
    "C10": {"1": "RSTM", "2": "GND"},
    "C11": {"1": "VREFGS", "2": "GND"},
    "C12": {"1": "VREF1", "2": "GND"},
    "C13": {"1": "VREFN1", "2": "GND"},
    "C14": {"1": "VREFH", "2": "GND"},
    "C15": {"1": "VREFN", "2": "GND"},
    "C20": {"1": "AVDD", "2": "GND"},
    "C21": {"1": "AVDD", "2": "GND"},
    "C22": {"1": "DVDD", "2": "GND"},
    "C23": {"1": "DOVDD", "2": "GND"},
    "C24": {"1": "DOVDD", "2": "GND"},
    "C30": {"1": "+3V3", "2": "GND"},
    "C31": {"1": "AVDD", "2": "GND"},
    "C32": {"1": "DOVDD", "2": "GND"},
    "C33": {"1": "DVDD", "2": "GND"},
    "C40": {"1": "+3V3", "2": "GND"},
    "C41": {"1": "+3V3", "2": "GND"},
}
ALL_NETS = sorted({n for m in NETMAP.values() for n in m.values()})

# ---------------------------------------------------------------- schematic
def _rot(ox, oy, rot):
    if rot == 90:
        return (oy, -ox)
    if rot == 180:
        return (-ox, -oy)
    if rot == 270:
        return (-oy, ox)
    return (ox, oy)


def pin_file_pos(pins, num, pos, rot=0):
    px, py = pins[num][0], pins[num][1]
    ox, oy = _rot(px, -py, rot)
    return (round(pos[0] + ox, 2), round(pos[1] + oy, 2))


def place_by_pin(pins, num, target, rot=0):
    px, py = pins[num][0], pins[num][1]
    ox, oy = _rot(px, -py, rot)
    return (round(target[0] - ox, 2), round(target[1] - oy, 2))


PLAN = {
    "J1": ("1", (25, 190), 0),
    "U1": ("A2", (95, 65), 0),
    "U3": ("1", (55, 35), 0),
    "U4": ("1", (105, 35), 0),
    "U2": ("1", (155, 35), 0),
    "Y1": ("1", (215, 35), 0),
    "SJ1": ("2", (190, 82), 0),
    "Q1": ("1", (55, 150), 0),
    "Q2": ("1", (55, 178), 0),
    "U9": ("1", (215, 95), 0),
    "SJ2": ("2", (190, 108), 0),
    "U7": ("1", (215, 125), 0),
    "U8": ("1", (215, 155), 0),
    "J2": ("1", (268, 125), 0),
}
_small = [r for r in PARTS if r not in PLAN]
for i, ref in enumerate(_small):
    col, row = divmod(i, 12)
    PLAN[ref] = ("1", (268 + col * 38, 30 + row * 13), 0)

POS, PINPOS, PINANG = {}, {}, {}
for ref, (anch, target, rot) in PLAN.items():
    sym = PARTS[ref][0]
    pins = PINS_OF[sym]
    pos = place_by_pin(pins, anch, target, rot)
    POS[ref] = (pos, rot)
    for num in pins:
        PINPOS[(ref, num)] = pin_file_pos(pins, num, pos, rot)
        PINANG[(ref, num)] = pins[num][2]

wires, junctions, labels, no_connects = [], [], [], []


def wire(a, b):
    wires.append((a[0], a[1], b[0], b[1]))


def stub_label(a, b, text):
    wire(a, b)
    junctions.append(a)
    labels.append((text, b[0], b[1]))


def PP(ref, pinnum):
    return PINPOS[(ref, pinnum)]


_OUT = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}
for ref, tab in NETMAP.items():
    for num, text in tab.items():
        p = PP(ref, num)
        dx, dy = _OUT[PINANG[(ref, num)]]
        stub_label(p, (round(p[0] + dx * 6.35, 2), round(p[1] + dy * 6.35, 2)), text)
for ref in PARTS:
    sym = PARTS[ref][0]
    for num in PINS_OF[sym]:
        if num not in NETMAP.get(ref, {}):
            no_connects.append(PP(ref, num))

sheet_uuid = U()
sch = []
sch.append('(kicad_sch (version 20230121) (generator eeschema)')
sch.append('  (uuid %s)' % sheet_uuid)
sch.append('  (paper "A3")')
sch.append('  (title_block (title "SC035HGS sensor board - 3-rail LDO sequence, XO EXTCLK, TRIG/STROBE translators, Pi22 CSI") (date "2026-11-29") (rev "0"))')
sch.append('  (lib_symbols')
_seen = set()
for ref, (sym, _v, _fp) in PARTS.items():
    if sym in _seen:
        continue
    _seen.add(sym)
    block = SYMS[sym].replace('(symbol "%s"' % sym, '(symbol "Local:%s"' % sym, 1)
    sch.append('    ' + block.replace('\n', '\n    '))
sch.append('  )')
for ref in PARTS:
    sym = PARTS[ref][0]
    pos, r = POS[ref]
    fp = PARTS[ref][2]
    sch.append('  (symbol (lib_id "Local:%s") (at %.2f %.2f %d) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid %s)'
               % (sym, pos[0], pos[1], r, U()))
    sch.append('    (property "Reference" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))'
               % (ref, pos[0], pos[1] - 2.54))
    sch.append('    (property "Value" "%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27))))'
               % (VAL_OF[ref], pos[0], pos[1] + 2.54))
    sch.append('    (property "Footprint" "%s:%s" (at %.2f %.2f 0) (effects (font (size 1.27 1.27)) hide))'
               % (fp[0], fp[1], pos[0], pos[1]))
    sch.append('    (property "Datasheet" "" (at %.2f %.2f 0) (effects (font (size 1.27 1.27)) hide))' % (pos[0], pos[1]))
    for num in sorted(PINS_OF[sym], key=lambda s: (len(s), s)):
        sch.append('    (pin "%s" (uuid %s))' % (num, U()))
    sch.append('    (instances (project "%s" (path "/%s" (reference "%s") (unit 1))))' % (PROJ, sheet_uuid, ref))
    sch.append('  )')
for (x1, y1, x2, y2) in wires:
    sch.append('  (wire (pts (xy %.2f %.2f) (xy %.2f %.2f)) (stroke (width 0) (type default)) (uuid %s))'
               % (x1, y1, x2, y2, U()))
for (x, y) in junctions:
    sch.append('  (junction (at %.2f %.2f) (diameter 0) (color 0 0 0 0) (uuid %s))' % (x, y, U()))
for (text, x, y) in labels:
    sch.append('  (global_label "%s" (shape input) (at %.2f %.2f 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid %s))'
               % (text, x, y, U()))
for (x, y) in no_connects:
    sch.append('  (no_connect (at %.2f %.2f) (uuid %s))' % (x, y, U()))
sch.append('  (sheet_instances (path "/" (page "1")))')
sch.append(')')
with open(os.path.join(HERE, PROJ + ".kicad_sch"), "w") as f:
    f.write("\n".join(sch) + "\n")
print("schematic written")

# ---------------------------------------------------------------- pcb
import pcbnew
MM = pcbnew.FromMM

board = pcbnew.BOARD()
board.SetCopperLayerCount(6)
nets = {}
for name in ALL_NETS:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni.GetNetCode()


def load_fp(lib, name):
    if lib == "custom":
        return pcbnew.FootprintLoad(os.path.join(HERE, "custom.pretty"), name)
    return pcbnew.FootprintLoad(os.path.join(FP_DIR, lib + ".pretty"), name)


def add_fp(lib, name, ref, value, pos, rot=0, netmap=None):
    fp = load_fp(lib, name)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.Value().SetVisible(False)
    if ref[0] in "RCQY" or ref.startswith("MH") or ref.startswith("HH") or ref.startswith("SJ"):
        fp.Reference().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I(MM(pos[0]), MM(pos[1])))
    fp.SetOrientationDegrees(rot)
    board.Add(fp)
    if netmap:
        for pad in fp.Pads():
            n = netmap.get(pad.GetNumber())
            if n:
                pad.SetNetCode(nets[n])
    return fp


def pad_pos(fp, num):
    for pad in fp.Pads():
        if pad.GetNumber() == str(num):
            p = pad.GetPosition()
            return (round(pcbnew.ToMM(p.x), 3), round(pcbnew.ToMM(p.y), 3))
    raise KeyError((fp.GetReference(), num))


def track(a, b, w, net, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
    t.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    t.SetWidth(MM(w))
    t.SetLayer(layer)
    t.SetNetCode(nets[net])
    board.Add(t)


def route(net, pts, layer=pcbnew.F_Cu, w=0.1):
    for a, b in zip(pts, pts[1:]):
        if a != b:
            track(a, b, w, net, layer)


def via(pos, net, w=0.35, drill=0.2):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(MM(pos[0]), MM(pos[1])))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetDrill(MM(drill))
    v.SetWidth(MM(w))
    v.SetNetCode(nets[net])
    board.Add(v)


# custom solder-jumper footprint SJ_1x03 (3 SMD pads, 1.27 pitch)
def _layers(*ids):
    ls = pcbnew.LSET()
    for i in ids:
        ls.AddLayer(i)
    return ls


sj_fp = pcbnew.FOOTPRINT(board)
sj_fp.SetFPID(pcbnew.LIB_ID("custom", "SJ_1x03"))
for i, lx in enumerate((-1.27, 0.0, 1.27), start=1):
    p = pcbnew.PAD(sj_fp)
    p.SetNumber(str(i))
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_RECT)
    p.SetSize(pcbnew.VECTOR2I(MM(0.9), MM(1.6)))
    p.SetLayerSet(_layers(pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste))
    p.SetPosition(pcbnew.VECTOR2I(MM(lx), MM(0)))
    sj_fp.Add(p)
os.makedirs(os.path.join(HERE, "custom.pretty"), exist_ok=True)
pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(os.path.join(HERE, "custom.pretty"), sj_fp)

FPS = {}
PLACE = {
    "U1": ((20.039, 19.827), 0),
    "J1": ((20, 38.2), 0),
    "U3": ((9, 6), 0), "U4": ((17, 6), 0), "U2": ((25, 6), 0),
    "Y1": ((29.0, 13), 0),
    "Q1": ((27.5, 30.15), 0), "Q2": ((27.5, 33.25), 0),
    "U7": ((31.5, 25), 180), "U8": ((31.5, 29.5), 0), "U9": ((12, 27), 0),
    "J2": ((37.5, 10), 0),
    "SJ1": ((25.8, 15.9), 90), "SJ2": ((16, 24.5), 90),
    "R1": ((25.3, 18.9), 180), "R2": ((27.6, 21.3), 90), "R3": ((29.8, 22.5), 0),
    "R4": ((13, 9.5), 0), "R5": ((21, 9.5), 0),
    "R6": ((15.5, 17.8), 180), "R7": ((12.3, 21), 90), "R9": ((13.5, 29.5), 0),
    "R8": ((24.6, 12.9), 180),
    "C1": ((17, 9.5), 0), "C2": ((24.3, 9.5), 0), "C3": ((12.9, 23.5), 180),
    "C20": ((21.5, 14.8), 0), "C21": ((22.6, 16.2), 0), "C22": ((24.85, 21.95), 0),
    "C23": ((24.3, 23.6), 0), "C24": ((26.8, 23.6), 0),
    "C30": ((6, 9.5), 0), "C31": ((28.5, 9.5), 0), "C32": ((11, 12.5), 0),
    "C33": ((20, 12.5), 0), "C40": ((24.2, 11.3), 180), "C41": ((32.5, 34.8), 0),
}
VREF_Y = {"C10": (16.6, 19.25), "C11": (16.6, 19.85), "C12": (14.6, 19.85),
          "C13": (16.6, 20.42), "C14": (14.6, 20.5), "C15": (14.6, 21.15)}
for ref, (x, y) in VREF_Y.items():
    PLACE[ref] = ((x, y), 180)

for ref, (sym, val, fp) in PARTS.items():
    pos, rot = PLACE[ref]
    FPS[ref] = add_fp(fp[0], fp[1], ref, val, pos, rot, NETMAP.get(ref))

# mounting holes + M12 holder holes (provisional 22mm pitch)
for i, (x, y) in enumerate([(3.5, 3.5), (36.5, 3.5), (3.5, 36.5), (36.5, 36.5)], 1):
    add_fp("MountingHole", "MountingHole_3.2mm_M3", "MH%d" % i, "M3", (x, y))
for i, (x, y) in enumerate([(9, 20), (31, 20)], 1):
    add_fp("MountingHole", "MountingHole_2.2mm_M2", "HH%d" % i, "M12 HOLDER", (x, y))

# normalize J1: pad 1 must be the WEST pad
j1 = FPS["J1"]
if pad_pos(j1, "1")[0] > pad_pos(j1, "22")[0]:
    j1.SetOrientationDegrees(180)
    print("J1 rotated 180 so pad1 is west")
print("J1 pad1", pad_pos(j1, "1"), "pad22", pad_pos(j1, "22"))
print("U1 B1", pad_pos(FPS["U1"], "B1"), "H1", pad_pos(FPS["U1"], "H1"))

SP = {b: pad_pos(FPS["U1"], b) for b in NETMAP["U1"]}
JP = {str(k): pad_pos(j1, str(k)) for k in range(1, 23)}
F, B, IN1, IN2, IN3, IN4 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu

# ---- MIPI (v4 routing) ----
# MCP: F south first at x=20.24 (row G is fully populated), jog west, south at x=20.15
route("MCP", [SP["G4"], (20.6, 20.58), (20.749, 20.607), (21.049, 21.007), (21.06, 21.38), (20.88, 21.7)], F, 0.09)
via((20.88, 21.7), "MCP")
route("MCP", [(20.88, 21.7), (20.35, 21.78), (19.98, 22.25), (19.98, 24.55), (20.72, 24.75), (20.72, 34.55), (JP["9"][0], 34.55)], B)
via((JP["9"][0], 34.55), "MCP")
route("MCP", [(JP["9"][0], 34.55), JP["9"]])
# MCN: F diagonal -> B (south at x=20.85, west at y=22.15, south at x=15.4) -> F stub
route("MCN", [SP["H3"], (20.52, 21.35), (20.52, 21.38), (20.5, 21.38), (20.5, 22.62)])
via((20.5, 22.62), "MCN")
route("MCN", [(20.5, 22.62), (20.5, 22.85), (20.42, 22.85), (20.42, 22.98)], IN2)
via((20.42, 22.98), "MCN")
route("MCN", [(20.42, 22.98), (20.42, 24.2), (20.36, 24.2)], B)
via((20.36, 24.2), "MCN")
route("MCN", [(20.36, 24.2), (18.85, 24.2), (18.85, 24.3)], IN2)
via((18.85, 24.3), "MCN")
route("MCN", [(18.85, 24.3), (18.05, 24.3)], B)
via((18.05, 24.3), "MCN")
route("MCN", [(18.05, 24.3), (15.4, 24.3), (15.4, 26.6)], IN2)
via((15.4, 26.6), "MCN")
route("MCN", [(15.4, 26.6), (15.4, 34.9), (JP["8"][0], 34.9)], B)
via((JP["8"][0], 34.9), "MCN")
route("MCN", [(JP["8"][0], 34.9), JP["8"]])
# MD0N: F south channel between H1/H3 -> via -> B south at x=21.2 -> In2 hop
# over XS_IN -> B -> In2 west at y=34.4 -> F stub
route("MD0N", [SP["G2"], (21.7, 20.63), (22.2, 21.55), (23.15, 21.38), (24.05, 20.8)])
via((24.05, 20.8), "MD0N")
route("MD0N", [(24.05, 20.8), (24.05, 32.28)], B)
via((24.05, 32.28), "MD0N")
route("MD0N", [(24.05, 32.28), (14.7, 32.28)], IN2)
via((14.7, 32.28), "MD0N")
route("MD0N", [(14.7, 32.28), (14.7, 34.35)], B)
via((14.7, 34.35), "MD0N")
route("MD0N", [(14.7, 34.35), (15.12, 34.35), (15.3, 34.8), JP["2"]])
# MD0P: F along the F1/G2 bisector -> In2 south at x=22.2 -> F stub
via(SP["F3"], "MD0P", 0.3)
route("MD0P", [SP["F3"], (21.5, 20.75), (22.9, 20.95)], IN3, 0.15)
via((22.9, 20.95), "MD0P")
route("MD0P", [(22.9, 20.95), (23.26, 20.95), (23.26, 22.18)], IN2)
via((23.26, 22.18), "MD0P")
route("MD0P", [(23.26, 22.18), (23.3, 22.18), (23.3, 31.5), (22.4, 31.5), (22.4, 32.45), (21.7, 32.45), (21.7, 32.65)], B)
via((21.7, 32.65), "MD0P")
route("MD0P", [(21.7, 32.65), (21.7, 32.8), (15.85, 32.8)], IN2)
via((15.85, 32.8), "MD0P")
route("MD0P", [(15.85, 32.8), JP["3"]])
# MD1N: F diagonal west of H5 -> In2 (west at y=25.6, south at x=16.6) -> F stub
via(SP["F5"], "MD1N")
route("MD1N", [SP["F5"], (19.3, 20.6), (19.2, 21.3), (18.9, 22.3), (18.45, 22.85)], B)
via((18.45, 22.85), "MD1N")
route("MD1N", [(18.45, 22.85), (18.45, 25.6), (16.6, 25.6), (16.6, 31.9)], IN2)
via((16.6, 31.9), "MD1N")
route("MD1N", [(16.6, 31.9), JP["5"]])
# MD1P: F diagonal -> In2 (jog east at y=22.2, south at x=20.25, west at y=26.8/28.5) -> F stub
via(SP["H5"], "MD1P")
route("MD1P", [SP["H5"], (20.15, 21.5), (20.5, 22.05), (20.95, 22.22)], IN3)
via((20.95, 22.22), "MD1P")
route("MD1P", [(20.95, 22.22), (21.2, 22.22), (21.2, 23.1), (22.32, 23.1), (22.32, 26.4), (21.05, 26.4)], B)
via((21.05, 26.4), "MD1P")
route("MD1P", [(21.05, 26.4), (18.2, 26.4)], IN2)
via((18.2, 26.4), "MD1P")
route("MD1P", [(18.2, 26.4), (18.2, 28.5), (17.15, 28.5)], B)
via((17.15, 28.5), "MD1P")
route("MD1P", [(17.15, 28.5), JP["6"]])

# ---- VREF caps ----
# A column (F tracks west): RSTM, VREFN1 direct; VREFGS jogs south of VREF1 via
for cref, ball in (("C10", "C8"), ("C13", "F7")):
    route(NETMAP["U1"][ball], [SP[ball], pad_pos(FPS[cref], "1")], F, 0.1)
route("VREFGS", [SP["D7"], (17.1, 19.7), (16.95, 19.8), pad_pos(FPS["C11"], "1")], F, 0.1)
# B column via In2: VREF1 (via far north), VREFH, VREFN
route("VREF1", [SP["E8"], (17.5, 20.04)], F, 0.1)
via((17.5, 20.04), "VREF1")
route("VREF1", [(17.5, 20.04), (17.5, 18.8), (15.2, 18.8)], IN2, 0.1)
via((15.2, 18.8), "VREF1")
route("VREF1", [(15.2, 18.8), pad_pos(FPS["C12"], "1")], F, 0.1)
route("VREFH", [SP["G8"], (18.22, 20.78)], F, 0.1)
via((18.22, 20.78), "VREFH")
route("VREFH", [(18.22, 20.78), (18.22, 20.42), (14.9, 20.42)], IN2, 0.1)
via((14.9, 20.42), "VREFH")
route("VREFH", [(14.9, 20.42), pad_pos(FPS["C14"], "1")], F, 0.1)
route("VREFN", [SP["H7"], (18.35, 21.65)], F, 0.1)
via((18.35, 21.65), "VREFN")
route("VREFN", [(18.35, 21.65), (15.2, 21.65)], IN2, 0.1)
via((15.2, 21.65), "VREFN")
route("VREFN", [(15.2, 21.65), pad_pos(FPS["C15"], "1")], F, 0.1)
# GND stitches into the ball field (In1 is a solid GND plane)
route("GND", [SP["D5"], (19.6, 19.4), SP["C6"]], F, 0.1)
route("GND", [SP["A8"], (18.15, 18.9)], F, 0.1)
via((18.15, 18.9), "GND")
route("GND", [SP["B5"], SP["A6"]], F, 0.1)
route("GND", [SP["B5"], SP["D5"]], F, 0.1)
route("GND", [SP["G6"], (18.98, SP["G6"][1])], F, 0.1)
via((20.92, 19.98), "GND", 0.3)

via((17.35, 22.68), "GND")
via((24.8, 19.45), "GND")
via((5.0, 20.0), "GND")
via((33.0, 6.0), "GND")
via((6.0, 33.0), "GND")
via((35.0, 33.0), "GND")
via((13.0, 19.0), "GND")
via((21.9, 24.5), "GND")
route("GND", [(19.28, 20.58), (19.44, 20.74), (19.3, 21.0), (19.05, 21.3), (18.95, 21.35)], F, 0.1)

via((26.0, 22.0), "GND")
via((21.9, 28.0), "GND")

# ---- +3V3 distribution (In2 trunk at x=30.9; F drops at the loads) ----
route("+3V3", [JP["22"], (25.6, JP["22"][1]), (25.6, 35.0)])
via((25.6, 35.0), "+3V3")
route("+3V3", [(25.6, 35.0), (28.6, 35.0), (28.6, 3.2), (6.26, 3.2)], IN2, 0.25)
for ref in ("U2", "U3", "U4"):
    ip = pad_pos(FPS[ref], "1")
    via((ip[0] - 1.6, 3.2), "+3V3")
    route("+3V3", [(ip[0] - 1.6, 3.2), (ip[0] - 1.6, ip[1]), ip], F, 0.25)
u3d = pad_pos(FPS["U3"], "1")[0] - 1.6
route("+3V3", [(u3d, pad_pos(FPS["U3"], "1")[1]), (u3d, 6.95), pad_pos(FPS["U3"], "3")], F, 0.2)
route("+3V3", [(u3d, 6.95), (u3d, 8.6), (pad_pos(FPS["C30"], "1")[0], 8.6), pad_pos(FPS["C30"], "1")], F, 0.2)
# east branch on In2 at y=12: J2 pin1 feed + Y1 feed
route("+3V3", [(28.6, 12), (36.2, 12)], IN2, 0.25)
via((36.2, 12), "+3V3")
route("+3V3", [(36.2, 12), (36.2, 10), pad_pos(FPS["J2"], "1")], F, 0.25)
route("+3V3", [(28.6, 12), (28.6, 10.4), (28.1, 10.4)], IN2, 0.2)
via((28.1, 10.4), "+3V3")
route("+3V3", [(28.1, 10.4), (pad_pos(FPS["Y1"], "4")[0], 10.4), pad_pos(FPS["Y1"], "4")], F, 0.2)
route("+3V3", [(pad_pos(FPS["Y1"], "4")[0], 11.3), pad_pos(FPS["C40"], "1")], F, 0.15)
route("+3V3", [(25.9, 11.3), (25.9, pad_pos(FPS["R8"], "1")[1]), pad_pos(FPS["R8"], "1")], F, 0.15)
# C41 feed: In2 jog east to x=29.3 to clear the J1 MP pad
route("+3V3", [(28.6, 35.0), (29.3, 35.0), (29.3, 35.45)], IN2, 0.2)
via((29.3, 35.45), "+3V3")
route("+3V3", [(29.3, 35.45), (29.3, 34.8), pad_pos(FPS["C41"], "1")], F, 0.15)
# U7 VCCA/DIR feed at y=25, F column at x=31.55 also feeds U8 VCCB
# (In2 stops at x=29.3 and hops to B to cross the DOVDD In2 column x=29.62)
route("+3V3", [(28.6, 25), (29.3, 25)], IN2, 0.2)
via((29.3, 25), "+3V3")
route("+3V3", [(29.3, 25), (31.55, 25)], B, 0.2)
via((31.55, 25), "+3V3")
route("+3V3", [(31.55, 25), (31.55, pad_pos(FPS["U7"], "3")[1]), pad_pos(FPS["U7"], "3")], F, 0.15)
route("+3V3", [(31.55, 25), (31.55, pad_pos(FPS["U7"], "1")[1]), pad_pos(FPS["U7"], "1")], F, 0.15)
route("+3V3", [(31.55, pad_pos(FPS["U7"], "1")[1]), (31.55, pad_pos(FPS["U8"], "6")[1]), pad_pos(FPS["U8"], "6")], F, 0.15)
# U9 VCCA/DIR: In2 west run at y=33.55, pin3 via (11.6,29.9), pin1 via (9.3,26.3)
route("+3V3", [(28.6, 33.7), (9.0, 33.7), (9.0, 26.3)], IN2, 0.2)
route("+3V3", [(9.0, 29.9), (11.6, 29.9)], IN2, 0.15)
via((11.6, 29.9), "+3V3")
route("+3V3", [(11.6, 29.9), (11.6, pad_pos(FPS["U9"], "3")[1]), pad_pos(FPS["U9"], "3")], F, 0.15)
via((9.0, 26.3), "+3V3")
route("+3V3", [(9.0, 26.3), (9.0, pad_pos(FPS["U9"], "1")[1]), pad_pos(FPS["U9"], "1")], F, 0.15)

# ---- XO OE pull-up return (B hop past the SJ1 pads) ----
route("XO_OE", [pad_pos(FPS["R8"], "2"), (24.3, pad_pos(FPS["R8"], "2")[1]), (24.3, 15.35)], F, 0.15)
via((24.3, 15.35), "XO_OE")
route("XO_OE", [(24.3, 15.35), (27.05, 15.35)], B, 0.15)
via((27.05, 15.35), "XO_OE")
route("XO_OE", [(27.05, 15.35), (27.05, pad_pos(FPS["Y1"], "1")[1]), pad_pos(FPS["Y1"], "1")], F, 0.15)

# ---- AVDD: U2 out -> In2 (south at x=27.6) -> F fan-in; decouplers; R6 ----
av_out = pad_pos(FPS["U2"], "5")
via((27.6, 7.05), "AVDD")
route("AVDD", [av_out, (27.6, av_out[1]), (27.6, 7.05)], F, 0.25)
route("AVDD", [(27.6, 7.05), (27.6, 23.4), (19.25, 23.4)], IN2, 0.2)
route("AVDD", [SP["E6"], (19.44, SP["E6"][1])], F, 0.1)
via((19.44, SP["E6"][1]), "AVDD")
route("AVDD", [(19.44, SP["E6"][1]), (19.25, SP["E6"][1]), (19.25, 23.4)], IN2, 0.15)
route("AVDD", [(19.25, SP["E6"][1]), (19.25, 18.3), (19.36, 18.3)], IN2, 0.15)
via((19.36, 18.3), "AVDD")
route("AVDD", [(19.36, 18.3), (20.24, 18.3), SP["A4"]], F, 0.2)
via((27.6, 9.5), "AVDD")
route("AVDD", [(27.6, 9.5), pad_pos(FPS["C31"], "1")], F, 0.15)
route("AVDD", [(19.75, 18.3), (19.75, 14.8), pad_pos(FPS["C20"], "1")], F, 0.15)
route("AVDD", [(19.75, 16.2), pad_pos(FPS["C21"], "1")], F, 0.15)
r6p1, r6p2 = pad_pos(FPS["R6"], "1"), pad_pos(FPS["R6"], "2")
route("AVDD", [(19.75, 16.9), (18.3, 16.9), (18.3, 17.55), (r6p1[0], 17.55), r6p1], F, 0.1)

# ---- DVDD: U4 out -> B -> F east feed into F1; C4-E4 chain; C22 ----
dv_out = pad_pos(FPS["U4"], "5")
via((21.7, 5.05), "DVDD")
route("DVDD", [dv_out, (21.7, dv_out[1])], F, 0.25)
route("DVDD", [(21.7, 5.05), (21.7, 21.28), (22.5, 21.85)], B, 0.2)
via((22.5, 21.85), "DVDD")
route("DVDD", [(22.5, 21.85), (22.5, 22.1), (21.98, 22.1)], IN2, 0.2)

via(SP["C4"], "DVDD")
via(SP["F1"], "DVDD")
route("DVDD", [SP["C4"], (20.3, 19.55), (20.3, 19.98)], B, 0.15)
route("DVDD", [SP["F1"], (21.7, 20.28)], B, 0.2)
route("DVDD", [SP["C4"], SP["E4"]], F, 0.1)
via(SP["E4"], "DVDD")
route("DVDD", [SP["E4"], (20.3, 19.98), (20.3, 20.9), (21.7, 20.9)], B, 0.15)
via((21.98, 22.1), "DVDD")
route("DVDD", [(21.98, 22.1), (22.84, 22.1), (22.84, 21.7), (24.08, 21.7), pad_pos(FPS["C22"], "1")], F, 0.15)

# ---- DOVDD: U3 out -> In2 -> H1 (F loop); decoupling; translator feeds ----
do_out = pad_pos(FPS["U3"], "5")
via((13.8, 7.05), "DOVDD")
route("DOVDD", [do_out, (13.8, do_out[1]), (13.8, 7.05)], F, 0.25)
route("DOVDD", [(13.8, 7.05), (13.8, 9)], IN2, 0.2)
via((27.1, 22.68), "DOVDD")
route("DOVDD", [(27.1, 22.68), (27.1, 22.6), (29.03, 22.6)], B, 0.2)
route("DOVDD", [(13.8, 7.05), (12.6, 7.05), (12.6, 24.3), (12.3, 24.3)], B, 0.2)
via((12.3, 24.3), "DOVDD")
route("DOVDD", [(12.3, 24.3), (18.2, 23.65), (19.8, 23.45), (20.9, 23.45), (21.6, 22.65)], IN3, 0.2)
via((29.03, 22.6), "DOVDD")
route("DOVDD", [(29.03, 22.6), (29.85, 22.6)], IN2, 0.2)
route("DOVDD", [(21.6, 22.68), (27.1, 22.68)], IN2, 0.2)
via((21.6, 22.65), "DOVDD")
route("DOVDD", [SP["H1"], (21.58, 21.5), (21.6, 22.65)], F, 0.2)
route("DOVDD", [do_out, (11.5, do_out[1]), (11.5, 11.8), (pad_pos(FPS["C32"], "1")[0], 11.8), pad_pos(FPS["C32"], "1")], F, 0.15)
route("DOVDD", [(21.6, 22.65), (21.6, 23.6), pad_pos(FPS["C23"], "1")], F, 0.15)
route("DOVDD", [pad_pos(FPS["C23"], "1"), (pad_pos(FPS["C23"], "1")[0], 24.3), (pad_pos(FPS["C24"], "1")[0], 24.3), pad_pos(FPS["C24"], "1")], F, 0.15)
route("DOVDD", [pad_pos(FPS["C24"], "1"), (pad_pos(FPS["C24"], "1")[0], pad_pos(FPS["Q1"], "1")[1]), pad_pos(FPS["Q1"], "1")], F, 0.15)
route("DOVDD", [pad_pos(FPS["C24"], "1"), (pad_pos(FPS["C24"], "1")[0], 22.75), (pad_pos(FPS["R2"], "1")[0], 22.75), pad_pos(FPS["R2"], "1")], F, 0.15)
via((29.85, 22.6), "DOVDD")
route("DOVDD", [(29.85, 22.6), (29.85, pad_pos(FPS["R3"], "1")[1]), pad_pos(FPS["R3"], "1")], F, 0.15)
route("DOVDD", [(29.85, 22.6), (29.85, pad_pos(FPS["U8"], "3")[1])], IN2, 0.15)
for _ref, _pin in (("U7", "6"), ("U8", "1"), ("U8", "3")):
    via((29.85, pad_pos(FPS[_ref], _pin)[1]), "DOVDD")
    route("DOVDD", [(29.85, pad_pos(FPS[_ref], _pin)[1]), pad_pos(FPS[_ref], _pin)], F, 0.15)
# (stub vias above sit on the In2 column x=29.8 south of (29.8, 22.68))
route("DOVDD", [pad_pos(FPS["C24"], "1"), (pad_pos(FPS["C24"], "1")[0], 24.6)], F, 0.15)
via((pad_pos(FPS["C24"], "1")[0], 24.6), "DOVDD")
route("DOVDD", [(pad_pos(FPS["C24"], "1")[0], 24.6), (pad_pos(FPS["C24"], "1")[0], 32.35), (25.9, 32.35)], B, 0.15)
via((25.9, 32.35), "DOVDD")
route("DOVDD", [(25.9, 32.35), pad_pos(FPS["Q2"], "1")], F, 0.15)
route("DOVDD", [(13.8, 9), (13.8, pad_pos(FPS["U9"], "6")[1])], IN2, 0.15)
via((13.8, pad_pos(FPS["U9"], "6")[1]), "DOVDD")
route("DOVDD", [(13.8, pad_pos(FPS["U9"], "6")[1]), pad_pos(FPS["U9"], "6")], F, 0.15)

# ---- EN delay chains ----
r4p1, r4p2 = pad_pos(FPS["R4"], "1"), pad_pos(FPS["R4"], "2")
route("DOVDD", [do_out, (r4p1[0], do_out[1]), r4p1], F, 0.15)
u4en = pad_pos(FPS["U4"], "3")
route("EN_DVDD", [r4p2, (r4p2[0], 7.6), (15.2, 7.6), (15.2, u4en[1]), u4en], F, 0.15)
route("EN_DVDD", [pad_pos(FPS["C1"], "1"), (pad_pos(FPS["C1"], "1")[0], u4en[1]), u4en], F, 0.15)
r5p1, r5p2 = pad_pos(FPS["R5"], "1"), pad_pos(FPS["R5"], "2")
route("DVDD", [dv_out, (r5p1[0], dv_out[1]), r5p1], F, 0.15)
u2en = pad_pos(FPS["U2"], "3")
route("EN_AVDD", [r5p2, (r5p2[0], u2en[1]), u2en], F, 0.15)
route("EN_AVDD", [pad_pos(FPS["C2"], "1"), (pad_pos(FPS["C2"], "1")[0], u2en[1]), u2en], F, 0.15)
route("DVDD", [r5p1, (pad_pos(FPS["C33"], "1")[0], r5p1[1]), pad_pos(FPS["C33"], "1")], F, 0.15)

# ---- EXTCLK chain: XO -> SJ1 -> D1 (B hop); host clock via In2 hop ----
sj1_1, sj1_2, sj1_3 = (pad_pos(FPS["SJ1"], str(k)) for k in (1, 2, 3))
xo_out = pad_pos(FPS["Y1"], "3")
route("XO_OUT", [xo_out, (xo_out[0], 10.8), (31.0, 10.8), (31.0, sj1_1[1]), sj1_1], F, 0.15)
route("EXTCLK", [sj1_2, (24.35, sj1_2[1]), (24.35, 17.1), (24.02, 17.1)], F, 0.15)
via((24.02, 17.1), "EXTCLK")
route("EXTCLK", [(24.02, 17.1), (23.2, 17.1)], IN2, 0.15)
via((23.2, 17.1), "EXTCLK")
route("EXTCLK", [(23.2, 17.1), (23.2, 19.48), (22.92, 19.48)], B, 0.15)
via((22.92, 19.48), "EXTCLK")
route("EXTCLK", [(22.92, 19.48), (22.9, 19.4), (21.9, 19.45), SP["D1"]], F, 0.15)
via((23.4, 32.9), "IO1_CLK")
route("IO1_CLK", [JP["18"], (23.4, JP["18"][1]), (23.4, 32.9)], F, 0.15)
route("IO1_CLK", [(23.4, 32.9), (23.66, 32.9), (23.66, 14.55), (25.8, 14.55), (25.8, 14.9)], B, 0.15)
via((25.8, 14.9), "IO1_CLK", 0.4, 0.2)
route("IO1_CLK", [(25.8, 14.9), sj1_3], F, 0.15)

# ---- I2C level shift ----
route("SDA_1V8", [SP["C2"], (21.06, 19.16)], F, 0.15)
via((21.06, 19.16), "SDA_1V8")
route("SDA_1V8", [(21.06, 19.16), (21.06, 19.36), (22.45, 19.36), (22.45, 19.55), (22.62, 19.9)], IN3, 0.15)
via((22.62, 19.9), "SDA_1V8")
route("SDA_1V8", [pad_pos(FPS["R2"], "2"), (24.5, pad_pos(FPS["R2"], "2")[1])], F, 0.15)
via((24.5, pad_pos(FPS["R2"], "2")[1]), "SDA_1V8")
route("SDA_1V8", [(22.62, 19.9), (22.6, 20.05), (23.15, 20.18), (24.5, 20.42), (24.5, pad_pos(FPS["R2"], "2")[1])], F, 0.15)
route("SDA_1V8", [(24.5, pad_pos(FPS["R2"], "2")[1]), (24.5, pad_pos(FPS["Q1"], "2")[1]), (25.55, pad_pos(FPS["Q1"], "2")[1])], B, 0.15)
via((25.55, pad_pos(FPS["Q1"], "2")[1]), "SDA_1V8")
route("SDA_1V8", [(25.55, pad_pos(FPS["Q1"], "2")[1]), pad_pos(FPS["Q1"], "2")], F, 0.15)
via(SP["D3"], "SCL_1V8", 0.3)
route("SCL_1V8", [SP["D3"], (21.05, 19.62), (21.75, 19.95), (22.22, 20.36)], IN3, 0.1)
via((24.6, 31.95), "SCL_1V8")
route("SCL_1V8", [(24.6, 31.95), (24.55, 31.95), (24.55, 33.2)], B, 0.15)
via((24.55, 33.2), "SCL_1V8")
route("SCL_1V8", [(24.55, 33.2), (24.55, 33.25), (26.7, 33.25)], IN2, 0.15)
via((26.7, 33.25), "SCL_1V8")
route("SCL_1V8", [(26.7, 33.25), (26.7, 34.52)], B, 0.15)
via((26.7, 34.52), "SCL_1V8")
route("SCL_1V8", [(26.7, 34.52), (26.7, pad_pos(FPS["Q2"], "2")[1]), pad_pos(FPS["Q2"], "2")], F, 0.15)
route("SCL_1V8", [pad_pos(FPS["R3"], "2"), (pad_pos(FPS["R3"], "2")[0], 21.3), (29.72, 21.3)], F, 0.1)
via((29.72, 21.3), "SCL_1V8")
route("SCL_1V8", [(29.72, 21.3), (29.72, 19.3)], B, 0.1)
via((29.72, 19.3), "SCL_1V8")
route("SCL_1V8", [(29.72, 19.3), (29.72, 18.35)], IN2, 0.1)
via((29.72, 18.35), "SCL_1V8")
route("SCL_1V8", [(29.72, 18.35), (29.72, 16.1), (25.3, 16.1), (25.3, 18.35)], B, 0.1)
via((25.3, 18.35), "SCL_1V8")
route("SCL_1V8", [(25.3, 18.35), (22.34, 18.6), (22.34, 19.2), (22.28, 19.9), (22.28, 20.1), (22.22, 20.36)], IN2, 0.1)
via((22.22, 20.36), "SCL_1V8")
route("SCL_1V8", [(22.22, 20.36), (22.1, 20.32), (22.1, 20.6), (23.25, 20.6), (23.25, 21.6), (22.95, 21.6), (22.9, 21.6), (22.9, 22.5), (23.05, 22.5), (23.05, 30.0), (22.05, 30.0), (22.05, 31.8), (22.0, 31.8)], B, 0.1)
via((22.0, 31.8), "SCL_1V8")
route("SCL_1V8", [(22.0, 31.8), (24.6, 31.78), (24.6, 31.95)], IN2, 0.1)
q1d = pad_pos(FPS["Q1"], "3")
route("SDA_3V3", [q1d, (27.7, q1d[1]), (27.7, 32.45)], F, 0.15)
via((27.7, 32.45), "SDA_3V3")
route("SDA_3V3", [(27.7, 32.45), (27.7, 32.8), (25.2, 32.8)], IN2, 0.15)
via((25.2, 32.8), "SDA_3V3")
route("SDA_3V3", [(25.2, 32.8), (25.2, 36.8)], B, 0.15)
via((25.2, 36.8), "SDA_3V3")
route("SDA_3V3", [(25.2, 36.8), (JP["21"][0], 36.8), JP["21"]], F, 0.15)
q2d = pad_pos(FPS["Q2"], "3")
route("SCL_3V3", [q2d, (q2d[0], 32.85), (25.6, 32.85), (25.6, 34.55), (JP["20"][0], 34.55), JP["20"]], F, 0.15)

# ---- TRIG / STROBE ----
u7a, u7b = pad_pos(FPS["U7"], "2"), pad_pos(FPS["U7"], "4")
route("TRIG_1V8", [u7b, (29.08, u7b[1])], F, 0.15)
via((29.08, u7b[1]), "TRIG_1V8")
route("TRIG_1V8", [(29.08, u7b[1]), (29.44, u7b[1]), (29.44, 21.9), (29.3, 21.9), (29.3, 16.53)], B, 0.15)
via((29.3, 16.53), "TRIG_1V8")
route("TRIG_1V8", [(29.3, 16.53), (24.8, 16.53), (24.8, 17.55), (SP["B3"][0], 17.55), SP["B3"]], F, 0.15)
u8a = pad_pos(FPS["U8"], "2")
route("STROBE_1V8", [SP["B1"], (23.35, SP["B1"][1]), (23.35, 19.9), (28.3, 19.9), (28.3, u8a[1]), u8a], F, 0.15)
j2_3, j2_4, j2_5 = (pad_pos(FPS["J2"], str(k)) for k in (3, 4, 5))
route("TRIG_3V3", [u7a, (34.2, u7a[1]), (34.2, j2_3[1]), j2_3], F, 0.15)
u8b = pad_pos(FPS["U8"], "4")
route("STROBE_3V3", [u8b, (35.6, u8b[1]), (35.6, j2_4[1]), j2_4], F, 0.15)

# ---- XSHUTDN path ----
via((22.45, 33.22), "XS_IN_3V3")
route("XS_IN_3V3", [JP["17"], (22.6, JP["17"][1]), (22.6, 34.55), (22.45, 34.55), (22.45, 33.22)], F, 0.15)
route("XS_IN_3V3", [(22.45, 33.22), (16.6, 33.22), (16.6, 33.2), (9.7, 33.2)], IN2, 0.15)
via((9.7, 33.2), "XS_IN_3V3")
u9a = pad_pos(FPS["U9"], "2")
route("XS_IN_3V3", [(9.7, 33.2), (9.7, u9a[1]), u9a], F, 0.15)
route("XS_IN_3V3", [(22.45, 33.22), (22.45, 34.12), (24.1, 34.12)], B, 0.15)
via((24.1, 34.12), "XS_IN_3V3")
route("XS_IN_3V3", [(24.1, 34.12), (27.95, 34.12), (27.95, 34.2)], IN2, 0.15)
via((27.95, 34.2), "XS_IN_3V3")
route("XS_IN_3V3", [(27.95, 34.2), (29.08, 34.2), (29.08, 34.05)], B, 0.15)
via((29.08, 34.05), "XS_IN_3V3")
route("XS_IN_3V3", [(29.08, 34.05), (30.35, 34.05), (30.35, 34.15)], IN2, 0.15)
via((30.35, 34.15), "XS_IN_3V3")
route("XS_IN_3V3", [(30.35, 34.15), (36.2, 34.15), (36.2, j2_5[1]), j2_5], B, 0.15)
u9b = pad_pos(FPS["U9"], "4")
sj2_1, sj2_2, sj2_3 = (pad_pos(FPS["SJ2"], str(k)) for k in (1, 2, 3))
route("XS_T45", [u9b, (17.5, u9b[1]), (17.5, sj2_1[1]), sj2_1], F, 0.15)
via((14.35, 21.9), "XSHUTDN")
route("XSHUTDN", [sj2_2, (14.35, sj2_2[1]), (14.35, 21.9)], F, 0.15)
route("XSHUTDN", [(14.35, 21.9), (14.35, 18.2), (18.78, 18.2)], B, 0.15)
via((18.78, 18.2), "XSHUTDN")
route("XSHUTDN", [(18.78, 18.2), SP["B7"]], F, 0.15)
route("XSHUTDN", [sj2_2, (15.0, sj2_2[1])], F, 0.15)
via((15.0, sj2_2[1]), "XSHUTDN")
route("XSHUTDN", [(15.0, sj2_2[1]), (14.9, sj2_2[1]), (14.9, 28.6), (pad_pos(FPS["R9"], "1")[0], 28.6)], B, 0.15)
via((pad_pos(FPS["R9"], "1")[0], 28.6), "XSHUTDN")
route("XSHUTDN", [(pad_pos(FPS["R9"], "1")[0], 28.6), pad_pos(FPS["R9"], "1")], F, 0.15)
# XS_RC cluster (south column at x=13.4, east along y=21.2 into SJ2 pad3)
route("XS_RC", [r6p2, (13.4, r6p2[1]), (13.4, 23.5)], F, 0.1)
route("XS_RC", [(13.4, 22.05), (13.35, 22.05), (13.35, 22.3)], F, 0.1)
via((13.35, 22.3), "XS_RC")
route("XS_RC", [(13.35, 22.3), (14.85, 22.3)], B, 0.1)
via((14.85, 22.3), "XS_RC")
route("XS_RC", [(14.85, 22.3), (17.8, 22.3), (17.8, sj2_3[1]), sj2_3], F, 0.1)
route("XS_RC", [(13.4, pad_pos(FPS["R7"], "1")[1]), pad_pos(FPS["R7"], "1")], F, 0.1)
route("XS_RC", [(13.4, pad_pos(FPS["C3"], "1")[1]), pad_pos(FPS["C3"], "1")], F, 0.1)
# OTPPGM pull-down (F north at x=21.3, In2 east at y=18.0, F south into R1 pin1)
route("OTPPGM", [SP["A2"], (21.3, SP["A2"][1]), (21.3, 17.95)], F, 0.1)
via((21.3, 17.95), "OTPPGM")
route("OTPPGM", [(21.3, 17.95), (26.9, 17.95)], IN2, 0.1)
via((26.9, 17.95), "OTPPGM")
route("OTPPGM", [(26.9, 17.95), (26.9, 18.9), pad_pos(FPS["R1"], "1")], F, 0.1)


# ---- board outline, GND zones, silk ----
for a, b in [((0, 0), (40, 0)), ((40, 0), (40, 40)), ((40, 40), (0, 40)), ((0, 40), (0, 0))]:
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
    s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    board.Add(s)
for layer in (F, IN1, IN4, B):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNetCode(nets["GND"])
    z.SetLocalClearance(MM(0.09))
    z.SetMinThickness(MM(0.09))
    try:
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    except Exception:
        pass
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for (cx, cy) in [(0.3, 0.3), (39.7, 0.3), (39.7, 39.7), (0.3, 39.7)]:
        chain.Append(MM(cx), MM(cy))
    chain.SetClosed(True)
    z.Outline().AddOutline(chain)
    board.Add(z)


def silk(text, pos, size=0.9):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pcbnew.VECTOR2I(MM(pos[0]), MM(pos[1])))
    t.SetLayer(pcbnew.F_SilkS)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    board.Add(t)


silk("SC035HGS SENSOR v0", (5.6, 1.6), 1.1)
silk("SJ1 XO/HOST", (27.6, 16.9), 0.8)
silk("SJ2 HOST/RC", (2, 30.2), 0.8)
silk("VREF CAPS TBD", (2, 17.6), 0.85)
silk("J1 PIN1", (11.8, 33.6), 0.85)

# move visible reference fields off pads / away from neighbours
for _ref, _pos in {"U1": (20.04, 16.55), "U7": (32.6, 22.6), "U8": (31.5, 32.3), "U9": (9.8, 24.3)}.items():
    _fp = FPS[_ref]
    _fp.Reference().SetPosition(pcbnew.VECTOR2I(MM(_pos[0]), MM(_pos[1])))

ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.09)
ds.m_ViasMinSize = MM(0.35)
ds.m_ViasMinAnnularWidth = MM(0.05)
ds.m_ViasMinDrill = MM(0.2)
ds.m_MinClearance = MM(0.09)
board.Save(os.path.join(HERE, PROJ + ".kicad_pcb"))
# fresh BOARD() drops m_ViasMinAnnularWidth on Save (KiCad 10 quirk):
# reload, set, re-save so the 0.05 annular rule (JLC POFV 0.2/0.35) persists
_b2 = pcbnew.LoadBoard(os.path.join(HERE, PROJ + ".kicad_pcb"))
_b2.GetDesignSettings().m_ViasMinAnnularWidth = MM(0.05)
_b2.Save(os.path.join(HERE, PROJ + ".kicad_pcb"))
print("pcb written")

pro = {
    "board": {"design_settings": {"defaults": {}, "rules": {
        "min_track_width": 0.09, "min_via_diameter": 0.3, "min_via_drill": 0.2, "min_via_annular_width": 0.05,
        "min_through_hole_diameter": 0.2, "min_microvia_diameter": 0.3,
        "min_microvia_drill": 0.1, "min_hole_clearance": 0.1,
        "min_hole_to_hole": 0.15}}, "layer_presets": [], "viewports": []},
    "boards": [], "cvpcb": {"equivalence_files": []},
    "erc": {"erc_exclusions": [], "meta": {"version": 0}, "pin_map": [], "rule_severities": {}},
    "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
    "meta": {"filename": PROJ + ".kicad_pro", "version": 1},
    "net_settings": {"classes": [{"bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.15,
                                  "diff_pair_via_gap": 0.15, "diff_pair_width": 0.1,
                                  "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": "Default",
                                  "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                                  "track_width": 0.1, "via_diameter": 0.5, "via_drill": 0.25,
                                  "wire_width": 6}], "meta": {"version": 3}, "net_colors": None,
                     "netclass_assignments": None, "netclass_patterns": []},
    "pcbnew": {"last_paths": {"gencad": "", "idf": "", "netlist": "", "netlist": "", "plot": "", "pos_files": "", "specctra_dsn": "", "step": "", "svg": "", "vrml": ""}, "page_layout_descr_file": ""},
    "schematic": {"annotate_start_num": 0, "drawing": {}, "legacy_lib_dir": "", "legacy_lib_list": [], "meta": {"version": 1}, "pin_symbol_size": 0, "text_offset_ratio": 0.08},
    "text_variables": {},
}
open(os.path.join(HERE, PROJ + ".kicad_pro"), "w").write(json.dumps(pro, indent=1))
with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
    f.write("(fp_lib_table\n  (version 7)\n")
    f.write('  (lib (name "custom") (type "KiCad") (uri "${KIPRJMOD}/custom.pretty") (options "") (descr ""))\n')
    for n in ("Connector_FFC-FPC", "Package_TO_SOT_SMD", "Resistor_SMD", "Capacitor_SMD",
              "Oscillator", "Connector_PinHeader_2.54mm", "MountingHole"):
        f.write('  (lib (name "%s") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/%s.pretty") (options "") (descr ""))\n' % (n, n))
    f.write(")\n")
with open(os.path.join(HERE, "netlist.txt"), "w") as f:
    f.write("SC035HGS sensor board v0 - nets by component pin (design intent)\n\n")
    by_net = {}
    for ref, m in NETMAP.items():
        for pin, n in m.items():
            by_net.setdefault(n, []).append("%s.%s" % (ref, pin))
    for n in ALL_NETS:
        f.write("%-12s: %s\n" % (n, " ".join(sorted(by_net.get(n, [])))))
print("project written")
