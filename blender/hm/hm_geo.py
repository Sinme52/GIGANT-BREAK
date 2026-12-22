"""手組みの機体を組み上げた姿で並べ、全部品で1枚の絵（アトラス）を使う UV を付けて geo.blend に保存する。
blender -b -P hm_geo.py -- <name> <手組みの glb> <作業フォルダ>
左右で同じ部品も、位置ごとに別の形（別の塗り）にする。"""
import bpy, bmesh, sys, os, importlib, math
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import lib
from common import KEEP
NAME, PROXY, WORK = sys.argv[sys.argv.index('--') + 1:][:3]
os.makedirs(WORK, exist_ok=True)
mod = importlib.import_module(NAME)
lib.reset()
bpy.ops.import_scene.gltf(filepath=PROXY)
proc = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
for o in proc.values():
    o.parent = None
new = []
for pname, mats in mod.layout():
    src = proc.get(pname)
    if not src or pname in KEEP[NAME]:
        continue
    for i, m in enumerate(mats):
        W = lib.G2B @ m @ lib.G2B.inverted()
        me = src.data.copy()
        me.transform(W)
        if W.determinant() < 0:
            me.flip_normals()
        o = bpy.data.objects.new('%s~%d' % (pname, i), me)
        bpy.context.scene.collection.objects.link(o)
        o['piece'] = pname; o['inst'] = i
        o['mat'] = [v for row in m for v in row]   # ゲームの座標での関節の行列
        new.append(o)
for o in proc.values():
    bpy.data.objects.remove(o)

# ---- 細部を足す（DETAIL=1 のときだけ。手組みの面は曲面や三角形が多く、まだ効きが弱い）----
# 07号機の手作り版のように、大きな面にパネルの継ぎ目（一段くぼんだ縁）と、四隅のボルトを付ける。
# 描き込みの絵は形をそのまま塗るので、ここで足した凹凸がそのまま絵の細部になる。
import random
rng = random.Random(7)
lo = [min(v.co[i] for o in new for v in o.data.vertices) for i in range(3)]
hi = [max(v.co[i] for o in new for v in o.data.vertices) for i in range(3)]
H = max(hi[i] - lo[i] for i in range(3))   # 機体の大きさ
def is_glow(m):
    b_ = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
    return bool(b_) and b_.inputs['Emission Strength'].default_value > 0 and max(b_.inputs['Emission Color'].default_value[:3]) > 0.05
bolt_src = bmesh.new()
bmesh.ops.create_cone(bolt_src, cap_ends=True, segments=6, radius1=1, radius2=0.8, depth=1)
nb_total = 0
for o in (new if os.environ.get('DETAIL') == '1' else []):
    me = o.data
    glow_idx = {i for i, m in enumerate(me.materials) if is_glow(m)}
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    uvo = bm.loops.layers.uv.active
    amin = (0.035 * H) ** 2
    big = [f for f in bm.faces if f.material_index not in glow_idx and f.calc_area() > amin and len(f.verts) <= 6]
    # 面がほぼ平らなものだけ
    big = [f for f in big if max(abs((v.co - f.calc_center_median()).dot(f.normal)) for v in f.verts) < 0.002 * H]
    if big:
        th = 0.006 * H
        r = bmesh.ops.inset_individual(bm, faces=big, thickness=th, depth=-0.0025 * H, use_even_offset=True)
        bolts = []
        for f in big:
            if not f.is_valid: continue
            c = f.calc_center_median(); n = f.normal.copy()
            if f.calc_area() < amin * 2.5 or rng.random() < 0.35: continue
            for v in f.verts:
                p = v.co + (c - v.co).normalized() * 0.012 * H
                bolts.append((p, n, f.material_index, [tuple(l[uvo].uv) for l in f.loops][0] if uvo else None))
        for p, n, mi, uvc in bolts[:400]:
            rad = 0.0035 * H
            M_ = Matrix.Translation(p + n * rad * 0.3) @ n.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((rad, rad, rad * 0.6, 1))
            tmp = bolt_src.copy(); tmp.transform(M_)
            m2 = bpy.data.meshes.new('b'); tmp.to_mesh(m2); tmp.free()
            n0 = len(bm.faces)
            bm.from_mesh(m2); bpy.data.meshes.remove(m2); bm.faces.ensure_lookup_table()
            for f2 in bm.faces[n0:]:
                f2.material_index = mi
                if uvo:
                    for l in f2.loops: l[uvo].uv = uvc
            nb_total += 1
    bm.normal_update(); bm.to_mesh(me); bm.free()
print('detail: bolts', nb_total)
# UV: 全部品を1枚に
bpy.ops.object.select_all(action='DESELECT')
for o in new:
    # もとの UV（手組みの色の焼き込みが使う）は orig として残し、絵に使う atlas を足す
    uvs = o.data.uv_layers
    while len(uvs) > 1:
        uvs.remove(uvs[1])
    if len(uvs):
        uvs[0].name = 'orig'
    at = uvs.new(name='atlas')
    uvs.active = at
    if len(uvs) > 1:
        uvs['orig'].active_render = True
    o.select_set(True)
bpy.context.view_layer.objects.active = new[0]
if os.environ.get('UV') == 'planar':
    # 07号機 手作り版と同じ: 平らな島＋小さい金具・隠れた面・黒は色見本（hm_uv.py）
    import hm_uv
    hm_uv.planar(new, 1.0 / getattr(mod, 'KPX', 0.02312))
else:
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
tri = sum(len(p.vertices) - 2 for o in new for p in o.data.polygons)
print('objects', len(new), 'tris', tri)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.abspath(WORK), 'geo.blend'))
