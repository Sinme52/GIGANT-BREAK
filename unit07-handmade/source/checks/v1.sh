B=/home/user/blender/blender
(for n in front,back left,right,top; do $B -b -P views.py -- $n 5 2>&1 | grep -E "Error|line " & done; wait); $B -b -P exr.py 2>&1 | grep Error; echo done
