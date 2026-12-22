# 三面図と同じ画素の枠で撮る（重ねて見比べる用）。いまはマエストロだけ。
# blender -b -P tools/refview.py -- <出力フォルダ> [front,side,back,q1,q2] [glb|build] [倍率=1]
# build: blender/maestro.py をその場で組む（塗りなし）。glb: models/maestro.glb を読む。
import bpy, sys, os, math
from mathutils import Vector as V
a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]; VIEWS = (a[1] if len(a) > 1 else 'front,side,back').split(','); SRC = a[2] if len(a) > 2 else 'build'; Z = float(a[3]) if len(a) > 3 else 1
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(R, 'blender'))
import lib, maestro as mod
lib.reset(); lib._mats.clear()
if SRC == 'glb': bpy.ops.import_scene.gltf(filepath=os.path.join(R, 'models', 'maestro.glb'))
else: mod.build()
objs = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}; used = set(); sc = bpy.context.scene
for n, ms in mod.layout():
    if n in ('mae_pod', 'drone', 'mae_turret'): continue
    for i, m in enumerate(ms):
        o = objs[n]
        if i: o = o.copy(); sc.collection.objects.link(o)
        o.parent = None; o.matrix_world = lib.G2B @ m @ lib.G2B.inverted(); used.add(o)
for o in objs.values(): o.hide_render = o not in used
print('tris', sum(len(p.vertices) - 2 for o in used for p in o.data.polygons))
K = mod.KPX; hip = V((0, 0, 14))
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 12; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs[0].default_value = (.56, .56, .56, 1); b.inputs[1].default_value = 1.1
s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.data.energy = 2.2; s.data.angle = .4; sc.collection.objects.link(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.clip_end = 400
# 名前: 方位, 仰角, 幅, 原点の画素
VW = {'front': (0, 0, 945, 499), 'side': (90, 0, 608, 308), 'back': (180, 0, 941, 447), 'q1': (42, 8, 1000, 500), 'q2': (138, 8, 1000, 500), 'right': (270, 0, 608, 300)}
for n in VIEWS:
    az, el, W, ox = VW[n]; A, E = math.radians(az), math.radians(el)
    d = V((math.sin(A) * math.cos(E), -math.cos(A) * math.cos(E), math.sin(E))); q = (-d).to_track_quat('-Z', 'Y'); r = q @ V((1, 0, 0)); u = q @ V((0, 1, 0))
    H = 1440; sc.render.resolution_x, sc.render.resolution_y = int(W * Z), int(H * Z); cam.data.ortho_scale = max(W, H) * K
    cam.location = hip + d * 60 + r * (W / 2 - ox) * K + u * (765 - H / 2) * K; cam.rotation_euler = q.to_euler()
    s.rotation_euler = (d + r * -.5 + V((0, 0, 1.0))).to_track_quat('Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, n + '.png'); bpy.ops.render.render(write_still=True)
