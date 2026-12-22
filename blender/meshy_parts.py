"""Meshy で作った一体の機体を、ゲームの部品（関節ごとの部品）に切り分けて models/<name>.glb を作り直す。

使い方: blender -b -P blender/meshy_parts.py -- <name> <meshy.glb> <手組みの glb> [三角形の数=60000] [光る部分の画像] [Z軸まわりの回転（度）]
手組みの glb は build.py が書いた models/<name>.glb の写し（このスクリプトは models/<name>.glb を上書きする）。

やり方:
1. 手組みの glb を layout() で組み立て、部品ごとの「型」にする。
2. Meshy の機体を型と同じ大きさ・位置に合わせ、三角形を減らす。
3. Meshy の三角形をそれぞれ一番近い型の部品に割り当て、その部品の関節を原点にした形にする。
   左右で同じ部品を使うもの（太ももなど）は、位置ごとに別の形として書き出す（2つ目からは名前が <部品>~<番号>）。
   Meshy の機体は左右で形が違う（右手に銃など）ので、片側の写しで済ませると、もう片側が欠ける。
   どの形がどの位置のものかは、各形の extras の gpos（ゲームの座標での関節の位置）に入れてあり、
   src/models.js の pickVariants() が、組み上げた機体の関節の位置から選ぶ。
4. KEEP の部品（光る核・光の剣など、ゲームが光り方を変える部品）と、Meshy に無い部品は手組みのまま残す。
   そこに割り当たった Meshy の三角形は捨てる。
5. 材質は Meshy のものを1つ共有し、名前を <name>_mx にする（src/models.js がこの名前で見分ける）。
"""
import bpy, bmesh, sys, os, importlib, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
NAME, SRC = argv[0], os.path.abspath(argv[1])
PROXY = os.path.abspath(argv[2])
TRIS = int(argv[3]) if len(argv) > 3 else 60000
EMIS = os.path.abspath(argv[4]) if len(argv) > 4 and argv[4] != '-' else None
ROTZ = float(argv[5]) if len(argv) > 5 else 0.0
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'blender'))
import lib
mod = importlib.import_module(NAME)

# 手組みのまま残す部品（Meshy の三角形は割り当てない）
KEEP = {
    'borg': {'borg_core'},
    'vesper': {'ves_core', 'ves_blade', 'ves_hilt'},
    # 輪は Meshy だと板のようにつながるので手組みの輪を使う
    'maestro': {'mae_core', 'mae_turret', 'mae_pod', 'drone', 'mae_ring1', 'mae_ring2', 'mae_ring3'},
    'player': set(),
}[NAME]
# Meshy に無いので型にも使わない部品
NOT_IN_MESHY = {'mae_pod', 'drone'}

lib.reset()
bpy.ops.import_scene.gltf(filepath=PROXY)
proc = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
for o in proc.values():
    o.parent = None
bpy.context.view_layer.update()

# ---- 型を組み立てる ----
dg = bpy.context.evaluated_depsgraph_get()
proxies = []   # (piece name, instance index, world matrix, BVH)
lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
first_matrix = {}
inst_matrix = {}   # (piece, instance) -> world matrix
gpos = {}          # piece -> [ゲームの座標での関節の位置, ...]
for pname, mats in mod.layout():
    src = proc.get(pname)
    if not src:
        print('missing proxy', pname)
        continue
    for i, m in enumerate(mats):
        W = lib.G2B @ m @ lib.G2B.inverted()
        if i == 0:
            first_matrix[pname] = W
        inst_matrix[(pname, i)] = W
        t = m.to_translation()
        gpos.setdefault(pname, []).append([round(t.x, 4), round(t.y, 4), round(t.z, 4)])
        if pname in NOT_IN_MESHY:
            continue
        bm = bmesh.new()
        bm.from_mesh(src.data)
        bm.transform(W)
        bvh = BVHTree.FromBMesh(bm)
        for v in bm.verts:
            lo = Vector(map(min, lo, v.co)); hi = Vector(map(max, hi, v.co))
        bm.free()
        proxies.append((pname, i, W, bvh))
print('proxy bounds', lo, hi)

# ---- Meshy の機体を読み、型に合わせる ----
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=SRC)
new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
for o in new:
    o.select_set(True)
bpy.context.view_layer.objects.active = new[0]
if len(new) > 1:
    bpy.ops.object.join()
mx = bpy.context.view_layer.objects.active
mx.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = mx.data
if ROTZ:
    # Meshy が横向きに作ったときは、前（-Y）を向くように回す
    me.transform(Matrix.Rotation(math.radians(ROTZ), 4, 'Z'))
vs = [v.co for v in me.vertices]
mlo = Vector(map(min, *vs)) if False else Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
mhi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
print('meshy bounds', mlo, mhi)
# 高さを合わせ、足元（下端）と水平の中心をそろえる
s = (hi.z - lo.z) / (mhi.z - mlo.z)
off = Vector(((lo.x + hi.x) / 2 - s * (mlo.x + mhi.x) / 2, (lo.y + hi.y) / 2 - s * (mlo.y + mhi.y) / 2, lo.z - s * mlo.z))
FIT = Matrix.Translation(off) @ Matrix.Scale(s, 4)
me.transform(FIT)
me.update()

