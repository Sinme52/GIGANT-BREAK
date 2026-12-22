"""書き出し: -- full|lite  （high は 30 万面 4K、lite は約 6 万面 2K）"""
import bpy,os,sys
kind=sys.argv[-1]; OUT=os.path.abspath('out'); os.makedirs(OUT,exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath('posed.blend'))
rig=bpy.data.objects['Rig']; body=bpy.data.objects['Unit07']; gun=[o for o in bpy.data.objects if o.type=='MESH' and o is not body][0]
bpy.ops.object.select_all(action='DESELECT')
if kind=='lite':
    for o,r in ((body,.24),(gun,.5)):
        d=o.modifiers.new('d','DECIMATE'); d.ratio=r; d.use_collapse_triangulate=True
        if o is body: bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_move_to_index(modifier='d',index=0); bpy.ops.object.modifier_apply(modifier='d')
        else: bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier='d')
    for i in bpy.data.images:
        if i.size[0]>2048 and i.users: i.scale(2048,2048)
        elif i.size[0] and i.users and 'em' in i.name: i.scale(1024,1024)
kw=dict(export_format='GLB',export_image_format='JPEG',export_jpeg_quality=92 if kind=='full' else 82,use_selection=True,export_animations=False,export_yup=True)
sfx='' if kind=='full' else '-lite'
def ex(name,obs,**k):
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.ops.export_scene.gltf(filepath=f'{OUT}/{name}{sfx}.glb',**kw,**k)
rs={}
# 1) 関節入り・基本姿勢・素手
ex('unit07-rigged',[rig,body],export_rest_position_armature=True,export_skins=True)
# 2) 銃を構えた姿（元絵の姿勢。骨なし）
M=gun.matrix_world.copy(); gun.parent=None; gun.matrix_world=M; dg=bpy.context.evaluated_depsgraph_get()
me=bpy.data.meshes.new_from_object(body.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); st=bpy.data.objects.new('Unit07_posed',me); bpy.context.scene.collection.objects.link(st)
ex('unit07-with-rifle',[st,gun])
# 3) 銃だけ（原点は握る所）
gun.rotation_mode='XYZ'; gun.location=(0,0,0); gun.rotation_euler=(0,0,0); gun.scale=(1,1,1); ex('unit07-rifle',[gun])
print('TRIS',kind,len(st.data.loop_triangles) or sum(len(p.vertices)-2 for p in st.data.polygons),sum(len(p.vertices)-2 for p in gun.data.polygons))
