# 使い方: blender -b -P turn.py -- <model> <outdir> [views=front,side,back] [res=900]
# models/<model>.glb を読み、blender/<model>.py の layout() で組み立て、正射影で写す。
import bpy, sys, os, importlib
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
name, out = argv[0], argv[1]
views = (argv[2] if len(argv) > 2 else 'front,side,back').split(',')
H = int(argv[3]) if len(argv) > 3 else 900
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(R, 'blender'))
import lib
lib.reset()
bpy.ops.import_scene.gltf(filepath=os.path.join(R, 'models', f'{name}.glb'))
mod = importlib.import_module(name)
objs = {o.name: o for o in bpy.context.scene.objects if o.type in ('MESH', 'EMPTY')}
placed = []
for pname, mats in mod.layout():
    src = objs.get(pname)
    if pname in ('mae_pod', 'drone'):
        if src: src.hide_render = True
        continue
    if not src:
        print('missing', pname); continue
    for i, m in enumerate(mats):
        v = objs.get('%s~%d' % (pname, i)) if i else None
        o = src if i == 0 else (v or src.copy())
        if i and not v: bpy.context.scene.collection.objects.link(o)
        o.matrix_world = lib.G2B @ m @ lib.G2B.inverted()
        placed.append(o)
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o not in placed: o.hide_render = True
bpy.context.view_layer.update()
# 全体の大きさ
lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
for o in placed:
    if o.type != 'MESH': continue
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
ctr = (lo + hi) / 2
size = max(hi - lo) * 1.08
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.device = 'CPU'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.55, 0.56, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.2
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3; sc.collection.objects.link(sun); sun.rotation_euler = (0.8, 0.2, 0.6)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = size; cam.data.clip_end = size * 10
sc.render.resolution_y = H; sc.render.resolution_x = H
# ゲームの座標: x=機体の左, z=前。Blender では (x, -z, y)
dirs = {'front': (0, -1), 'side': (1, 0), 'right': (-1, 0), 'back': (0, 1), 'fl': (0.707, -0.707), 'bl': (0.707, 0.707)}
for v in views:
    dx, dy = dirs[v]
    cam.location = ctr + Vector((dx, dy, 0)) * size * 3
    cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{out}/{name}-{v}.png'
    bpy.ops.render.render(write_still=True)
