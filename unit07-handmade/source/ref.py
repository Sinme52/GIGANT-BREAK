"""元絵の構図で撮る: -- out w h samples"""
import bpy,os,sys,math
from mathutils import Vector as V
a=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.open_mainfile(filepath=os.path.abspath('posed.blend')); sc=bpy.context.scene
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam
CX=float(os.environ.get('CX','.52')); cam.location=(CX,2.85,-.72); cam.rotation_euler=(V((CX,0,.12))-V(cam.location)).to_track_quat('-Z','Y').to_euler(); cam.data.lens=35
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; n=W.node_tree.nodes['Background']; n.inputs[0].default_value=(1,.62,.30,1); n.inputs[1].default_value=.55
def light(d,c,e,an=.03):
    s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=e; s.data.color=c; s.data.angle=an; s.rotation_euler=V(d).to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(s)
light((.75,.75,.75),(1,.80,.55),3.6); light((.9,-.6,.1),(1,.45,.15),2.2,.2); light((-.6,.8,.3),(.9,.75,.7),.7,.5)
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.952)); g=bpy.context.object; gm=bpy.data.materials.new('sand'); gm.use_nodes=True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.62,.27,.09,1); gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=1; g.data.materials.append(gm)
sc.render.engine='CYCLES'; sc.cycles.samples=int(a[3]); sc.cycles.use_denoising=True; sc.render.resolution_x,sc.render.resolution_y=int(a[1]),int(a[2]); sc.view_settings.view_transform='Standard'; sc.render.film_transparent=True
sc.render.filepath=os.path.abspath(a[0]); bpy.ops.render.render(write_still=True)
