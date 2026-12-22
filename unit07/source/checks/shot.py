import bpy,sys,math
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]  # out w h az,el ... （blend を開いて撮る）
src=bpy.data.filepath
