# SC035HGS モジュール変換基板（IADIY MCM03M180M7 → 22p ホスト）

SC035HGS カメラモジュール（IADIY MCM03M180M7、24p FPC）を、Pi 5 系
22p CSI コネクタのホスト（ESP32-P4 ボード等）へつなぐための変換基板。
モジュール側は電源3系統（2.8/1.8/1.5V）を外部供給する仕様なので、
電源生成・シーケンス・クロック・レベル変換をこの基板が担う。
35×35mm、4層。

## 仕様・要点

- J1（北辺）：モジュール 24p FPC（Molex 501951-2430、垂直・V-Flip）。
  ピン配置は IADIY データシート準拠。アクチュエータは内向き（南）。
- J2（南辺）：ホスト 22p FPC（Molex 501951-2230、垂直・V-Flip、
  Pi 5 系ピン配置。pin17 = PWDN 入力、pin18 = IO1 クロック入力、
  pin20/21 = I2C 3.3V、pin22 = +3V3、D2/D3 は NC）。
  アクチュエータは内向き（北）。
- J1/J2 のフットプリントは Molex 公式図面 SD-501951-001 の推奨
  ランドパターンから起こしたカスタム品（`custom.pretty`）。
  信号パッドは千鳥配置、pin1 はアクチュエータ側の列（奇数ピン前列・
  偶数ピン後列、図面準拠）。
- J3（西辺）：補助ヘッダ 1×5（+3V3 / GND / TRIG 入力 / NC / PWDN 入力）。
  TRIG は 22p 側を通さずここから別入（2026-11-30 決定）。
- 電源：ホスト +3V3 → TLV702 ×3 で AVDD 2.8V / DOVDD 1.8V / DVDD 1.5V。
  EN シーケンスは RC チェーン（R4/C1 で DVDD、R5/C2 で AVDD）で
  DVDD → AVDD の順。DOVDD（U2）の EN は +3V3 直結。
- クロック：Y1 24MHz XO。SJ1 ハンダジャンパで XO / ホスト IO1 の
  どちらをモジュールの MCLK へ入れるか選択。
- I2C：Q1/Q2 BSS138 で 3.3V ↔ 1.8V レベル変換（プルアップ R2/R3）。
- TRIG：U4 SN74LVC1T45 で 3.3→1.8V 変換しモジュール pin2 へ。
  LED STROBE はモジュール FPC に出ていないので、リングストロボは
  P4 の GPIO で TRIG タイミングから駆動する想定。
- PWDN：U5 1T45 経由（ホスト pin17 / J3 pin5 から）。SJ2 で U5 出力 /
  自律 RC ノード（AVDD を R6/R7 分圧 + C3）のどちらかを選択。R9 プルダウン。
- 取付穴：M2 ×4（四隅）。

## BOM

| Ref | 部品 | 備考 |
|---|---|---|
| J1 | Molex 501951-2430（24p FPC、0.5mm、垂直 V-Flip） | モジュール側 |
| J2 | Molex 501951-2230（22p FPC、0.5mm、垂直 V-Flip） | ホスト側 |
| J3 | ピンヘッダ 2.54mm 1×5 | 補助入力 |
| U1 | TLV70228（SOT-23-5） | AVDD 2.8V |
| U2 | TLV70218（SOT-23-5） | DOVDD 1.8V |
| U3 | TLV70215（SOT-23-5） | DVDD 1.5V |
| U4 / U5 | SN74LVC1T45（SOT-23-6） | TRIG / PWDN レベル変換 |
| Q1 / Q2 | BSS138（SOT-23） | I2C レベル変換 |
| Y1 | 24MHz XO 3225（Abracon ASE 形状） | MCLK ソース |
| SJ1 / SJ2 | ハンダジャンパ 1×3（カスタム形状） | MCLK / PWDN 選択 |
| R2–R9 | 0603（10k / 18k / 33k） | プルアップ・分圧・EN 系 |
| C1–C41 | 0603（1µF / 10µF）、C23 のみ 0402 0.1µF | デカップリング・遅延 |

## レイアウト方針

- 4層（F / In1 GND / In2 信号 / B）。GND ゾーンは F・In1・B、
  各所にスチッチビア。ビア 0.4/0.2。
- MIPI 2レーン＋クロックは J1（北）から J2（南）へ最短で引き回し、
  ペアはなるべく同層・並走。
- LDO 3 個は北辺寄りに一列配置し、EN の RC チェーンと合わせて
  電源シーケンスを基板上で完結。

## 検証状態（2026-11-30）

- ERC エラー 0、ネット 27/27 一致。
- **KiCad 10.0.8 の kicad-cli DRC（ゾーン再充填あり）で実害違反 0 件**
  （clearance / shorting / crossing / unconnected / dangling /
  sliver すべて 0）。残り 35 件はシルク・コートヤードの
  見た目項目のみ。
- J1/J2 は当初案の水平タイプから垂直タイプ（Molex 501951）へ変更済み
  （2026-11-30）。
- 実機未検証。発注・実装前に DESIGN.md の「Verify on real
  hardware / at order time」を必ず確認すること（モジュール FPC の
  接点面・pin1 向き、PWDN 極性、モジュールの NoIR 可否など）。

## ファイル

- `SC035HGS_adapter.kicad_pro / .kicad_sch / .kicad_pcb` — KiCad 10 プロジェクト
- `build_design.py` — 回路図・基板の生成スクリプト（再生成用。KiCad 10 の python で実行：`KICAD_SHARE=<kicad share dir> python3 build_design.py`）
- `DESIGN.md` — 設計ノート（回路の意図・実機確認事項）
- `preview_pcb_top.svg / preview_schematic.pdf` — プレビュー
- `drc.rpt / erc.rpt` — KiCad 10.0.8 kicad-cli の DRC / ERC レポート
- `netlist.txt` — 検証時のネットリスト出力
