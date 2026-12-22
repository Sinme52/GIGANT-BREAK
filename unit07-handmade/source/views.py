"""描き込み用の材料: 各方向の 見た目(flat) / 色だけ(alb) / 位置(pos)。 -- names samples"""
import bpy,sys,os,math,json,numpy as np
from mathutils import Vector as V
# 名前: 方位, 仰角, 中心の右, 中心の高さ(三面図 y), 幅, 高さ（画素）, 倍率
VW=json.load(open('views.json'))
ARG=a=sys.argv[sys.argv.index('--')+1:]; os.makedirs('v',exist_ok=True); sfx=a[2] if len(a)>2 else 'base'
src=open('paint.py').read(); sys.argv=['x','--',sfx,'v/_','64x64',a[1],'flat']; exec(src)
def shot(path,exr=False):
    sc.render.image_settings.file_format='OPEN_EXR' if exr else 'PNG'
    if exr: sc.render.image_settings.color_depth='32'
    sc.render.filepath=os.path.abspath(path); bpy.ops.render.render(write_still=True)
def setup(n):
    az,el,cx,cz,w,h,k=VW[n]; A,E=math.radians(az),math.radians(el); d=V((math.sin(A)*math.cos(E),-math.cos(A)*math.cos(E),math.sin(E))); q=(-d).to_track_quat('-Z','Y') if abs(el)<89 else V((0,0,-1)).to_track_quat('-Z','Y'); r=q@V((1,0,0)); u=q@V((0,1,0))
    sc.render.resolution_x,sc.render.resolution_y=int(w*k),int(h*k); cam.data.ortho_scale=max(w,h)/575; o=V((0,0,-.95+(1094-576)/575))+r*cx/575+u*(576-cz)/575; cam.location=o+d*5; cam.rotation_euler=q.to_euler(); s.rotation_euler=(d+r*-.4+V((0,0,.9))).to_track_quat('Z','Y').to_euler()
    json.dump(dict(o=o[:],r=r[:],u=u[:],d=d[:],w=w,h=h,k=k),open(f'v/{n}.json','w'))
N=ARG[0].split(',')
for n in N: setup(n); shot(f'v/{n}_flat.png')
W.node_tree.nodes['Background'].inputs[1].default_value=0; s.hide_render=True; sc.cycles.use_denoising=False; sc.cycles.samples=4; sc.view_settings.view_transform='Standard'
M_=[m for m in bpy.data.materials if m.use_nodes]
for m in M_:
    T=m.node_tree; b=T.nodes['Principled BSDF']; e=T.nodes.new('ShaderNodeEmission'); e.name='E'; l=b.inputs['Base Color'].links
    if l: T.links.new(l[0].from_socket,e.inputs[0])
    else: e.inputs[0].default_value=b.inputs['Base Color'].default_value
    T.links.new(e.outputs[0],T.nodes['Material Output'].inputs[0])
for n in N: setup(n); shot(f'v/{n}_alb.png')
sc.cycles.samples=1; sc.render.film_transparent=True; sc.cycles.pixel_filter_type='BOX'; sc.cycles.filter_width=.01
for m in M_:
    T=m.node_tree; g=T.nodes.new('ShaderNodeNewGeometry'); T.links.new(g.outputs['Position'],T.nodes['E'].inputs[0])
sc.view_settings.view_transform='Raw'
for n in N: setup(n); shot(f'v/{n}_pos.exr',True)
