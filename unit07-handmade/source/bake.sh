B=/home/user/blender/blender
$B -b -P uvtest.py 2>&1 | grep -E "UV|Error|line"
for a in A B; do ($B -b -P maps.py -- $a pos,nrm,id,ao,edge 4096 ${1:-12} 2>&1 | grep -E "Error|line"; python3 tex.py $a) & done; wait; echo baked
