#!/usr/bin/env python3
"""Generate the SC035HGS module-adapter board KiCad project (v0).

Adapts an IADIY MCM03M180M7 camera module (SmartSens SC035HGS,
24-pin 0.5mm FPC, pinout published in the module datasheet) to the
Waveshare ESP32-P4-POE-ETH (32088) 22-pin 0.5mm MIPI-CSI connector
(Raspberry Pi 5 style pinout). Alternative to the bare-sensor board:
no WLCSP fanout, the module carries the sensor.

Circuit (see DESIGN.md):
  J1 24-pin FPC (module) <-> J2 22-pin FPC (host): MIPI 2-lane direct
  3x TLV702 LDO (DOVDD 1.8 / DVDD 1.5 / AVDD 2.8) fed from host +3V3,
    RC-delayed EN chain DOVDD -> DVDD -> AVDD (module rails are
    external-input, sequencing is this board's job)
  XO 24MHz on board -> module MCLK (pin 21); solder jumper SJ1 can
    select the host clock on J2 pin18 instead
  I2C level shift 2x BSS138 (3.3V host <-> 1.8V module)
  TRIG via SN74LVC1T45 (3.3V -> 1.8V), input on aux header J3 pin3
    (the 22-pin CSI connector has no trigger pin)
  PWDN (= sensor XSHUTDN) via SN74LVC1T45 from host J2 pin17 / J3 pin5;
    solder jumper SJ2 can select an autonomous AVDD RC delay node
    instead; 10k pull-down keeps the module shut down at power-up
  NOTE: the module FPC does not bring out the sensor LED STROBE.

Board: 30x30mm, 4-layer (F / GND / In2 / B).

Run with the KiCad-bundled python:
  KICAD_SHARE=<share> <kicad python3> build_design.py
"""
import json
import math
import os
import re
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "SC035HGS_adapter"
KICAD_SHARE = os.environ.get("KICAD_SHARE", "/usr/share/kicad")
SYM_DIR = os.path.join(KICAD_SHARE, "symbols")
FP_DIR = os.path.join(KICAD_SHARE, "footprints")


def U():
    return str(uuid.uuid4())


