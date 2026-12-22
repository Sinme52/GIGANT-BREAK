import bpy,bmesh,sys
import numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='../meshy1/robot.glb')
o=[o for o in bpy.data.objects if o.type=='MESH'][0]; print(o.name,o.matrix_world,[ (m.name,[ (n.image.name,tuple(n.image.size)) for n in m.node_tree.nodes if n.type=='TEX_IMAGE']) for m in o.data.materials])
bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); print('V',len(bm.verts),'F',len(bm.faces))
seen=set(); C=[]
for v in bm.verts:
    if v.index in seen: continue
    st=[v]; seen.add(v.index); c=[]
    while st:
        a=st.pop(); c.append(a.co[:])
        for e in a.link_edges:
            b=e.other_vert(a)
            if b.index not in seen: seen.add(b.index); st.append(b)
    C.append(np.array(c))
C.sort(key=len,reverse=True); print(len(C),'parts')
for c in C[:40]: print(len(c),c.min(0).round(2),c.max(0).round(2))
