import bpy,os
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('geo.blend')); exec(open('uv.py').read()); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('geo.blend'))
