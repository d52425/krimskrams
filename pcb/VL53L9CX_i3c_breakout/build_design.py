#!/usr/bin/env python3
"""Generate the VL53L9CX I3C breakout board KiCad project.

Breakout for the ST VL53L9CX 3D dToF module for the Tenmou ESP32-P4
node. The host MIPI CSI is occupied by the OV9281 camera, so the ToF
module is read over I3C (I2C fallback for bench hosts). Host IO is
3.3V, the sensor IO domain is 1.8V:

    J1 (3V3 host header) -> +3V3 rail -> VBAT_LDD / VBAT_RX / AVDD
                         -> LDO 1.8V -> IOVDD, translators, XO
                         -> LDO 1.2V -> DVDD
    SCL/SDA  <-> TCA39306 (I3C-rated 12.5MHz; PCA9306 is 400kHz-class
                 and was rejected) <-> sensor SCL/SDA (1.8V)
    INTR/XSHUT/SYNC_IN/EXTCLK <-> TXS0104E <-> sensor (1.8V)
    AP_CLK   <- 12MHz 1.8V XO (SJ1) or host EXTCLK (SJ2)

Board: 35x25mm, 4-layer, M2 holes x4. U1 footprint is built from
DS14879 Rev 6 Figure 30 (solder pattern, view through top of module)
cross-checked against Figure 25 (substrate pads, bottom view) and
Table 6. Pad geometry derivation (module centre origin, mm):

    corner pads A1/A12/E1/E12      1.255 x 0.880
    A/E small pads (26 total)      0.600 x 0.880 (side pads rotated)
    thermal pads B4-B9/D4-D9       1.008 x 1.225, pitch X 1.208,
                                   rows at y +/-0.7125 (gap 0.200)
    A/E column pitch 0.950; corner centres at |x| 5.5525
    (inner-edge datum 0.000 / 9.850, centre 4.925, edge gap 0.350)
    row centres y: A +1.950, B +1.125, C 0, D -1.125, E -1.950
    (KiCad footprint coords, A1 at bottom-right in top view)

Schematic is emitted as text in the KiCad 7.0 dialect; the PCB is
built with the pcbnew API. Run with the KiCad-bundled python:

    KICAD_SHARE=<kicad share dir> <kicad python3> build_design.py

Then fill zones / DRC / gerbers with kicad-cli.
"""
import json
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "VL53L9CX_i3c_breakout"
KICAD_SHARE = os.environ.get("KICAD_SHARE", "/usr/share/kicad")
SYM_DIR = os.path.join(KICAD_SHARE, "symbols")
FP_DIR = os.path.join(KICAD_SHARE, "footprints")


def U():
    return str(uuid.uuid4())


