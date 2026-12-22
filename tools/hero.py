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
w.node_tree.nodes['Background'].inputs[0].default_value = (0.62, 0.45, 0.30, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
sun.data.energy = 4; sun.rotation_euler = (0.9, 0.0, -0.9); sun.data.color = (1, .92, .8)
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0)); g = bpy.context.object
gm = bpy.data.materials.new('g'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.55, .36, .2, 1); g.data.materials.append(gm)
cam.data.lens = 50; sc.render.resolution_x = int(H * 1.5); sc.render.resolution_y = H; sc.cycles.samples = 64
az = float(views[0]) if views and views[0] not in ('close',) else 35
import math
A = math.radians(az); d = Vector((math.sin(A), -math.cos(A), 0.0))
tgt = ctr + Vector((0, 0, -(hi.z - lo.z) * 0.08))
cam.location = tgt + d * size * float(argv[4] if len(argv) > 4 else 1.75) + Vector((0, 0, -(hi.z - lo.z) * 0.32))
cam.rotation_euler = (tgt + Vector((0, 0, (hi.z - lo.z) * 0.05)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.filepath = f'{out}/{name}-hero.png'
bpy.ops.render.render(write_still=True)
