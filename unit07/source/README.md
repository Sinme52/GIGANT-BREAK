# 07号機の作り方

1. 元絵 → gpt-image（edit, medium）で三面図。正面と側面の左右の取り違えを直して4方向の絵にした（unit07-turnaround.png）。
2. Meshy multi-image-to-3d（latest, geometry 4k, 4K テクスチャ, 30万面, 35 クレジット）→ meshy-robot-original.glb
3. 銃は gun.py（Blender）で組み、Meshy retexture（10 クレジット）の質感を guntex.py で塗り直し、gunfix.py で仕上げ。
4. emis.py（噴射口とセンサーの発光）→ rig.py（骨と重み）→ pose.py（銃を持つ姿勢）→ export.py -- full / lite。

スクリプトは作業フォルダ（bl/, meshy1/, tex/）を前提にした相対パスで書いてある。Blender 4.5 LTS、Blender 側の Python に scipy が必要。

## 置いてあるもの
- `posed.blend`: 骨を入れて銃を持たせた Blender ファイル（本体の絵は `tex/` を読む）。`rig.blend` は `rig.py` で作り直せるので置いていない。
- `turnaround/`: 三面図の途中の絵と指示文。`sheet-draft-*` が最初の2案、`*0.png` が切り出し、`side*-fix` が側面の描き直し、`*1.png` が Meshy に渡した4方向。
- `meshy-tasks/`: Meshy に頼んだときの設定の記録（期限つきのダウンロードリンクは省いた）。
- `checks/`: 見た目の確認に使ったスクリプト。
- 元にした背面のイラストは、ここには入れていない。
