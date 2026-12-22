#!/bin/bash
# repaint.sh <name> <作業フォルダ>  下塗りから先だけやり直す（PXU と GROUND を環境変数で）
set -e
B=/home/user/blender/blender; R=/home/user/gamedev/games/gigant-break; N=$1; W=$2
cd $R
python3 blender/hm/hm_tex.py $W $N
$B -b -P blender/hm/hm_views.py -- $W $W/maps/base.png all 2>&1 | grep -E "views done|Error"
bash blender/hm/paint.sh $W $N front back left right top fl fr bl br
python3 blender/hm/hm_proj.py $W 1 front back left right top | tail -1
python3 blender/hm/hm_proj.py $W 2 fl fr bl br | tail -1
$B -b -P blender/hm/hm_export.py -- $N $W $W/tex/full2.png $W/proxy.glb 4096 2>&1 | grep -E "WROTE|Error"
