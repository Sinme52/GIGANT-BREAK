# 07号機 手作り版（Meshy 不使用）
形・骨・塗装とも Meshy を使っていない。三面図（../../unit07/unit07-turnaround.png）の画素を単位に、Blender のスクリプトで組む。
1. `unit07.py`（道具は `kit.py`、UV は `uv.py`）→ `geo.blend`
2. `bake.sh`（`maps.py` で位置・向き・AO・角を焼き、`tex.py` で下塗り）
3. `views.py` で前後左右上を撮り、`exr.py`、gpt-image の edit（文は `pp.txt`、結果は `paint/`）で描き込み、`proj.py` で立体へ写す。斜め4方向は `v2.sh`
4. `maps2.py`（粗さ・金属・発光・凹凸）、銃は `gun.py`→`gunmaps.py`→`guntex.py`。`rig.py` は銃の形だけ `gunfix.py` の出力から読み、絵は差し替える
5. `trim.py`（見えない面を落とす）→ `export.py -- full|lite`、ビューアは `vexp.py`→`pack.py`
- gunfix.py は元は Meshy 由来の絵も貼る。手作り版では絵を使わない。

## 置いてあるもの
- `posed.blend`: 骨を入れて銃を持たせた Blender ファイル（絵は `tex/` を読む）。`geo.blend` は塗る前の形。
- `tex/`: 仕上がりの絵。A=上半身、B=脚、G=銃。`_col` 色、`_mr` 粗さと金属、`_n` 凹凸、`_em` 発光。
- `paint/`: 描き込みの絵と指示文。`paint/round1/` は作り直す前の1回目（ざらつきが出たので描き直した）。
- `viewer/`: 見比べビューア。`k/` が手作り版、`m/` が Meshy 版。
- `checks/`: 見た目の確認に使ったスクリプト。
- 焼いた地図（`maps/*.npy`、約1.9GB）と各方向の撮影データは、`bake.sh` と `views.py` で作り直せるので置いていない。
- スクリプトは作業フォルダ `work/hand/`（隣に `../bl/`、`../viewer2/`）で動かした前提の相対パス。Blender は 4.5 LTS、`/home/user/blender/blender`。
