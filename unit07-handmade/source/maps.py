"""焼き込み: -- atlas kind,kind.. size samples （pos / nrm / id / ao / edge）→ maps/<atlas>_<kind>.npy"""
import bpy,sys,os,numpy as np
at,kinds,S,N=sys.argv[-4],sys.argv[-3].split(','),int(sys.argv[-2]),int(sys.argv[-1]); bpy.ops.wm.open_mainfile(filepath=os.path.abspath('geo.blend')); sc=bpy.context.scene; os.makedirs('maps',exist_ok=True)
sys.path.insert(0,os.getcwd()); from kit import MATS
obs=[o for o in bpy.data.objects if o.type=='MESH' and ('B' if o.name.split('.')[0] in('Thigh','Shin','Foot') else 'A')==at]; bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.context.view_layer.objects.active=obs[0]
if len(obs)>1: bpy.ops.object.join()
sc.render.engine='CYCLES'; sc.cycles.device='CPU'
for kind in kinds:
    im=bpy.data.images.new(kind,S,S,float_buffer=True,alpha=True); im.generated_color=(0,0,0,0); im.colorspace_settings.name='Non-Color'; sc.cycles.samples=N; mg=0 if kind=='id' else 3
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        nt=m.node_tree; L=nt.links; n=nt.nodes.new('ShaderNodeTexImage'); n.image=im; nt.nodes.active=n; out=nt.nodes['Material Output']; e=nt.nodes.new('ShaderNodeEmission'); L.new(e.outputs[0],out.inputs[0]); g=nt.nodes.new('ShaderNodeNewGeometry')
        if kind=='pos': L.new(g.outputs['Position'],e.inputs[0])
        elif kind=='nrm': L.new(g.outputs['Normal'],e.inputs[0])
        elif kind=='id': v=(MATS.index(m.name)+1)/16 if m.name in MATS else 0; e.inputs[0].default_value=(v,v,v,1)
        elif kind=='ao': a=nt.nodes.new('ShaderNodeAmbientOcclusion'); a.samples=N; a.inputs['Distance'].default_value=.09; L.new(a.outputs['AO'],e.inputs[0]); sc.cycles.samples=1
        elif kind=='edge':
            sc.cycles.samples=1; b=nt.nodes.new('ShaderNodeBevel'); b.samples=N; b.inputs['Radius'].default_value=.0065; d=nt.nodes.new('ShaderNodeVectorMath'); d.operation='DOT_PRODUCT'; L.new(b.outputs[0],d.inputs[0]); L.new(g.outputs['Normal'],d.inputs[1]); L.new(d.outputs['Value'],e.inputs[0])
    bpy.ops.object.bake(type='EMIT',margin=mg,use_clear=False)
    a=np.empty(S*S*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(S,S,4); c=(a[...,3]>0).mean()
    np.save(f'maps/{at}_{kind}.npy',a.astype(np.float32) if kind=='pos' else a[...,:3].astype(np.float16) if kind=='nrm' else a[...,0].astype(np.float16)); print(kind,at,'cover',c,flush=True); bpy.data.images.remove(im)
