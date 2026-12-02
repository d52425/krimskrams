#!/usr/bin/env python3
"""Draw the system wiring diagram: P4 + camera module -> boost module
-> strobe driver board -> FRS5CC IR LED ring. The camera's exposure-
synced STROB output (photocoupler) drives the strobe board; sync
across nodes is PTP, each node triggers its own ring.
Output: wiring_diagram.png (PIL, Noto CJK)."""
from PIL import Image, ImageDraw, ImageFont

FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

W, H = 1800, 1100
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)

RED = (200, 40, 30)
BLK = (30, 30, 30)
ORG = (230, 110, 0)
BOXF = (247, 247, 247)
BOXT = (40, 40, 40)


def font(path, size):
    return ImageFont.truetype(path, size)


def box(x, y, w, h, title, sub=None):
    d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=BOXF,
                        outline=BOXT, width=3)
    d.text((x + w / 2, y + 34), title, font=font(FB, 30), fill=BOXT,
           anchor="ma")
    if sub:
        d.text((x + w / 2, y + 74), sub, font=font(FR, 22), fill=(90, 90, 90),
               anchor="ma")


def term(x, y, label, side="r", color=BLK):
    """Terminal dot on a box edge; label drawn inside the box."""
    d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=color, outline=BOXT, width=2)
    if side == "r":
        d.text((x + 18, y), label, font=font(FB, 23), fill=BOXT, anchor="lm")
    else:
        d.text((x - 18, y), label, font=font(FB, 23), fill=BOXT, anchor="rm")


def wire(pts, color, width=5):
    d.line(pts, fill=color, width=width, joint="curve")


def wlabel(x, y, text, color):
    d.text((x, y), text, font=font(FB, 24), fill=color, anchor="ma")


d.text((W / 2, 36), "IRリング ストロボ結線図", font=font(FB, 46),
       fill=BOXT, anchor="ma")
d.text((W / 2, 102), "カメラの露光同期 STROB → ストロボドライバ → LEDリング",
       font=font(FR, 25), fill=(90, 90, 90), anchor="ma")

                                                        
box(50, 300, 300, 300, "ESP32-P4 ボード", "（PoE 給電）")
box(520, 300, 340, 300, "昇圧モジュール", "（写真のもの）")
box(1030, 300, 340, 300, "ストロボドライバ基板", "（30×30mm）")
box(1540, 300, 230, 300, "IR LEDリング", "FRS5CC")
box(50, 660, 300, 180, "カメラモジュール", "InnoMaker OV9281")

                         
wire([(200, 600), (200, 660)], (120, 120, 120), 4)
d.text((212, 630), "CSI", font=font(FB, 22), fill=(120, 120, 120),
       anchor="lm")

                                 
term(350, 390, "5V", "l", RED)
term(350, 470, "GND", "l")
                                                                
                                             
term(350, 712, "", "l", ORG)
term(350, 772, "", "l", ORG)
d.text((430, 720), "STROB+", font=font(FB, 23), fill=ORG, anchor="ma")
d.text((430, 780), "STROB−", font=font(FB, 23), fill=ORG, anchor="ma")
                 
term(520, 390, "IN+", "r", RED)
term(520, 470, "IN−", "r")
term(860, 390, "OUT+", "l", RED)
term(860, 470, "OUT−", "l")
d.text((690, 520), "ボリュームで", font=font(FR, 22), fill=(90, 90, 90),
       anchor="ma")
d.text((690, 550), "12.0V に調整", font=font(FB, 22), fill=(90, 90, 90),
       anchor="ma")
                  
term(1030, 390, "+12V", "r", RED)
term(1030, 455, "GND", "r")
term(1030, 520, "ST+", "r", ORG)
term(1030, 585, "ST−", "r", ORG)
term(1370, 400, "RING+", "l", RED)
term(1370, 500, "RING−", "l")
                       
term(1540, 400, "+", "r", RED)
term(1540, 500, "−", "r")
d.ellipse([1615, 415, 1695, 495], outline=(230, 120, 0), width=10)

              
wire([(350, 390), (520, 390)], RED)
wlabel(435, 352, "+5V", RED)
wire([(350, 470), (520, 470)], BLK)
wire([(860, 390), (950, 390), (950, 390), (1030, 390)], RED)
wlabel(945, 330, "12.0V", RED)
wire([(860, 470), (950, 470), (950, 455), (1030, 455)], BLK)
                                                            
wire([(350, 712), (945, 712), (945, 520), (1030, 520)], ORG)
wire([(350, 772), (990, 772), (990, 585), (1030, 585)], ORG)
wlabel(700, 802, "STROB（露光同期・フォトカプラ出力）", ORG)
             
wire([(1370, 400), (1540, 400)], RED)
wire([(1370, 500), (1540, 500)], BLK)
wlabel(1455, 522, "FETでスイッチ", (90, 90, 90))

notes = [
    "・GND は全て共通（昇圧は非絶縁）。STROB はカメラ側フォトカプラの絶縁出力なので、ST+ / ST− はペアのまま基板へ（ST− を GND に落とさないこと）。",
    "・同期は PTP 前提。各ノードが自分のカメラの STROB で自分のリングを叩く（カメラ間に信号線は引かない）。",
    "・リングをつなぐ前に、昇圧モジュールの出力が 12.0V になっているか確認する。",
    "・FRS5CC は CDS をバイパス（ショート）して「12V が来れば点灯」にしておくこと。",
]
for i, n in enumerate(notes):
    d.text((60, 872 + i * 52), n, font=font(FR, 24), fill=BOXT, anchor="la")

img.save("/home/hatch/workspace/goals/esp32-p4-ir-tracker/files/pcb/"
         "IR_ring_strobe_driver/wiring_diagram.png")
print("saved")
