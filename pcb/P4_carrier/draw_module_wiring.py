#!/usr/bin/env python3
"""Per-module connection diagram for the ESP32-P4 IR tracker node.

Panel A: carrier build (P4 carrier rev C + AE-LMR62421 boost module).
Panel B: standalone strobe driver build (universal-board prototype).
Signal flow in both: P4 GPIO5 triggers the camera (EXT TRIG, J3); the
camera's exposure-synced STROB output (J2, photocoupler) drives the
MOSFET that strobes the FRS5CC ring. Node sync is PTP; each node
triggers its own camera.
Output: module_wiring.png (PIL, Noto CJK)."""
from PIL import Image, ImageDraw, ImageFont

FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

W, H = 1900, 2280
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)

BLK = (30, 30, 30)
BOXF = (247, 247, 247)
P12 = (200, 40, 30)
P5 = (230, 110, 0)
SIG = (30, 90, 200)
TRG = (20, 140, 60)
CSI = (120, 120, 120)
HDR = (60, 60, 160)


def font(path, size):
    return ImageFont.truetype(path, size)


def box(x, y, w, h, title, lines=(), title_size=29):
    d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=BOXF,
                        outline=BLK, width=3)
    d.text((x + w / 2, y + 16), title, font=font(FB, title_size),
           fill=BLK, anchor="ma")
    ty = y + 16 + title_size + 18
    for ln in lines:
        d.text((x + 18, ty), ln, font=font(FR, 20), fill=(70, 70, 70),
               anchor="la")
        ty += 27


def dot(x, y, color):
    d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=color, outline=BLK, width=2)


def tlabel(x, y, text, anchor="la", color=BLK, size=20):
    d.text((x, y), text, font=font(FB, size), fill=color, anchor=anchor)


def wire(pts, color, width=5):
    d.line(pts, fill=color, width=width, joint="curve")


def wlabel(x, y, text, color, size=21):
    f = font(FB, size)
    tb = d.textbbox((x, y), text, font=f, anchor="ma")
    d.rectangle([tb[0] - 6, tb[1] - 3, tb[2] + 6, tb[3] + 3], fill="white")
    d.text((x, y), text, font=f, fill=color, anchor="ma")


def panel_title(y, text):
    d.text((30, y), text, font=font(FB, 34), fill=BLK, anchor="la")
    d.line([(30, y + 52), (W - 30, y + 52)], fill=BLK, width=3)


def note(y, text):
    d.text((30, y), text, font=font(FR, 20), fill=(70, 70, 70), anchor="la")





panel_title(24, "A. キャリア構成（P4 キャリア rev C）")

box(30, 96, 330, 104, "PoE スイッチ", ("PoE 給電 + LAN（PTP）",), 26)
dot(195, 200, P5)

box(30, 268, 430, 330, "ESP32-P4-POE-ETH (32088)",
    ("RJ45：PoE 受電", "USB-C：補助電源・書込", "",
     "2×20 ヘッダ（キャリア J8 へ）",
     " pin40 VBUS 5.0V / pin39 VSYS",
     " pin10 GPIO5 = トリガー出力", " GND 3/8/13/18/23/28/33/38"))
dot(195, 268, P5)
dot(460, 360, HDR)
dot(150, 598, CSI)

box(580, 268, 540, 420, "P4 キャリア rev C",
    ("J8 ソケット：32088 を受ける", "SJ1：5V 選択（既定 = VBUS 5.0V）",
     "F1 ポリヒューズ → 昇圧へ", "", "ストロボ入力段",
     " R5 470Ω / R4 10k / R1 100Ω / R2 10k", " ゲート約 5.7V（12V 時）",
     "", "TP1 = +5V / TP2 = +12V"))
dot(580, 360, HDR)
dot(880, 268, P5)
dot(1010, 268, P12)
dot(950, 688, SIG)
dot(700, 688, TRG)
dot(1120, 470, P12)
tlabel(962, 700, "J5 STROB IN", "la", SIG)
tlabel(688, 700, "J6 TRIG OUT", "ra", TRG)
tlabel(1102, 436, "J2", "ma", P12)

box(790, 96, 380, 104, "昇圧モジュール AE-LMR62421",
    ("出力 12.0V に調整（VR1 / 18kΩ 固定）",), 24)
dot(880, 200, P5)
dot(1010, 200, P12)

box(30, 700, 430, 300, "カメラ InnoMaker OV9281 V2",
    ("CSI 15ピン FPC", "J3 EXT TRIG（カプラ入力 3.3–5.0V）",
     " pin1 TRIG+ / pin2 TRIG−",
     "J2 STROB（カプラ出力・最大 50mA）",
     " pin1 STROB+ / pin2 STROB−", "M12 レンズ（狭角へ交換）"))
dot(150, 700, CSI)
dot(460, 790, TRG)
dot(460, 880, SIG)
tlabel(442, 758, "J3", "ra", TRG)
tlabel(442, 848, "J2", "ra", SIG)

box(1330, 700, 420, 190, "IR リング FRS5CC (850nm)",
    ("上 = R+ (+12V) / 下 = R− (ドレイン)",
     "定格 12V / 200mA（最大 18V は短パルス）", "CDS はバイパス済みにすること"))
dot(1330, 770, P12)
dot(1330, 830, BLK)

