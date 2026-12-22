"""geo.blend などを正射影で撮る。-- in.blend out_prefix size samples az,el ..."""
import bpy,sys,os,math
from mathutils import Vector as V
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a[0])); sc=bpy.context.scene
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=1152/575
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.62,.62,.64,1)
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=2.6; s.data.angle=.2; sc.collection.objects.link(s)
sc.render.engine='CYCLES'; sc.cycles.samples=int(a[3]); sc.cycles.use_denoising=True; sc.render.resolution_x=sc.render.resolution_y=int(a[2]); sc.view_settings.view_transform='Standard'
CX={'0':0/575,'180':-4/575,'90':-9/575,'270':-9/575}
for v in a[4:]:
    az,el=v.split(','); A,E=math.radians(float(az)),math.radians(float(el)); d=V((math.sin(A)*math.cos(E),-math.cos(A)*math.cos(E),math.sin(E)))
    q=(-d).to_track_quat('-Z','Y'); r=q@V((1,0,0)); off={'0':4,'180':-4,'90':-9,'270':9}.get(az,0)/575
    cam.location=V((0,0,-.95+(1094-576)/575))+r*off+d*5; cam.rotation_euler=q.to_euler(); s.rotation_euler=(d+r*-.5+V((0,0,.9))).to_track_quat('Z','Y').to_euler()
    sc.render.filepath=os.path.abspath(f'{a[1]}_{az}.png'); bpy.ops.render.render(write_still=True)
