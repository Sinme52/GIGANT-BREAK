import bpy,os,sys,math
from mathutils import Vector as V
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('posed.blend')); sc=bpy.context.scene
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=60
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.7,.72,.78,1)
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=2.5; sc.collection.objects.link(s)
sc.render.engine='CYCLES'; sc.cycles.samples=10; sc.cycles.use_denoising=True; sc.render.resolution_x=sc.render.resolution_y=800; sc.view_settings.view_transform='Standard'
T=[((.60,-.08,.12),(180,5)),((.60,-.08,.12),(90,5)),((.60,-.08,.12),(20,5)),((.60,-.08,.12),(130,-10)),((.32,0,-.35),(35,0)),((-.45,0,.55),(200,30))]
for i,(t,(az,el)) in enumerate(T):
    az,el=math.radians(az),math.radians(el); d=V((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el))); cam.location=V(t)+d*1.5
    q=(-d).to_track_quat('-Z','Y'); cam.rotation_euler=q.to_euler(); s.rotation_euler=(d+V((.4,0,.8))).to_track_quat('Z','Y').to_euler(); sc.render.filepath=os.path.abspath(f'c_{i}.png'); bpy.ops.render.render(write_still=True)
