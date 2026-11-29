#!/usr/bin/env python3
"""Generate + verify the KiCad footprint for SC035HGS-MSMNN00 (32-ball WLCSP).

Source: SC035HGS datasheet Preliminary V0.5, section 1.3 table 1-2 (MIPI ball
map, Package Top View) and section 5.2.2 table 5-3 (package dimensions).
Transcribed in files/sc035hgs_deep_dive_2026-11-29.md appendix.

CRITICAL - mirror rule: the datasheet ball map is a TOP view (through the
cover glass). A PCB footprint is a BOTTOM view of the package, so the map is
mirrored left-right (columns reversed: footprint col = 9 - datasheet col).
Rows are NOT mirrored. This follows the deep-dive report's explicit note
("furiintopurinto sakusei ji wa sayuu wo hanten saseru").

Coordinates (KiCad footprint local, mm, origin = chip centre, +x east,
+y south as drawn on the board top view):
    x = (4.5 - col) * 0.4        # col 1..8, mirrored
    y = (row - 4.5) * 0.3        # row A=1 .. H=8, not mirrored

Pads: NSMD, copper diameter 0.20mm (ball diameter 0.25mm; no vendor
recommended land pattern exists in the datasheet - 0.20 NSMD is the
starting design value from the deep-dive report, to be confirmed with
the assembly house).

Optical centre (pixel centre), datasheet: (+38.98, -172.655) um from chip
centre. Assuming the package drawing's usual convention (x east, y north /
up in top view): x = +0.039 east, y = -0.173 in y-up terms = 0.173 SOUTH.
Converted to footprint coordinates (x mirrored, KiCad +y = south):
    x_fp = -0.039,  y_fp = +0.173
    => optical centre in footprint coords: (-0.039, +0.173)
CAVEAT: if the datasheet axis is y-down (image style) instead of y-up,
the y sign flips. The magnitude (0.173mm) is certain, the sign is marked
VERIFY ON FIRST ARTICLE (principal-point calibration) in the design doc.
"""
import csv
import os
import re
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "custom.pretty")
FP_NAME = "SC035HGS_WLCSP32"
os.makedirs(LIB, exist_ok=True)

# Datasheet ball map (MIPI version, top view): ball -> signal
BALLMAP = {
    "A2": "OTPPGM", "A4": "AVDD", "A6": "SID1", "A8": "AGND",
    "B1": "LEDSTROBE", "B3": "TRIG", "B5": "AGND", "B7": "XSHUTDN",
    "C2": "SDA", "C4": "DVDD", "C6": "SID0", "C8": "RSTM",
    "D1": "EXTCLK", "D3": "SCL", "D5": "DOGND", "D7": "VREFGS",
    "E2": "DOGND", "E4": "DVDD", "E6": "AVDD", "E8": "VREF1",
    "F1": "DVDD", "F3": "MD0P", "F5": "MD1N", "F7": "VREFN1",
    "G2": "MD0N", "G4": "MCP", "G6": "AGND", "G8": "VREFH",
    "H1": "DOVDD", "H3": "MCN", "H5": "MD1P", "H7": "VREFN",
}
PKG_X, PKG_Y = 3.7038, 3.0720
PITCH_X, PITCH_Y = 0.4, 0.3
PAD_D = 0.20
OPT_X, OPT_Y = -0.039, 0.173  # optical centre, footprint coords (see docstring)


def ball_xy(ball):
    row = ord(ball[0]) - ord("A") + 1
    col = int(ball[1:])
    return (4.5 - col) * PITCH_X, (row - 4.5) * PITCH_Y


def U():
    return str(uuid.uuid4())


