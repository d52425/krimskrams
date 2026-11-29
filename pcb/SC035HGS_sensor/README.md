# SC035HGS センサーボード（素子単体ルート）

SmartSens SC035HGS-MSMNN00（32ボール WLCSP）を自前基板に載せる
ESP32-P4（Waveshare 32088）用センサーボード。設計判断と現状は
`DESIGN.md` を参照。**v0 ドラフト — 発注不可**（DRC 残件あり）。

## ファイル

- `build_design.py` — 回路図＋基板の生成スクリプト（キャリア基板と同方式）
- `gen_footprint.py` — WLCSP フットプリント生成＋自動検証
- `SC035HGS_sensor.kicad_sch` / `.kicad_pcb` / `.kicad_pro`
- `custom.pretty/` — SC035HGS_WLCSP32、SJ_1x03（ハンダジャンパ）
- `sc035hgs_pad_table.csv` — 全32ボールの基板座標表
- `preview_schematic.pdf` / `preview_pcb_top.svg` — プレビュー
- `netlist.txt` — 設計意図のネット表（回路図ネットリストと全数照合済み）
- `erc.rpt` / `drc.rpt` — 検証レポート

## 再生成

```
KICAD_SHARE=<kicad share> <kicad python3> gen_footprint.py
KICAD_SHARE=<kicad share> <kicad python3> build_design.py
kicad-cli pcb drc --refill-zones --save-board SC035HGS_sensor.kicad_pcb
```
