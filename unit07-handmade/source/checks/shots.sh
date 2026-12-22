B=/home/user/blender/blender; ($B -b -P paint.py -- $1 pb 1152x1152 6 lit 0,0,0,576,1152 180,0,0,576,1152 2>&1 | grep Error & $B -b -P paint.py -- $1 pc 1152x1152 6 lit 35,15,0,576,1152 215,15,0,576,1152 2>&1 | grep Error & wait)
python3 -c "
from PIL import Image
o=Image.new('RGB',(2304,2304))
for i,a in enumerate(('pb_0','pb_1','pc_0','pc_1')): o.paste(Image.open(a+'.png').convert('RGB'),(1152*(i%2),1152*(i//2)))
o.save('/tmp/t.png')"
