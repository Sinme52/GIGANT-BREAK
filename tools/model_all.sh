#!/bin/bash
# model_all.sh <name> <作業フォルダ>  （PXU と GROUND を環境変数で）
set -e
B=/home/user/blender/blender; R=/home/user/gamedev/games/gigant-break; N=$1; W=$2
cd $R
$B -b -P blender/build.py -- $N --nobake 2>&1 | grep -E "BUILT|Error|Traceback"
rm -rf $W; mkdir -p $W; cp models/$N.glb $W/proxy.glb
UV=planar $B -b -P blender/hm/hm_geo.py -- $N models/$N.glb $W 2>&1 | grep -E "UV|objects|Error"
# 焼き込みは 3 つに分けて同時に走らせる
for k in pos,nrm glow,id ao,edge; do $B -b -P blender/hm/hm_bake.py -- $W 4096 $k 2>&1 | grep -E "cover|Error" & done; wait
python3 blender/hm/hm_tex.py $W $N
$B -b -P blender/hm/hm_views.py -- $W $W/maps/base.png all 2>&1 | grep -E "views done|Error"
bash blender/hm/paint.sh $W $N front back left right top fl fr bl br
python3 blender/hm/hm_proj.py $W 1 front back left right top | tail -1
python3 blender/hm/hm_proj.py $W 2 fl fr bl br | tail -1
$B -b -P blender/hm/hm_export.py -- $N $W $W/tex/full2.png $W/proxy.glb 4096 2>&1 | grep -E "WROTE|Error"
