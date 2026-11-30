# SC035HGS adapter (IADIY MCM03M180M7 -> 22p host) — design notes

Status (2026-11-30): circuit + schematic + floorplan + routing drafted in
KiCad 10 via build_design.py (generator, same style as SC035HGS_sensor).
ERC 0 errors. Board nets = 27/27 intended nets.
DRC NOT yet clean: ~210 items total, of which shorting ~43 /
tracks_crossing ~47 / clearance ~39; the rest is cosmetic
(silk / courtyard / mask-bridge knock-ons). Remaining real violations
concentrate in (a) the SE cluster around U4/U5/SJ2/Q1/Q2/R2/R3,
(b) the MCLK/SDA/SJ1 corridor, (c) the MIPI B-layer fanout crossings.
Not fabrication-ready. No order without user instruction.

## Circuit (as designed)
- J1: module 24p FPC (MCM03M180M7 pinout per IADIY datasheet).
- J2: host 22p FPC, Pi-5-style pinout (D2/D3 NC; pin17 PWDN in,
  pin18 IO1 clock in, pin20/21 I2C 3V3, pin22 +3V3).
- J3: aux header 1x5 (+3V3 / GND / TRIG in / NC / PWDN in).
- Power: host +3V3 -> 3x TLV702 (AVDD 2.8 / DOVDD 1.8 / DVDD 1.5),
  EN sequencing DVDD -> AVDD via RC chain (R4/C1, R5/C2), same scheme
  as the bare-sensor board.
- Y1 24 MHz XO; SJ1 selects XO vs host IO1 clock into module MCLK.
- I2C level shift Q1/Q2 BSS138 (3V3 <-> DOVDD), pull-ups R2/R3.
- TRIG: J3 pin3 only (user decision 2026-11-30, separate input),
  U4 SN74LVC1T45 3.3->1.8 into module pin2. LED STROBE is not on the
  module FPC; ring strobe stays P4-GPIO timed off TRIG.
- PWDN: U5 1T45 from host pin17 / J3 pin5; SJ2 selects U5 output vs
  autonomous RC node (R6/R7 divider from AVDD + C3); R9 pull-down.

## Board
30x30 mm, 4-layer (F / In1 GND / In2 / B), GND zones F+In1+B,
vias 0.4/0.2, M2 holes at the corners.

## Verify on real hardware / at order time
- Module FPC contact side and pin-1 orientation vs J1 footprint.
- PWDN polarity assumed XSHUTDN-like (active-low shutdown).
- MIPI RDN/RDP naming taken as N<->N, P<->P per datasheet drawing.
- Waveshare CAM IO0/IO1 functions on the host side.
- Module NoIR / IR-filter variant, price and sales channel (IADIY).
- M7 lens choice for 40-50 deg horizontal FOV.
