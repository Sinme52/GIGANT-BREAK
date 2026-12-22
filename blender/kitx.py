"""kit.py（07号機 手作り版の道具）の上で使う、よく使う形のまとめ。座標は三面図の画素。"""
import math
import bmesh
import bpy
from mathutils import Matrix as M, Vector as V
import kit
from lib import material

PI = math.pi
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)


def RS(cx, w, f, b, z, p=2.4):
    """丸みのある 16 角の輪（超楕円）。0〜2 が前、4〜6 が +X、8〜10 が後ろ、12〜14 が -X。"""
    m, d = (f + b) / 2, (b - f) / 2; out = []
    for i in range(16):
        a = math.radians(-112.5 + 22.5 * i); c, s_ = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / p), c); y = math.copysign(abs(s_) ** (2 / p), s_)
        out.append(V((cx + x * w, m + y * d, z)))
    return out


def quad(R, k, i):
    n = len(R[0]); j = (i + 1) % n
    return (R[k + 1][i], R[k + 1][j], R[k][j], R[k][i])


def outw(R, k, i):
    c = sum(R[k], V()) / len(R[k]); q = quad(R, k, i); o = sum(q, V()) / 4 - c; o.z = 0
    return o


def face(K, R, k, i):
    return K.at(K.basis(quad(R, k, i), outw(R, k, i)))


def plate(K, pts, th, out, mat='yellow', bevel=2.2):
    o = V(out).normalized()
    K.hull([V(p) for p in pts] + [V(p) - o * th for p in pts], mat, bevel)


def piston(K, a, b, r=8, outer='dark', rod='chrome'):
    a, b = V(a), V(b); m = a.lerp(b, .55)
    K.cyl(a, m, r, outer, 12, bevel=1)
    K.cyl(m - (m - a).normalized() * 3, b, r * .55, rod, 10, bevel=.5)
    K.lathe([(-3, r * 1.25), (3, r * 1.25)], m - (m - a).normalized() * 2, b - a, 'steel', 12, .5)


def hose(K, a, b, sag, r=6, mat='rubber', ribs=('steel',)):
    a, b = V(a), V(b); pts = []
    for i in range(6):
        t = i / 5; q = a.lerp(b, t); q.z -= sag * math.sin(PI * t); pts.append(q)
    K.tube(pts, r, mat, 10, 5, ribs=list(ribs), every=4)


def rail(K, pts, r=2.6):
    K.tube([V(p) for p in pts], r, 'steel', 8, 3)


def _clip(poly, x0, x1, y0, y1):
    def cut(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]; ia, ib = inside(a), inside(b)
            if ib:
                if not ia:
                    out.append(inter(a, b))
                out.append(b)
            elif ia:
                out.append(inter(a, b))
        return out
    ix = lambda v: (lambda a, b: (v, a[1] + (b[1] - a[1]) * (v - a[0]) / (b[0] - a[0])))
    iy = lambda v: (lambda a, b: (a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]), v))
    p = cut(poly, lambda q: q[0] >= x0, ix(x0)); p = cut(p, lambda q: q[0] <= x1, ix(x1)) if p else p
    p = cut(p, lambda q: q[1] >= y0, iy(y0)) if p else p; p = cut(p, lambda q: q[1] <= y1, iy(y1)) if p else p
    return p


def stripes(k, w, h, n=6, x=0, y=0, z=0.6, mat='yellow'):
    """面の枠（at の中）に黒と黄の斜め縞の板を貼る。"""
    k.box((x, y, z), (w + 5, h + 5, 2.4), 'black', bevel=.6, seg=1)
    step = w / n
    for i in range(-3, n + 3):
        a0 = -w / 2 + i * step
        band = [(a0, -h / 2), (a0 + step * .5, -h / 2), (a0 + step * .5 + h * .9, h / 2), (a0 + h * .9, h / 2)]
        poly = _clip(band, -w / 2, w / 2, -h / 2, h / 2)
        if len(poly) < 3:
            continue
        k.hull([V((x + a, y + b, z + zz)) for a, b in poly for zz in (1.0, 2.6)], mat, bevel=0)


