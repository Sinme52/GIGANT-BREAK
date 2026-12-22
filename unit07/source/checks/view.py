"""glb を正射影で並べて撮る: blender -b -P view.py -- out.png w h in.glb az,el [az,el ...]"""
import bpy, sys, math
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; out,w,h,src=a[0],int(a[1]),int(a[2]),a[3]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
sc=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get()
P=[o.matrix_world@Vector(c) for o in sc.objects if o.type=='MESH' for c in o.bound_box]
lo=Vector(map(min,zip(*P))); hi=Vector(map(max,zip(*P))); c=(lo+hi)/2; R=(hi-lo).length
print('BOUNDS',lo,hi,'TRIS',sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in sc.objects if o.type=='MESH'))
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.6,.62,.68,1); W.node_tree.nodes['Background'].inputs[1].default_value=.9
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'; cam.data.clip_end=R*10
sun=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); sun.data.energy=3; sun.data.angle=.1; sc.collection.objects.link(sun)
sc.render.engine='CYCLES'; sc.cycles.samples=12; sc.cycles.use_denoising=True; sc.render.resolution_x=w; sc.render.resolution_y=h; sc.view_settings.view_transform='Standard'
for i,v in enumerate(a[4:]):
    az,el=map(lambda s:math.radians(float(s)),v.split(','))
    d=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
    cam.location=c+d*R*2; q=(-d).to_track_quat('-Z','Y'); cam.rotation_euler=q.to_euler()
    M=q.to_matrix().transposed(); X=[M@(p-c) for p in P]
    ex=max(abs(x.x) for x in X)*2*1.04; ey=max(abs(x.y) for x in X)*2*1.04
    cam.data.ortho_scale=max(ex,ey*w/h) if w>=h else max(ey,ex*h/w)
    sun.rotation_euler=(q@Vector((0,0,1))+Vector((.5,0,.9))+q@Vector((-.5,.2,0))).to_track_quat('Z','Y').to_euler()
    sc.render.filepath=out.replace('.png',f'_{i}.png'); bpy.ops.render.render(write_still=True)
