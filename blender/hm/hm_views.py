"""描き込み用に各方向から撮る: 見た目(flat.png) / 色だけ(alb.png) / 位置(pos.npy) と向きの情報(.json)。
blender -b -P hm_views.py -- <作業フォルダ> <下塗りの png> [向き,向き,...]"""
import bpy, sys, os, math, json, numpy as np
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common import VIEWS, PX
a = sys.argv[sys.argv.index('--') + 1:]
WORK = os.path.abspath(a[0]); TEX = os.path.abspath(a[1]); NAMES = a[2].split(',') if len(a) > 2 and a[2] != 'all' else list(VIEWS)
OUT = a[3] if len(a) > 3 else 'v'   # look なら見た目だけを look/ に撮る（確かめ用）
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, 'geo.blend')); sc = bpy.context.scene
os.makedirs(os.path.join(WORK, OUT), exist_ok=True)
obs = [o for o in bpy.data.objects if o.type == 'MESH']
def is_glow(m):
    b = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
    if not b: return False
    c = b.inputs['Emission Color'].default_value; s = b.inputs['Emission Strength'].default_value
    return s > 0 and max(c[:3]) > 0.05 or bool(b.inputs['Emission Color'].links) and s > 0
U = bpy.data.materials.new('atlas'); U.use_nodes = True; T = U.node_tree; B = T.nodes['Principled BSDF']
tx = T.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(TEX); T.links.new(tx.outputs[0], B.inputs['Base Color'])
uvn = T.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'atlas'; T.links.new(uvn.outputs[0], tx.inputs[0])
B.inputs['Roughness'].default_value = .75; B.inputs['Metallic'].default_value = 0; B.inputs['Specular IOR Level'].default_value = .25
for o in obs:
    for i, m in enumerate(o.data.materials):
        if m and not is_glow(m): o.data.materials[i] = U
lo = V((1e9,) * 3); hi = -lo
for o in obs:
    for v in o.data.vertices: lo = V(map(min, lo, v.co)); hi = V(map(max, hi, v.co))
ctr = (lo + hi) / 2
corners = [V((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; bg = W.node_tree.nodes['Background']; bg.inputs[0].default_value = (.62, .62, .62, 1); bg.inputs[1].default_value = 1.25
s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.data.energy = 1.2; s.data.angle = .6; sc.collection.objects.link(s)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.view_settings.view_transform = 'Standard'
def setup(n):
    az, el = VIEWS[n]; A, E = math.radians(az), math.radians(el)
    d = V((math.sin(A) * math.cos(E), -math.cos(A) * math.cos(E), math.sin(E)))
    q = (-d).to_track_quat('-Z', 'Y'); r = q @ V((1, 0, 0)); u = q @ V((0, 1, 0))
    xs = [(c - ctr).dot(r) for c in corners]; ys = [(c - ctr).dot(u) for c in corners]
    o = ctr + r * (max(xs) + min(xs)) / 2 + u * (max(ys) + min(ys)) / 2
    w = (max(xs) - min(xs)) * 1.06; h = (max(ys) - min(ys)) * 1.06; k = PX / max(w, h)
    W_, H_ = int(round(w * k / 16)) * 16, int(round(h * k / 16)) * 16
    sc.render.resolution_x, sc.render.resolution_y = W_, H_; cam.data.ortho_scale = max(W_, H_) / k
    cam.location = o + d * 50; cam.rotation_euler = q.to_euler(); cam.data.clip_end = 200
    s.rotation_euler = (d + r * -.4 + V((0, 0, .9))).to_track_quat('Z', 'Y').to_euler()
    json.dump(dict(o=o[:], r=r[:], u=u[:], d=d[:], w=W_, h=H_, k=k), open(os.path.join(WORK, f'{OUT}/{n}.json'), 'w'))
def shot(path, exr=False):
    sc.render.image_settings.file_format = 'OPEN_EXR' if exr else 'PNG'
    if exr: sc.render.image_settings.color_depth = '32'
    sc.render.filepath = os.path.join(WORK, path); bpy.ops.render.render(write_still=True)
for n in NAMES: setup(n); shot(f'{OUT}/{n}_flat.png')
if OUT != 'v':
    sys.exit(0)
bg.inputs[1].default_value = 0; s.hide_render = True; sc.cycles.use_denoising = False; sc.cycles.samples = 4
M_ = [m for m in bpy.data.materials if m.use_nodes and m.users]
for m in M_:
    T = m.node_tree; b = T.nodes.get('Principled BSDF')
    if not b: continue
    e = T.nodes.new('ShaderNodeEmission'); e.name = 'E'; l = b.inputs['Base Color'].links
    if l: T.links.new(l[0].from_socket, e.inputs[0])
    else: e.inputs[0].default_value = b.inputs['Base Color'].default_value
    T.links.new(e.outputs[0], T.nodes['Material Output'].inputs[0])
for n in NAMES: setup(n); shot(f'v/{n}_alb.png')
sc.cycles.samples = 1; sc.render.film_transparent = True; sc.cycles.pixel_filter_type = 'BOX'; sc.cycles.filter_width = .01; sc.view_settings.view_transform = 'Raw'
for m in M_:
    T = m.node_tree
    if 'E' not in T.nodes: continue
    g = T.nodes.new('ShaderNodeNewGeometry'); T.links.new(g.outputs['Position'], T.nodes['E'].inputs[0])
for n in NAMES:
    setup(n); shot(f'v/{n}_pos.exr', True)
    im = bpy.data.images.load(os.path.join(WORK, f'v/{n}_pos.exr')); im.colorspace_settings.name = 'Non-Color'
    w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
    np.save(os.path.join(WORK, f'v/{n}_pos.npy'), px.reshape(h, w, 4)[::-1]); bpy.data.images.remove(im)
print('views done', NAMES)