def fmt(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"




NETS = {
    "+3V3": [("J1", "1"), ("U1", "B1"), ("U1", "D1"), ("U1", "E6"), ("U1", "E7"),
             ("C1", "1"), ("C2", "1"), ("C3", "1"), ("C4", "1"), ("C16", "1"),
             ("C17", "1"), ("C18", "1"), ("U2", "8"), ("U3", "14"), ("U4", "1"),
             ("U4", "3"), ("C10", "1"), ("U5", "1"), ("U5", "3"), ("C12", "1"),
             ("R8", "1"), ("SJ5", "2"), ("SJ6", "2"), ("C21", "1"), ("C23", "1")],
    "GND": [("J1", "2"), ("U1", "A1"), ("U1", "A2"), ("U1", "A3"), ("U1", "A4"),
            ("U1", "A7"), ("U1", "C1"), ("U1", "E1"), ("U1", "E2"), ("U1", "E4"),
            ("U1", "E5"), ("U1", "E9"), ("U1", "E10"),
            ("U1", "B4"), ("U1", "B5"), ("U1", "B6"), ("U1", "B7"), ("U1", "B8"),
            ("U1", "B9"), ("U1", "D4"), ("U1", "D5"), ("U1", "D6"), ("U1", "D7"),
            ("U1", "D8"), ("U1", "D9"),
            ("C1", "2"), ("C2", "2"), ("C3", "2"), ("C4", "2"), ("C5", "2"),
            ("C6", "2"), ("C10", "2"), ("C11", "2"), ("C12", "2"), ("C13", "2"),
            ("C14", "2"), ("C15", "2"), ("C16", "2"), ("C17", "2"), ("C18", "2"),
            ("C19", "2"), ("C20", "2"), ("C21", "2"), ("C22", "2"), ("C23", "2"),
            ("U2", "4"), ("U3", "7"), ("U4", "2"), ("U5", "2"), ("Y1", "2")],
    "+1V8": [("U4", "5"), ("C11", "1"), ("U1", "E8"), ("C5", "1"), ("U2", "1"),
             ("U3", "1"), ("U3", "8"), ("Y1", "4"), ("Y1", "1"), ("C14", "1"),
             ("SJ3", "2"), ("SJ4", "2"), ("R5", "1"), ("R6", "1"), ("R7", "1"),
             ("TP1", "1"), ("C20", "1"), ("C22", "1")],
    "+1V2": [("U5", "5"), ("C13", "1"), ("U1", "C12"), ("C6", "1"), ("C19", "1"),
             ("TP2", "1")],
    "SCL_S": [("U1", "A11"), ("U2", "2"), ("R1", "2"), ("TP3", "1")],
    "SDA_S": [("U1", "A12"), ("U2", "3"), ("R2", "2"), ("TP4", "1")],
    "SCL_H": [("U2", "6"), ("R3", "2"), ("J1", "3")],
    "SDA_H": [("U2", "5"), ("R4", "2"), ("J1", "4")],
    "PU1V8_SCL": [("R1", "1"), ("SJ3", "1")],
    "PU1V8_SDA": [("R2", "1"), ("SJ4", "1")],
    "PU3V3_SCL": [("R3", "1"), ("SJ5", "1")],
    "PU3V3_SDA": [("R4", "1"), ("SJ6", "1")],
    "XSHUT_S": [("U1", "B12"), ("U3", "2"), ("R5", "2")],
    "SYNC_S": [("U1", "D12"), ("U3", "3"), ("R6", "2")],
    "EXTCLK_S": [("U3", "4"), ("SJ2", "1")],
    "INTR_S": [("U1", "A10"), ("U3", "5"), ("R7", "2")],
    "XSHUT_H": [("U3", "13"), ("J1", "6")],
    "SYNC_H": [("U3", "12"), ("J1", "7")],
    "EXTCLK_H": [("U3", "11"), ("J1", "8")],
    "INTR_H": [("U3", "10"), ("J1", "5")],
    "APCLK": [("U1", "E11"), ("SJ1", "2"), ("SJ2", "2")],
    "XO_OUT": [("Y1", "3"), ("SJ1", "1")],
    "EN2": [("U2", "7"), ("R8", "2"), ("C15", "1")],
    "MIPI_DP": [("U1", "A5")],
    "MIPI_DN": [("U1", "A6")],
    "MIPI_CP": [("U1", "A8")],
    "MIPI_CN": [("U1", "A9")],
}
NC_PINS = [("U1", "E3"), ("U1", "E12"), ("U3", "6"), ("U3", "9"),
           ("U4", "4"), ("U5", "4")]


def pin_etype(name):
    if name in ("GND", "VSS", "VSS_DRIVER"):
        return "power_in"
    if name.startswith(("VBAT", "AVDD", "DVDD", "IOVDD", "VREF", "VCC", "VIN", "VOUT")):
        return "power_in" if not name.startswith("VOUT") else "power_out"
    return "bidirectional"


def rect_symbol(name, ref, w, h, left, right, top, bottom):
    """left/right/top/bottom: list of (pinname, pinnumber)."""
    pins = []

    def add(lst, side):
        n = len(lst)
        for i, (pn, num) in enumerate(lst):
            if side == "L":
                x, y, ang = -w / 2 - 2.54, (n - 1) * 1.27 - i * 2.54, 0
            elif side == "R":
                x, y, ang = w / 2 + 2.54, (n - 1) * 1.27 - i * 2.54, 180
            elif side == "T":
                x, y, ang = (i - (n - 1) / 2) * 2.54, h / 2 + 2.54, 270
            else:
                x, y, ang = (i - (n - 1) / 2) * 2.54, -h / 2 - 2.54, 90
            pins.append((pn, num, x, y, ang))

    add(left, "L"); add(right, "R"); add(top, "T"); add(bottom, "B")
    s = [f'(symbol "custom:{name}" (pin_names (offset 0.254)) (in_bom yes) (on_board yes)']
    s.append(f'  (property "Reference" "{ref}" (at 0 {fmt(h/2+1.27)} 0) (effects (font (size 1.27 1.27))))')
    s.append(f'  (property "Value" "{name}" (at 0 {fmt(-h/2-1.27)} 0) (effects (font (size 1.27 1.27))))')
    s.append('  (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
    s.append('  (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
    s.append(f'  (symbol "{name}_0_1"')
    s.append(f'    (rectangle (start {fmt(-w/2)} {fmt(h/2)}) (end {fmt(w/2)} {fmt(-h/2)})'
             ' (stroke (width 0.254) (type default)) (fill (type background)))')
    s.append('  )')
    s.append(f'  (symbol "{name}_1_1"')
    for pn, num, x, y, ang in pins:
        if name in ("R2P", "C2P", "SJ2P", "TP1P"):
            et = "passive"
        elif name == "J1X8" and pn in ("3V3", "GND"):
            et = "power_out"
        elif name == "LDO5" and pn == "EN":
            et = "input"
        elif name == "XO4" and pn == "OE":
            et = "input"
        elif name == "XO4" and pn == "OUT":
            et = "output"
        elif pn == "VDD":
            et = "power_in"
        else:
            et = pin_etype(pn)
        s.append(f'    (pin {et} line (at {fmt(x)} {fmt(y)} {ang}) (length 2.54)'
                 f' (name "{pn}" (effects (font (size 1.27 1.27))))'
                 f' (number "{num}" (effects (font (size 1.27 1.27)))))')
    s.append('  )')
    s.append(')')
    return "\n".join(s), {num: (x, y, ang) for pn, num, x, y, ang in pins}


U1_LEFT = [("SDA", "A12"), ("SCL", "A11"), ("INTR", "A10"), ("XSHUT", "B12"),
           ("SYNC_IN", "D12"), ("DVDD", "C12"), ("AP_CLK", "E11"),
           ("RSVD2", "E12"), ("RSVD1", "E3")]
U1_RIGHT = [("VBAT_LDD", "B1"), ("VBAT_RX", "D1"), ("AVDD", "E6"), ("AVDD", "E7"),
            ("IOVDD", "E8"), ("DATA_P", "A5"), ("DATA_N", "A6"),
            ("CLK_P", "A8"), ("CLK_N", "A9")]
U1_TOP = [("VSS", "A1"), ("VSS_DRIVER", "A2"), ("VSS_DRIVER", "A3"), ("VSS", "A4"),
          ("VSS", "A7"), ("VSS", "C1"), ("VSS", "E1"), ("VSS", "E2"),
          ("VSS", "E4"), ("VSS", "E5"), ("VSS", "E9"), ("VSS", "E10")]
U1_BOT = [("VSS", f"B{i}") for i in range(4, 10)] + [("VSS", f"D{i}") for i in range(4, 10)]

SYMS = {}
SYM_PINS = {}
SYMS["VL53L9CX"], SYM_PINS["VL53L9CX"] = rect_symbol(
    "VL53L9CX", "U", 25.4, 30.48, U1_LEFT, U1_RIGHT, U1_TOP, U1_BOT)
SYMS["TCA39306"], SYM_PINS["TCA39306"] = rect_symbol(
    "TCA39306", "U", 12.7, 12.7,
    [("VREF1", "1"), ("SCL1", "2"), ("SDA1", "3"), ("GND", "4")],
    [("VREF2", "8"), ("EN", "7"), ("SCL2", "6"), ("SDA2", "5")], [], [])
SYMS["LDO5"], SYM_PINS["LDO5"] = rect_symbol(
    "LDO5", "U", 10.16, 10.16,
    [("VIN", "1"), ("GND", "2"), ("EN", "3")],
    [("VOUT", "5"), ("NC", "4")], [], [])
SYMS["XO4"], SYM_PINS["XO4"] = rect_symbol(
    "XO4", "Y", 10.16, 10.16,
    [("OE", "1"), ("GND", "2")], [("VDD", "4"), ("OUT", "3")], [], [])
SYMS["R2P"], SYM_PINS["R2P"] = rect_symbol(
    "R2P", "R", 5.08, 7.62, [], [], [("1", "1")], [("2", "2")])
SYMS["C2P"], SYM_PINS["C2P"] = rect_symbol(
    "C2P", "C", 5.08, 7.62, [], [], [("1", "1")], [("2", "2")])
SYMS["SJ2P"], SYM_PINS["SJ2P"] = rect_symbol(
    "SJ2P", "SJ", 7.62, 7.62, [("1", "1")], [("2", "2")], [], [])
SYMS["TP1P"], SYM_PINS["TP1P"] = rect_symbol(
    "TP1P", "TP", 5.08, 5.08, [], [("1", "1")], [], [])
SYMS["J1X8"], SYM_PINS["J1X8"] = rect_symbol(
    "J1X8", "J", 10.16, 22.86,
    [("3V3", "1"), ("GND", "2"), ("SCL", "3"), ("SDA", "4"), ("INTR", "5"),
     ("XSHUT", "6"), ("SYNC_IN", "7"), ("EXTCLK", "8")], [], [], [])


_tx = open(os.path.join(SYM_DIR, "Logic_LevelTranslator.kicad_symdir",
                        "TXS0104EPW.kicad_sym")).read()
SYMS["TXS0104EPW"] = _tx[_tx.index('(symbol "TXS0104EPW"'):_tx.rindex(")")].strip().replace(
    '(symbol "TXS0104EPW"', '(symbol "custom:TXS0104EPW"', 1)
SYM_PINS["TXS0104EPW"] = {"1": (-2.54, 12.7, 270), "2": (-10.16, 2.54, 0),
                          "3": (-10.16, 0, 0), "4": (-10.16, -2.54, 0),
                          "5": (-10.16, -5.08, 0), "6": (-7.62, -7.62, 0),
                          "7": (0, -12.7, 90), "8": (-10.16, 5.08, 0),
                          "9": (7.62, -7.62, 180), "10": (10.16, -5.08, 180),
                          "11": (10.16, -2.54, 180), "12": (10.16, 0, 180),
                          "13": (10.16, 2.54, 180), "14": (2.54, 12.7, 270)}


SCH = {
    "U1": ("VL53L9CX", "VL53L9CX", "custom:VL53L9CX_OLGA", 70, 60),
    "U2": ("TCA39306", "TCA39306", "Package_TO_SOT_SMD:SOT-23-8", 30, 110),
    "U3": ("TXS0104EPW", "TXS0104EPW", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", 130, 110),
    "U4": ("LDO5", "TLV75518", "Package_TO_SOT_SMD:SOT-23-5", 200, 40),
    "U5": ("LDO5", "TLV75512", "Package_TO_SOT_SMD:SOT-23-5", 200, 70),
    "Y1": ("XO4", "XO_12MHz_1V8", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", 30, 150),
    "J1": ("J1X8", "HOST", "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical", 170, 150),
}
for i, (v, x, y) in enumerate([("2.2k", 55, 102), ("2.2k", 55, 122), ("2.2k", 105, 102),
                               ("2.2k", 105, 122), ("10k", 55, 142), ("10k", 55, 162),
                               ("10k", 55, 182), ("200k", 12, 122)]):
    SCH[f"R{i+1}"] = ("R2P", v, "Resistor_SMD:R_0603_1608Metric", x, y)
CAPS = [("C1", "10u", "Capacitor_SMD:C_0805_2012Metric", 120, 32),
        ("C2", "10u", "Capacitor_SMD:C_0805_2012Metric", 120, 52),
        ("C3", "47u", "Capacitor_SMD:C_1206_3216Metric", 135, 32),
        ("C4", "4.7u", "Capacitor_SMD:C_0603_1608Metric", 120, 72),
        ("C5", "1u", "Capacitor_SMD:C_0603_1608Metric", 120, 94),
        ("C6", "4.7u", "Capacitor_SMD:C_0603_1608Metric", 30, 54),
        ("C10", "1u", "Capacitor_SMD:C_0603_1608Metric", 185, 40),
        ("C11", "4.7u", "Capacitor_SMD:C_0603_1608Metric", 215, 40),
        ("C12", "1u", "Capacitor_SMD:C_0603_1608Metric", 185, 70),
        ("C13", "4.7u", "Capacitor_SMD:C_0603_1608Metric", 215, 70),
        ("C14", "100n", "Capacitor_SMD:C_0603_1608Metric", 45, 150),
        ("C15", "10n", "Capacitor_SMD:C_0603_1608Metric", 20, 134),
        ("C16", "100n", "Capacitor_SMD:C_0603_1608Metric", 135, 52),
        ("C17", "100n", "Capacitor_SMD:C_0603_1608Metric", 135, 72),
        ("C18", "100n", "Capacitor_SMD:C_0603_1608Metric", 135, 94),
        ("C19", "100n", "Capacitor_SMD:C_0603_1608Metric", 30, 74),
        ("C20", "100n", "Capacitor_SMD:C_0603_1608Metric", 15, 110),
        ("C21", "100n", "Capacitor_SMD:C_0603_1608Metric", 45, 98),
        ("C22", "100n", "Capacitor_SMD:C_0603_1608Metric", 115, 140),
        ("C23", "100n", "Capacitor_SMD:C_0603_1608Metric", 145, 140)]
for ref, v, fp, x, y in CAPS:
    SCH[ref] = ("C2P", v, fp, x, y)
for i, (x, y, bridged) in enumerate([(55, 165, True), (75, 165, False),
                                     (70, 110, True), (70, 122, True),
                                     (90, 110, True), (90, 122, True)]):
    fp = ("Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm" if bridged
          else "Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm")
    SCH[f"SJ{i+1}"] = ("SJ2P", "SJ", fp, x, y)
for i, (x, y) in enumerate([(215, 55), (215, 85), (40, 86), (40, 100)]):
    SCH[f"TP{i+1}"] = ("TP1P", "TP", "TestPoint:TestPoint_Pad_D1.5mm", x, y)

PINNET = {}
for net, lst in NETS.items():
    for ref, pin in lst:
        PINNET[(ref, pin)] = net


def build_schematic():
    sch_uuid = U()
    out = ['(kicad_sch (version 20211123) (generator eeschema)',
           f'  (uuid "{sch_uuid}")',
           '  (paper "A3")',
           '  (title_block (title "VL53L9CX I3C BREAKOUT") (rev "A")'
           ' (date "2026-12-09") (company "Tenmou"))',
           '  (lib_symbols']
    for name in ["VL53L9CX", "TCA39306", "TXS0104EPW", "LDO5", "XO4", "R2P",
                 "C2P", "SJ2P", "TP1P", "J1X8"]:
        out.append("    " + SYMS[name].replace("\n", "\n    "))
    out.append('  )')
    for ref, (sym, val, fp, x0, y0) in SCH.items():
        x = round(x0 / 1.27) * 1.27
        y = round(y0 / 1.27) * 1.27
        out.append(f'  (symbol (lib_id "custom:{sym}") (at {x} {y} 0) (unit 1)'
                   f' (in_bom yes) (on_board yes) (uuid "{U()}")')
        out.append(f'    (property "Reference" "{ref}" (at {x} {y-8} 0) (effects (font (size 1.27 1.27))))')
        out.append(f'    (property "Value" "{val}" (at {x} {y+8} 0) (effects (font (size 1.27 1.27))))')
        out.append(f'    (property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))')
        out.append(f'    (property "Datasheet" "~" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))')
        for pin in SYM_PINS[sym]:
            out.append(f'    (pin "{pin}" (uuid "{U()}"))')
        out.append(f'    (instances (project "VL53L9CX_i3c_breakout"'
                   f' (path "/{sch_uuid}" (reference "{ref}") (unit 1))))')
        out.append('  )')
        for pin, (px, py, ang) in SYM_PINS[sym].items():
            ax, ay = x + px, y - py
            if (ref, pin) in NC_PINS:
                out.append(f'  (no_connect (at {fmt(ax)} {fmt(ay)}) (uuid "{U()}"))')
                continue
            net = PINNET.get((ref, pin))
            if net is None:
                continue
            dx, dy = {0: (-2.54, 0), 180: (2.54, 0), 270: (0, -2.54), 90: (0, 2.54)}[ang]
            ex, ey = ax + dx, ay + dy
            out.append(f'  (wire (pts (xy {fmt(ax)} {fmt(ay)}) (xy {fmt(ex)} {fmt(ey)}))'
                       f' (stroke (width 0) (type default)) (uuid "{U()}"))')
            just = "right" if ang == 180 else ("left" if ang == 0 else "left")
            out.append(f'  (label "{net}" (at {fmt(ex)} {fmt(ey)} 0)'
                       f' (effects (font (size 1.27 1.27)) (justify {just} bottom))'
                       f' (uuid "{U()}"))')
    out.append('  (sheet_instances (path "/" (page "1")))')
    out.append(')')
    return "\n".join(out) + "\n"



import pcbnew

MM = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))



COLX = {1: 5.5525, 2: 4.275, 3: 3.325, 4: 2.375, 5: 1.425, 6: 0.475,
        7: -0.475, 8: -1.425, 9: -2.375, 10: -3.325, 11: -4.275, 12: -5.5525}
ROWY = {"A": 1.95, "B": 1.125, "C": 0.0, "D": -1.125, "E": -1.95}
THERMX = [3.525, 2.316, 1.108, -0.100, -1.309, -2.517]


def u1_pads():
    pads = {}
    for row in ("A", "E"):
        for c in range(1, 13):
            if c in (1, 12):
                pads[f"{row}{c}"] = (COLX[c], ROWY[row], 1.255, 0.800)
            else:
                pads[f"{row}{c}"] = (COLX[c], ROWY[row], 0.600, 0.880)
    for row in ("B", "C", "D"):
        pads[f"{row}1"] = (5.365, ROWY[row], 0.880, 0.500)
        pads[f"{row}12"] = (-5.365, ROWY[row], 0.880, 0.500)
    for i, x in enumerate(THERMX):
        pads[f"B{4+i}"] = (x, 0.7125, 1.008, 1.225)
        pads[f"D{4+i}"] = (x, -0.7125, 1.008, 1.225)
    return pads


def make_u1_footprint(board):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("custom", "VL53L9CX_OLGA"))
    fp.Reference().SetText("U1")
    fp.Value().SetText("VL53L9CX")
    fp.SetPosition(V(0, 0))
    for num, (x, y, w, h) in u1_pads().items():
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT)
        pad.SetSize(pcbnew.VECTOR2I(MM(w), MM(h)))
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); ls.AddLayer(pcbnew.F_Paste)
        pad.SetLayerSet(ls)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pad.SetPosition(V(x, y))
        if num[0] in "BD" and num[1:] in ("4", "5", "6", "7", "8", "9"):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        fp.Add(pad)

    sh = pcbnew.PCB_SHAPE(fp)
    sh.SetShape(pcbnew.SHAPE_T_RECT)
    sh.SetStart(V(-3.1, -1.38))
    sh.SetEnd(V(4.1, 1.38))
    sh.SetLayer(pcbnew.F_Mask)
    sh.SetFilled(True)
    fp.Add(sh)

    for layer in (pcbnew.F_SilkS, pcbnew.F_Fab):
        sh = pcbnew.PCB_SHAPE(fp)
        sh.SetShape(pcbnew.SHAPE_T_RECT)
        sh.SetStart(V(-6.415, -3.05))
        sh.SetEnd(V(6.415, 3.05))
        sh.SetLayer(layer)
        sh.SetWidth(MM(0.12))
        fp.Add(sh)
    sh = pcbnew.PCB_SHAPE(fp)
    sh.SetShape(pcbnew.SHAPE_T_CIRCLE)
    sh.SetStart(V(7.2, 1.95))
    sh.SetEnd(V(7.55, 1.95))
    sh.SetLayer(pcbnew.F_SilkS)
    sh.SetWidth(MM(0.15))
    fp.Add(sh)
    sh = pcbnew.PCB_SHAPE(fp)
    sh.SetShape(pcbnew.SHAPE_T_RECT)
    sh.SetStart(V(-6.7, -3.35))
    sh.SetEnd(V(6.7, 3.35))
    sh.SetLayer(pcbnew.F_CrtYd)
    sh.SetWidth(MM(0.05))
    fp.Add(sh)
    return fp



