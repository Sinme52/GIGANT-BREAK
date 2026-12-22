"""銃: 握りを元絵に合わせ（機関部と銃床の間の棒を握る）、テクスチャを貼る"""
import bpy,os,numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='gun_raw.glb')
o=[o for o in bpy.data.objects if o.type=='MESH'][0]; me=o.data
P=np.array([v.co[:] for v in me.vertices]); _,inv=np.unique(P.round(4),axis=0,return_inverse=True); inv=inv.ravel()
par=np.arange(inv.max()+1)
def f(a):
    while par[a]!=a: par[a]=par[par[a]]; a=par[a]
    return a
for e in me.edges:
    a,b=f(inv[e.vertices[0]]),f(inv[e.vertices[1]])
    if a!=b: par[a]=b
lab=np.array([f(i) for i in range(len(par))])[inv]
SH=.9; kill=np.zeros(len(P),bool); Q=P.copy()
for l in np.unique(lab):
    k=lab==l; q=P[k]; d0,d1=q[:,1].min()+11.3,q[:,1].max()+11.3; y0,y1=q[:,2].min(),q[:,2].max(); wx=np.ptp(q[:,0])
    if 11.0<=d0 and d1<11.85 and y1<-.25 and wx>.45: kill|=k; continue               # 拳銃握り
    if 11.2<d0<11.4 and 11.9<d1<12.2 and y1>.5:                                       # つなぎの棒
        c=(q[:,2].min()+q[:,2].max())/2; u=(q[:,1]-q[:,1].min())/np.ptp(q[:,1])
        Q[k]=np.c_[q[:,0]*.62,q[:,1].min()-.15+u*(np.ptp(q[:,1])+SH+.2),.25+(q[:,2]-c)*.44]; print('neck',k.sum()); continue
    if d0>=11.95 and y1>-.7: Q[k,1]+=SH; continue
    if y1<-.65 and d0>10.0 and wx<.5: Q[k,1]+=SH*np.clip((q[:,1]+11.3-10.4)/2.4,0,1)  # ケーブル
print('kill',kill.sum())
for v,q in zip(me.vertices,Q): v.co=q
import bmesh
bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[bm.verts[i] for i in np.where(kill)[0]],context='VERTS'); bm.to_mesh(me); bm.free()
m=bpy.data.materials.new('gun'); m.use_nodes=True; N=m.node_tree.nodes; L=m.node_tree.links; b=N['Principled BSDF']
def t(f,nc=False):
    n=N.new('ShaderNodeTexImage'); n.image=bpy.data.images.load(os.path.abspath(f))
    if nc: n.image.colorspace_settings.name='Non-Color'
    return n
L.new(t('tex/gun_col.png').outputs[0],b.inputs['Base Color'])
s=N.new('ShaderNodeSeparateColor'); L.new(t('tex/gun_mr0.png',True).outputs[0],s.inputs[0]); L.new(s.outputs['Green'],b.inputs['Roughness']); L.new(s.outputs['Blue'],b.inputs['Metallic'])
nm=N.new('ShaderNodeNormalMap'); L.new(t('tex/gun_n.png',True).outputs[0],nm.inputs['Color']); L.new(nm.outputs[0],b.inputs['Normal'])
L.new(t('tex/gun_em.png').outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=2
me.materials.clear(); me.materials.append(m)
for p in me.polygons: p.material_index=0
o.name='Rifle'; me.transform(__import__('mathutils').Matrix.Translation((0,-(11.95+.0-11.3+.0),-.25)))  # 原点=握る棒の中心
me.transform(__import__('mathutils').Matrix.Scale(.091,4))
bpy.ops.export_scene.gltf(filepath='gun.glb',export_image_format='JPEG',export_jpeg_quality=90)
