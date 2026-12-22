"""本体に骨を入れ、発光を付けて書き出す。-- [segcheck]"""
import bpy,os,sys,numpy as np
from mathutils import Matrix,Vector
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='../meshy1/robot.glb')
o=[o for o in bpy.data.objects if o.type=='MESH'][0]; o.name='Unit07'; me=o.data
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
P=np.array([v.co[:] for v in me.vertices]); _,inv=np.unique(P.round(6),axis=0,return_inverse=True); inv=inv.ravel(); n=inv.max()+1
U=np.zeros((n,3)); U[inv]=P; E=np.array([[inv[e.vertices[0]],inv[e.vertices[1]]] for e in me.edges]); x,y,z=U.T
def reach(mask,seed):
    e=E[mask[E[:,0]]&mask[E[:,1]]]; _,l=connected_components(coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(n,n)),False)
    i=np.where(mask)[0]; return (l==l[i[np.argmin(((U[i]-seed)**2).sum(1))]])&mask
J=dict(shoulder=(.345,.02,.50),elbow=(.497,-.005,.245),wrist=(.557,-.106,-.081),fist=(.53,-.14,-.172),hip=(.20,.0,.07),knee=(.265,.02,-.29),ankle=(.325,.01,-.775),toe=(.33,-.25,-.92))
B={'Root':((0,0,-.05),(0,0,.12),None),'Torso':((0,0,.12),(0,0,.6),'Root')}
for s,t in ((1,'L'),(-1,'R')):
    j={k:(s*v[0],v[1],v[2]) for k,v in J.items()}
    B.update({'UpperArm.'+t:(j['shoulder'],j['elbow'],'Torso'),'Forearm.'+t:(j['elbow'],j['wrist'],'UpperArm.'+t),'Hand.'+t:(j['wrist'],j['fist'],'Forearm.'+t),
      'Thigh.'+t:(j['hip'],j['knee'],'Root'),'Shin.'+t:(j['knee'],j['ankle'],'Thigh.'+t),'Foot.'+t:(j['ankle'],j['toe'],'Shin.'+t)})
W={b:np.zeros(n) for b in B}
sm=lambda a,b,v: np.clip((v-a)/(b-a),0,1)
rest=np.ones(n)
for s,t in ((1,'L'),(-1,'R')):
    X=x*s
    arm=reach(~((X<(.352 if s>0 else .332))&(z>.05)),np.array([s*.55,-.1,-.2]))
    # 前腕: 肘の円筒から下。外側と内側に立つ装甲は高い所まで前腕
    el=np.array(J['elbow']); r=np.hypot(y-el[1],z-el[2]); a=np.array(J['wrist'])-el; a/=np.linalg.norm(a)
    d=np.c_[X,y,z]-el; h=d@a; off=np.abs(X-el[0]-h*a[0]/1.0)
    fore=np.where((r<.088)&(off<.085),sm(-.02,.03,h),((h>.0)|((off>.085)&(h>-.09)&(r<.14))).astype(float))*arm
    hw=(np.c_[X,y,z]-np.array((.553,-.10,-.062)))@a
    hand=sm(.015,.021,hw)*arm*((h>.2))
    W['Hand.'+t]=hand; W['Forearm.'+t]=fore*(1-hand); W['UpperArm.'+t]=(1-fore)*(1-hand)*arm; rest-=arm
    leg=reach((X>.0)&~((X<.105)&(z>-.33))&(z<.11)&~arm&~((y>.10)&(z>-.02)&(X<.32)),np.array([s*.3,0,-.9]))
    kz=np.hypot(y-J['knee'][1],z-J['knee'][2])
    shin=np.where(kz<.075,sm(-.27,-.31,z),(z<-.285).astype(float))
    # すねの上端の装甲（膝の前・横に立つ）
    shin=np.maximum(shin,((z<-.235)&(kz>.082)&(U[:,2]<-.235)&(np.abs(y-.02)>.05)&(z<-.255)).astype(float))
    foot=sm(-.768,-.782,z)*((np.abs(y)<9))
    top=sm(.11,.04,z)
    W['Foot.'+t]=leg*foot; W['Shin.'+t]=leg*shin*(1-foot); W['Thigh.'+t]=leg*(1-shin)*(1-foot)*top; rest-=leg*np.where(shin>0,1,top)
rest=np.clip(rest,0,1); t=sm(.02,.12,z); W['Torso']=rest*np.where((y>.1)&(z>-.05),1,t); W['Root']=rest-W['Torso']
S=sum(W.values()); print('weight sum',S.min(),S.max(),{k:int((v>.5).sum()) for k,v in W.items()})
arm=bpy.data.armatures.new('Rig'); ao=bpy.data.objects.new('Rig',arm); bpy.context.scene.collection.objects.link(ao); bpy.context.view_layer.objects.active=ao
bpy.ops.object.mode_set(mode='EDIT')
for k,(h,tl,p) in B.items():
    e=arm.edit_bones.new(k); e.head=h; e.tail=tl
    if p: e.parent=arm.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')
for k,w in W.items():
    g=o.vertex_groups.new(name=k); q=(w/S).round(2)[inv]
    for val in np.unique(q):
        if val>0: g.add(np.where(q==val)[0].tolist(),float(val),'REPLACE')
o.parent=ao; md=o.modifiers.new('Rig','ARMATURE'); md.object=ao
m=me.materials[0]; N=m.node_tree.nodes; L=m.node_tree.links; b=N['Principled BSDF']; m.name='Unit07'
if 'segcheck' in sys.argv:
    C={'Root':(.5,.5,.5),'Torso':(.9,.9,.9),'UpperArm':(.9,.2,.2),'Forearm':(.2,.8,.2),'Hand':(.2,.3,1),'Thigh':(.9,.8,.1),'Shin':(.8,.2,.8),'Foot':(.1,.8,.8)}
    at=me.color_attributes.new('seg','FLOAT_COLOR','POINT'); c=sum((W[k]/S)[:,None]*np.array(C[k.split('.')[0]]) for k in W)[inv]
    at.data.foreach_set('color',np.c_[c,np.ones(len(c))].astype('f4').ravel()); a=N.new('ShaderNodeVertexColor'); a.layer_name='seg'; L.new(a.outputs[0],b.inputs['Base Color'])
    b.inputs['Metallic'].default_value=0
    for l in list(b.inputs['Metallic'].links): L.remove(l)
else:
    def t(f):
        i=N.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(os.path.abspath(f)); return i
    L.new(t('tex/rob_col.png').outputs[0],b.inputs['Base Color']); L.new(t('tex/rob_em.png').outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=1.6
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('seg.blend' if 'segcheck' in sys.argv else 'rig.blend'))