# 三角形を減らす
tri0 = sum(len(p.vertices) - 2 for p in me.polygons)
if tri0 > TRIS:
    d = mx.modifiers.new('d', 'DECIMATE')
    d.ratio = TRIS / tri0
    d.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='d')
print('tris', tri0, '->', len(me.polygons))

# ---- 三角形を一番近い型の部品へ ----
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
owner = {}
for f in bm.faces:
    c = f.calc_center_median()
    best, bd = None, 1e9
    for (pname, i, W, bvh) in proxies:
        hit = bvh.find_nearest(c, bd)
        if hit[0] is not None and hit[3] < bd:
            bd, best = hit[3], (pname, i)
    owner[f.index] = best

# ---- 割り当てをならす ----
# 一番近い部品だけで決めると、境目がぎざぎざになり、よその部品に小さな切れ端が混ざる。
# 1) 周りの三角形と一つも同じでない三角形は、周りで一番多い部品に変える。
# 2) 部品ごとにつながった塊に分け、一番大きい塊の3割に満たない塊は、接している部品のうち一番多いものへ移す。
from collections import Counter
nbrs = {}
for f in bm.faces:
    ns = set()
    for e in f.edges:
        for g in e.link_faces:
            if g is not f:
                ns.add(g.index)
    nbrs[f.index] = ns
for _ in range(3):
    changed = 0
    for fi, ns in nbrs.items():
        if not ns:
            continue
        cnt = Counter(owner[g] for g in ns)
        if cnt[owner[fi]] == 0:
            owner[fi] = cnt.most_common(1)[0][0]
            changed += 1
    if not changed:
        break
moved = 0
for _ in range(2):
    seen = set()
    comps = {}
    for fi in nbrs:
        if fi in seen:
            continue
        lab = owner[fi]
        stack, comp = [fi], []
        seen.add(fi)
        while stack:
            x = stack.pop()
            comp.append(x)
            for g in nbrs[x]:
                if g not in seen and owner[g] == lab:
                    seen.add(g)
                    stack.append(g)
        comps.setdefault(lab, []).append(comp)
    for lab, cs in comps.items():
        big = max(len(c) for c in cs)
        for c in cs:
            if len(c) >= big * 0.3:
                continue
            cset = set(c)
            cnt = Counter(owner[g] for x in c for g in nbrs[x] if g not in cset)
            if cnt:
                new = cnt.most_common(1)[0][0]
                for x in c:
                    owner[x] = new
                moved += len(c)
print('smoothed, moved', moved)

# ---- 部品ごとに切り出す ----
mat = me.materials[0]
mat.name = NAME + '_mx'
if EMIS:
    # 塗られた光の色（シアン・マゼンタ・橙）を発光させる（emis.py で色から作った画像）
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(EMIS)
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 1.0
for img in bpy.data.images:
    if img.users and img.size[0] > 2048:
        img.scale(2048, 2048)
out_objs = []
pieces = sorted({p for p, _ in owner.values() if p})
for pname in sorted(set(first_matrix)):
    if pname in KEEP or pname in NOT_IN_MESHY or pname not in pieces:
        if pname in proc:
            out_objs.append(proc[pname])   # 手組みのまま（もとの原点は関節）
        continue
    n_inst = len(gpos[pname])
    if not any(owner[f.index] == (pname, 0) for f in bm.faces):
        out_objs.append(proc[pname])
        continue
    for inst in range(n_inst):
        sel = [f for f in bm.faces if owner[f.index] == (pname, inst)]
        if not sel:
            continue
        oname = pname if inst == 0 else '%s~%d' % (pname, inst)
        nb = bmesh.new()
        uvl = bm.loops.layers.uv.active
        nuv = nb.loops.layers.uv.new('UVMap')
        vmap = {}
        for f in sel:
            vv = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = nb.verts.new(v.co)
                vv.append(vmap[v.index])
            try:
                nf = nb.faces.new(vv)
            except ValueError:
                continue
            for l0, l1 in zip(f.loops, nf.loops):
                l1[nuv].uv = l0[uvl].uv
            nf.smooth = True
        W = inst_matrix[(pname, inst)]
        nb.transform(W.inverted())
        if W.determinant() < 0:
            bmesh.ops.reverse_faces(nb, faces=nb.faces[:])
        m2 = bpy.data.meshes.new(oname + '_mesh')
        nb.to_mesh(m2)
        nb.free()
        m2.materials.append(mat)
        old = proc.get(oname)
        if old:
            old.name = oname + '_old'
        o = bpy.data.objects.new(oname, m2)
        bpy.context.scene.collection.objects.link(o)
        if n_inst > 1:
            o['gpos'] = gpos[pname][inst]
        out_objs.append(o)
        print('piece', oname, len(sel))

# ---- 書き出し ----
bpy.ops.object.select_all(action='DESELECT')
for o in out_objs:
    o.matrix_world = Matrix.Identity(4)
    o.select_set(True)
dst = os.path.join(ROOT, 'models', NAME + '.glb')
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True, export_yup=True,
                          export_image_format='JPEG', export_jpeg_quality=85, export_animations=False,
                          export_extras=True)
print('WROTE', dst, os.path.getsize(dst))
