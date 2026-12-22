"""部品を 1 つの体にまとめ、骨を入れ、銃を持たせる → rig.blend, posed.blend"""
import bpy,os,sys,math,numpy as np
from mathutils import Matrix as M,Vector as V
sys.path.insert(0,os.getcwd()); from kit import P,frame
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('geo.blend')); W=lambda p: V((p[0]/575,p[1]/575,p[2]/575-.95))
def mat(name,col,mr,em,nr,es):
    m=bpy.data.materials.new(name); m.use_nodes=True; T=m.node_tree; L=T.links; b=T.nodes['Principled BSDF']
    def t(f,nc=True):
        n=T.nodes.new('ShaderNodeTexImage'); n.image=bpy.data.images.load(os.path.abspath('tex/'+f))
        if nc: n.image.colorspace_settings.name='Non-Color'
        return n
    L.new(t(col,False).outputs[0],b.inputs['Base Color']); s=T.nodes.new('ShaderNodeSeparateColor'); L.new(t(mr).outputs[0],s.inputs[0]); L.new(s.outputs['Green'],b.inputs['Roughness']); L.new(s.outputs['Blue'],b.inputs['Metallic'])
    if em: L.new(t(em,False).outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=es
    if nr: n=T.nodes.new('ShaderNodeNormalMap'); L.new(t(nr).outputs[0],n.inputs['Color']); L.new(n.outputs[0],b.inputs['Normal'])
    return m
UA=mat('Unit07_upper','A_col.png','A_mr.png','A_em.png','A_n.png',1.1); UB=mat('Unit07_legs','B_col.png','B_mr.png',None,'B_n.png',0)
obs=[o for o in bpy.data.objects if o.type=='MESH']; J={}
def j(px,py,pz): return W(P(px,py,pz))
HF=frame(P(870,585,419),rx=-20)@frame((0,0,0),ry=-13)@M.Translation((3,0,0))@frame((0,0,-210),rx=9,ry=8)@M.Scale(1.12,4)
wrist=W(HF@V((0,0,18))); hole=W(HF@V((3,0,-66)))
Jn=dict(shoulder=W((190,-8,1094-288)),elbow=j(870,585,419),wrist=wrist,fist=hole,hip=V((.20,0,.07)),knee=j(740,587,735),ankle=j(780,586,1036),toe=j(796,430,1080))
B={'Root':(V((0,0,-.05)),V((0,0,.12)),None),'Torso':(V((0,0,.12)),V((0,0,.6)),'Root')}
for s,t in ((1,'L'),(-1,'R')):
    q={k:V((s*v.x,v.y,v.z)) for k,v in Jn.items()}
    B.update({'UpperArm.'+t:(q['shoulder'],q['elbow'],'Torso'),'Forearm.'+t:(q['elbow'],q['wrist'],'UpperArm.'+t),'Hand.'+t:(q['wrist'],q['fist'],'Forearm.'+t),'Thigh.'+t:(q['hip'],q['knee'],'Root'),'Shin.'+t:(q['knee'],q['ankle'],'Thigh.'+t),'Foot.'+t:(q['ankle'],q['toe'],'Shin.'+t)})
for o in obs:
    m=UB if o.name.split('.')[0] in('Thigh','Shin','Foot') else UA; o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set('material_index',[0]*len(o.data.polygons))
    g=o.vertex_groups.new(name=o.name); g.add(list(range(len(o.data.vertices))),1,'REPLACE')
    for a in ('sw','grp'): 
        if a in o.data.attributes: o.data.attributes.remove(o.data.attributes[a])
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; body=[o for o in obs if o.name=='Torso'][0]; bpy.context.view_layer.objects.active=body; bpy.ops.object.join(); body.name='Unit07'
arm=bpy.data.armatures.new('Rig'); rig=bpy.data.objects.new('Rig',arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; bpy.ops.object.mode_set(mode='EDIT')
for k,(h,tl,p) in B.items():
    e=arm.edit_bones.new(k); e.head=h; e.tail=tl
    if p: e.parent=arm.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT'); body.parent=rig; md=body.modifiers.new('Rig','ARMATURE'); md.object=rig
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('rig.blend'))
# ---- 構え
PB=rig.pose.bones; D=math.radians; up=lambda: bpy.context.view_layer.update()
def rot(bone,R): up(); b=PB[bone]; h=b.head.copy(); b.matrix=M.Translation(h)@R.to_4x4()@M.Translation(-h)@b.matrix; up()
X,Y='XY'; r=lambda a,ax: M.Rotation(D(a),3,ax)
rot('UpperArm.L',r(-14,Y)@r(-7,X)); rot('Forearm.L',r(3,Y)@r(-8,X)); hb=PB['Hand.L']; up()
tilt=31; bar=V((math.cos(D(tilt)),0,-math.sin(D(tilt)))); down=V((-math.sin(D(tilt)),-.12,-math.cos(D(tilt)))).normalized(); dn=(down-bar*down.dot(bar)).normalized(); back=bar.cross(dn); back=back if back.y>0 else -back
H3=HF.to_3x3().normalized(); A=M((H3.col[0],H3.col[1],-H3.col[2])).transposed(); g=M((back,bar,dn)).transposed()
if A.determinant()*g.determinant()<0: g=M((back,-bar,dn)).transposed()
R=g@A.inverted(); h=hb.head.copy(); h0=hb.bone.head_local; hb.matrix=M.Translation(h)@R.to_4x4()@M.Translation(-h0)@hb.bone.matrix_local; up(); hp=h+R@(hole-h0); print('GRIP',hp,'det',R.determinant())
rot('UpperArm.R',r(7,Y)@r(4,X)); rot('Forearm.R',r(-3,Y)@r(-4,X))
for s,t,f in ((1,'L',-6),(-1,'R',4)): rot('Thigh.'+t,r(-5*s,Y)@r(-f,X)); rot('Shin.'+t,r(f*.8,X)); rot('Foot.'+t,r(5*s,Y)@r(f*.2,X))
# 銃: 前に手で組んだ形。塗装だけ差し替え
bpy.ops.object.select_all(action='DESELECT'); bpy.ops.import_scene.gltf(filepath='../bl/gun.glb'); gun=[o for o in bpy.context.selected_objects if o.type=='MESH'][0]; gun.data.materials.clear(); gun.data.materials.append(mat('Rifle','G_col.png','G_mr.png','G_em.png',None,1.1)); gun.name='Rifle'
upv=-dn; side=bar.cross(upv); G=M((-side,-bar,upv)).transposed(); G=G if G.determinant()>0 else M((side,-bar,upv)).transposed()
gun.rotation_mode='QUATERNION'; gun.matrix_world=M.Translation(hp)@G.to_4x4(); up(); gun.parent=rig; gun.parent_type='BONE'; gun.parent_bone='Hand.L'; up(); gun.matrix_world=M.Translation(hp)@G.to_4x4(); up()
dg=bpy.context.evaluated_depsgraph_get(); e=body.evaluated_get(dg); z=min(v.co.z for v in e.data.vertices); print('FLOOR',z)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('posed.blend'))