wire([(195, 200), (195, 268)], P5)
wlabel(300, 218, "RJ45", P5)
wire([(460, 360), (580, 360)], HDR, 9)
wlabel(520, 318, "2×20 ヘッダ", HDR, 19)
wire([(880, 268), (880, 200)], P5)
wlabel(806, 234, "J3→CN1 +5V/GND", P5, 18)
wire([(1010, 268), (1010, 200)], P12)
wlabel(1096, 234, "J4→CN2 +12V/GND", P12, 18)
wire([(150, 598), (150, 700)], CSI)
wlabel(268, 634, "CSI（15→22 変換ケーブル）", CSI, 19)
wire([(460, 790), (700, 790), (700, 688)], TRG)
wlabel(580, 758, "TRIG+ / TRIG−", TRG)
wire([(460, 880), (950, 880), (950, 688)], SIG)
wlabel(705, 892, "STROB+ / STROB−", SIG)
wire([(1120, 470), (1240, 470), (1240, 770), (1330, 770)], P12)
wire([(1240, 770), (1240, 830), (1330, 830)], BLK)
wlabel(1180, 500, "リング出力", P12, 19)

note(1030, "同期：PTP でスケジュールを揃え、各ノードが GPIO5 で自分のカメラをトリガーする（トリガーモード切替は I2C レジスタ操作）。")
note(1062, "STROB は絶縁出力なのでペアのまま配線し、ST− を GND に落とさないこと。")




panel_title(1140, "B. 単体ドライバ構成（ユニバーサル基板での試作）")

box(30, 1250, 430, 310, "ESP32-P4-POE-ETH (32088)",
    ("USB-C または PoE で給電", "", "ヘッダから取り出し",
     " pin40 VBUS 5V / GND", " pin10 GPIO5 = トリガー出力",
     "", "CSI 22ピン（カメラへ）"))
dot(460, 1330, P5)
dot(460, 1420, TRG)
dot(150, 1560, CSI)
tlabel(478, 1300, "5V/GND", "la", P5)
tlabel(478, 1390, "GPIO5", "la", TRG)

box(830, 1218, 380, 104, "汎用昇圧モジュール",
    ("ボリュームで 12.0V に調整",), 24)
dot(830, 1270, P5)
dot(1020, 1322, P12)

box(830, 1520, 470, 300, "ストロボドライバ rev C",
    ("J1（4P 端子台）", " pin1 +12V / pin2 GND",
     " pin3 ST+ / pin4 ST−", "J2（2P 端子台）",
     " 上 = R+ (+12V) / 下 = R− (ドレイン)",
     "Q1 MOSFET ローサイドスイッチ"))
dot(1020, 1520, P12)
dot(830, 1620, SIG)
dot(1300, 1655, P12)
tlabel(1020, 1486, "J1.1/2 電源", "ma", P12)
tlabel(1282, 1620, "J2", "ma", P12)

box(30, 1700, 430, 300, "カメラ InnoMaker OV9281 V2",
    ("CSI 15ピン FPC", "J3 EXT TRIG（カプラ入力 3.3–5.0V）",
     " pin1 TRIG+ / pin2 TRIG−",
     "J2 STROB（カプラ出力・最大 50mA）",
     " pin1 STROB+ / pin2 STROB−", "M12 レンズ（狭角へ交換）"))
dot(150, 1700, CSI)
dot(460, 1790, TRG)
dot(460, 1880, SIG)
tlabel(442, 1758, "J3", "ra", TRG)
tlabel(442, 1848, "J2", "ra", SIG)

box(1420, 1560, 420, 190, "IR リング FRS5CC (850nm)",
    ("上 = R+ (+12V) / 下 = R− (ドレイン)",
     "定格 12V / 200mA（最大 18V は短パルス）", "CDS はバイパス済みにすること"))
dot(1420, 1620, P12)
dot(1420, 1690, BLK)

wire([(460, 1330), (660, 1330), (660, 1270), (830, 1270)], P5)
wlabel(660, 1296, "5V / GND", P5)
wire([(1020, 1322), (1020, 1520)], P12)
wlabel(1020, 1420, "+12V / GND", P12, 19)
wire([(460, 1420), (520, 1420), (520, 1790), (460, 1790)], TRG)
wlabel(520, 1620, "GPIO5 → 220Ω → TRIG", TRG, 19)
wire([(460, 1880), (640, 1880), (640, 1620), (830, 1620)], SIG)
wlabel(550, 1848, "STROB+ / STROB−", SIG, 19)
wire([(150, 1560), (150, 1700)], CSI)
wlabel(268, 1614, "CSI（15→22 変換ケーブル）", CSI, 19)
wire([(1300, 1655), (1370, 1655), (1370, 1620), (1420, 1620)], P12)
wire([(1370, 1655), (1370, 1690), (1420, 1690)], BLK)

note(2060, "トリガーの 220Ω はユニバーサル基板上に置く（キャリア構成では基板上の R6）。STROB の扱いは A と同じ。")
note(2092, "昇圧は常時 ON、パルスは MOSFET だけで切る。リング接続前に必ず 12.0V を確認すること。")

img.save("/home/hatch/workspace/goals/esp32-p4-ir-tracker/files/pcb/"
         "P4_carrier/module_wiring.png")
print("saved")
