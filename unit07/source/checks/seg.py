import bpy,bmesh
import numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='../meshy1/robot.glb')
o=[o for o in bpy.data.objects if o.type=='MESH'][0]
bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); bm.verts.ensure_lookup_table(); bm.verts.index_update()
P=np.array([v.co[:] for v in bm.verts]); E=np.array([[e.verts[0].index,e.verts[1].index] for e in bm.edges])
np.savez('mesh.npz',P=P,E=E)
