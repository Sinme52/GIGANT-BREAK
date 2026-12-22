"""装甲ロボットを組む道具。座標は三面図の画素（X: 機体の左が+, Y: 後ろが+, Z: 上が+）。"""
import math,random
import bmesh,bpy
from mathutils import Matrix as M,Vector as V
MATS=['beige','dark','steel','grey','orange','rubber','black','glow','white']
def P(fx,sy,py): return V((fx-572,sy-585,1094-py))
def frame(o,rx=0,ry=0,rz=0):
    return M.Translation(V(o))@M.Rotation(math.radians(rz),4,'Z')@M.Rotation(math.radians(ry),4,'Y')@M.Rotation(math.radians(rx),4,'X')
class Kit:
    def __init__(s): s.b={}; s.bone='Root'; s.T=M.Identity(4); s.flip=False; s.rng=random.Random(7)
    def bm(s):
        if s.bone not in s.b: s.b[s.bone]=bmesh.new()
        return s.b[s.bone]
    def add(s,t,mat,bevel=0,seg=2,ang=25,smooth=None,mats=None):
        """t: 作りたての bmesh。角を落として、今の骨の部品に足す。mats があれば面ごとの材質"""
        lay=t.faces.layers.int.new('m'); t.faces.ensure_lookup_table()
        for i,f in enumerate(t.faces): f[lay]=MATS.index(mats[i] if mats else mat)
        bmesh.ops.recalc_face_normals(t,faces=t.faces)
        if bevel>0:
            E=[e for e in t.edges if len(e.link_faces)==2 and e.link_faces[0].normal.angle(e.link_faces[1].normal,0)>math.radians(ang)]
            if E: bmesh.ops.bevel(t,geom=E,offset=bevel,offset_type='OFFSET',segments=seg,profile=.6,affect='EDGES',clamp_overlap=True)
        W=(M.Diagonal((-1,1,1,1)) if s.flip else M.Identity(4))@s.T
        bmesh.ops.transform(t,matrix=W,verts=t.verts)
        if W.determinant()<0: bmesh.ops.reverse_faces(t,faces=t.faces)
        for f in t.faces: f.material_index=f[lay]
        me=bpy.data.meshes.new('t'); t.to_mesh(me); t.free(); s.bm().from_mesh(me); bpy.data.meshes.remove(me)
    # --- 形 ---
    def box(s,c,size,mat='beige',rot=(0,0,0),bevel=2,taper=(1,1),shift=(0,0),seg=2):
        t=bmesh.new(); bmesh.ops.create_cube(t,size=1)
        for v in t.verts:
            v.co=V((v.co.x*size[0],v.co.y*size[1],v.co.z*size[2]))
            if v.co.z>0: v.co.x=v.co.x*taper[0]+shift[0]; v.co.y=v.co.y*taper[1]+shift[1]
        bmesh.ops.transform(t,matrix=frame(c,*rot),verts=t.verts); s.add(t,mat,min(bevel,min(size)*.3),seg)
    def lathe(s,prof,o,axis,mat='steel',n=32,bevel=.8,mats=None):
        """prof=[(軸方向, 半径)...] を回した形。"""
        t=bmesh.new(); q=V((0,0,1)).rotation_difference(V(axis).normalized()).to_matrix().to_4x4(); R=[]
        for h,r in prof:
            R.append([t.verts.new((0,0,h))] if r<=1e-6 else [t.verts.new((r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),h)) for i in range(n)])
        ms=[]
        for k,(a,b) in enumerate(zip(R,R[1:])):
            for i in range(n):
                j=(i+1)%n
                vs=[a[0],b[j],b[i]] if len(a)==1 else ([a[i],a[j],b[0]] if len(b)==1 else [a[i],a[j],b[j],b[i]])
                t.faces.new(vs); ms.append(mats[k] if mats else mat)
        for r,rev in ((R[0],True),(R[-1],False)):
            if len(r)>1: t.faces.new(list(reversed(r)) if rev else r); ms.append(ms[0] if rev else ms[-1])
        bmesh.ops.transform(t,matrix=M.Translation(V(o))@q,verts=t.verts); s.add(t,mat,bevel,1,30,mats=ms)
    def cyl(s,a,b,r,mat='steel',n=20,r2=None,bevel=1):
        a,b=V(a),V(b); s.lathe([(0,r),((b-a).length,r2 or r)],a,b-a,mat,n,bevel)
    def hull(s,pts,mat='beige',bevel=2.5):
        t=bmesh.new(); [t.verts.new(p) for p in pts]; r=bmesh.ops.convex_hull(t,input=t.verts)
        bmesh.ops.delete(t,geom=list({g for g in r['geom_interior']+r['geom_unused'] if isinstance(g,bmesh.types.BMVert)}),context='VERTS')
        bmesh.ops.dissolve_limit(t,angle_limit=.02,verts=t.verts,edges=t.edges); s.add(t,mat,bevel)
    def loft(s,rings,mat='beige',th=9,bevel=2.5,cap=(False,False),colmats=None,groove=True,inner='black',cellmats=None):
        """輪を重ねた装甲。th>0 なら厚みのある殻にする。colmats: 縦の列ごとの材質"""
        t=bmesh.new(); n=len(rings[0]); O=[[t.verts.new(p) for p in r] for r in rings]; ms=[]; face=[]
        for k,(a,b) in enumerate(zip(O,O[1:])):
            for i in range(n):
                j=(i+1)%n; f=t.faces.new((a[i],a[j],b[j],b[i])); face.append((f,k,i)); ms.append((cellmats or {}).get((k,i)) or (colmats[i] if colmats else mat))
        if th>0:
            I=[]
            for r in rings:
                c=sum((V(p) for p in r),V())/n; q=[]
                for p in r:
                    d=V(p)-c; d.z=0; q.append(t.verts.new(V(p)-d*min(.6,th/max(d.length,1))))
                I.append(q)
            for a,b in zip(I,I[1:]):
                for i in range(n): j=(i+1)%n; t.faces.new((a[j],a[i],b[i],b[j])); ms.append(inner)
            for x,y in ((O[0],I[0]),(I[-1],O[-1])):
                for i in range(n): j=(i+1)%n; t.faces.new((x[j],x[i],y[i],y[j])); ms.append(colmats[i] if colmats else mat)
            if cap[0]: t.faces.new(I[0]); ms.append(inner)
            if cap[1]: t.faces.new(I[-1]); ms.append(inner)
        else:
            t.faces.new(O[0]); t.faces.new(O[-1]); ms+= [mat,mat]
        s.add(t,mat,bevel,2,14,mats=ms)
    def tube(s,pts,r,mat='rubber',n=10,sub=6,ribs=None,every=3,rr=1.22):
        """なめらかな配管。ribs: 節の材質の並び"""
        p=[V(q) for q in pts]; Q=[]
        for i in range(len(p)-1):
            a,b,c,d=p[max(i-1,0)],p[i],p[i+1],p[min(i+2,len(p)-1)]
            for k in range(sub):
                u=k/sub; Q.append(.5*((2*b)+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(-a+3*b-3*c+d)*u**3))
        Q.append(p[-1]); t=bmesh.new(); R=[]; up=V((.3,.2,.93)); ms=[]
        for i,q in enumerate(Q):
            d=(Q[min(i+1,len(Q)-1)]-Q[max(i-1,0)]).normalized(); x=d.cross(up); x=x.normalized() if x.length>.05 else d.orthogonal().normalized(); y=d.cross(x)
            R.append([t.verts.new(q+x*math.cos(2*math.pi*k/n)*r+y*math.sin(2*math.pi*k/n)*r) for k in range(n)])
        for a,b in zip(R,R[1:]):
            for k in range(n): j=(k+1)%n; t.faces.new((a[k],a[j],b[j],b[k]))
        t.faces.new(list(reversed(R[0]))); t.faces.new(R[-1]); s.add(t,mat)
        if ribs:
            for m,i in enumerate(range(1,len(Q)-1,every)):
                d=(Q[i+1]-Q[i-1]).normalized(); w=r*.55; s.lathe([(-w,r*rr),(w,r*rr)],Q[i],d,ribs[m%len(ribs)],n,r*.15)
    # --- 細部 ---
    def bolt(s,p,nrm,r=2.6,mat='dark'): s.lathe([(-1,r),(r*.55,r),(r*.8,r*.6)],p,nrm,mat,6,0)
    def on(s,quad,u,v,h=0):
        a,b,c,d=map(V,quad); p=(a*(1-u)+b*u)*(1-v)+(d*(1-u)+c*u)*v; n=(b-a).cross(d-a)+(c-b).cross(a-b)*0; return p+n.normalized()*h
    def basis(s,quad,out):
        """四角い面の上に部品を置くための枠。x: 横, y: 上, z: 外向き"""
        a,b,c,d=map(V,quad); n=((c-a).cross(d-b)).normalized()
        if n.dot(V(out))<0: n=-n
        y=V((0,0,1)) if abs(n.z)<.9 else V((0,-1,0)); y=(y-n*y.dot(n)).normalized()
        x=y.cross(n); o=(a+b+c+d)/4; return M((( x.x,y.x,n.x,o.x),(x.y,y.y,n.y,o.y),(x.z,y.z,n.z,o.z),(0,0,0,1)))
    def at(s,B): 
        k=Kit.__new__(Kit); k.__dict__=dict(s.__dict__); k.T=s.T@B; return k
    def grille(s,w,h,nh=5,nv=3,fr=5,d=6,frame_mat='steel',x=0,y=0,seed=0):
        """枠つきの放熱口。面の枠(basis)の中で使う"""
        s.box((x,y,-d*.3),(w-2,h-2,d*.5),'black',bevel=0)
        for sx in (-1,1): s.box((x+sx*(w/2),y,1.5),(fr,h+fr,d),frame_mat,bevel=1.4)
        for sy in (-1,1): s.box((x,y+sy*(h/2),1.5),(w+fr,fr,d),frame_mat,bevel=1.4)
        R=random.Random(seed+int(w*7+h))
        for i in range(nh): s.box((x,y+h*((i+.5)/nh-.5)+R.uniform(-1,1),1.2),(w-3,2.2,2),'steel',bevel=.4,seg=1)
        for i in range(nv): s.box((x+w*((i+.5)/nv-.5)+R.uniform(-1,1),y,.2),(2,h-3,2),'dark',bevel=.4,seg=1)
        for sx in (-1,1):
            for sy in (-1,1): s.bolt((x+sx*w/2,y+sy*h/2,4),(0,0,1),1.6)
    def latch(s,x,y,w=8,h=14,rot=0): 
        s.box((x,y,1.5),(w,h,4),'steel',rot=(0,0,rot),bevel=1); s.box((x,y+h*.18,3.6),(w*.6,h*.35,3),'dark',rot=(0,0,rot),bevel=.8)
    def handle(s,x,y,w=22,mat='dark',h=6):
        for q in (-1,1): s.box((x+q*w/2,y,h/2),(3.5,4,h),mat,bevel=.8,seg=1)
        s.box((x,y,h),(w+4,3.6,3.2),mat,bevel=1)
    def slot(s,x,y,w,h):
        s.box((x,y,.2),(w,h,2),'black',bevel=.4,seg=1)
        for sx in (-1,1): s.box((x+sx*w/2,y,1),(3,h+3,4),'dark',bevel=.8,seg=1)
        for sy in (-1,1): s.box((x,y+sy*h/2,1),(w+3,3,4),'dark',bevel=.8,seg=1)
        s.box((x,y,1),(w*.7,h*.35,2.4),'steel',bevel=.6,seg=1)
    def rivets(s,quad,out,step=30,ins=7,r=2.2,skip=.25):
        """面の縁に沿ってボルトを打ち、ところどころに小さな金具を置く"""
        a,b,c,d=map(V,quad); ce=(a+b+c+d)/4; n=((c-a).cross(d-b)).normalized(); n=n if n.dot(V(out))>0 else -n; Q=[p+(ce-p).normalized()*ins*1.35 for p in (a,b,c,d)]
        for p,q in zip(Q,Q[1:]+Q[:1]):
            L=(q-p).length
            if L<14: continue
            k=max(1,int(L/(step*1.5)))
            for i in range(k):
                if s.rng.random()<skip+.1: continue
                s.bolt(p.lerp(q,(i+s.rng.uniform(-.12,.12)*(i>0))/k),n,r*s.rng.uniform(.75,1.1),s.rng.choice(['dark','beige','steel']) )
    def seam(s,quad,out,u0,v0,u1,v1,w=1.5):
        a,b,c,d=map(V,quad); f=lambda u,v:(a*(1-u)+b*u)*(1-v)+(d*(1-u)+c*u)*v; p,q=f(u0,v0),f(u1,v1); n=((c-a).cross(d-b)).normalized(); n=n if n.dot(V(out))>0 else -n
        x=(q-p).normalized(); y=n.cross(x); o=(p+q)/2; B=M(((x.x,y.x,n.x,o.x),(x.y,y.y,n.y,o.y),(x.z,y.z,n.z,o.z),(0,0,0,1))); s.at(B).box((0,0,-.1),((q-p).length,w,1.1),'black',bevel=0)
    def objects(s,scale=1/575,off=(0,0,-.95)):
        obs=[]
        for name,b in s.b.items():
            bmesh.ops.remove_doubles(b,verts=b.verts,dist=.001); bmesh.ops.transform(b,matrix=M.Translation(V(off))@M.Scale(scale,4),verts=b.verts)
            me=bpy.data.meshes.new(name); b.to_mesh(me); b.free()
            for m in MATS: me.materials.append(material(m))
            me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(50)); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); obs.append(o)
            w=o.modifiers.new('w','WEIGHTED_NORMAL'); w.weight=100; w.keep_sharp=True; bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier='w')
        return obs
COL=dict(beige=(.80,.70,.57),dark=(.23,.215,.205),steel=(.42,.40,.385),grey=(.315,.315,.315),orange=(.86,.42,.10),rubber=(.20,.17,.15),black=(.05,.045,.04),glow=(1,.52,.12),white=(.88,.86,.82))
lin=lambda c:tuple(x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4 for x in c)
def material(n):
    if n in bpy.data.materials: return bpy.data.materials[n]
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*lin(COL[n]),1); b.inputs['Roughness'].default_value=.55 if n in('steel','dark') else .7; b.inputs['Metallic'].default_value=.6 if n in('steel','dark') else 0
    if n=='glow': b.inputs['Emission Color'].default_value=(1,.3,.04,1); b.inputs['Emission Strength'].default_value=2
    return m
