"""ビューア用に書き出し: 軽くした形＋骨 → viewer2/k/"""
import bpy,os,sys
bpy.ops.wm.open_mainfile(filepath=os.path.abspath('posed_t.blend')); rig=bpy.data.objects['Rig']; body=bpy.data.objects['Unit07']; gun=bpy.data.objects['Rifle']

[setattr(bpy.data.materials[n].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'],'default_value',1.1) for n in('Unit07_upper','Rifle')]
for o,r in ((body,.62),(gun,.5)):
    d=o.modifiers.new('d','DECIMATE'); d.ratio=r; d.use_collapse_triangulate=True; bpy.context.view_layer.objects.active=o
    if o is body: bpy.ops.object.modifier_move_to_index(modifier='d',index=0)
    bpy.ops.object.modifier_apply(modifier='d')
print('VTRIS',len(body.data.polygons),len(gun.data.polygons))
for i in bpy.data.images:
    if not i.size[0]: continue
    n=os.path.basename(i.filepath); s=2048 if '_col' in n and n[0] in'AB' else 1024 if '_em' not in n else 512
    if i.size[0]>s: i.scale(s,s)
V=os.path.abspath('../viewer2/k'); os.makedirs(V,exist_ok=True); [os.remove(V+'/'+f) for f in os.listdir(V)]
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in (rig,body,gun)]
bpy.ops.export_scene.gltf(filepath=V+'/unit07.gltf',export_format='GLTF_SEPARATE',export_image_format='JPEG',export_jpeg_quality=84,use_selection=True,export_animations=False,export_rest_position_armature=False)