PLACE = {
    "U1": ("custom", "VL53L9CX_OLGA", 14.0, 9.0, 0, False),
    "U2": ("Package_TO_SOT_SMD", "SOT-23-8", 11.5, 18.8, 0, False),
    "U3": ("Package_SO", "TSSOP-14_4.4x5mm_P0.65mm", 24.5, 18.8, 0, False),
    "U4": ("Package_TO_SOT_SMD", "SOT-23-5", 33.5, 7.0, 0, False),
    "U5": ("Package_TO_SOT_SMD", "SOT-23-5", 34.5, 13.5, 0, False),
    "C10": ("Capacitor_SMD", "C_0603_1608Metric", 29.6, 7.0, 0, False),
    "C11": ("Capacitor_SMD", "C_0603_1608Metric", 34.0, 9.9, 0, False),
    "C12": ("Capacitor_SMD", "C_0603_1608Metric", 30.6, 13.5, 0, False),
    "C13": ("Capacitor_SMD", "C_0603_1608Metric", 34.5, 17.0, 0, False),
    "R1": ("Resistor_SMD", "R_0603_1608Metric", 9.0, 15.3, 90, False),
    "R2": ("Resistor_SMD", "R_0603_1608Metric", 11.2, 15.3, 90, False),
    "R3": ("Resistor_SMD", "R_0603_1608Metric", 14.8, 15.3, 90, False),
    "R4": ("Resistor_SMD", "R_0603_1608Metric", 17.0, 15.3, 90, False),
    "R5": ("Resistor_SMD", "R_0603_1608Metric", 19.6, 15.3, 90, False),
    "R6": ("Resistor_SMD", "R_0603_1608Metric", 16.2, 17.8, 0, False),
    "R7": ("Resistor_SMD", "R_0603_1608Metric", 16.2, 19.8, 0, False),
    "SJ3": ("Jumper", "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 10.8, 24.25, 90, False),
    "SJ4": ("Jumper", "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 14.0, 24.25, 90, False),
    "SJ5": ("Jumper", "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 17.2, 24.25, 90, False),
    "SJ6": ("Jumper", "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 20.0, 24.25, 90, False),
    "SJ1": ("Jumper", "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 22.8, 24.2, 90, False),
    "SJ2": ("Jumper", "SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm", 25.6, 24.2, 90, False),
    "R8": ("Resistor_SMD", "R_0603_1608Metric", 31.5, 24.6, 0, False),
    "C15": ("Capacitor_SMD", "C_0603_1608Metric", 31.5, 26.9, 0, False),
    "C20": ("Capacitor_SMD", "C_0603_1608Metric", 7.2, 19.0, 0, False),
    "C21": ("Capacitor_SMD", "C_0603_1608Metric", 30.5, 19.0, 0, False),
    "C22": ("Capacitor_SMD", "C_0603_1608Metric", 30.5, 21.6, 0, False),
    "C23": ("Capacitor_SMD", "C_0603_1608Metric", 30.5, 16.4, 0, False),
    "Y1": ("Crystal", "Crystal_SMD_3225-4Pin_3.2x2.5mm", 7.2, 23.8, 0, False),
    "C14": ("Capacitor_SMD", "C_0603_1608Metric", 7.0, 20.9, 0, False),
    "J1": ("Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical", 8.0, 28.2, 90, False),
    "TP1": ("TestPoint", "TestPoint_Pad_D1.5mm", 38.0, 7.0, 0, False),
    "TP2": ("TestPoint", "TestPoint_Pad_D1.5mm", 38.0, 13.5, 0, False),
    "TP3": ("TestPoint", "TestPoint_Pad_D1.5mm", 3.8, 13.5, 0, False),
    "TP4": ("TestPoint", "TestPoint_Pad_D1.5mm", 3.8, 16.8, 0, False),

    "C1": ("Capacitor_SMD", "C_0805_2012Metric", 21.7, 10.125, 0, True),
    "C16": ("Capacitor_SMD", "C_1206_3216Metric", 26.4, 10.4, 0, True),
    "C2": ("Capacitor_SMD", "C_0805_2012Metric", 21.3, 7.875, 0, True),
    "C17": ("Capacitor_SMD", "C_0603_1608Metric", 24.8, 7.6, 0, True),
    "C3": ("Capacitor_SMD", "C_0603_1608Metric", 17.2, 5.2, 90, True),
    "C18": ("Capacitor_SMD", "C_0603_1608Metric", 15.0, 5.2, 90, True),
    "C4": ("Capacitor_SMD", "C_0603_1608Metric", 12.8, 5.2, 90, True),
    "C5": ("Capacitor_SMD", "C_0603_1608Metric", 10.6, 5.2, 90, True),
    "C6": ("Capacitor_SMD", "C_0603_1608Metric", 8.6, 11.6, 0, True),
    "C19": ("Capacitor_SMD", "C_0603_1608Metric", 8.0, 6.4, 0, True),
}
HOLES = [(2.5, 2.5), (37.5, 2.5), (2.5, 27.5), (37.5, 27.5)]


def build_pcb():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.12)
    ds.m_ViasMinSize = MM(0.5)
    ds.m_ViasMinDrill = MM(0.25)
    ds.m_MinClearance = MM(0.15)
    ds.m_CopperEdgeClearance = MM(0.3)
    ds.m_HoleClearance = MM(0.2)
    ds.m_HoleToHoleMin = MM(0.2)
    ds.m_MinThroughDrill = MM(0.25)
    ds.m_MinClearance = MM(0.15)
    ds.m_SolderMaskMinWidth = MM(0.05)
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.15))
    nc.SetTrackWidth(MM(0.25))
    nc.SetViaDiameter(MM(0.5))
    nc.SetViaDrill(MM(0.25))
    nets = {}
    for name in NETS:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    for (x1, y1, x2, y2) in [(0, 0, 40, 0), (40, 0, 40, 30), (40, 30, 0, 30), (0, 30, 0, 0)]:
        sh = pcbnew.PCB_SHAPE(board)
        sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sh.SetStart(V(x1, y1)); sh.SetEnd(V(x2, y2))
        sh.SetLayer(pcbnew.Edge_Cuts)
        sh.SetWidth(MM(0.1))
        board.Add(sh)
    u1fp = make_u1_footprint(board)
    io = pcbnew.PCB_IO_KICAD_SEXPR()
    io.FootprintSave(os.path.join(HERE, "custom.pretty"), u1fp)
    pads = {}

    def place(ref):
        lib, name, x, y, rot, back = PLACE[ref]
        if lib == "custom":
            fp = pcbnew.FootprintLoad(os.path.join(HERE, "custom.pretty"), name)
        else:
            fp = pcbnew.FootprintLoad(os.path.join(FP_DIR, lib + ".pretty"), name)
        fp.SetReference(ref)
        fp.SetValue(SCH[ref][1])
        fp.SetPosition(V(x, y))
        if rot:
            fp.SetOrientationDegrees(rot)
        board.Add(fp)
        if back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        r = fp.Reference()
        r.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        r.SetTextThickness(MM(0.13))
        fp.Value().SetVisible(False)
        for p in fp.Pads():
            pos = p.GetPosition()
            pads[(ref, p.GetNumber())] = (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))
            net = PINNET.get((ref, p.GetNumber()))
            if net:
                p.SetNet(nets[net])
                if net == "GND" or ref == "J1":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        return fp

    for ref in PLACE:
        place(ref)
    for i, (x, y) in enumerate(HOLES):
        fp = pcbnew.FootprintLoad(os.path.join(FP_DIR, "MountingHole.pretty"),
                                  "MountingHole_2.2mm_M2")
        fp.SetReference(f"H{i+1}")
        fp.SetPosition(V(x, y))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        board.Add(fp)

    F, B = pcbnew.F_Cu, pcbnew.B_Cu

    def track(net, pts, layer=F, width=0.25):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(V(*a)); t.SetEnd(V(*b))
            t.SetLayer(layer); t.SetWidth(MM(width))
            t.SetNet(nets[net])
            board.Add(t)

    def via(net, x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(V(x, y))
        v.SetWidth(MM(0.5)); v.SetDrill(MM(0.25))
        v.SetLayerPair(F, B)
        v.SetNet(nets[net])
        board.Add(v)

    def P(ref, pin):
        return pads[(ref, pin)]

    def stub_via(net, ref, pin, vx, vy, layer=F, width=0.3):
        track(net, [P(ref, pin), (vx, vy)], layer, width)
        via(net, vx, vy)


    import heapq

    G = 0.1
    GW, GH = 401, 301

    def cell_of(x, y):
        return (int(round(x / G)), int(round(y / G)))

    net_idx = {n: i for i, n in enumerate(NETS)}
    HARD = -2

    tmap = [bytearray([0]) * 0 for _ in range(2)]

    from array import array
    tmap = [array('h', [-1]) * (GW * GH) for _ in range(2)]
    vmap = array('h', [-1]) * (GW * GH)

    def midx(cx, cy):
        return cy * GW + cx

    import math

    def mark_rect(mp, x1, y1, x2, y2, owner, force=False):
        cx1 = max(0, int(math.ceil(x1 / G + 1e-6))); cx2 = min(GW - 1, int(math.floor(x2 / G - 1e-6)))
        cy1 = max(0, int(math.ceil(y1 / G + 1e-6))); cy2 = min(GH - 1, int(math.floor(y2 / G - 1e-6)))
        for cy in range(cy1, cy2 + 1):
            base = cy * GW
            for cx in range(cx1, cx2 + 1):
                k = base + cx
                cur = mp[k]
                if force:
                    mp[k] = owner
                elif cur == -1:
                    mp[k] = owner
                elif cur != owner:
                    mp[k] = HARD

    def mark_circle(mp, x, y, r, owner, force=False):
        cx1 = max(0, int(math.ceil((x - r) / G + 1e-6))); cx2 = min(GW - 1, int(math.floor((x + r) / G - 1e-6)))
        cy1 = max(0, int(math.ceil((y - r) / G + 1e-6))); cy2 = min(GH - 1, int(math.floor((y + r) / G - 1e-6)))
        for cy in range(cy1, cy2 + 1):
            for cx in range(cx1, cx2 + 1):
                if (cx * G - x) ** 2 + (cy * G - y) ** 2 < r * r - 1e-9:
                    k = cy * GW + cx
                    cur = mp[k]
                    if force:
                        mp[k] = owner
                    elif cur == -1:
                        mp[k] = owner
                    elif cur != owner:
                        mp[k] = HARD


    for L in range(2):
        mark_rect(tmap[L], -1, -1, 0.44, 31, HARD, force=True)
        mark_rect(tmap[L], 39.56, -1, 41, 31, HARD, force=True)
        mark_rect(tmap[L], -1, -1, 41, 0.44, HARD, force=True)
        mark_rect(tmap[L], -1, 29.56, 41, 31, HARD, force=True)
    mark_rect(vmap, -1, -1, 0.54, 31, HARD, force=True)
    mark_rect(vmap, 39.46, -1, 41, 31, HARD, force=True)
    mark_rect(vmap, -1, -1, 41, 0.54, HARD, force=True)
    mark_rect(vmap, -1, 29.46, 41, 31, HARD, force=True)

    for (hx, hy) in HOLES:
        for L in range(2):
            mark_circle(tmap[L], hx, hy, 1.425, HARD, force=True)
        mark_circle(vmap, hx, hy, 1.55, HARD, force=True)

    mark_rect(tmap[0], 8.3, 6.7, 19.7, 11.3, HARD, force=True)


    pad_geom = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        for p in fp.Pads():
            pos = p.GetPosition(); sz = p.GetSize()
            cx = pcbnew.ToMM(pos.x); cy = pcbnew.ToMM(pos.y)
            w = pcbnew.ToMM(sz.x); h = pcbnew.ToMM(sz.y)

            bb = p.GetBoundingBox()
            x1 = pcbnew.ToMM(bb.GetLeft()); y1 = pcbnew.ToMM(bb.GetTop())
            x2 = pcbnew.ToMM(bb.GetRight()); y2 = pcbnew.ToMM(bb.GetBottom())
            net = PINNET.get((ref, p.GetNumber()))
            layers = []
            ls = p.GetLayerSet()
            if ls.Contains(F):
                layers.append(0)
            if ls.Contains(B):
                layers.append(1)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                layers = [0, 1]
            pad_geom[(ref, p.GetNumber())] = (net, layers, x1, y1, x2, y2, cx, cy)

    TE = 0.275
    VE = 0.4
    for (ref, pin), (net, layers, x1, y1, x2, y2, cx, cy) in pad_geom.items():
        owner = net_idx[net] if net else HARD
        for L in layers:
            mark_rect(tmap[L], x1 - TE, y1 - TE, x2 + TE, y2 + TE, owner)
            mark_rect(tmap[L], x1 + 0.02, y1 + 0.02, x2 - 0.02, y2 - 0.02, owner, force=True)
        mark_rect(vmap, x1 - VE, y1 - VE, x2 + VE, y2 + VE, owner)

    def passable(mp, cx, cy, ni):
        v = mp[cy * GW + cx]
        return v == -1 or v == ni

    def pad_cells(ref, pin):
        net, layers, x1, y1, x2, y2, cx, cy = pad_geom[(ref, pin)]
        cells = []
        for L in layers:
            cx1 = int((x1 + 0.03) / G + 0.5); cx2 = int((x2 - 0.03) / G + 0.5)
            cy1 = int((y1 + 0.03) / G + 0.5); cy2 = int((y2 - 0.03) / G + 0.5)
            for yy in range(cy1, cy2 + 1):
                for xx in range(cx1, cx2 + 1):
                    cells.append((L, xx, yy))
        if not cells:
            cc = cell_of(cx, cy)
            cells = [(layers[0], cc[0], cc[1])]
        return cells

    VIA_COST = 10

    def astar(net, sources, target_test, target_center=None):
        ni = net_idx[net]
        dist = {}
        parent = {}
        heap = []
        tc = cell_of(*target_center) if target_center else None

        def heur(cx, cy):
            if tc is None:
                return 0
            return abs(cx - tc[0]) + abs(cy - tc[1])

        for s in sources:
            dist[s] = 0
            heapq.heappush(heap, (heur(s[1], s[2]), 0, s))
        goal = None
        while heap:
            f, g, node = heapq.heappop(heap)
            if dist.get(node, None) != g:
                continue
            if target_test(node):
                goal = node
                break
            L, cx, cy = node
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if nx < 0 or ny < 0 or nx >= GW or ny >= GH:
                    continue
                if not passable(tmap[L], nx, ny, ni):
                    continue
                nn = (L, nx, ny)
                ng = g + 1
                if ng < dist.get(nn, 1 << 30):
                    dist[nn] = ng
                    parent[nn] = node
                    heapq.heappush(heap, (ng + heur(nx, ny), ng, nn))

            if passable(vmap, cx, cy, ni) and passable(tmap[1 - L], cx, cy, ni):
                nn = (1 - L, cx, cy)
                ng = g + VIA_COST
                if ng < dist.get(nn, 1 << 30):
                    dist[nn] = ng
                    parent[nn] = node
                    heapq.heappush(heap, (ng + heur(cx, cy), ng, nn))
        if goal is None:
            print("ASTAR FAIL", net, "explored", len(dist))
            return None
        path = [goal]
        while path[-1] in parent:
            path.append(parent[path[-1]])
        path.reverse()
        return path

    routed_vias = []
    via_positions = set()

    def place_via(net, vx, vy):
        key = (round(vx, 3), round(vy, 3))
        if key in via_positions:
            return
        via_positions.add(key)
        via(net, vx, vy)
        routed_vias.append((net, vx, vy))
        ni = net_idx[net]
        for L in range(2):
            mark_rect(tmap[L], vx - 0.525, vy - 0.525, vx + 0.525, vy + 0.525, ni)
        mark_rect(vmap, vx - 0.65, vy - 0.65, vx + 0.65, vy + 0.65, HARD)

    def emit_path(net, path, start_pad=None, end_pad=None):
        ni = net_idx[net]

        vias_here = []
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                vias_here.append((b[1] * G, b[2] * G))
        for (vx, vy) in vias_here:
            place_via(net, vx, vy)

        runs = []
        cur = [path[0]]
        for node in path[1:]:
            if node[0] != cur[-1][0]:
                runs.append(cur)
                cur = [node]
            else:
                cur.append(node)
        runs.append(cur)
        for ri, run in enumerate(runs):
            L = run[0][0]
            pts = [(n[1] * G, n[2] * G) for n in run]
            if ri == 0 and start_pad is not None:
                pc = pad_geom[start_pad]
                pts = [(pc[6], pc[7])] + pts
            if ri == len(runs) - 1 and end_pad is not None:
                pc = pad_geom[end_pad]
                pts = pts + [(pc[6], pc[7])]

            simp = [pts[0]]
            for i in range(1, len(pts) - 1):
                ax, ay = simp[-1]; bx, by = pts[i]; cx2, cy2 = pts[i + 1]
                if (bx - ax) * (cy2 - by) == (by - ay) * (cx2 - bx):
                    continue
                simp.append(pts[i])
            if len(pts) > 1:
                simp.append(pts[-1])
            if len(simp) >= 2:
                track(net, simp, F if L == 0 else B, 0.25)
                for a, b in zip(simp, simp[1:]):
                    mark_rect(tmap[L], min(a[0], b[0]) - 0.4, min(a[1], b[1]) - 0.4,
                              max(a[0], b[0]) + 0.4, max(a[1], b[1]) + 0.4, ni)
                    mark_rect(vmap, min(a[0], b[0]) - 0.525, min(a[1], b[1]) - 0.525,
                              max(a[0], b[0]) + 0.525, max(a[1], b[1]) + 0.525, ni)
        return set(path)

    def route_signal(net):
        pins = NETS[net]
        tree = set(pad_cells(*pins[0]))

        for pin in pins[1:]:
            targets = set(pad_cells(*pin))
            pc = pad_geom[pin]
            path = astar(net, list(tree), lambda n: n in targets, (pc[6], pc[7]))
            if path is None:
                print("  targets", len(targets), "src", len(tree))
                print("ROUTE FAIL", net, pin)
                return False

            newcells = emit_path(net, path, end_pad=pin)
            tree |= newcells
            tree |= targets
        return True


    R18 = [(4.5, 3.5, 13.4, 26.5), (13.0, 7.5, 15.5, 26.5), (15.0, 3.5, 34, 8.0),
           (15.0, 21.5, 28, 26.5)]
    R12 = [(4.5, 3.5, 12.2, 14), (12.2, 11, 34, 14)]

    def in_rects(rects, x, y, shrink):
        for (x1, y1, x2, y2) in rects:
            if x1 + shrink <= x <= x2 - shrink and y1 + shrink <= y <= y2 - shrink:
                return True
        return False

    def plane_ok(net, x, y):
        if net == "GND":
            return True
        if net == "+1V8":
            return in_rects(R18, x, y, 0.55) and not in_rects(R12, x, y, -0.55)
        if net == "+1V2":
            return in_rects(R12, x, y, 0.55)
        if net == "+3V3":
            return not in_rects(R18, x, y, -0.55) and not in_rects(R12, x, y, -0.55)
        return False

    def route_power_pad(net, pin):
        ni = net_idx[net]
        src = pad_cells(*pin)

        def test(node):
            L, cx, cy = node
            x, y = cx * G, cy * G
            return passable(vmap, cx, cy, ni) and plane_ok(net, x, y)

        path = astar(net, src, test)
        if path is None:
            print("  pad", pad_geom[pin])
            print("POWER FAIL", net, pin)
            return False
        end = path[-1]
        vx, vy = end[1] * G, end[2] * G
        emit_path(net, path, start_pad=pin)
        place_via(net, vx, vy)
        return True



    place_via("+1V8", 12.8, 6.9)
    place_via("+1V8", 13.3, 14.6)
    BRG = [(12.8, 6.9), (13.3, 7.6), (13.3, 14.6)]
    track("+1V8", BRG, B, 0.25)

    def mark_seg(mp, pts, rad, val):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        for gx in range(int((min(xs) - rad) * 10), int((max(xs) + rad) * 10) + 1):
            for gy in range(int((min(ys) - rad) * 10), int((max(ys) + rad) * 10) + 1):
                px, py = gx / 10, gy / 10
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    dx, dy = bx - ax, by - ay
                    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
                    if ((px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2) ** 0.5 < rad:
                        if 0 <= gx < GW and 0 <= gy < GH:
                            k = gy * GW + gx
                            cur = mp[k]
                            if cur == -1:
                                mp[k] = val
                            elif cur != val:
                                mp[k] = HARD
                        break

    mark_seg(tmap[1], BRG, 0.4, net_idx["+1V8"])
    mark_seg(vmap, BRG, 0.525, net_idx["+1V8"])


    for num, (lx, ly, w, h) in u1_pads().items():
        if num[0] in "BD" and num[1:] in ("4", "5", "6", "7", "8", "9"):
            vx, vy = 14.0 + lx, 9.0 + ly
            place_via("GND", vx, vy)

    failed = []

    def run_signals(order):
        for net in order:
            if not route_signal(net):
                failed.append(net)

    run_signals(["EN2", "SCL_S", "SDA_S", "SCL_H", "SDA_H",
                 "PU1V8_SCL", "PU1V8_SDA", "PU3V3_SCL", "PU3V3_SDA",
                 "XO_OUT", "EXTCLK_S"])
    for net in ["+1V2", "+1V8", "+3V3", "GND"]:
        for pin in NETS[net]:
            if pin in (("J1", "1"), ("J1", "2")):
                continue
            if pin[0] == "U1" and pin[1][0] in "BD" and pin[1][1:] in ("4", "5", "6", "7", "8", "9"):
                continue
            route_power_pad(net, pin)
    run_signals(["INTR_S", "XSHUT_S", "SYNC_S", "APCLK",
                 "INTR_H", "XSHUT_H", "SYNC_H", "EXTCLK_H"])
    for net in failed:
        print("retry", net)
        route_signal(net)



    def zone(net, layer, pts, prio=0, clearance=0.25):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(nets[net])
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.2))
        z.SetAssignedPriority(prio)
        z.Outline().NewOutline()
        for x, y in pts:
            z.Outline().Append(MM(x), MM(y))
        board.Add(z)

    zone("GND", pcbnew.In1_Cu, [(0.3, 0.3), (39.7, 0.3), (39.7, 29.7), (0.3, 29.7)])
    zone("+3V3", pcbnew.In2_Cu, [(0.3, 0.3), (39.7, 0.3), (39.7, 29.7), (0.3, 29.7)], 1)
    zone("+1V8", pcbnew.In2_Cu, [(4.5, 3.5), (13.4, 3.5), (13.4, 26.5), (4.5, 26.5)], 2)
    zone("+1V8", pcbnew.In2_Cu, [(13.0, 7.5), (15.5, 7.5), (15.5, 26.5), (13.0, 26.5)], 3)
    zone("+1V8", pcbnew.In2_Cu, [(15.0, 3.5), (34, 3.5), (34, 8.0), (15.0, 8.0)], 4)
    zone("+1V8", pcbnew.In2_Cu, [(15.0, 21.5), (28, 21.5), (28, 26.5), (15.0, 26.5)], 5)
    zone("+1V2", pcbnew.In2_Cu, [(4.5, 3.5), (12.2, 3.5), (12.2, 11), (34, 11),
                                 (34, 14), (4.5, 14)], 7)
    zone("GND", F, [(0.3, 0.3), (39.7, 0.3), (39.7, 29.7), (0.3, 29.7)], 0, 0.2)
    zone("GND", B, [(0.3, 0.3), (39.7, 0.3), (39.7, 29.7), (0.3, 29.7)], 0, 0.2)

    def text(s, x, y, size=0.8, layer=pcbnew.F_SilkS, mirrored=False):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(0.13))
        if mirrored:
            t.SetMirrored(True)
        board.Add(t)

    text("VL53L9CX I3C BREAKOUT", 24.5, 1.4, 1.0)
    for i, s in enumerate(["3V3", "GND", "SCL", "SDA", "INT", "XSH", "SYN", "CLK"]):
        text(s, 8.0 + 2.54 * i, 26.29, 0.8)
    text("1V8", 36.2, 8.6)
    text("1V2", 36.2, 11.2)
    text("SCL", 3.8, 11.6)
    text("SDA", 3.8, 15.0)
    text("VL53L9CX I3C BREAKOUT revA", 20.0, 15.0, 0.8, pcbnew.B_SilkS, True)
    text("J1 3V3 GND SCL SDA INTR XSHUT SYNC EXTCLK", 20.0, 17.5, 0.8, pcbnew.B_SilkS, True)
    text("SJ1=XO SJ2=EXT", 20.0, 20.0, 0.8, pcbnew.B_SilkS, True)


    def text_bbox(s, x, y, size):
        w = len(s) * size * 0.62 + 0.4
        return (x - w / 2, y - size * 1.475, x + w / 2, y + size * 1.475)

    def gtext_bbox(s, x, y, size):
        w = len(s) * size * 0.62 + 0.2
        return (x - w / 2, y - size * 0.56, x + w / 2, y + size * 0.56)

    reserved = []
    reserved.append(text_bbox("VL53L9CX I3C BREAKOUT", 24.5, 1.4, 1.0))
    for i2, s2 in enumerate(["3V3", "GND", "SCL", "SDA", "INT", "XSH", "SYN", "CLK"]):
        reserved.append(gtext_bbox(s2, 8.0 + 2.54 * i2, 26.29, 0.8))
    REF_POS = {"SJ1": (20.15, 19.1, False), "SJ2": (28.3, 24.2, True),
               "SJ3": (10.8, 21.63, False), "SJ4": (13.1, 21.63, False),
               "SJ5": (15.0, 21.63, False), "SJ6": (18.5, 19.4, False),
               "U2": (8.78, 17.45, False), "C20": (6.9, 16.9, False),
               "R1": (8.9, 13.05, True), "R2": (11.3, 13.05, True),
               "R3": (14.7, 13.05, True), "R4": (17.1, 13.05, True),
               "R5": (19.6, 13.05, True), "TP3": (3.8, 9.9, False),
               "R7": (18.15, 16.9, False), "R6": (16.85, 21.75, False)}
    reserved.append(gtext_bbox("1V8", 36.2, 8.6, 0.8))
    reserved.append(gtext_bbox("1V2", 36.2, 11.2, 0.8))
    reserved.append(gtext_bbox("SCL", 3.8, 11.6, 0.8))
    reserved.append(gtext_bbox("SDA", 3.8, 15.0, 0.8))

    def rects_hit(a, b, m=0.0):
        return not (a[2] + m < b[0] or b[2] + m < a[0] or a[3] + m < b[1] or b[3] + m < a[1])

    copper = {0: [], 1: []}
    for (ref, pin), (net, layers, x1, y1, x2, y2, cx, cy) in pad_geom.items():
        for L in layers:
            copper[L].append((x1, y1, x2, y2))
    for (net, vx, vy) in routed_vias:
        for L in range(2):
            copper[L].append((vx - 0.25, vy - 0.25, vx + 0.25, vy + 0.25))

    courtyards = {0: [], 1: []}
    for fp in board.GetFootprints():
        ref0 = fp.GetReference()
        if ref0.startswith("H"):
            continue
        b0 = fp.GetLayer() == B
        bb0 = fp.GetCourtyard(pcbnew.B_CrtYd if b0 else pcbnew.F_CrtYd).BBox()
        courtyards[1 if b0 else 0].append((pcbnew.ToMM(bb0.GetLeft()), pcbnew.ToMM(bb0.GetTop()),
                                          pcbnew.ToMM(bb0.GetRight()), pcbnew.ToMM(bb0.GetBottom()), ref0))


    silk_obs = {0: [], 1: []}
    for (ref, pin), (net, layers, x1, y1, x2, y2, cx, cy) in pad_geom.items():
        for L in layers:
            silk_obs[L].append((x1 - 0.03, y1 - 0.03, x2 + 0.03, y2 + 0.03))
    for (net, vx, vy) in routed_vias:
        for L in range(2):
            silk_obs[L].append((vx - 0.28, vy - 0.28, vx + 0.28, vy + 0.28))
    for L in range(2):
        for (x1, y1, x2, y2, r0) in courtyards[L]:
            if r0[0] in "UYJ" or r0.startswith(("SJ", "TP")):
                silk_obs[L].append((x1 + 0.2, y1 + 0.2, x2 - 0.2, y2 - 0.2))

    def vtext_bbox(s, x, y, size):
        b = text_bbox(s, 0, 0, size)
        w = b[2] - b[0]; h = b[3] - b[1]
        return (x - h / 2, y - w / 2, x + h / 2, y + w / 2)

    placed_refs = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        if ref in REF_POS:
            rx, ry, rv = REF_POS[ref]
            r = fp.Reference()
            r.SetPosition(V(rx, ry))
            if rv:
                r.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
            placed_refs.append(vtext_bbox(ref, rx, ry, 0.8) if rv else text_bbox(ref, rx, ry, 0.8))
            continue
        back = fp.GetLayer() == B
        L = 1 if back else 0
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
        bb = cy.BBox()
        x1 = pcbnew.ToMM(bb.GetLeft()); y1 = pcbnew.ToMM(bb.GetTop())
        x2 = pcbnew.ToMM(bb.GetRight()); y2 = pcbnew.ToMM(bb.GetBottom())
        cx = (x1 + x2) / 2; cyy = (y1 + y2) / 2
        rot = PLACE[ref][4]
        tb = text_bbox(ref, 0, 0, 0.8)
        w = tb[2] - tb[0]
        cands = []
        for d in (0.3, 0.4, 0.55, 0.85, 1.2, 1.7, 2.4, 3.2, 4.5, 6.0):
            cands += [(cx, y1 - d, False), (cx, y2 + d, False),
                      (x1 - d - w / 2 + 0.55, cyy, False),
                      (x2 + d + w / 2 - 0.55, cyy, False),
                      (x1 - d * 0.7, y1 - d * 0.7, False), (x2 + d * 0.7, y1 - d * 0.7, False),
                      (x1 - d * 0.7, y2 + d * 0.7, False), (x2 + d * 0.7, y2 + d * 0.7, False)]
        if rot in (90, 270):
            vc = []
            for d in (0.2, 0.3, 0.4, 0.55, 0.85, 1.2, 1.7, 2.4, 3.2, 4.5, 6.0):
                vc += [(x1 - d, cyy, True), (x2 + d, cyy, True),
                       (cx, y1 - d - w / 2 + 0.55, True), (cx, y2 + d + w / 2 - 0.55, True)]
            cands = vc + cands

        def score(tx, ty, vert):
            b2 = vtext_bbox(ref, tx, ty, 0.8) if vert else text_bbox(ref, tx, ty, 0.8)
            if b2[0] < 0.3 or b2[1] < 0.3 or b2[2] > 39.7 or b2[3] > 29.7:
                return None, b2
            n = 0
            n += sum(1 for c in silk_obs[L] if rects_hit(b2, c, 0.03))
            n += 2 * sum(1 for r in reserved if rects_hit(b2, r, 0.05))
            n += 3 * sum(1 for r in placed_refs if rects_hit(b2, r, 0.05))
            return n, b2

        chosen = None
        best = None
        for (tx, ty, vert) in cands:
            n, b2 = score(tx, ty, vert)
            if n is None:
                continue
            if n == 0:
                chosen = (tx, ty, vert, b2)
                break
            if best is None or n < best[0]:
                best = (n, tx, ty, vert, b2)
        if chosen is None:
            if best is not None:
                chosen = (best[1], best[2], best[3], best[4])
                print("REF BEST-EFFORT", ref, "overlaps", best[0])
            else:
                chosen = (cx, y1 - 0.55, False, text_bbox(ref, cx, y1 - 0.55, 0.8))
                print("REF FALLBACK", ref)
        r = fp.Reference()
        r.SetPosition(V(chosen[0], chosen[1]))
        if chosen[2]:
            r.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        placed_refs.append(chosen[3])

    return board

