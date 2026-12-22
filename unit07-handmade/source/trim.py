"""どの姿勢でも外から見えない面を落とす: posed.blend → posed_t.blend"""
import bpy,os,random,math,bmesh,numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('posed.blend')); body=bpy.data.objects['Unit07']; rig=bpy.data.objects['Rig']; R=random.Random(3); D=[]
while len(D)<64:
    q=V([R.uniform(-1,1) for _ in range(3)])
    if .1<q.length<1: D.append(q.normalized())
def vis(me,todo):
    vs=[v.co.copy() for v in me.vertices]; BV=BVHTree.FromPolygons(vs,[p.vertices[:] for p in me.polygons]); out=set()
    for i in todo:
        p=me.polygons[i]; n=p.normal; c=p.center; k=max(.0008,min(.006,math.sqrt(p.area)*.05)); pts=[c]+([c.lerp(vs[j],.85) for j in p.vertices] if p.area*575**2>12 else [])
        for q in pts:
            for d in D:
                if d.dot(n)>.05 and BV.ray_cast(q+n*k,d)[0] is None: out.add(i); break
            else: continue
            break
    return out
N=len(body.data.polygons); todo=set(range(N)); v0=vis(body.data,todo); dg=bpy.context.evaluated_depsgraph_get(); v1=vis(body.evaluated_get(dg).data,todo-v0); keep=v0|v1
tri=lambda S: sum(len(body.data.polygons[i].vertices)-2 for i in S); print('TRIM',tri(range(N)),'->',tri(keep))
b=bmesh.new(); b.from_mesh(body.data); b.faces.ensure_lookup_table(); bmesh.ops.delete(b,geom=[b.faces[i] for i in range(N) if i not in keep],context='FACES'); 
b.to_mesh(body.data); b.free(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('posed_t.blend'))
