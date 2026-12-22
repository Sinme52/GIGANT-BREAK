import bpy,os,sys,math
from mathutils import Matrix as M,Vector as V
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('rig.blend')); rig=bpy.data.objects['Rig']; PB=rig.pose.bones
D=math.radians; up=lambda: bpy.context.view_layer.update()
def rot(bone,R,pivot=None):
    """骨を、その付け根のまわりに（全身の座標で）回す"""
    up(); b=PB[bone]; h=(pivot or b.head).copy(); b.matrix=M.Translation(h)@R.to_4x4()@M.Translation(-h)@b.matrix; up()
X,Y,Z='XYZ'; r=lambda a,ax: M.Rotation(D(a),3,ax)
# 左腕（07 の側）: 外へ開き、少し前へ。手首を返して銃の棒を握る
rot('UpperArm.L',r(-17,Y)@r(-8,X)); rot('Forearm.L',r(4,Y)@r(-6,X))
hb=PB['Hand.L']; up()
# 手: 休めの姿勢の穴の向き(前後)を銃身の向きに、甲を後ろへ
tilt=31; bar=V((math.cos(D(tilt)),0,-math.sin(D(tilt)))); down=V((-math.sin(D(tilt)),-.12,-math.cos(D(tilt)))).normalized(); 
rest=hb.bone.matrix_local; hole=V((.530,-.150,-.176)); 
# 休め: 穴=+Y, 指先=-Z, 甲=+X -> 目標: 甲=+Y(後ろ)
dn=(down-bar*down.dot(bar)).normalized(); back=bar.cross(dn); 
if back.y<0: back=-back
A=M((V((1,0,0)),V((0,1,0)),V((0,0,-1)))).transposed()
hv=back.cross(dn) ; 
if A.determinant()*M((back,bar,dn)).transposed().determinant()<0: g=M((back,-bar,dn)).transposed()
else: g=M((back,bar,dn)).transposed()
R=g@A.inverted(); print('det',R.determinant(),'back',back,'dn',dn)
h=hb.head.copy(); h0=hb.bone.head_local
hb.matrix=M.Translation(h)@R.to_4x4()@M.Translation(-h0)@rest; up()
hp=h+R@(hole-h0); print('grip',hp)
# 右腕: 少し開く
rot('UpperArm.R',r(7,Y)@r(4,X)); rot('Forearm.R',r(-3,Y)@r(-4,X))
# 脚: 踏ん張って左右に開き、左足をわずかに前へ
for s,t,f in ((1,'L',-6),(-1,'R',4)):
    rot('Thigh.'+t,r(-5*s,Y)@r(-f,X)); rot('Shin.'+t,r(f*.8,X)); rot('Foot.'+t,r(5*s,Y)@r(f*.2,X))
bpy.ops.import_scene.gltf(filepath='gun.glb'); gun=[o for o in bpy.context.selected_objects if o.type=='MESH'][0]
# 銃: 休めでは銃口=-Y, 上=+Z, 左右=X
upv=-dn; side=bar.cross(upv); G=M((-side,-bar,upv)).transposed()
if G.determinant()<0: G=M((side,-bar,upv)).transposed()
gun.rotation_mode='QUATERNION'; gun.matrix_world=M.Translation(hp)@G.to_4x4(); up()
gun.parent=rig; gun.parent_type='BONE'; gun.parent_bone='Hand.L'; up(); gun.matrix_world=M.Translation(hp)@G.to_4x4(); up()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('posed.blend'))