def fmt(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# ---------------------------------------------------------------- symbols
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


SYMS = {}
SYMS["CONN24"], P_CONN24 = box_symbol(
    "CONN24", "J",
    [(str(k), "P%d" % k) for k in range(1, 13)],
    [(str(k), "P%d" % k) for k in range(13, 25)], 6.35)
SYMS["CONN22"], P_CONN22 = box_symbol(
    "CONN22", "J",
    [(str(k), "P%d" % k) for k in range(1, 12)],
    [(str(k), "P%d" % k) for k in range(12, 23)], 6.35)
SYMS["LDO5"], P_LDO = box_symbol("LDO5", "U", [("1", "IN"), ("3", "EN")],
                                 [("5", "OUT"), ("4", "NC"), ("2", "GND")], 5.08)
SYMS["T45"], P_T45 = box_symbol("T45", "U", [("1", "VCCA"), ("2", "A"), ("3", "DIR")],
                                [("6", "VCCB"), ("4", "B"), ("5", "GND")], 5.08)
SYMS["NMOS"], P_NMOS = box_symbol("NMOS", "Q", [("1", "G")],
                                  [("3", "D"), ("2", "S")], 5.08)
SYMS["XO4"], P_XO = box_symbol("XO4", "Y", [("1", "OE"), ("2", "GND")],
                               [("4", "VDD"), ("3", "OUT")], 5.08)
SYMS["HDR5"], P_HDR5 = box_symbol("HDR5", "J",
                                  [(str(k), "P%d" % k) for k in range(1, 6)], [], 5.08)
SYMS["RC2"], P_RC2 = box_symbol("RC2", "R", [("1", "1")], [("2", "2")], 2.54)
SYMS["SJ3"], P_SJ3 = box_symbol("SJ3", "SJ", [("1", "A"), ("2", "COM"), ("3", "B")], [], 5.08)
PINS_OF = {"CONN24": P_CONN24, "CONN22": P_CONN22, "LDO5": P_LDO, "T45": P_T45,
           "NMOS": P_NMOS, "XO4": P_XO, "HDR5": P_HDR5, "RC2": P_RC2, "SJ3": P_SJ3}

# ---------------------------------------------------------------- parts
SOT235 = ("Package_TO_SOT_SMD", "SOT-23-5")
SOT236 = ("Package_TO_SOT_SMD", "SOT-23-6")
SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
R0603 = ("Resistor_SMD", "R_0603_1608Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0402 = ("Capacitor_SMD", "C_0402_1005Metric")

PARTS = {
    "J1": ("CONN24", "MODULE 24p F32Q (IADIY MCM03M180M7)",
           ("Connector_FFC-FPC", "Amphenol_F32Q-1A7x1-11024_1x24-1MP_P0.5mm_Horizontal")),
    "J2": ("CONN22", "HOST CSI 22p F32Q (Pi5 style)",
           ("Connector_FFC-FPC", "Amphenol_F32Q-1A7x1-11022_1x22-1MP_P0.5mm_Horizontal")),
    "J3": ("HDR5", "AUX TRIG/PWDN", ("Connector_PinHeader_2.54mm", "PinHeader_1x05_P2.54mm_Vertical")),
    "U1": ("LDO5", "TLV70228 AVDD", SOT235),
    "U2": ("LDO5", "TLV70218 DOVDD", SOT235),
    "U3": ("LDO5", "TLV70215 DVDD", SOT235),
    "U4": ("T45", "LVC1T45 TRIG", SOT236),
    "U5": ("T45", "LVC1T45 PWDN", SOT236),
    "Q1": ("NMOS", "BSS138 SDA", SOT23),
    "Q2": ("NMOS", "BSS138 SCL", SOT23),
    "Y1": ("XO4", "XO 24MHz 3225", ("Oscillator", "Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm")),
    "SJ1": ("SJ3", "MCLK SEL", ("custom", "SJ_1x03")),
    "SJ2": ("SJ3", "PWDN SEL", ("custom", "SJ_1x03")),
    "R2": ("RC2", "10k SDA PU 1V8", R0603),
    "R3": ("RC2", "10k SCL PU 1V8", R0603),
    "R4": ("RC2", "10k EN_DVDD", R0603),
    "R5": ("RC2", "10k EN_AVDD", R0603),
    "R6": ("RC2", "18k PWDN_RC", R0603),
    "R7": ("RC2", "33k PWDN_RC", R0603),
    "R8": ("RC2", "10k XO OE PU", R0603),
    "R9": ("RC2", "10k PWDN PD", R0603),
    "C1": ("RC2", "1uF EN_DVDD dly", C0603),
    "C2": ("RC2", "1uF EN_AVDD dly", C0603),
    "C3": ("RC2", "1uF PWDN_RC dly", C0603),
    "C20": ("RC2", "10uF AVDD", C0603),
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
# J1 = module FPC (IADIY MCM03M180M7 datasheet pin table, 2026-11-30):
#   2 TRIG, 3 PWDN, 5 SDA, 6 SCL, 9/10 D0, 11/12 D1, 18/19 CLK,
#   21 MCLK, 22 DOVDD 1.8V, 23 DVDD 1.5V, 24 AVDD 2.8V, GND 7/8/17/20
# J2 = host CSI 22p (Pi 5 style): 17 IO0 -> PWDN in, 18 IO1 -> clock alt
NETMAP = {
    "J1": {"2": "TRIG_1V8", "3": "PWDN", "5": "SDA_1V8", "6": "SCL_1V8",
           "7": "GND", "8": "GND", "9": "MD0N", "10": "MD0P", "11": "MD1N",
           "12": "MD1P", "17": "GND", "18": "MCN", "19": "MCP", "20": "GND",
           "21": "MCLK", "22": "DOVDD", "23": "DVDD", "24": "AVDD"},
    "J2": {"1": "GND", "2": "MD0N", "3": "MD0P", "4": "GND", "5": "MD1N",
           "6": "MD1P", "7": "GND", "8": "MCN", "9": "MCP", "10": "GND",
           "13": "GND", "16": "GND", "17": "PWDN_IN_3V3", "18": "IO1_CLK",
           "19": "GND", "20": "SCL_3V3", "21": "SDA_3V3", "22": "+3V3"},
    "J3": {"1": "+3V3", "2": "GND", "3": "TRIG_3V3", "5": "PWDN_IN_3V3"},
    "U1": {"1": "+3V3", "2": "GND", "3": "EN_AVDD", "5": "AVDD"},
    "U2": {"1": "+3V3", "2": "GND", "3": "+3V3", "5": "DOVDD"},
    "U3": {"1": "+3V3", "2": "GND", "3": "EN_DVDD", "5": "DVDD"},
    "Y1": {"1": "XO_OE", "2": "GND", "3": "XO_OUT", "4": "+3V3"},
    "Q1": {"1": "DOVDD", "2": "SDA_1V8", "3": "SDA_3V3"},
    "Q2": {"1": "DOVDD", "2": "SCL_1V8", "3": "SCL_3V3"},
    "U4": {"1": "+3V3", "2": "TRIG_3V3", "3": "+3V3", "4": "TRIG_1V8",
           "5": "GND", "6": "DOVDD"},
    "U5": {"1": "+3V3", "2": "PWDN_IN_3V3", "3": "+3V3", "4": "PWDN_T45",
           "5": "GND", "6": "DOVDD"},
    "SJ1": {"1": "XO_OUT", "2": "MCLK", "3": "IO1_CLK"},
    "SJ2": {"1": "PWDN_T45", "2": "PWDN", "3": "PWDN_RC"},
    "R2": {"1": "DOVDD", "2": "SDA_1V8"},
    "R3": {"1": "DOVDD", "2": "SCL_1V8"},
    "R4": {"1": "DOVDD", "2": "EN_DVDD"},
    "R5": {"1": "DVDD", "2": "EN_AVDD"},
    "R6": {"1": "AVDD", "2": "PWDN_RC"},
    "R7": {"1": "PWDN_RC", "2": "GND"},
    "R8": {"1": "+3V3", "2": "XO_OE"},
    "R9": {"1": "PWDN", "2": "GND"},
    "C1": {"1": "EN_DVDD", "2": "GND"},
    "C2": {"1": "EN_AVDD", "2": "GND"},
    "C3": {"1": "PWDN_RC", "2": "GND"},
    "C20": {"1": "AVDD", "2": "GND"},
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
    "J1": ("1", (25, 65), 0),
    "J2": ("1", (235, 190), 0),
    "J3": ("1", (235, 65), 0),
    "U2": ("1", (55, 35), 0),
    "U3": ("1", (105, 35), 0),
    "U1": ("1", (155, 35), 0),
    "Y1": ("1", (215, 35), 0),
    "SJ1": ("2", (190, 82), 0),
    "Q1": ("1", (55, 150), 0),
    "Q2": ("1", (55, 178), 0),
    "U5": ("1", (215, 95), 0),
    "SJ2": ("2", (190, 108), 0),
    "U4": ("1", (215, 125), 0),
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
sch.append('  (title_block (title "SC035HGS module adapter - IADIY MCM03M180M7 24p to Pi22 CSI, 3-rail LDO sequence, XO MCLK, TRIG/PWDN translators") (date "2026-11-30") (rev "0"))')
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

# netlist.txt (design intent, same format as the sensor board)
_by_net = {}
for ref, tab in NETMAP.items():
    for num, net in tab.items():
        _by_net.setdefault(net, []).append("%s.%s" % (ref, num))
with open(os.path.join(HERE, "netlist.txt"), "w") as f:
    f.write("SC035HGS adapter board v0 - nets by component pin (design intent)\n\n")
    for net in ALL_NETS:
        f.write("%-12s: %s\n" % (net, " ".join(sorted(_by_net[net]))))
print("netlist written")

# ---------------------------------------------------------------- pcb
import pcbnew
MM = pcbnew.FromMM

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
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
    if ref[0] in "RCQY" or ref.startswith("MH") or ref.startswith("SJ"):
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


def via(pos, net, w=0.4, drill=0.2):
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
    "J1": ((15, 1.8), 180),
    "J2": ((15, 28.2), 0),
    "J3": ((2.2, 9), 0),
    "U1": ((5.5, 8), 0), "U3": ((10.5, 8), 0), "U2": ((15.5, 8), 0),
    "Y1": ((24.5, 8), 0),
    "SJ1": ((17.9, 14.6), 0),
    "U4": ((26, 13), 0), "U5": ((26, 18.5), 180),
    "SJ2": ((21, 17.5), 90),
    "Q1": ((20.2, 22.5), 0), "Q2": ((25.6, 22.5), 0),
    "R2": ((22.6, 22.3), 0), "R3": ((21.9, 14.8), 0),
    "R4": ((19.3, 6.6), 0), "R5": ((9.8, 13.0), 0),
    "R6": ((13.5, 17.8), 0), "R7": ((14.9, 20.6), 0),
    "R8": ((27.0, 15.6), 180), "R9": ((21.9, 23.6), 0),
    "C1": ((21.3, 7.9), 0), "C2": ((5.2, 16.8), 0), "C3": ((15.6, 22.0), 0),
    "C20": ((4.6, 17.9), 0), "C22": ((8.5, 14.5), 0),
    "C23": ((27.3, 21.3), 0), "C24": ((12.9, 14.5), 0),
    "C30": ((20.4, 12.6), 0), "C31": ((5.5, 11.5), 0),
    "C32": ((17.6, 12.2), 0), "C33": ((9.6, 10.6), 0),
    "C40": ((20.6, 10.9), 180), "C41": ((16.0, 23.9), 180),
}
for ref, (sym, val, fp) in PARTS.items():
    pos, rot = PLACE[ref]
    FPS[ref] = add_fp(fp[0], fp[1], ref, val, pos, rot, NETMAP.get(ref))

for i, (x, y) in enumerate([(3, 3), (27, 3), (3, 27), (27, 27)], 1):
    add_fp("MountingHole", "MountingHole_2.2mm_M2", "MH%d" % i, "M2", (x, y))

MP = {str(k): pad_pos(FPS["J1"], str(k)) for k in range(1, 25)}
HP = {str(k): pad_pos(FPS["J2"], str(k)) for k in range(1, 23)}
print("J1 module pad1", MP["1"], "pad24", MP["24"], "pad2", MP["2"], "pad21", MP["21"])
print("J2 host pad1", HP["1"], "pad22", HP["22"])
print("J3 pin1", pad_pos(FPS["J3"], "1"), "pin5", pad_pos(FPS["J3"], "5"))
for _r in ("U1", "U2", "U3", "U4", "U5", "Q1", "Q2", "Y1", "SJ1", "SJ2"):
    print(_r, {n: pad_pos(FPS[_r], n) for n in NETMAP[_r]})

F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu

def P2(ref, num):
    return pad_pos(FPS[ref], num)


# ---- MIPI (module J1 y=4.7 -> host J2 y=25.3) ----
# J1 rotated 180 flips the whole lane order vs J2: pairs swap places
# mid-board. F carriers: MD1P, MCP. B carriers: MD0P, MD1N, MCN.
# MD0N starts on F, dives to B to cross under MD1P, resurfaces west.
route("MD0N", [MP["9"], (17.9, 7.0), (16.3, 8.2), (15.9, 8.45), (15.2, 12.9)], F, 0.1)
via((15.2, 12.9), "MD0N")
route("MD0N", [(15.2, 12.9), (13.6, 16.5), (12.9, 20.6), (10.9, 21.5)], B, 0.1)
via((10.9, 21.5), "MD0N")
route("MD0N", [(10.9, 21.5), (10.35, 22.8), HP["2"]], F, 0.1)
route("MD0P", [MP["10"], (16.45, 5.9), (17.9, 6.3), (18.7, 9.6), (19.3, 10.1)], F, 0.1)
via((19.3, 10.1), "MD0P")
route("MD0P", [(19.3, 10.1), (17.2, 12.2), (15.3, 13.5), (14.6, 17.6), (14.3, 20.9), (13.1, 21.5), (11.6, 23.9)], B, 0.1)
via((11.6, 23.9), "MD0P")
route("MD0P", [(11.6, 23.9), (10.9, 24.3), (10.4, 24.6), HP["3"]], F, 0.1)
route("MD1P", [MP["12"], (16.0, 7.6), (15.3, 8.3)], F, 0.1)
via((15.3, 8.3), "MD1P")
route("MD1P", [(15.3, 8.3), (14.5, 10.6), (13.8, 14.2), (14.1, 17.2), (13.5, 20.8), (13.3, 22.0), (12.9, 23.2)], B, 0.1)
via((12.9, 23.2), "MD1P")
route("MD1P", [(12.9, 23.2), HP["6"]], F, 0.1)
route("MD1N", [MP["11"], (15.75, 5.5)], F, 0.1)
via((15.75, 5.5), "MD1N")
route("MD1N", [(15.75, 5.5), (14.7, 10), (14.1, 15.0), (12.7, 19.5), (11.5, 22.5), (11.0, 23.6)], B, 0.1)
via((11.0, 23.6), "MD1N")
route("MD1N", [(11.0, 23.6), HP["5"]], F, 0.1)
route("MCP", [MP["19"], (13.9, 10.9), (14.3, 11.6), (14.9, 14.8), (14.8, 17.6), (14.1, 19.6), (13.5, 22.5), HP["9"]], F, 0.1)
route("MCN", [MP["18"], (12.75, 6.3)], F, 0.1)
via((12.75, 6.3), "MCN")
route("MCN", [(12.75, 6.3), (13.3, 9.3), (15.6, 10.9), (16.0, 11.5), (16.3, 18.6), (14.2, 22.9), (13.0, 23.7)], B, 0.1)
via((13.0, 23.7), "MCN")
route("MCN", [(13.0, 23.7), HP["8"]], F, 0.1)

# ---- +3V3 distribution (In2 trunk, via taps) ----
route("+3V3", [HP["22"], (20.25, 23.9)], F, 0.25)
via((20.25, 23.9), "+3V3")
route("+3V3", [(20.25, 23.9), (21.3, 22.6), (23.0, 21.3), (24.6, 19.0), (24.2, 18), (24.2, 10.6), (21, 8.5), (18, 7.0), (5.2, 7.0), (2.2, 7.6), (2.2, 9.0)], IN2, 0.25)
via((16.2, 7.9), "+3V3")
route("+3V3", [(18, 7.0), (16.2, 7.9)], IN2, 0.2)
route("+3V3", [(16.2, 7.9), (15.5, 7.05), P2("U2", "1")], F, 0.25)
via((8.2, 7.0), "+3V3")
route("+3V3", [(8.2, 7.0), (8.9, 7.3), P2("U3", "1")], F, 0.25)
route("+3V3", [(5.2, 7.0), (5.6, 7.6)], IN2, 0.2)
via((5.6, 7.6), "+3V3")
route("+3V3", [(5.6, 7.6), P2("U1", "1")], F, 0.25)
route("+3V3", [P2("U2", "1"), (13.15, 7.35)], F, 0.25)
via((13.15, 7.35), "+3V3")
route("+3V3", [(13.15, 7.35), (13.9, 8.9)], B, 0.15)
via((13.9, 8.9), "+3V3")
route("+3V3", [(13.9, 8.9), P2("U2", "3")], F, 0.25)
via((24.2, 10.6), "+3V3")
route("+3V3", [(24.2, 10.6), (25.5, 8.0), (24.9, 5.6)], IN2, 0.2)
via((24.9, 5.6), "+3V3")
route("+3V3", [(24.9, 5.6), P2("Y1", "4")], F, 0.2)
route("+3V3", [(24.2, 10.6), (24.35, 10.45), (23.6, 11.5), (21.6, 10.5), P2("C40", "1")], F, 0.15)
route("+3V3", [(24.2, 10.6), (24.2, 18), (25.3, 16.9)], IN2, 0.2)
via((25.3, 16.9), "+3V3")
via((24.9, 14.9), "+3V3")
route("+3V3", [(24.2, 18), (24.2, 14.9), (24.9, 14.9)], IN2, 0.2)
route("+3V3", [(24.9, 14.9), (26.0, 13.9), (26.0, 12.2), P2("U4", "1")], F, 0.15)
route("+3V3", [(26.0, 13.2), (26.3, 14.3), P2("U4", "3")], F, 0.15)
route("+3V3", [(24.9, 14.9), (27.3, 14.9), P2("R8", "1")], F, 0.15)
route("+3V3", [(25.3, 16.9), (26.4, 16.8), P2("U5", "3")], F, 0.15)
route("+3V3", [P2("U5", "3"), (28.3, 17.55), (28.3, 19.45), P2("U5", "1")], F, 0.15)
route("+3V3", [(21, 8.5), (17.6, 10.2)], IN2, 0.2)
via((17.6, 10.2), "+3V3")
route("+3V3", [(17.6, 10.2), (19.0, 10.9), (21.3, 10.2)], B, 0.15)
via((21.3, 10.2), "+3V3")
route("+3V3", [(21.3, 10.2), (20.0, 12.2), P2("C30", "1")], F, 0.15)
via((20.45, 23.6), "+3V3")
route("+3V3", [(20.25, 23.9), (20.45, 23.6)], IN2, 0.15)
route("+3V3", [(20.45, 23.6), (20.2, 24.4), (19.0, 24.3), (18.9, 23.7), (17.9, 23.9), (17.6, 24.2), P2("C41", "1")], F, 0.2)

# ---- LDO outputs -> module power pins ----
route("AVDD", [P2("U1", "5"), (7.6, 5.6), MP["24"]], F, 0.25)
via((6.9, 6.5), "AVDD")
route("AVDD", [(6.9, 6.5), (5.9, 9.8), (5.6, 12.9)], B, 0.2)
via((5.6, 12.9), "AVDD")
route("AVDD", [(5.6, 12.9), P2("C31", "1")], F, 0.2)
route("AVDD", [(5.6, 12.9), (3.3, 13.2)], B, 0.2)
via((3.3, 13.2), "AVDD")
route("AVDD", [(3.3, 13.2), (3.5, 14.6), P2("C20", "1")], F, 0.2)
route("AVDD", [(5.6, 12.9), (7.5, 14.5), (10.2, 17.6), (10.5, 20.6)], B, 0.15)
via((10.5, 20.6), "AVDD")
route("AVDD", [(10.5, 20.6), (12.4, 19.7), P2("R6", "1")], F, 0.15)
route("DVDD", [P2("U3", "5"), (11.9, 5.9), (10.7, 6.3), (10.6, 5.45), MP["23"]], F, 0.25)
via((11.9, 5.9), "DVDD")
route("DVDD", [(11.9, 5.9), (10.9, 8.6), (9.7, 12.9)], B, 0.2)
via((9.7, 12.9), "DVDD")
route("DVDD", [(9.7, 12.9), P2("C33", "1")], F, 0.2)
route("DVDD", [(9.7, 12.9), (8.6, 13.0)], B, 0.2)
via((8.6, 13.0), "DVDD")
route("DVDD", [(8.6, 13.0), P2("C22", "1")], F, 0.2)
route("DVDD", [(11.9, 5.9), (12.3, 6.6)], IN2, 0.15)
via((12.3, 6.6), "DVDD")
route("DVDD", [(12.3, 6.6), (12.75, 9.0), (11.0, 11.9), (10.5, 11.3), P2("R5", "1")], F, 0.15)
route("DOVDD", [(17.9, 6.2), P2("U2", "5")], F, 0.25)
via((17.9, 6.2), "DOVDD")
via((15.9, 6.55), "DOVDD")
route("DOVDD", [(15.9, 6.55), P2("R4", "1")], F, 0.15)
route("DOVDD", [(17.9, 6.2), (15.9, 6.55), (13, 5.9), (12.2, 5.05), (10.05, 5.5)], IN2, 0.25)
via((10.05, 5.5), "DOVDD")
route("DOVDD", [(10.05, 5.5), MP["22"]], F, 0.25)
route("DOVDD", [(17.9, 6.2), (15.6, 10.9), (13.7, 12.3)], IN2, 0.2)
via((13.7, 12.3), "DOVDD")
route("DOVDD", [(13.7, 12.3), (15.5, 13.6), P2("C32", "1")], F, 0.15)
route("DOVDD", [(13.7, 12.3), (13.5, 12.6), (11.4, 12.9)], IN2, 0.15)
via((11.4, 12.9), "DOVDD")
route("DOVDD", [(11.4, 12.9), P2("C24", "1")], F, 0.15)
route("DOVDD", [(13.7, 12.3), (16.3, 13.0)], IN2, 0.15)
via((16.3, 13.0), "DOVDD")
route("DOVDD", [(16.3, 13.0), (17.6, 15.8), (18.3, 16.4)], B, 0.15)
via((18.3, 16.4), "DOVDD")
route("DOVDD", [(18.3, 16.4), (20.5, 16.5), (22.8, 17.8), (23.5, 18.6), (24.3, 20.6)], IN2, 0.2)
route("DOVDD", [(24.3, 20.6), (26.3, 20.8)], IN2, 0.15)
via((26.3, 20.8), "DOVDD")
route("DOVDD", [(26.3, 20.8), P2("C23", "1")], F, 0.15)
route("DOVDD", [(20.5, 16.5), (21.9, 14.9)], IN2, 0.15)
via((21.9, 14.9), "DOVDD")
route("DOVDD", [(21.9, 14.9), (25.6, 13.0), (26.8, 11.9)], B, 0.15)
via((26.8, 11.9), "DOVDD")
route("DOVDD", [(26.8, 11.9), P2("U4", "6")], F, 0.15)
route("DOVDD", [(23.5, 18.6), (24.3, 20.6), (21.9, 20.54), (20.4, 20.75)], IN2, 0.15)
via((23.2, 18.9), "DOVDD")
route("DOVDD", [(22.8, 17.8), (23.2, 18.9)], IN2, 0.15)
route("DOVDD", [(23.2, 18.9), (24.9, 20.1), P2("Q2", "1")], F, 0.15)
route("DOVDD", [(24.9, 20.1), P2("U5", "6")], F, 0.15)
route("DOVDD", [(22.8, 17.8), (22.6, 18.6)], IN2, 0.15)
via((22.6, 18.6), "DOVDD")
route("DOVDD", [(22.6, 18.6), (22.5, 16.3), P2("R3", "1")], F, 0.15)
via((21.7, 19.9), "DOVDD")
route("DOVDD", [(21.9, 20.54), (21.7, 19.9)], IN2, 0.15)
route("DOVDD", [(21.7, 19.9), (22.3, 21.4), P2("R2", "1")], F, 0.15)
via((20.4, 20.75), "DOVDD")
route("DOVDD", [(20.4, 20.75), (20.1, 21.9), P2("Q1", "1")], F, 0.15)

# ---- EN delay chain ----
route("EN_DVDD", [P2("R4", "2"), (18.5, 8.1)], F, 0.1)
via((15.9, 11.2), "EN_DVDD")
route("EN_DVDD", [(18.5, 8.1), (17.3, 8.3), (17.6, 10.5), (17.0, 11.05), (15.9, 11.2)], F, 0.1)
route("EN_DVDD", [(15.9, 11.2), (13.8, 11.3), (11.6, 10.9), (10.2, 9.3)], IN2, 0.1)
via((10.2, 9.3), "EN_DVDD")
route("EN_DVDD", [(10.2, 9.3), P2("U3", "3")], F, 0.1)
via((18.5, 8.1), "EN_DVDD")
route("EN_DVDD", [(18.5, 8.1), (21.6, 6.6)], B, 0.1)
via((21.6, 6.6), "EN_DVDD")
route("EN_DVDD", [(21.6, 6.6), P2("C1", "1")], F, 0.1)
route("EN_AVDD", [P2("R5", "2"), (11.9, 12.2), (11.9, 10.7), (10.9, 9.7), (9.3, 9.9), (7.7, 9.1)], F, 0.1)
route("EN_AVDD", [(7.7, 9.1), (6.3, 10.3), (4.9, 9.9), P2("U1", "3")], F, 0.1)
route("EN_AVDD", [(7.7, 9.1), (7.9, 11.5), (7.0, 13.8), (5.9, 15.3), (4.9, 15.9), P2("C2", "1")], F, 0.1)

# ---- I2C level shift ----
route("SDA_1V8", [MP["5"], (18.9, 9), (18.55, 12.6), (17.26, 13.2), (17.26, 19.6), (17.35, 21.5), (18.3, 23.3), P2("Q1", "2")], F, 0.1)
route("SDA_1V8", [(17.26, 19.6), (20.3, 19.6), (21.9, 20.6), P2("R2", "2")], F, 0.1)
route("SCL_1V8", [MP["6"], (20.9, 8.3), (20.45, 13.0), (19.7, 15.9), (19.55, 18.6), (22.2, 19.3), (24.9, 22.3), P2("Q2", "2")], F, 0.1)
route("SCL_1V8", [P2("R3", "2"), (23.6, 18.3), (24.18, 22.61)], F, 0.1)
route("SDA_3V3", [P2("Q1", "3"), (21.3, 24.0), (21.0, 25.0), (21.0, 26.9), (19.75, 26.9), HP["21"]], F, 0.15)
route("SCL_3V3", [P2("Q2", "3"), (26.4, 23.6)], F, 0.15)
via((26.4, 23.6), "SCL_3V3")
route("SCL_3V3", [(26.4, 23.6), (22, 23.9), (20.6, 25.6), (19.25, 26.9)], B, 0.15)
via((19.25, 26.9), "SCL_3V3")
route("SCL_3V3", [(19.25, 26.9), HP["20"]], F, 0.15)

# ---- TRIG (aux header J3 pin3, separate input) ----
route("TRIG_3V3", [(2.2, 14.08), (10, 13.9), (20, 13.2), (21.9, 13.6)], IN2, 0.15)
via((21.9, 13.6), "TRIG_3V3")
route("TRIG_3V3", [(21.9, 13.6), (22.7, 12.9), P2("U4", "2")], F, 0.15)
route("TRIG_1V8", [P2("U4", "4"), (27.9, 14.6)], F, 0.15)
via((27.9, 14.6), "TRIG_1V8")
route("TRIG_1V8", [(27.9, 14.6), (27.4, 11.8), (26.6, 10.4)], B, 0.15)
via((26.6, 10.4), "TRIG_1V8")
route("TRIG_1V8", [(26.6, 10.4), (25.2, 11.3), (23.9, 11.3), (22.6, 11.1), (21.3, 8.3), (19.9, 7.9), (19.7, 6.2), MP["2"]], F, 0.15)

# ---- PWDN (host J2 pin17 / aux J3 pin5 -> U5 -> SJ2 -> module pin3) ----
route("PWDN_IN_3V3", [(2.2, 19.16), (12, 20.3), (20, 22.0), (25.9, 19.6)], IN2, 0.15)
via((25.9, 19.6), "PWDN_IN_3V3")
route("PWDN_IN_3V3", [(25.9, 19.6), (26.3, 18.7), P2("U5", "2")], F, 0.15)
route("PWDN_IN_3V3", [(12, 20.3), (16.2, 20.9), (17.3, 24.5)], IN2, 0.15)
via((17.3, 24.5), "PWDN_IN_3V3")
route("PWDN_IN_3V3", [(17.3, 24.5), (17.9, 24.9), HP["17"]], F, 0.15)
route("PWDN_T45", [P2("U5", "4"), (24.0, 17.55), (23.4, 20.2), (21.6, 18.9), P2("SJ2", "1")], F, 0.15)
route("PWDN", [P2("SJ2", "2"), (22.9, 17.3), (23.6, 16.4), (22.9, 14.9), (22.1, 15.2), (22.3, 12.7), (21.4, 11.9), (20.55, 11.7), (19.9, 7), MP["3"]], F, 0.15)
route("PWDN", [P2("R9", "1"), (22.2, 22.7), (22.9, 22.9)], F, 0.1)
via((22.9, 22.9), "PWDN")
route("PWDN", [(22.9, 22.9), (20.2, 21.3)], B, 0.1)
via((20.2, 21.3), "PWDN")
route("PWDN", [(20.2, 21.3), (19.9, 17.6)], B, 0.1)
via((19.9, 17.6), "PWDN")
route("PWDN", [(19.9, 17.6), (21.4, 17.3), P2("SJ2", "2")], F, 0.1)
route("PWDN_RC", [P2("SJ2", "3"), (19.6, 15.7), (18.9, 15.9)], F, 0.1)
via((18.9, 15.9), "PWDN_RC")
route("PWDN_RC", [(18.9, 15.9), (17.9, 17.5), (16.9, 18.6)], B, 0.1)
via((16.9, 18.6), "PWDN_RC")
route("PWDN_RC", [(16.9, 18.6), P2("R6", "2")], F, 0.1)
route("PWDN_RC", [P2("R6", "2"), (13.6, 18.9), (12.95, 19.0), P2("R7", "1")], F, 0.1)
route("PWDN_RC", [P2("R7", "1"), (12.7, 21.8), (13.7, 23.3)], F, 0.1)
via((13.7, 23.3), "PWDN_RC")
route("PWDN_RC", [(13.7, 23.3), (14.3, 21.7)], B, 0.1)
via((14.3, 21.7), "PWDN_RC")
route("PWDN_RC", [(14.3, 21.7), P2("C3", "1")], F, 0.1)

# ---- MCLK / XO ----
route("XO_OUT", [P2("Y1", "3"), (24.9, 7.6)], F, 0.15)
via((24.9, 7.6), "XO_OUT")
route("XO_OUT", [(24.9, 7.6), (24.9, 11), (19.5, 11.9), (16.8, 15.3)], B, 0.15)
via((16.8, 15.3), "XO_OUT")
route("XO_OUT", [(16.8, 15.3), P2("SJ1", "1")], F, 0.15)
route("MCLK", [P2("SJ1", "2"), (17.75, 11.9), (16.2, 10.3), (13.2, 9.6)], F, 0.1)
via((13.2, 9.6), "MCLK")
route("MCLK", [(13.2, 9.6), (12.9, 9.9), (12.4, 10.6)], IN2, 0.1)
via((12.4, 10.6), "MCLK")
route("MCLK", [(12.4, 10.6), (12.5, 8.4), (11.5, 7.9), (10.2, 7.3), (10.35, 6.35)], F, 0.1)
via((10.35, 6.35), "MCLK")
route("MCLK", [(10.35, 6.35), (11.3, 5.55)], IN2, 0.1)
via((11.3, 5.55), "MCLK")
route("MCLK", [(11.3, 5.55), (11.15, 6.1), (10.75, 5.9), MP["21"]], F, 0.1)
route("IO1_CLK", [HP["18"], (18.25, 24.3)], F, 0.15)
via((18.25, 24.3), "IO1_CLK")
route("IO1_CLK", [(18.25, 24.3), (18.1, 19.5), (17.6, 15.6), (18.9, 17.9)], B, 0.15)
via((18.9, 17.9), "IO1_CLK")
route("IO1_CLK", [(18.9, 17.9), (19.9, 16.2), (20.3, 15.1), P2("SJ1", "3")], F, 0.15)
route("XO_OE", [P2("R8", "2"), (24.6, 16.6), (23.2, 14.6), (23.35, 11.9), (22.5, 9.7), P2("Y1", "1")], F, 0.1)

# ---- GND stitching ----
for _p in ((6, 21.5), (28.5, 21.5), (18.6, 19.3), (28.6, 15.8)):
    via(_p, "GND")

# ---- board outline, GND zones, silk ----
for a, b in [((0, 0), (30, 0)), ((30, 0), (30, 30)), ((30, 30), (0, 30)), ((0, 30), (0, 0))]:
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
    s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.1))
    board.Add(s)
for layer in (F, IN1, B):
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
    for (cx, cy) in [(0.3, 0.3), (29.7, 0.3), (29.7, 29.7), (0.3, 29.7)]:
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


silk("SC035HGS ADAPTER v0", (5.6, 1.0), 1.0)
silk("SJ1 XO/HOST", (8.2, 12.2), 0.8)
silk("SJ2 HOST/RC", (16.2, 19.9), 0.8)
silk("J1 MODULE", (2.0, 5.9), 0.8)
silk("J2 HOST", (24.0, 24.2), 0.8)

ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.09)
ds.m_ViasMinSize = MM(0.4)
ds.m_ViasMinAnnularWidth = MM(0.1)
ds.m_ViasMinDrill = MM(0.2)
ds.m_MinClearance = MM(0.09)
board.Save(os.path.join(HERE, PROJ + ".kicad_pcb"))
print("pcb written")

