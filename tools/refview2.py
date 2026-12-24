# 三面図と同じ画素の枠で撮る（どの機体でも）。背景は透明。
# blender -b -P tools/refview2.py -- <model> <出力フォルダ> [front,side,back] [build|圧縮前の .glb]
# 機体ごとの枠は CFG（三面図の幅・体の軸の画素・地面の画素・側面の向き）。
import bpy, sys, os, math, importlib
from mathutils import Vector as V
a = sys.argv[sys.argv.index('--') + 1:]
NAME, OUT = a[0], a[1]; VIEWS = (a[2] if len(a) > 2 else 'front,side,back').split(','); SRC = a[3] if len(a) > 3 else 'build'
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(R, 'blender'))
import lib
mod = importlib.import_module(NAME)
# 名前: {向き: (方位, 幅, 体の軸の画素)}, 高さ, 地面の画素, 原点の高さ（ゲームの長さ）
CFG = {'player': ({'front': (0, 772, 386), 'side': (90, 442, 160), 'back': (180, 760, 380), 'q0': (25, 772, 386), 'q1': (40, 772, 386), 'q2': (145, 772, 386), 'q3': (215, 772, 386)}, 1152, 1095, 0.0),
       'raptor': ({'front': (0, 1557, 774), 'side': (90, 893, 340), 'back': (180, 1540, 770), 'q0': (25, 1557, 774), 'q1': (40, 1557, 774), 'q2': (145, 1557, 774), 'q3': (215, 1557, 774)}, 1280, 1195, 0.0)}
VW, H, GROUND, Y0 = CFG[NAME]
lib.reset(); lib._mats.clear()
if SRC.endswith('.glb'): bpy.ops.import_scene.gltf(filepath=SRC)   # 圧縮前の glb を渡す（Blender は meshopt を読めない）
else: mod.build()
objs = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}; used = set(); sc = bpy.context.scene
for n, ms in mod.layout():
    if n not in objs: continue
    for i, m in enumerate(ms):
        o = objs[n]
        if i: o = o.copy(); sc.collection.objects.link(o)
        o.parent = None; o.matrix_world = lib.G2B @ m @ lib.G2B.inverted(); used.add(o)
for o in objs.values(): o.hide_render = o not in used
print('tris', sum(len(p.vertices) - 2 for o in used for p in o.data.polygons))
K = mod.KPX
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 10; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs[0].default_value = (.56, .56, .56, 1); b.inputs[1].default_value = 1.1
s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.data.energy = 2.2; s.data.angle = .4; sc.collection.objects.link(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.clip_end = 400
for n in VIEWS:
    az, W, ox = VW[n]; A = math.radians(az)
    d = V((math.sin(A), -math.cos(A), 0)); q = (-d).to_track_quat('-Z', 'Y'); r = q @ V((1, 0, 0)); u = q @ V((0, 1, 0))
    sc.render.resolution_x, sc.render.resolution_y = W, H; cam.data.ortho_scale = max(W, H) * K
    cam.location = V((0, 0, Y0)) + d * 60 + r * (W / 2 - ox) * K + u * (GROUND - H / 2) * K; cam.rotation_euler = q.to_euler()
    s.rotation_euler = (d + r * -.5 + V((0, 0, 1.0))).to_track_quat('Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, n + '.png'); bpy.ops.render.render(write_still=True)
