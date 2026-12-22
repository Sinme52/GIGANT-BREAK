# UV: 面の向きが近いところをまとめて平らに投影する。ボルトなどの小さい金具と内側の黒は、材質ごとの色見本を共用
import bpy,bmesh,math,time
from mathutils import Vector as V
t0=time.time(); CT=math.cos(math.radians(52)); SW=[]; tot=sw=isl=0; ar={}
UOBS=[o for o in bpy.data.objects if o.type=='MESH']
from mathutils.bvhtree import BVHTree
import random
_v=[];_p=[]
for o in UOBS:
    k=len(_v); _v+=[v.co.copy() for v in o.data.vertices]; _p+=[[i+k for i in p.vertices] for p in o.data.polygons]
BV=BVHTree.FromPolygons(_v,_p); RR=random.Random(1); DIRS=[]
while len(DIRS)<40:
    q=V([RR.uniform(-1,1) for _ in range(3)])
    if .1<q.length<1: DIRS.append(q.normalized())
def hidden(f):
    # どの点からも外が見えない面 = 隠れている
    c=f.calc_center_median(); n=f.normal; pts=[c] if f.calc_area()*575**2<60 else [c]+[c.lerp(v.co,.85) for v in f.verts]
    k=max(.0006,min(.006,math.sqrt(f.calc_area())*.05))
    for p in pts:
      for w in (.0006,k):
        for d in DIRS:
            if d.dot(n)<=.05: continue
            if BV.ray_cast(p+n*w,d)[0] is None: return False
    return True
SWZ=.012   # 色見本 1 個の大きさ（UV の右下に並べる）
for o in UOBS:
    b=bmesh.new(); b.from_mesh(o.data); b.faces.ensure_lookup_table(); L=b.loops.layers.uv.get('UVMap') or b.loops.layers.uv.new('UVMap'); S=b.faces.layers.int.get('sw') or b.faces.layers.int.new('sw'); G=b.faces.layers.int.get('grp') or b.faces.layers.int.new('grp')
    N=len(b.faces); comp=[-1]*N; small=[]
    for f in b.faces:
        if comp[f.index]>=0: continue
        c=len(small); st=[f]; comp[f.index]=c; lo=V((9,9,9)); hi=-lo
        while st:
            g=st.pop()
            for v in g.verts: lo=V(map(min,lo,v.co)); hi=V(map(max,hi,v.co))
            for e in g.edges:
                for h in e.link_faces:
                    if comp[h.index]<0: comp[h.index]=c; st.append(h)
        d=sorted((hi-lo)[:]); small.append(d[1]*575<6.5 or d[2]*575<8)
    grp=[-1]*N; n=0; hid=[(not small[comp[f.index]]) and f.material_index!=6 and hidden(f) for f in b.faces]
    for f in sorted(b.faces,key=lambda f:-f.calc_area()):
        a=f.calc_area(); tot+=a
        if small[comp[f.index]] or f.material_index==6 or hid[f.index]: f[S]=1; sw+=a; continue
        if grp[f.index]>=0: continue
        nn=f.normal.copy(); st=[f]; grp[f.index]=n; x=max(f.edges,key=lambda e:e.calc_length()); x=(x.verts[1].co-x.verts[0].co); x=(x-nn*x.dot(nn)).normalized(); y=nn.cross(x)
        off=V((n%97,n//97))*4
        while st:
            g=st.pop(); g[S]=0; g[G]=n
            for l in g.loops: l[L].uv=(l.vert.co.dot(x)+off.x,l.vert.co.dot(y)+off.y)
            for e in g.edges:
                for h in e.link_faces:
                    if grp[h.index]<0 and h.material_index!=6 and not hid[h.index] and h.normal.dot(nn)>CT: grp[h.index]=n; st.append(h)
        n+=1
    isl+=n; ar[o.name]=sum(f.calc_area() for f in b.faces if f[S]==0)
    for e in b.edges:
        q=[grp[f.index] for f in e.link_faces]; e.seam=len(set(q))>1
    b.to_mesh(o.data); b.free()
print('UV islands',isl,'area px2',tot*575**2,'swatch',sw/tot,time.time()-t0)
import numpy as np
ATLAS=lambda n:'B' if n.split('.')[0] in('Thigh','Shin','Foot') else 'A'
for at in 'AB':
    UO=[o for o in UOBS if ATLAS(o.name)==at]
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in UO]; bpy.context.view_layer.objects.active=UO[0]
    bpy.context.scene.tool_settings.use_uv_select_sync=False
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    for o in UO:
        b=bmesh.from_edit_mesh(o.data); S=b.faces.layers.int['sw']; L=b.loops.layers.uv['UVMap']
        for f in b.faces:
            f.select_set(f[S]==0)
            for l in f.loops: l[L].select=f[S]==0; l[L].select_edge=f[S]==0
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM',rotate=True,rotate_method='ANY',scale=True,margin_method='FRACTION',margin=.0004,shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    A=0
    for o in UO:
        me=o.data; uv=np.empty(len(me.loops)*2,np.float32); me.uv_layers['UVMap'].data.foreach_get('uv',uv); uv=uv.reshape(-1,2); sf=np.empty(len(me.polygons),np.int32); me.attributes['sw'].data.foreach_get('value',sf); mi=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('material_index',mi); st=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('loop_start',st); lt=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('loop_total',lt)
        uv*=np.array([1,1-SWZ]); uv[:,1]+=SWZ
        fl=np.repeat(np.arange(len(sf)),lt); k=sf[fl]==1; j=np.arange(len(uv))-st[fl]; th=2*np.pi*j/lt[fl]
        uv[k,0]=((mi[fl][k]+.5)*SWZ*1.2)+np.cos(th[k])*SWZ*.25; uv[k,1]=SWZ*.45+np.sin(th[k])*SWZ*.25
        x=uv[:,0]; y=uv[:,1]
        for p in np.unique(lt):
            ii=st[(lt==p)&(sf==0)][:,None]+np.arange(p); X,Y=x[ii],y[ii]; A+=np.abs((X*np.roll(Y,-1,1)-np.roll(X,-1,1)*Y).sum(1)/2).sum()
        me.uv_layers['UVMap'].data.foreach_set('uv',uv.ravel())
    print('UV cover',at,A,'texel/px at 4096',4096*math.sqrt(A/(sum(ar[o.name] for o in UO)*575**2)),time.time()-t0)
