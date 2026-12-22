# 手描き仕上げ（Meshy なし）

07号機の手作り版（/mnt/project-files/unit07-handmade/source/）と同じく、
形に「各方向から撮った絵を gpt-image で描き込んだもの」を写して塗る。

1. `hm_geo.py -- <name> <手組みの glb> <作業>`: layout() で組み上げ、左右の部品も位置ごとに別の形にして、全部品で1枚のアトラス UV を付ける
2. `hm_bake.py -- <作業> 4096`: 位置・向き・光る所・下塗りの色をアトラスへ焼く
3. `hm_views.py -- <作業> <作業>/maps/base.png`: 9方向から 見た目・色・位置 を撮る
4. `paint.sh <作業> <name> 向き...`: gpt-image の edit で描き込む（画風は style_<name>.txt と三面図）
5. `hm_proj.py <作業> 1 front back left right top` → `hm_proj.py <作業> 2 fl fr bl br`: 絵を立体へ写す
6. `hm_export.py -- <name> <作業> <作業>/tex/full2.png <手組みの glb>`: 部品に戻して models/<name>.glb

材質名は <name>_hm（src/models.js が見分ける）。左右の部品は <部品>~<番号> と extras.gpos で、pickVariants() が選ぶ。

## 07号機と同じ密度で（ドレッジで使った手順）
形は `blender/kit.py`（07号機 手作り版の道具）で三面図の画素を単位に組む（`blender/dredge.py`）。塗りは次の通り。
1. `UV=planar hm_geo.py ...`: 07 と同じ UV（hm_uv.py）。向きの近い面を平らな島にし、小さい金具・見えない面・黒は色見本の帯へ
2. `hm_bake.py -- <作業> 4096 pos,nrm,glow,id,ao,edge`: 材質・遮蔽・角も焼く
3. `python3 hm_tex.py <作業> <name>`: 色むら・雨だれ・奥の汚れ・砂・角の剥げ・塗装の欠け・錆を計算で塗り、maps/base.png にする
4. 以下は上の 3〜6 と同じ（書き出しは 4096）。描き込みが余計な文字（03 など）を足したら、その向きの絵だけ edit で消して写し直す

## 割れた装甲・草摺・布（ヴェスパーで使った道具）
`blender/vesper.py` は点を `p(体の中心からの距離, 側面図の横, 縦)` の画素で直接書く。`shards()`=ぎざぎざの割れ目で割った曲面の装甲、`leaf()`=先のとがる板、
`fin()`=長い羽、`mech()`=黒い骨格、`cloth()`=裂けた布。左右は別の部品（`_L` / `_R`）で、関節の原点は `layout()` から自動で引く。
hm_proj.py は、描き込んだ絵が全体に縮んだりずれたりしたときに、輪郭で大きさと位置をそろえてから写す。
hm_tex.py の STYLE には `dust`（足元の砂）`warm`（日焼け）`chiprust`（欠けの錆）の強さを足せる（省くと 1）。
