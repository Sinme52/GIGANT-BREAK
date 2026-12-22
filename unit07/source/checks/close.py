import bpy,sys
from mathutils import Vector
exec(open('view.py').read().split("for i,v in enumerate")[0].replace("a=sys.argv","a=sys.argv"))
