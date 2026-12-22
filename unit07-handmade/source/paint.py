"""塗りを貼って撮る: -- suffix prefix WxH samples light(flat|lit) az,el,cx,cz,scale ...  （cx,cz,scale は三面図の画素）"""
import bpy,sys,os,math
from mathutils import Vector as V
a=sys.argv[sys.argv.index('--')+1:]; sfx,pre,wh,N,li=a[:5]; w,h=map(int,wh.split('x')); bpy.ops.wm.open_mainfile(filepath=os.path.abspath('geo.blend')); sc=bpy.context.scene
for o in [o for o in bpy.data.objects if o.type=='MESH']:
    at='B' if o.name.split('.')[0] in('Thigh','Shin','Foot') else 'A'; n='U'+at; m=bpy.data.materials.get(n)
    if not m:
        m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; t=T.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(os.path.abspath(f'tex/{at}_{sfx}.png')); T.links.new(t.outputs[0],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.75; b.inputs['Specular IOR Level'].default_value=.25
    g=bpy.data.materials['glow']; mats=[g if x and x.name=='glow' else m for x in o.data.materials]
    for i,x in enumerate(mats): o.data.materials[i]=x
gb=bpy.data.materials['glow'].node_tree.nodes['Principled BSDF']; gb.inputs['Base Color'].default_value=(0,0,0,1); gb.inputs['Emission Color'].default_value=(.9,.24,.02,1); gb.inputs['Emission Strength'].default_value=1
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.62,.62,.62,1); W.node_tree.nodes['Background'].inputs[1].default_value=1.25 if li=='flat' else .8
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=1.2 if li=='flat' else 2.8; s.data.angle=.6 if li=='flat' else .1; sc.collection.objects.link(s)
sc.render.engine='CYCLES'; sc.cycles.samples=int(N); sc.cycles.use_denoising=True; sc.cycles.max_bounces=3; sc.render.resolution_x,sc.render.resolution_y=w,h; sc.view_settings.view_transform='Standard'
for i,v in enumerate(a[5:]):
    az,el,cx,cz,sw=map(float,v.split(',')); A,E=math.radians(az),math.radians(el); d=V((math.sin(A)*math.cos(E),-math.cos(A)*math.cos(E),math.sin(E))); q=(-d).to_track_quat('-Z','Y'); r=q@V((1,0,0)); u=q@V((0,1,0))
    cam.data.ortho_scale=max(sw,sw*h/w)/575; cam.location=V((0,0,-.95+(1094-576)/575))+r*cx/575+u*(576-cz)/575+d*5; cam.rotation_euler=q.to_euler(); s.rotation_euler=(d+r*-.5+V((0,0,.9))).to_track_quat('Z','Y').to_euler()
    sc.render.filepath=os.path.abspath(f'{pre}_{i}.png'); bpy.ops.render.render(write_still=True)