def boxd(K, c, size, mat='yellow', rot=(0, 0, 0), bevel=3, step=26, r=2.2, sides=('x', '-x', 'y', '-y', 'z'), seam=False, skip=.25):
    """リベットを打った箱（面ごとに縁へボルト）。"""
    c = V(c); sx, sy, sz = (v / 2 for v in size)
    K.box(c, size, mat, rot=rot, bevel=bevel)
    R = (M.Rotation(math.radians(rot[2]), 3, 'Z') @ M.Rotation(math.radians(rot[1]), 3, 'Y') @ M.Rotation(math.radians(rot[0]), 3, 'X'))
    F = {'x': ((1, 0, 0), (0, 1, 0), (0, 0, 1), sx, sy, sz), '-x': ((-1, 0, 0), (0, 1, 0), (0, 0, 1), sx, sy, sz),
         'y': ((0, 1, 0), (1, 0, 0), (0, 0, 1), sy, sx, sz), '-y': ((0, -1, 0), (1, 0, 0), (0, 0, 1), sy, sx, sz),
         'z': ((0, 0, 1), (1, 0, 0), (0, 1, 0), sz, sx, sy), '-z': ((0, 0, -1), (1, 0, 0), (0, 1, 0), sz, sx, sy)}
    for k in sides:
        n, u, v, dn, du, dv = F[k]; n, u, v = R @ V(n), R @ V(u), R @ V(v)
        o = c + n * dn
        q = [o - u * du - v * dv, o + u * du - v * dv, o + u * du + v * dv, o - u * du + v * dv]
        if min(du, dv) > 8:
            K.rivets(q, n, step=step, ins=min(7, du * .3, dv * .3), r=r, skip=skip)
            if seam and du > 30:
                K.seam(q, n, .5, .04, .5, .96)


def onface(K, c, n, up=(0, 0, 1)):
    """点 c で外向き n の面に乗る枠（x 横, y 上, z 外）。"""
    n = V(n).normalized(); y = V(up); y = (y - n * y.dot(n))
    if y.length < 1e-3:
        y = V((0, 1, 0)) - n * n.y
    y.normalize(); x = y.cross(n); c = V(c)
    return K.at(M(((x.x, y.x, n.x, c.x), (x.y, y.y, n.y, c.y), (x.z, y.z, n.z, c.z), (0, 0, 0, 1))))


def finalize(K, MT, KPX, origins, prefix, sharp=50, flat=0):
    """骨ごとの bmesh を、原点を引いて縮め、材質を付けたオブジェクトにする。"""
    for name, b in K.b.items():
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=.05)
        if flat:   # ほぼ平らに並ぶ面を1枚にまとめて軽くする（度）
            bmesh.ops.dissolve_limit(b, angle_limit=math.radians(flat), use_dissolve_boundaries=False, verts=b.verts, edges=b.edges, delimit={'MATERIAL'})
        o = V(origins.get(name, (0, 0, 0)))
        bmesh.ops.transform(b, matrix=M.Scale(KPX, 4) @ M.Translation(-o), verts=b.verts)
        me = bpy.data.meshes.new(name); b.to_mesh(me); b.free()
        mi = [p.material_index for p in me.polygons]
        used = sorted(set(mi)); remap = {old: new for new, old in enumerate(used)}
        for i in used:
            me.materials.append(MT[kit.MATS[i]])
        me.polygons.foreach_set('material_index', [remap[i] for i in mi])
        me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(sharp))
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        w = ob.modifiers.new('w', 'WEIGHTED_NORMAL'); w.weight = 100; w.keep_sharp = True
        bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier='w')
        print('PIECE', name, len(me.polygons))


def mats(prefix, col, glow=None):
    """kit.MATS の役割ごとの材質。glow = {役割: (色, 強さ)}"""
    glow = glow or {}; out = {}
    for n in kit.MATS:
        metal = 0.65 if n in ('dark', 'steel', 'chrome', 'grey', 'tread', 'drill', 'rust') else 0.3
        rough = 0.32 if n == 'chrome' else 0.6
        e = glow.get(n)
        out[n] = material(prefix + n, col[n], metal=metal, rough=rough, emit=e[0] if e else None, strength=e[1] if e else 1)
    return out
