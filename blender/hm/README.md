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
