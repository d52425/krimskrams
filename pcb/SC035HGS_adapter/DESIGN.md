# SC035HGS adapter (IADIY MCM03M180M7 -> 22p host) — design notes

Status (2026-11-30): circuit + schematic + routing complete in
KiCad 10 via build_design.py (generator script), board enlarged to
35x35 mm and fully re-laid out (user decision 2026-11-30).
J1/J2 changed to vertical connectors (Molex 501951 series,
user request 2026-11-30) with custom footprints.
ERC 0 errors. Board nets = 27/27 intended nets.
DRC clean of real violations: 0 clearance / 0 shorting /
0 tracks_crossing / 0 unconnected / 0 dangling / 0 sliver.
Remaining 38 items are cosmetic only (silk_over_copper 19,
silk_overlap 6, silk_edge_clearance 1, courtyards_overlap 12).
Electrically fabrication-ready as a prototype; the
verify-on-real-hardware items below are still open.
No order without user instruction.

## Circuit (as designed)
- J1: module 24p FPC (MCM03M180M7 pinout per IADIY datasheet).
- J2: host 22p FPC, Pi-5-style pinout (D2/D3 NC; pin17 PWDN in,
  pin18 IO1 clock in, pin20/21 I2C 3V3, pin22 +3V3).
- J3: aux header 1x5 (+3V3 / GND / TRIG in / NC / PWDN in).
- Power: host +3V3 -> 3x TLV702 (AVDD 2.8 / DOVDD 1.8 / DVDD 1.5),
  EN sequencing DVDD -> AVDD via RC chain (R4/C1, R5/C2);
  U2 (DOVDD) EN is tied to +3V3 directly.
- Y1 24 MHz XO; SJ1 selects XO vs host IO1 clock into module MCLK.
- I2C level shift Q1/Q2 BSS138 (3V3 <-> DOVDD), pull-ups R2/R3.
- TRIG: J3 pin3 only (user decision 2026-11-30, separate input),
  U4 SN74LVC1T45 3.3->1.8 into module pin2. LED STROBE is not on the
  module FPC; ring strobe stays P4-GPIO timed off TRIG.
- PWDN: U5 1T45 from host pin17 / J3 pin5; SJ2 selects U5 output vs
  autonomous RC node (R6/R7 divider from AVDD + C3); R9 pull-down.

## Board
35x35 mm, 4-layer (F / In1 GND / In2 / B), GND zones F+In1+B,
vias 0.4/0.2, M2 holes at the corners (3,3) (32,3) (3,32) (32,32).
Connectors: J1 module FPC north edge, J2 host FPC south edge,
J3 aux header west edge.
J1 = Molex 501951-2430 (24 ckt), J2 = Molex 501951-2230 (22 ckt):
Easy-On V-Flip, vertical, 0.5 mm pitch, 1-sided contacts,
height 4.05 mm, FPC thickness 0.30 mm. Custom footprints in
custom.pretty, land pattern measured from the official drawing
SD-501951-001 (kept in the goal files): signal pads 0.60x1.20
staggered in two rows 2.90 apart, fitting-nail pads 0.80x1.40.
Pin 1 is in the front (actuator) row per the drawing
(odd pins front, even pins back). Actuators face inward:
J1 front faces south, J2 front faces north.

## Verify on real hardware / at order time
- Module FPC contact side and pin-1 orientation vs J1 footprint.
- 501951 pin-1 row convention (pin 1 = front/actuator row,
  odd front / even back) taken from SD-501951-001; the drawing
  alone cannot exclude a mirrored pattern view - check against
  the real part before fabrication.
- Host FPC contact side vs J2 front (actuator) direction.
- PWDN polarity assumed XSHUTDN-like (active-low shutdown).
- MIPI RDN/RDP naming taken as N<->N, P<->P per datasheet drawing.
- Waveshare CAM IO0/IO1 functions on the host side.
- Module NoIR / IR-filter variant, price and sales channel (IADIY).
- M7 lens choice for 40-50 deg horizontal FOV.