def fmt(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# ---------- self-checks on the source data ----------
assert len(BALLMAP) == 32, len(BALLMAP)
for ball in BALLMAP:
    row = ord(ball[0]) - ord("A") + 1
    col = int(ball[1:])
    assert (row + col) % 2 == 1, f"{ball} breaks checkerboard parity"
# edge distances S1/S2 from the datasheet must fall out of the grid
xs = sorted(ball_xy(b)[0] for b in BALLMAP)
ys = sorted(ball_xy(b)[1] for b in BALLMAP)
assert abs((PKG_X / 2 - max(xs)) - 0.4519) < 1e-9
assert abs((PKG_Y / 2 - max(ys)) - 0.4860) < 1e-9
# nearest-neighbour distance must be the diagonal 0.5mm
pts = {b: ball_xy(b) for b in BALLMAP}
dmin = min(
    ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
    for b, (ax, ay) in pts.items()
    for b2, (bx, by) in pts.items()
    if b < b2
)
assert abs(dmin - 0.5) < 1e-9, dmin
# mirror spot-checks: B1 (datasheet NW ball) must land on the EAST side
def _close(p, q):
    return abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9
assert _close(ball_xy("B1"), (1.4, -0.75))
assert _close(ball_xy("H7"), (-1.0, 1.05))   # VREFN, datasheet SE -> footprint SW
assert _close(ball_xy("F3"), (0.6, 0.45))    # MD0P
print("source-data checks OK: 32 balls, checkerboard, S1/S2, dmin=0.5mm, mirror spot-checks")

# ---------- write the footprint ----------
out = []
out.append(f'(footprint "{FP_NAME}"')
out.append('  (version 20240108) (generator "gen_footprint.py") (generator_version "1.0")')
out.append('  (layer "F.Cu")')
out.append('  (descr "SmartSens SC035HGS-MSMNN00 32-ball WLCSP, 3.7038x3.0720mm, pitch 0.4x0.3mm checkerboard, NSMD pads 0.20mm. Ball map mirrored from datasheet top view. Optical centre offset (-0.039,-0.173)mm from chip centre.")')
out.append('  (tags "WLCSP SC035HGS image sensor")')
out.append('  (property "Reference" "REF**" (at 0 -2.6 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U())
out.append('  (property "Value" "%s" (at 0 2.6 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % (FP_NAME, U()))
out.append('  (attr smd)')
# Fab outline = package body
hx, hy = PKG_X / 2, PKG_Y / 2
out.append('  (fp_rect (start %s %s) (end %s %s) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (uuid "%s"))' % (fmt(-hx), fmt(-hy), fmt(hx), fmt(hy), U()))
# Courtyard 0.25mm around body
out.append('  (fp_rect (start %s %s) (end %s %s) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % (fmt(-hx - 0.25), fmt(-hy - 0.25), fmt(hx + 0.25), fmt(hy + 0.25), U()))
# Pin-1 marker: ball A2 sits at footprint (-1.0,-1.05); marker dot NW outside body
out.append('  (fp_circle (center %s %s) (end %s %s) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % (fmt(-hx - 0.45), fmt(-hy - 0.45), fmt(-hx - 0.33), fmt(-hy - 0.45), U()))
out.append('  (fp_text user "A2" (at -1.0 -1.75 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.08))))' % U())
# Optical centre cross on Fab
out.append('  (fp_line (start %s %s) (end %s %s) (stroke (width 0.06) (type solid)) (layer "F.Fab") (uuid "%s"))' % (fmt(OPT_X - 0.3), fmt(OPT_Y), fmt(OPT_X + 0.3), fmt(OPT_Y), U()))
out.append('  (fp_line (start %s %s) (end %s %s) (stroke (width 0.06) (type solid)) (layer "F.Fab") (uuid "%s"))' % (fmt(OPT_X), fmt(OPT_Y - 0.3), fmt(OPT_X), fmt(OPT_Y + 0.3), U()))
out.append('  (fp_text user "OPT" (at %s %s 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.5 0.5) (thickness 0.07))))' % (fmt(OPT_X), fmt(OPT_Y + 0.55), U()))
for ball in sorted(BALLMAP, key=lambda b: (b[0], int(b[1:]))):
    x, y = ball_xy(ball)
    out.append(
        '  (pad "%s" smd circle (at %s %s) (size %s %s) (layers "F.Cu" "F.Mask" "F.Paste") '
        '(solder_mask_margin 0.03) (solder_paste_margin -0.03) (uuid "%s"))'
        % (ball, fmt(x), fmt(y), PAD_D, PAD_D, U())
    )
out.append('  (embedded_fonts no)')
out.append(")")
fp_path = os.path.join(LIB, FP_NAME + ".kicad_mod")
with open(fp_path, "w") as f:
    f.write("\n".join(out) + "\n")
print("footprint written:", fp_path)

# ---------- CSV for human review ----------
csv_path = os.path.join(HERE, "sc035hgs_pad_table.csv")
with open(csv_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ball", "signal", "fp_x_mm", "fp_y_mm", "note"])
    for ball in sorted(BALLMAP, key=lambda b: (b[0], int(b[1:]))):
        x, y = ball_xy(ball)
        w.writerow([ball, BALLMAP[ball], f"{x:.2f}", f"{y:.2f}", "x mirrored from datasheet top view"])
print("pad table written:", csv_path)

# ---------- read-back verification ----------
txt = open(fp_path).read()
pads = re.findall(r'\(pad "([A-H][1-8])" smd circle \(at ([-\d.]+) ([-\d.]+)\)', txt)
assert len(pads) == 32, len(pads)
for ball, xs_, ys_ in pads:
    ex, ey = ball_xy(ball)
    assert abs(float(xs_) - ex) < 1e-9 and abs(float(ys_) - ey) < 1e-9, ball
print("read-back verification OK: all 32 pads at computed coordinates")
