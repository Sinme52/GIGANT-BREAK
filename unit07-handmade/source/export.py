"""配る .glb を書き出す: -- full|lite"""
import bpy,os,sys
kind=sys.argv[-1]; OUT=os.path.abspath('out'); os.makedirs(OUT,exist_ok=True); sfx='' if kind=='full' else '-lite'
def op(f): bpy.ops.wm.open_mainfile(filepath=os.path.abspath(f)); [setattr(bpy.data.materials[n].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'],'default_value',1.1) for n in('Unit07_upper','Rifle')]; return [bpy.data.objects[n] for n in('Rig','Unit07','Rifle')]
def slim(body,gun):
    for o,r in ((body,.62),(gun,.5)):
        d=o.modifiers.new('d','DECIMATE'); d.ratio=r; d.use_collapse_triangulate=True; bpy.context.view_layer.objects.active=o
        if o is body: bpy.ops.object.modifier_move_to_index(modifier='d',index=0)
        bpy.ops.object.modifier_apply(modifier='d')
    for i in bpy.data.images:
        if i.size[0]>1024: s=2048 if '_col' in i.filepath else 1024; i.scale(s,s)
kw=dict(export_format='GLB',export_image_format='JPEG',export_jpeg_quality=92 if kind=='full' else 82,use_selection=True,export_animations=False,export_yup=True)
def ex(n,obs,**k): bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.ops.export_scene.gltf(filepath=f'{OUT}/{n}{sfx}.glb',**kw,**k)
T=lambda o: sum(len(p.vertices)-2 for p in o.data.polygons)
rig,body,gun=op('posed.blend' if kind=='full' else 'posed_t.blend')
if kind=='lite': slim(body,gun)
print('TRIS rigged',kind,T(body),T(gun)); ex('unit07-handmade-rigged',[rig,body],export_rest_position_armature=True,export_skins=True)
if kind=='full': rig,body,gun=op('posed_t.blend')
m=gun.matrix_world.copy(); gun.parent=None; gun.matrix_world=m; dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(body.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); st=bpy.data.objects.new('Unit07_posed',me); bpy.context.scene.collection.objects.link(st)
print('TRIS posed',kind,T(st)+T(gun)); ex('unit07-handmade-with-rifle',[st,gun])
gun.rotation_mode='XYZ'; gun.location=(0,0,0); gun.rotation_euler=(0,0,0); gun.scale=(1,1,1); ex('unit07-handmade-rifle',[gun])
