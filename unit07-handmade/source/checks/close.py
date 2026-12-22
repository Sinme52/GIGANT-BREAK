"""近くから撮る: -- in.blend prefix size samples x,y,z,az,el,dist ..."""
import bpy,sys,os,math
from mathutils import Vector as V
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a[0])); sc=bpy.context.scene
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=60; cam.data.clip_start=.01
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.62,.62,.64,1)
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=3; s.data.angle=.1; sc.collection.objects.link(s)
sc.render.engine='CYCLES'; sc.cycles.samples=int(a[3]); sc.cycles.use_denoising=True; sc.render.resolution_x=sc.render.resolution_y=int(a[2]); sc.view_settings.view_transform='Standard'
for i,v in enumerate(a[4:]):
    x,y,z,az,el,D=map(float,v.split(',')); A,E=math.radians(az),math.radians(el); d=V((math.sin(A)*math.cos(E),-math.cos(A)*math.cos(E),math.sin(E))); q=(-d).to_track_quat('-Z','Y')
    cam.location=V((x,y,z))+d*D; cam.rotation_euler=q.to_euler(); s.rotation_euler=(d+(q@V((1,0,0)))*-.6+V((0,0,.9))).to_track_quat('Z','Y').to_euler(); sc.render.filepath=os.path.abspath(f'{a[1]}_{i}.png'); bpy.ops.render.render(write_still=True)
