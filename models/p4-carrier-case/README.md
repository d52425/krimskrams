# P4 carrier case — 90mm cube

天網（ESP32-P4 ノード）キャリア基板を収める 90×90×90mm キューブケース。SolidCraft CLI（0.51.2）の JSON コマンドスクリプトで生成。

![body iso](shot_body_iso.png)
![front panel](shot_body_frontpanel.png)
![lens mount](shot_lensmount_iso.png)
![bottom](shot_body_bottom.png)
![lid iso](shot_lid_iso.png)

## 面の役割（v2、2026-11-29 リテイク）

- **正面**：カメラ＋LED リング（レンズマウント経由）
- **底面**：LAN（RJ45）＋三脚マウントネジ
- **背面（蓋）**：キャリア基板をマウント

## パーツ構成（v3 でレンズマウントを分離）

本体・蓋・**レンズマウント**の3パーツ。レンズマウントは前面パネルの内側に M3×4（64×64mm パターン）で固定し、カメラモジュールと LED リングを保持する。前面パネル側は Ø58 の窓＋Ø3.4 バカ穴4つだけになったので、カメラ／リングの仕様変更はレンズマウントの作り直しだけで済む。

## 構成

| 部品 | ファイル | 寸法 |
|---|---|---|
| 本体 | `case_body.json` → `case_body.sc` / `.step` / `.stl` | 90×90×87.5mm、壁 2.5mm シェル、背面開口、前面は Ø58 窓 |
| 蓋 | `case_lid.json` → `case_lid.sc` / `.step` / `.stl` | 90×90×2.5mm 板＋基板スタンドオフ（内側に 12mm 突出） |
| レンズマウント | `lens_mount.json` → `lens_mount.sc` / `.step` / `.stl` | 76×76×3mm 板＋カメラ用ボス（背面に 4mm 突出）。レンズ穴 Ø14、リング穴 4× Ø2.5（PCD 46）、カメラ穴 4× Ø2.5（34×34 パターン、仮値） |
| 合体 | — | 87.5 + 2.5 = **90mm** |

## 基板との整合（実測値ベース）

- キャリア基板は `pcb/P4_carrier` の実データから：外形 **86×63mm**、M3 取付穴は **78×55mm パターン**（各辺から 4mm インセット、Ø3.2）
- 基板は蓋側の4本のスタンドオフ（Ø7、高さ 12mm、Ø2.5 下穴）に M3 で固定する方式。基板を蓋に付けてから本体に閉める
- 本体四隅のポスト（Ø7、下穴 Ø2.5）に蓋を M3×4 で締結（蓋側は Ø3.4 バカ穴）

## 各面の開口

- **正面**：Ø58 の窓＋レンズマウント取付穴 4× Ø3.4（64×64mm パターン）。レンズ穴 Ø14 と LED リング（FRS5CC Ø52.5）取付穴 4× Ø2.5／**PCD 46mm**（仮値）はレンズマウント側に移設
- **底面**：LAN 窓 16×15mm（背面寄り・左寄せ）＋ 三脚マウント穴 **Ø6.4mm×深さ8mm**（1/4-20 熱圧入インサート用、内側に Ø14 ボス付き）。三脚穴は底面中央
- **左側面**：通気スリット 5本（14×9mm ×3 ＋ 5×17mm ×2）。v1 にあった側面 RJ45 窓は廃止し、LAN は底面へ移動

## 再生成

```
solidcraft-cli run case_body.json --out case_body.stl --out case_body.step --save case_body.sc
solidcraft-cli run case_lid.json  --out case_lid.stl  --out case_lid.step  --save case_lid.sc
solidcraft-cli run lens_mount.json --out lens_mount.stl --out lens_mount.step --save lens_mount.sc
solidcraft-cli eval case_body.sc        # 体積・外形の計測
solidcraft-cli snapshot case_body.sc --out shot.png --view iso
```

座標系：X=幅、Y=高さ、Z=奥行（前面が Z=0、背面開口が Z=87.5）。snapshot の view 名はレンダラ基準（前面パネルは `--view bottom` で見える）。

## 仮置き・未確定

- 底面 LAN 窓の位置は「背面寄り・左寄せ」の置き方で、基板上の 32088 の実位置とケーブル取り回しに合わせて要調整。JSON の数値を直すだけ
- リングライト穴 PCD 46 は FRS5CC の取付穴実測がまだ無いので仮値
- 三脚穴 Ø6.4 は一般的な 1/4-20 インサート（外径 6.3〜6.5）の想定。使うインサートが決まったら合わせる
- 外形のフィレット（角丸）は未適用。印刷時の反り・強度を見て追加する
- レンズマウントのカメラ穴 34×34 パターンは仮値。カメラモジュール（B0165 等）の実穴位置が確定したら合わせる
