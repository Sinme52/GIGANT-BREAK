#!/bin/bash
# cmp.sh <model> <三面図の接頭辞> <side名> <出力jpg>   右側面の絵と比べるときは VIEWS_SIDE=right
cd /home/user/gamedev/games/gigant-break
/home/user/blender/blender -b -P $(dirname "$0")/turn.py -- $1 /tmp/cmp_$1 front,${VIEWS_SIDE:-side},back 900 2>&1 | grep -E "Error|missing" | head -3
python3 - "$@" <<'PY'
import sys
from PIL import Image
m,D,side,out=sys.argv[1:5]
def fit(p,h=900):
    im=Image.open(p).convert('RGB'); return im.resize((int(im.width*h/im.height),h))
row=[]
for v,dv in (('front','front'),(__import__('os').environ.get('VIEWS_SIDE','side'),side),('back','back')):
    row+= [fit(f'{D}-{dv}-draft.png'), fit(f'/tmp/cmp_{m}/{m}-{v}.png')]
W=sum(i.width for i in row); im=Image.new('RGB',(W,900),(150,150,150)); x=0
for i in row: im.paste(i,(x,0)); x+=i.width
im.save(out,quality=82)
PY
