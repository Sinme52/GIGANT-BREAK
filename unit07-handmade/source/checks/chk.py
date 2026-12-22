import bpy,os
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('geo.blend'))
from mathutils.bvhtree import BVHTree
import math
for n in ('UpperArm.L','UpperArm.R','Torso','Shin.L','Thigh.L','Forearm.L','Foot.L','Hand.L','Root'):
    o=bpy.data.objects[n]; me=o.data; bv=BVHTree.FromPolygons([v.co for v in me.vertices],[p.vertices[:] for p in me.polygons]); c=0; big=[]
    for p in me.polygons:
        if p.area*575**2<150: continue
        # 外へ向く面なら、すぐ外側に自分の裏が無い。偶奇で内外を判定
        q=p.center+p.normal*.0008; k=0; d=(p.normal*.9+__import__('mathutils').Vector((.1,.23,.31))).normalized(); x=q.copy()
        for _ in range(60):
            h=bv.ray_cast(x,d)
            if h[0] is None: break
            k+=1 if h[1].dot(d)>0 else -1; x=h[0]+d*1e-5
        if k>0: c+=1; big.append((round(p.area*575**2),[round(v*575) for v in p.center],[round(v,2) for v in p.normal],p.material_index,k))
    print('FL',n,c,sorted(big,reverse=True)[:6])
