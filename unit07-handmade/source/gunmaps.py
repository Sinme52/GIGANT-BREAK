"""銃: 手組みの形から位置・向き・AO・角・材質を焼く → maps/G_*.npy"""
import bpy,os,numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='../bl/gun_raw.glb'); sc=bpy.context.scene
o=[o for o in bpy.data.objects if o.type=='MESH'][0]; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
names=[m.name for m in o.data.materials]; print('MATS',names,'dims',o.dimensions[:],'imgs',[i.name for i in bpy.data.images]); S=4096
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; R=max(o.dimensions)
for kind in ('pos','nrm','id','ao','edge'):
    im=bpy.data.images.new(kind,S,S,float_buffer=True,alpha=True); im.generated_color=(0,0,0,0); im.colorspace_settings.name='Non-Color'; sc.cycles.samples=1
    for i,m in enumerate(o.data.materials):
        nt=m.node_tree; L=nt.links; n=nt.nodes.new('ShaderNodeTexImage'); n.image=im; nt.nodes.active=n; e=nt.nodes.new('ShaderNodeEmission'); L.new(e.outputs[0],nt.nodes['Material Output'].inputs[0]); g=nt.nodes.new('ShaderNodeNewGeometry')
        if kind=='pos': L.new(g.outputs['Position'],e.inputs[0])
        elif kind=='nrm': L.new(g.outputs['Normal'],e.inputs[0])
        elif kind=='id': e.inputs[0].default_value=((i+1)/16,)*3+(1,)
        elif kind=='ao': a=nt.nodes.new('ShaderNodeAmbientOcclusion'); a.samples=14; a.inputs['Distance'].default_value=.055*R; L.new(a.outputs['AO'],e.inputs[0])
        else: b=nt.nodes.new('ShaderNodeBevel'); b.samples=12; b.inputs['Radius'].default_value=.0032*R; d=nt.nodes.new('ShaderNodeVectorMath'); d.operation='DOT_PRODUCT'; L.new(b.outputs[0],d.inputs[0]); L.new(g.outputs['Normal'],d.inputs[1]); L.new(d.outputs['Value'],e.inputs[0])
    bpy.ops.object.bake(type='EMIT',margin=0 if kind=='id' else 4,use_clear=False)
    a=np.empty(S*S*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(S,S,4); np.save(f'maps/G_{kind}.npy',a if kind=='pos' else a[...,:3].astype(np.float16) if kind=='nrm' else a[...,0].astype(np.float16)); print(kind,(a[...,3]>0).mean(),flush=True); bpy.data.images.remove(im)
import json; json.dump(names,open('maps/G_names.json','w'))