def write_libraries(board):
    os.makedirs("custom.pretty", exist_ok=True)
    for fp in board.GetFootprints():
        if fp.GetReference() == "U1":
            pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(
                os.path.abspath("custom.pretty"), fp)
    lib = ['(kicad_symbol_lib (version 20211014) (generator kicad_symbol_editor)']
    for name in ["VL53L9CX", "TCA39306", "TXS0104EPW", "LDO5", "XO4", "R2P",
                 "C2P", "SJ2P", "TP1P", "J1X8"]:
        lib.append(SYMS[name].replace(f'(symbol "custom:{name}"',
                                      f'(symbol "{name}"', 1))
    lib.append(')')
    open("custom.kicad_sym", "w").write("\n".join(lib) + "\n")
    fps = ["Capacitor_SMD", "Resistor_SMD", "Package_TO_SOT_SMD", "Package_SO",
           "Crystal", "Jumper", "TestPoint", "Connector_PinHeader_2.54mm",
           "MountingHole"]
    ft = ['(fp_lib_table', '  (version 7)',
          '  (lib (name "custom") (type "KiCad") (uri "${KIPRJMOD}/custom.pretty") (options "") (descr ""))']
    for f in fps:
        ft.append(f'  (lib (name "{f}") (type "KiCad") (uri "${{KICAD10_FOOTPRINT_DIR}}/{f}.pretty") (options "") (descr ""))')
    ft.append(')')
    open("fp-lib-table", "w").write("\n".join(ft) + "\n")
    st = ['(sym_lib_table', '  (version 7)',
          '  (lib (name "custom") (type "KiCad") (uri "${KIPRJMOD}/custom.kicad_sym") (options "") (descr ""))',
          ')']
    open("sym-lib-table", "w").write("\n".join(st) + "\n")


