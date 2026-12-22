B=/home/user/blender/blender; $B -b -P unit07.py 2>&1 | grep -E "TRIS|Error|line" ; $B -b -P look.py -- geo.blend g1 1152 8 0,0 180,0 2>&1 | grep Error & $B -b -P look.py -- geo.blend g1 1152 8 90,0 35,15 2>&1 | grep Error & wait
python3 -c "
from PIL import Image
o=Image.new('RGB',(2304,2304))
for i,a in enumerate(('g1_0','g1_90','g1_180','g1_35')): o.paste(Image.open(a+'.png').convert('RGB'),(1152*(i%2),1152*(i//2)))
o.crop((100,0,2304,2304)).save('cmp.png')"
