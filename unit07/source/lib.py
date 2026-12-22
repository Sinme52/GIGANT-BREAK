"""GIGANT BREAK のモデルを Blender の Python で組み立てるための道具。

座標はゲームと同じ向き（x: 左右, y: 上, z: 前）で書く。部品(Piece)ごとにオブジェクトを作り、
最後に Blender の向き（Z が上）へ変換する。glTF の書き出しで Y が上に戻るので、
ゲーム側では部品をそのまま関節（Group）に付ければよい。
"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# ゲーム座標 (x, y, z) -> Blender 座標 (x, -z, y)
G2B = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ---------- 材質 ----------
_mats = {}


def material(name, color, metal=0.4, rough=0.5, emit=None, strength=1.0, coat=0.0):
    """Principled BSDF の材質。color は 0xRRGGBB（sRGB）。"""
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*srgb(color), 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*srgb(emit), 1)
        b.inputs['Emission Strength'].default_value = strength
    _mats[name] = m
    return m


def srgb(hexcol):
    r, g, b = ((hexcol >> 16) & 255) / 255, ((hexcol >> 8) & 255) / 255, (hexcol & 255) / 255
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b))


# ---------- 変換 ----------
def xform(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """three.js と同じ XYZ 順のオイラー角で行列を作る（ゲーム座標）。"""
    rx = Matrix.Rotation(rot[0], 4, 'X')
    ry = Matrix.Rotation(rot[1], 4, 'Y')
    rz = Matrix.Rotation(rot[2], 4, 'Z')
    s = Matrix.Diagonal((*scale, 1))
    return Matrix.Translation(Vector(pos)) @ rx @ ry @ rz @ s


def _hard_edges(bm, angle_deg=30):
    a = math.radians(angle_deg)
    out = []
    for e in bm.edges:
        if len(e.link_faces) != 2:
            out.append(e)
            continue
        if e.link_faces[0].normal.angle(e.link_faces[1].normal, 0) > a:
            out.append(e)
    return out


def _bevel(bm, edges, width, segs):
    if width <= 0 or not edges:
        return
    bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type='OFFSET', segments=segs,
                    profile=0.5, affect='EDGES', clamp_overlap=True)


def _panel(bm, min_area, thickness, depth):
    faces = [f for f in bm.faces if f.calc_area() > min_area and max(abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)) > 0.97]
    if faces:
        bmesh.ops.inset_individual(bm, faces=faces, thickness=thickness, depth=-depth, use_even_offset=True)


class Piece:
    """1 つのオブジェクト（ゲームの 1 つの関節に付く部品）。原点は関節の位置。"""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []

    def _slot(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _merge(self, tmp, mat, matrix):
        bmesh.ops.transform(tmp, matrix=matrix, verts=tmp.verts)
        idx = self._slot(mat)
        for f in tmp.faces:
            f.material_index = idx
        me = bpy.data.meshes.new('tmp')
        tmp.to_mesh(me)
        tmp.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)

    # --- 基本形 ---
    def box(self, size, pos=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.06, segs=2, panel=0.0, taper=None, shear=None):
        """面取りした箱。taper=(sx, sz) で上面を縮める。shear=(dx, dz) で上面をずらす。
        panel > 0 で大きな面にパネルの溝を彫る（値は溝の幅）。"""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co.x *= size[0]
            v.co.y *= size[1]
            v.co.z *= size[2]
            if v.co.y > 0:
                if taper:
                    v.co.x *= taper[0]
                    v.co.z *= taper[1]
                if shear:
                    v.co.x += shear[0]
                    v.co.z += shear[1]
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        _bevel(t, list(t.edges), min(bevel, min(size) * 0.3), segs)
        if panel > 0 and not taper and not shear:
            area = min(size[0] * size[1], size[1] * size[2], size[0] * size[2])
            _panel(t, max(area * 0.5, panel * panel * 20), panel, panel * 0.4)
        self._merge(t, mat, xform(pos, rot))
        return self

    def cyl(self, r_top, r_bot, h, pos=(0, 0, 0), rot=(0, 0, 0), mat=None, segs=16, bevel=0.04, cap=True):
        """円柱（既定で y 軸向き）。"""
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=cap, cap_tris=False, segments=segs, radius1=r_bot, radius2=r_top, depth=h)
        bmesh.ops.rotate(t, verts=t.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi / 2, 3, 'X'))
        if bevel > 0 and cap:
            _bevel(t, _hard_edges(t, 40), min(bevel, h * 0.3, min(r_top, r_bot) * 0.3 if min(r_top, r_bot) > 0 else bevel), 2)
        self._merge(t, mat, xform(pos, rot))
        return self

    def sphere(self, r, pos=(0, 0, 0), mat=None, segs=24, rings=12, scale=(1, 1, 1), rot=(0, 0, 0)):
        t = bmesh.new()
        bmesh.ops.create_uvsphere(t, u_segments=segs, v_segments=rings, radius=r)
        self._merge(t, mat, xform(pos, rot, scale))
        return self

    def torus(self, R, r, pos=(0, 0, 0), rot=(0, 0, 0), mat=None, segs=32, rsegs=8, arc=2 * math.pi):
        """y 軸まわりの輪。arc で途中まで。"""
        t = bmesh.new()
        rings = []
        n = segs if arc >= 2 * math.pi - 1e-6 else segs + 1
        for i in range(n):
            a = arc * i / segs
            c = Vector((math.sin(a) * R, 0, math.cos(a) * R))
            out = Vector((math.sin(a), 0, math.cos(a)))
            ring = []
            for j in range(rsegs):
                b = 2 * math.pi * j / rsegs
                p = c + out * (math.cos(b) * r) + Vector((0, math.sin(b) * r, 0))
                ring.append(t.verts.new(p))
            rings.append(ring)
        for i in range(len(rings) - (0 if n == segs else 1)):
            a, b = rings[i], rings[(i + 1) % len(rings)]
            for j in range(rsegs):
                t.faces.new((a[j], a[(j + 1) % rsegs], b[(j + 1) % rsegs], b[j]))
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        self._merge(t, mat, xform(pos, rot))
        return self

    def poly(self, verts, faces, mat=None, pos=(0, 0, 0), rot=(0, 0, 0), bevel=0.0):
        t = bmesh.new()
        vs = [t.verts.new(v) for v in verts]
        for f in faces:
            t.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        _bevel(t, _hard_edges(t, 30), bevel, 1)
        self._merge(t, mat, xform(pos, rot))
        return self

    def prism(self, profile, depth, axis='z', pos=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.05):
        """2D の輪郭 [(a, b), ...]（反時計回り）を押し出した柱。axis は押し出す向き。"""
        n = len(profile)
        verts = []
        for s in (-0.5, 0.5):
            for (a, b) in profile:
                if axis == 'z':
                    verts.append((a, b, s * depth))
                elif axis == 'x':
                    verts.append((s * depth, b, a))
                else:
                    verts.append((a, s * depth, b))
        faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
        for i in range(n):
            j = (i + 1) % n
            faces.append([i, j, n + j, n + i])
        t = bmesh.new()
        vs = [t.verts.new(v) for v in verts]
        for f in faces:
            t.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        _bevel(t, _hard_edges(t, 30), bevel, 2)
        self._merge(t, mat, xform(pos, rot))
        return self

    def loft(self, sections, pos=(0, 0, 0), rot=(0, 0, 0), mat=None, segs=20, power=2.0, cap=True, bevel=0.0):
        """断面をつないだ殻（手足の装甲など）。sections=[(y, rx, rz, cx, cz), ...] を y の順に。
        power=2 で楕円、大きいほど角の丸い四角に近づく。"""
        t = bmesh.new()
        rings = []
        e = 2.0 / power
        for sec in sections:
            y, rx, rz = sec[0], sec[1], sec[2]
            cx = sec[3] if len(sec) > 3 else 0.0
            cz = sec[4] if len(sec) > 4 else 0.0
            ring = []
            for i in range(segs):
                a = 2 * math.pi * i / segs
                c, s_ = math.cos(a), math.sin(a)
                x = cx + rx * math.copysign(abs(c) ** e, c)
                z = cz + rz * math.copysign(abs(s_) ** e, s_)
                ring.append(t.verts.new((x, y, z)))
            rings.append(ring)
        for r0, r1 in zip(rings[:-1], rings[1:]):
            for i in range(segs):
                j = (i + 1) % segs
                t.faces.new((r0[i], r0[j], r1[j], r1[i]))
        if cap:
            t.faces.new(list(reversed(rings[0])))
            t.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        if bevel > 0:
            _bevel(t, _hard_edges(t, 50), bevel, 1)
        self._merge(t, mat, xform(pos, rot))
        return self

    # --- 細部 ---
    def tube(self, pts, r, mat=None, segs=8):
        """点列をつなぐ配管。"""
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = Vector(a), Vector(b)
            d = b - a
            L = d.length
            if L < 1e-5:
                continue
            q = Vector((0, 1, 0)).rotation_difference(d.normalized()).to_matrix().to_4x4()
            t = bmesh.new()
            bmesh.ops.create_cone(t, cap_ends=False, segments=segs, radius1=r, radius2=r, depth=L)
            bmesh.ops.rotate(t, verts=t.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi / 2, 3, 'X'))
            self._merge(t, mat, Matrix.Translation((a + b) / 2) @ q)
        for p in pts[1:-1]:
            self.sphere(r, p, mat, segs=segs, rings=max(4, segs // 2))
        return self

    def bolts(self, points, normal, r=0.08, mat=None):
        n = Vector(normal).normalized()
        q = Vector((0, 1, 0)).rotation_difference(n).to_matrix().to_4x4()
        for p in points:
            t = bmesh.new()
            bmesh.ops.create_cone(t, cap_ends=True, segments=6, radius1=r, radius2=r * 0.8, depth=r * 0.8)
            bmesh.ops.rotate(t, verts=t.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi / 2, 3, 'X'))
            self._merge(t, mat, Matrix.Translation(Vector(p) + n * r * 0.3) @ q)
        return self

    def vents(self, center, size, n, axis='x', normal=(0, 0, 1), mat=None, frame=None):
        """平行な溝（放熱口）。size=(幅, 高さ) を n 本の羽根で埋める。"""
        cx, cy, cz = center
        w, h = size
        nrm = Vector(normal).normalized()
        if frame:
            fs = (w + 0.12, h + 0.12, 0.08) if abs(nrm.z) > 0.5 else ((0.08, h + 0.12, w + 0.12) if abs(nrm.x) > 0.5 else (w + 0.12, 0.08, h + 0.12))
            self.box(fs, (cx - nrm.x * 0.02, cy - nrm.y * 0.02, cz - nrm.z * 0.02), mat=frame, bevel=0.02, segs=1)
        for i in range(n):
            k = (i + 0.5) / n - 0.5
            if abs(nrm.z) > 0.5:
                p = (cx, cy + k * h, cz) if axis == 'x' else (cx + k * w, cy, cz)
                s = (w, h / n * 0.45, 0.1) if axis == 'x' else (w / n * 0.45, h, 0.1)
            elif abs(nrm.x) > 0.5:
                p = (cx, cy + k * h, cz) if axis == 'z' else (cx, cy, cz + k * w)
                s = (0.1, h / n * 0.45, w) if axis == 'z' else (0.1, h, w / n * 0.45)
            else:
                p = (cx, cy, cz + k * h) if axis == 'x' else (cx + k * w, cy, cz)
                s = (w, 0.1, h / n * 0.45) if axis == 'x' else (w / n * 0.45, 0.1, h)
            self.box(s, p, mat=mat, bevel=0.015, segs=1)
        return self

    def mirror_x(self):
        """x を反転した複製を同じ部品に足す（左右対称の形）。"""
        t = self.bm.copy()
        bmesh.ops.scale(t, vec=(-1, 1, 1), verts=t.verts)
        bmesh.ops.reverse_faces(t, faces=t.faces)
        me = bpy.data.meshes.new('tmp')
        t.to_mesh(me)
        t.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        return self

    def finish(self, sharp_deg=35, scale=None):
        if scale:  # 部品全体の伸び縮み（ゲームの座標で x, y, z）。原点（関節）を中心に
            bmesh.ops.transform(self.bm, matrix=Matrix.Diagonal((*scale, 1.0)), verts=self.bm.verts)
        bmesh.ops.transform(self.bm, matrix=G2B, verts=self.bm.verts)
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def mirrored(piece_fn, name_l, name_r):
    """左右の部品を作る。piece_fn(s) は s=+1（左）/-1（右）で形を返す。"""
    return piece_fn(1, name_l), piece_fn(-1, name_r)


# ---------- 焼き込みと書き出し ----------
def _unwrap(obs):
    for o in obs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name='UVMap')
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')


def _cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.render.bake.margin = 6
    sc.world = sc.world or bpy.data.worlds.new('W')
    return sc


def _wear_graph(m, ao_dist, wear, edge_r, noise_scale):
    """塗装の角の剥げ、隙間の汚れ、まだらを足した色を Emission で出す節点を組む。"""
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    base = tuple(b.inputs['Base Color'].default_value)
    out = N['Material Output']
    rgb = N.new('ShaderNodeRGB')
    rgb.outputs[0].default_value = base
    # 角の検出: 丸めた法線（Bevel）と本来の法線のずれ
    geo = N.new('ShaderNodeNewGeometry')
    bev = N.new('ShaderNodeBevel')
    bev.samples = 8
    bev.inputs['Radius'].default_value = edge_r
    dot = N.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    L.new(bev.outputs['Normal'], dot.inputs[0])
    L.new(geo.outputs['Normal'], dot.inputs[1])
    edge = N.new('ShaderNodeMapRange')
    edge.inputs['From Min'].default_value = 0.995
    edge.inputs['From Max'].default_value = 0.93
    L.new(dot.outputs['Value'], edge.inputs['Value'])
    tc = N.new('ShaderNodeTexCoord')
    noise = N.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = noise_scale
    noise.inputs['Detail'].default_value = 8.0
    L.new(tc.outputs['Object'], noise.inputs['Vector'])
    chip = N.new('ShaderNodeMath')
    chip.operation = 'MULTIPLY'
    L.new(edge.outputs['Result'], chip.inputs[0])
    nr = N.new('ShaderNodeValToRGB')
    nr.color_ramp.elements[0].position = 0.45
    nr.color_ramp.elements[1].position = 0.55
    L.new(noise.outputs['Fac'], nr.inputs[0])
    L.new(nr.outputs[0], chip.inputs[1])
    chipk = N.new('ShaderNodeMath')
    chipk.operation = 'MULTIPLY'
    chipk.inputs[1].default_value = wear
    L.new(chip.outputs[0], chipk.inputs[0])
    metal = N.new('ShaderNodeRGB')
    metal.outputs[0].default_value = (0.42, 0.42, 0.44, 1)
    mix1 = N.new('ShaderNodeMix')
    mix1.data_type = 'RGBA'
    L.new(chipk.outputs[0], mix1.inputs['Factor'])
    L.new(rgb.outputs[0], mix1.inputs['A'])
    L.new(metal.outputs[0], mix1.inputs['B'])
    ao = N.new('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value = ao_dist
    ao.samples = 16
    aor = N.new('ShaderNodeMapRange')
    aor.inputs['To Min'].default_value = 0.55
    L.new(ao.outputs['AO'], aor.inputs['Value'])
    grime = N.new('ShaderNodeTexNoise')
    grime.inputs['Scale'].default_value = noise_scale * 0.3
    grime.inputs['Detail'].default_value = 4.0
    L.new(tc.outputs['Object'], grime.inputs['Vector'])
    gr = N.new('ShaderNodeMapRange')
    gr.inputs['To Min'].default_value = 0.88
    L.new(grime.outputs['Fac'], gr.inputs['Value'])
    m1 = N.new('ShaderNodeMath')
    m1.operation = 'MULTIPLY'
    L.new(aor.outputs[0], m1.inputs[0])
    L.new(gr.outputs[0], m1.inputs[1])
    mix2 = N.new('ShaderNodeMix')
    mix2.data_type = 'RGBA'
    mix2.blend_type = 'MULTIPLY'
    mix2.inputs['Factor'].default_value = 1.0
    L.new(mix1.outputs['Result'], mix2.inputs['A'])
    L.new(m1.outputs[0], mix2.inputs['B'])
    em = N.new('ShaderNodeEmission')
    L.new(mix2.outputs['Result'], em.inputs['Color'])
    L.new(em.outputs[0], out.inputs['Surface'])
    return b, out


def bake_surface(color_path, ao_path, size=2048, ao_dist=3.0, wear=0.8, samples=24, edge_r=0.05, noise_scale=6.0):
    """全オブジェクトの UV を 1 枚にまとめ、色（剥げ・汚れ入り）と環境遮蔽（AO）を焼き込む。
    色は Base Color のテクスチャとして glTF に入る。発光する材質は単色のまま。"""
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    _unwrap(obs)
    sc = _cycles(samples)
    # 部品は関節の位置が原点なので重なっている。焼くあいだは離して並べ、ほかの部品の影が入らないようにする
    home = {o: o.location.copy() for o in obs}
    x = 0.0
    for o in obs:
        w = max(o.dimensions) + ao_dist * 2 + 1.0
        o.location = home[o] + Vector((x + w / 2, 0, 0))
        x += w
    bpy.context.view_layer.update()
    mats = sorted({m for o in obs for m in o.data.materials}, key=lambda m: m.name)
    plain = [m for m in mats if m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value > 0]
    worn = [m for m in mats if m not in plain]

    # 色
    col = bpy.data.images.new('albedo', size, size, alpha=False)
    nodes = {}
    for m in mats:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = col
        m.node_tree.nodes.active = n
        nodes[m] = n
    saved = {}
    for m in worn:
        saved[m] = _wear_graph(m, ao_dist, wear, edge_r, noise_scale)
    for m in plain:
        b = m.node_tree.nodes['Principled BSDF']
        em = m.node_tree.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = b.inputs['Base Color'].default_value
        m.node_tree.links.new(em.outputs[0], m.node_tree.nodes['Material Output'].inputs['Surface'])
        saved[m] = (b, m.node_tree.nodes['Material Output'])
    bpy.ops.object.bake(type='EMIT', margin=6, use_clear=True)
    col.filepath_raw = color_path
    col.file_format = 'JPEG'
    bpy.context.scene.render.image_settings.quality = 90
    col.save()
    for m in mats:
        b, out = saved[m]
        m.node_tree.links.new(b.outputs[0], out.inputs['Surface'])
        if m in worn:
            m.node_tree.links.new(nodes[m].outputs['Color'], b.inputs['Base Color'])

    # AO
    ao = bpy.data.images.new('AO', size // 2, size // 2, alpha=False)
    for m in mats:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = ao
        m.node_tree.nodes.active = n
    sc.world.light_settings.distance = ao_dist
    bpy.ops.object.bake(type='AO', margin=6, use_clear=True)
    ao.filepath_raw = ao_path
    ao.file_format = 'PNG'
    ao.save()
    for m in mats:
        for n in list(m.node_tree.nodes):
            if n.type == 'TEX_IMAGE' and n.image == ao:
                m.node_tree.nodes.remove(n)
    for o in obs:
        o.location = home[o]
    bpy.context.view_layer.update()
    # 色の画像は書き出し時に glb へ入れる
    col.filepath_raw = color_path
    col.reload()


def export(path):
    bpy.ops.export_scene.gltf(
        filepath=path, export_format='GLB', use_selection=False, export_apply=True, export_yup=True,
        export_texcoords=True, export_normals=True, export_materials='EXPORT', export_cameras=False, export_lights=False,
        export_image_format='JPEG', export_jpeg_quality=88,
    )


def preview(path, pieces_layout, cam_pos, target, size=(1280, 720), samples=24, world_color=(0.55, 0.6, 0.7), sun_dir=(0.5, -0.6, 0.7)):
    """確認用の画像。pieces_layout は {オブジェクト名: 行列（ゲーム座標）} で、組み立てた姿を一時的に作る。"""
    sc = bpy.context.scene
    tmp = []
    for name, mats in pieces_layout:
        src = bpy.data.objects[name]
        for m in mats:
            c = src.copy()
            c.matrix_world = G2B @ m @ G2B.inverted()
            sc.collection.objects.link(c)
            tmp.append(c)
    for o in sc.objects:
        if o.type == 'MESH' and o not in tmp:
            o.hide_render = True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cp = G2B @ Vector((*cam_pos, 1))
    tp = G2B @ Vector((*target, 1))
    cam.location = cp.xyz
    cam.rotation_euler = (tp.xyz - cp.xyz).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 40
    sc.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 4
    sun.rotation_euler = Vector(sun_dir).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(sun)
    sc.world = sc.world or bpy.data.worlds.new('W')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (*world_color, 1)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
    ground = bpy.data.objects.new('ground', bpy.data.meshes.new('g'))
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=200)
    bm.to_mesh(ground.data)
    bm.free()
    gm = bpy.data.materials.new('gm')
    gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*srgb(0xc9a370), 1)
    gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1
    ground.data.materials.append(gm)
    sc.collection.objects.link(ground)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'JPEG'
    bpy.ops.render.render(write_still=True)
    for o in tmp + [cam, sun, ground]:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in sc.objects:
        o.hide_render = False