def main():
    with open(os.path.join(HERE, "VL53L9CX_i3c_breakout.kicad_sch"), "w") as f:
        f.write(build_schematic())
    pro = {
        "board": {"design_settings": {
            "defaults": {},
            "rules": {
                "min_clearance": 0.15, "min_through_hole_diameter": 0.25,
                "min_hole_clearance": 0.2, "min_hole_to_hole": 0.2,
                "solder_mask_min_width": 0.05, "min_track_width": 0.12,
                "min_via_diameter": 0.5, "min_via_annular_width": 0.1,
                "min_copper_edge_clearance": 0.3, "min_text_height": 0.8,
            },
            "track_widths": [0.25],
            "via_dimensions": [{"diameter": 0.5, "drill": 0.25}],
        }},
        "meta": {"filename": "VL53L9CX_i3c_breakout.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [{
                "bus_width": 12, "clearance": 0.15, "diff_pair_gap": 0.25,
                "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "name": "Default", "track_width": 0.25,
                "via_diameter": 0.5, "via_drill": 0.25, "wire_width": 6,
            }],
            "meta": {"version": 3},
            "net_colors": None, "netclass_assignments": None,
            "netclass_patterns": [],
        },
    }
    with open(os.path.join(HERE, "VL53L9CX_i3c_breakout.kicad_pro"), "w") as f:
        json.dump(pro, f, indent=2)
    board = build_pcb()
    pcbnew.SaveBoard(os.path.join(HERE, "VL53L9CX_i3c_breakout.kicad_pcb"), board)
    write_libraries(board)
    print("pcb written")


if __name__ == "__main__":
    main()