pro = {
    "board": {"design_settings": {"defaults": {}, "rules": {
        "min_track_width": 0.09, "min_via_diameter": 0.4, "min_via_drill": 0.2, "min_via_annular_width": 0.1,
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
                                  "track_width": 0.1, "via_diameter": 0.4, "via_drill": 0.2,
                                  "wire_width": 6}], "meta": {"version": 3}, "net_colors": None,
                     "netclass_assignments": None, "netclass_patterns": []},
    "pcbnew": {"last_paths": {"gencad": "", "idf": "", "netlist": "", "netlist": "", "plot": "", "pos_files": "", "specctra_dsn": "", "step": "", "svg": "", "vrml": ""}, "page_layout_descr_file": ""},
    "schematic": {"annotate_start_num": 0, "drawing": {}, "legacy_lib_dir": "", "legacy_lib_list": [], "meta": {"version": 1}, "pin_symbol_size": 0, "text_offset_ratio": 0.08},
    "text_variables": {},
}
open(os.path.join(HERE, PROJ + ".kicad_pro"), "w").write(json.dumps(pro, indent=1))
with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
    f.write('''(fp_lib_table
  (version 7)
  (lib (name "custom") (type "KiCad") (uri "${KIPRJMOD}/custom.pretty") (options "") (descr ""))
  (lib (name "Connector_FFC-FPC") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Connector_FFC-FPC.pretty") (options "") (descr ""))
  (lib (name "Package_TO_SOT_SMD") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Package_TO_SOT_SMD.pretty") (options "") (descr ""))
  (lib (name "Resistor_SMD") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Resistor_SMD.pretty") (options "") (descr ""))
  (lib (name "Capacitor_SMD") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Capacitor_SMD.pretty") (options "") (descr ""))
  (lib (name "Oscillator") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Oscillator.pretty") (options "") (descr ""))
  (lib (name "Connector_PinHeader_2.54mm") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/Connector_PinHeader_2.54mm.pretty") (options "") (descr ""))
  (lib (name "MountingHole") (type "KiCad") (uri "${KICAD10_FOOTPRINT_DIR}/MountingHole.pretty") (options "") (descr ""))
)
''')
print("pro + fp-lib-table written")
