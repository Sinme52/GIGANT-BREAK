import bpy
src=open('export.py').read().split("kw=dict")[0]; import sys; sys.argv.append('lite'); exec(src)
import os
V=os.path.abspath('../viewer'); os.makedirs(V+'/m',exist_ok=True); bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in (rig,body,gun)]
bpy.ops.export_scene.gltf(filepath=V+'/m/unit07.gltf',export_format='GLTF_SEPARATE',export_image_format='JPEG',export_jpeg_quality=84,use_selection=True,export_animations=False,export_rest_position_armature=False)
