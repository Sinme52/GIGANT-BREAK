"""ドレッジ（採掘機）。三面図 /mnt/project-files/concept-art/bosses/dredge-*-draft.png の画素を写して組む。
1 画素 = K（約 0.023）単位。正面図の x = (px - 625) * K、y = (1066 - py) * K、側面図の z = (330 - px) * K。
黄色い重機の装甲、右腕（-x）にドリル、左腕（+x）に三本爪、脚はキャタピラ、背中に吸気タービン 2 基と排気筒 2 本、
胸の檻の奥にシアンの炉心、頭は運転席。部品の原点は src/bosses/dredge.js の関節に合わせてある。
座標はゲームと同じ（x 左, y 上, z 前）。形は世界座標で書き、関節の逆行列で部品の原点へ移す。"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector
from lib import Piece, material, xform
from borg import _clip

PI = math.pi
AO_DIST = 2.5
EDGE_R = 0.1
NOISE = 1.6
WEAR = 1.0

TRACK = (5.0, 0.0, -0.8)        # キャタピラ（x は左右の符号を掛ける）。原点は接地面の中心
WAIST = (0.0, 7.2, 0.0)         # 腰（上半身はここで旋回する）
CAB = (0.0, 16.8, 4.6)          # 運転席（世界座標）
CORE = (0.0, 13.8, 3.4)         # 炉心
GRILLE = (0.0, 15.6, 4.5)       # 胸の檻の蝶番（上辺）
TURB = (4.95, 21.2, -2.2)       # 吸気タービン
SHOULDER = (7.4, 16.2, 1.0)
ELBOW = (10.8, 12.2, 1.6)
DRILL_DY = -2.2                 # 肘からドリルの回転軸の付け根
WRIST_DY = -3.9                 # 肘から爪の手首
FORE_ROT = (-0.2, 0.0, 0.12)    # 前腕の構え（x: 先を前へ、z: 外へ。z は左右の符号を掛ける）
FINGERS = [(-1.35, 0.0), (0.7, 1.2), (0.7, -1.2)]   # 手首から指の付け根（x, z）。左腕の向き
FINGER_OPEN = -0.5

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


# ---------- 世界座標で書くための枠 ----------
class F:
    """Piece の形を、世界座標で書いて部品の原点へ移す。M は世界→部品の行列。"""

    def __init__(self, p, M):
        self.p, self.M = p, M

    def _t(self, pos, rot):
        X = self.M @ xform(pos, rot)
        e = X.to_3x3().to_euler('ZYX')   # three.js の XYZ 順（Rx Ry Rz）
        return tuple(X.to_translation()), (e.x, e.y, e.z)

    def __getattr__(self, name):
        f = getattr(self.p, name)

        def g(*a, pos=(0, 0, 0), rot=(0, 0, 0), **k):
            p2, r2 = self._t(pos, rot)
            return f(*a, pos=p2, rot=r2, **k)
        return g

    def tube(self, pts, r, mat=None, segs=8):
        return self.p.tube([tuple(self.M @ Vector(q)) for q in pts], r, mat, segs)

    def bolts(self, points, normal, r=0.08, mat=None):
        n = self.M.to_3x3() @ Vector(normal)
        return self.p.bolts([tuple(self.M @ Vector(q)) for q in points], tuple(n), r, mat)

    def vents(self, center, size, n, axis='x', normal=(0, 0, 1), mat=None, frame=None):
        # 向きの決まった細かい形なので、部品の回転を含まない移動だけに使う
        c = self.M @ Vector(center)
        return self.p.vents(tuple(c), size, n, axis, normal, mat, frame)

    def merge(self, t, mat, X):
        self.p._merge(t, mat, self.M @ X)


def inv(pos, rot=(0, 0, 0)):
    return xform(pos, rot).inverted()


# ---------- 細部の部品 ----------
def stripes(f, x0, x1, y0, y1, z, n, yellow, black, face=1, rot=(0, 0, 0), origin=None):
    """z 向きの面に黄黒の斜め縞の板を貼る（face=-1 で後ろ向きの面）。"""
    o = origin or (0, 0, 0)
    f.box((x1 - x0 + 0.14, y1 - y0 + 0.14, 0.1), pos=((x0 + x1) / 2 + o[0], (y0 + y1) / 2 + o[1], z + o[2]), rot=rot, mat=black, bevel=0.02, segs=1)
    w, h = x1 - x0, y1 - y0
    step = w / n
    for i in range(-3, n + 3):
        a0 = x0 + i * step
        band = [(a0, y0), (a0 + step * 0.5, y0), (a0 + step * 0.5 + h * 0.9, y1), (a0 + h * 0.9, y1)]
        poly = _clip(band, x0, x1, y0, y1)
        if len(poly) < 3:
            continue
        prof = [(a + o[0], b + o[1]) for a, b in poly]
        f.prism(prof, 0.05, axis='z', pos=(0, 0, z + o[2] + face * 0.06), rot=rot, mat=yellow, bevel=0.0)


def text(f, s, size, pos, rot, mat, depth=0.06):
    cu = bpy.data.curves.new('txt', 'FONT')
    cu.body = s
    cu.size = size
    cu.extrude = depth
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    try:
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception:
        pass
    ob = bpy.data.objects.new('txt', cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    t = bmesh.new()
    t.from_mesh(me)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    f.merge(t, mat, xform(pos, rot))


def rail(f, pts, mat):
    """手すり（細い管と支柱）。"""
    f.tube(pts, 0.07, mat, segs=6)


def hose(f, a, b, sag, mat, r=0.16, n=6):
    a, b = Vector(a), Vector(b)
    pts = []
    for i in range(n + 1):
        t = i / n
        q = a.lerp(b, t)
        q.y -= sag * math.sin(PI * t)
        pts.append(tuple(q))
    f.tube(pts, r, mat, segs=8)


def piston(f, a, b, outer, rod, r=0.22):
    a, b = Vector(a), Vector(b)
    m = a.lerp(b, 0.55)
    f.tube([tuple(a), tuple(m)], r, outer, segs=10)
    f.tube([tuple(m), tuple(b)], r * 0.55, rod, segs=8)


def wheel(f, z, y, r, w, x, mats, spokes=0, teeth=0):
    """x 向きの車輪。mats=(縁, 面, 軸)。"""
    rim, face, hub = mats
    rot = (0, 0, PI / 2)
    f.cyl(r, r, w, pos=(x, y, z), rot=rot, mat=rim, segs=28, bevel=0.08)
    for s in (-1, 1):
        f.cyl(r * 0.72, r * 0.72, 0.12, pos=(x + s * w / 2, y, z), rot=rot, mat=face, segs=24, bevel=0.03)
        f.cyl(r * 0.28, r * 0.32, 0.3, pos=(x + s * (w / 2 + 0.12), y, z), rot=rot, mat=hub, segs=12, bevel=0.03)
        for i in range(spokes):
            a = 2 * PI * i / spokes
            f.bolts([(x + s * (w / 2 + 0.06), y + math.sin(a) * r * 0.5, z + math.cos(a) * r * 0.5)], (s, 0, 0), r=0.08, mat=hub)
    for i in range(teeth):
        a = 2 * PI * (i + 0.5) / teeth
        f.box((w * 0.5, 0.36, 0.3), pos=(x, y + math.sin(a) * (r + 0.1), z + math.cos(a) * (r + 0.1)), rot=(-a, 0, 0), mat=rim, bevel=0.04, segs=1)


def hull2d(pts):
    pts = sorted(set(pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def resample(poly, step):
    segs = []
    n = len(poly)
    for i in range(n):
        a, b = Vector(poly[i]), Vector(poly[(i + 1) % n])
        segs.append((a, b, (b - a).length))
    L = sum(s[2] for s in segs)
    m = max(8, int(L / step))
    out = []
    for k in range(m):
        d = L * k / m
        for a, b, l in segs:
            if d <= l:
                t = (b - a).normalized()
                out.append((a.lerp(b, d / l if l else 0), t))
                break
            d -= l
    return out


# ---------- 部品 ----------
def build_track(M):
    yellow, steel, dark, black, tread, chrome = M['yellow'], M['steel'], M['dark'], M['black'], M['tread'], M['chrome']
    p = Piece('dr_track')
    f = F(p, Matrix.Identity(4))   # 原点＝キャタピラの接地面の中心。z は前
    W = 4.2
    idler = (3.9, 1.55, 1.25)
    sprocket = (-2.5, 5.2, 1.75)
    rear = (-4.1, 1.45, 1.1)
    roads = [(z, 0.85, 0.62) for z in (2.3, 1.0, -0.3, -1.6, -2.8)]
    circles = [idler, sprocket, rear] + roads
    # 履帯（車輪を包む凸の輪郭を、板と爪でなぞる）
    samples = []
    for (z, y, r) in circles:
        for i in range(72):
            a = 2 * PI * i / 72
            samples.append((round(z + math.cos(a) * (r + 0.22), 4), round(y + math.sin(a) * (r + 0.22), 4)))
    path = hull2d(samples)
    cz = sum(c[0] for c in circles) / len(circles)
    cy = sum(c[1] for c in circles) / len(circles)
    for q, t in resample(path, 0.6):
        th = math.atan2(-t.y, t.x)
        out = Vector((q.x - cz, q.y - cy))
        nrm = Vector((-t.y, t.x))
        if nrm.dot(out) < 0:
            nrm = -nrm
        pos = (0, q.y, q.x)
        f.box((W, 0.3, 0.5), pos=pos, rot=(th, 0, 0), mat=tread, bevel=0.05, segs=1)
        g = (0, q.y + nrm.y * 0.2, q.x + nrm.x * 0.2)
        f.box((W * 0.92, 0.16, 0.16), pos=g, rot=(th, 0, 0), mat=tread, bevel=0.03, segs=1)
        # 内側の案内の突起
        gi = (0, q.y - nrm.y * 0.22, q.x - nrm.x * 0.22)
        f.box((0.5, 0.2, 0.3), pos=gi, rot=(th, 0, 0), mat=dark, bevel=0.03, segs=1)
    # 車輪
    wheel(f, *idler[:2], idler[2], 3.0, 0, (steel, dark, chrome), spokes=6)
    wheel(f, *sprocket[:2], sprocket[2], 3.0, 0, (dark, yellow, steel), spokes=8, teeth=14)
    wheel(f, *rear[:2], rear[2], 3.0, 0, (steel, dark, chrome), spokes=6)
    for (z, y, r) in roads:
        wheel(f, z, y, r, 2.6, 0, (steel, dark, chrome))
    # 側板（車輪の間の枠）と、下の転輪の台
    prof = [(idler[0], idler[1]), (sprocket[0] + 0.4, sprocket[1] - 0.3), (rear[0] + 0.3, rear[1] + 0.2), (rear[0] + 0.6, 0.9), (idler[0] - 0.6, 0.9)]
    for s in (-1, 1):
        f.prism(prof, 0.18, axis='x', pos=(s * 1.25, 0, 0), mat=dark, bevel=0.04)
        f.box((0.3, 0.8, 4.2), pos=(s * 1.45, 1.45, 0.0), mat=steel, bevel=0.05, segs=1, panel=0.04)
        f.bolts([(s * 1.62, 1.45, z) for z in (-1.6, -0.6, 0.4, 1.4)], (s, 0, 0), r=0.1, mat=chrome)
        # 斜めの補強
        f.tube([(s * 1.4, 1.9, 1.8), (s * 1.4, 4.4, -1.6)], 0.2, dark)
        f.tube([(s * 1.4, 1.9, -3.4), (s * 1.4, 4.6, -2.2)], 0.2, dark)
    # 履帯の上の泥除けと、腰へつながる台
    f.box((W + 0.3, 0.25, 3.4), pos=(0, 4.2, 1.6), rot=(0.62, 0, 0), mat=yellow, bevel=0.06, segs=1, panel=0.04)
    f.box((2.4, 1.4, 2.2), pos=(0, 4.6, -0.5), mat=dark, bevel=0.12, segs=2)
    f.box((W + 0.4, 0.3, 0.3), pos=(0, 3.15, 3.0), rot=(0.62, 0, 0), mat=black, bevel=0.04, segs=1)
    p.finish()


def build_pelvis(M):
    yellow, steel, dark, black, chrome = M['yellow'], M['steel'], M['dark'], M['black'], M['chrome']
    p = Piece('dr_pelvis')
    f = F(p, Matrix.Identity(4))   # 原点＝地面の中心（ルートに付く）
    f.box((4.4, 2.4, 4.2), pos=(0, 5.9, 0.0), mat=dark, bevel=0.2, segs=2, panel=0.05)
    f.box((3.2, 1.6, 0.4), pos=(0, 6.0, 2.2), mat=yellow, bevel=0.08, segs=2, panel=0.04)
    stripes(f, -1.3, 1.3, 5.4, 6.0, 2.42, 5, yellow, black)
    # 左右のキャタピラへの車軸
    f.cyl(0.85, 0.85, 6.8, pos=(0, 4.6, -1.3), rot=(0, 0, PI / 2), mat=steel, segs=20)
    for s in (-1, 1):
        f.cyl(1.2, 1.2, 0.5, pos=(s * 2.4, 4.6, -1.3), rot=(0, 0, PI / 2), mat=dark, segs=20)
        f.bolts([(s * 2.68, 4.6 + math.sin(a) * 0.85, -1.3 + math.cos(a) * 0.85) for a in [i * PI / 4 for i in range(8)]], (s, 0, 0), r=0.09, mat=chrome)
        # 履帯の上の黄色い箱（正面図 x 373〜465 / y 648〜690）
        f.box((2.0, 1.0, 1.8), pos=(s * 4.75, 8.1, 1.4), mat=yellow, bevel=0.1, segs=2, panel=0.04)
        f.box((1.2, 0.5, 1.0), pos=(s * 4.75, 8.8, 1.4), mat=dark, bevel=0.06, segs=1)
        f.tube([(s * 4.75, 7.6, 1.4), (s * 4.9, 5.0, 0.2)], 0.25, dark)
        piston(f, (s * 2.0, 6.6, 1.6), (s * 4.2, 7.9, 1.4), steel, chrome, r=0.2)
        hose(f, (s * 1.6, 6.8, -1.6), (s * 4.4, 7.6, 0.4), 0.6, black, r=0.14)
    # 腰の旋回輪
    f.cyl(2.3, 2.5, 0.8, pos=(0, 7.0, 0.4), mat=steel, segs=32)
    f.torus(2.45, 0.12, pos=(0, 6.75, 0.4), mat=chrome, segs=40)
    p.finish()


def build_hull(M):
    yellow, yel2, steel, dark, black, chrome, rust = (M[k] for k in ('yellow', 'yel2', 'steel', 'dark', 'black', 'chrome', 'rust'))
    p = Piece('dr_hull')
    f = F(p, inv(WAIST))
    # 胴の芯（檻の奥）
    f.box((9.8, 8.4, 4.0), pos=(0, 15.6, -0.2), mat=yel2, bevel=0.3, segs=2, panel=0.06)
    # 胸の上（運転席の左右の胸板。正面図 x 423〜542 / y 232〜423）
    f.box((9.6, 4.6, 2.8), pos=(0, 17.7, 3.0), mat=yellow, bevel=0.7, segs=1, taper=(0.94, 0.9), panel=0.05)
    for s in (-1, 1):
        f.cyl(1.6, 1.6, 2.4, pos=(s * 5.6, 16.2, 1.0), rot=(0, 0, PI / 2), mat=dark, segs=20)
        f.torus(1.45, 0.15, pos=(s * 6.0, 16.2, 1.0), rot=(0, 0, PI / 2), mat=steel, segs=24)
        for k in range(4):
            x = s * (1.0 + k * 0.5)
            hose(f, (x, 8.4, 2.6 - k * 0.3), (s * (2.6 + k * 0.4), 7.6, 1.8 - k * 0.6), 0.5, black if k % 2 else dark, r=0.13)
        piston(f, (s * 3.0, 11.0, -1.0), (s * 2.2, 7.3, -1.4), dark, chrome, r=0.24)
    for s in (-1, 1):
        f.box((2.9, 4.4, 0.6), pos=(s * 3.3, 17.1, 4.5), rot=(-0.1, s * 0.22, 0), mat=yellow, bevel=0.15, segs=2, panel=0.05)
        f.bolts([(s * (3.3 + dx), 17.1 + dy, 4.85 - abs(dx) * s * 0.0) for dx in (-1.2, 1.2) for dy in (-1.9, 1.9)], (0, 0, 1), r=0.11, mat=steel)
        f.vents((s * 3.6, 18.4, 4.86), (1.2, 0.8), 4, axis='x', normal=(0, 0, 1), mat=dark, frame=black)
        # 檻の左右の柱
        f.box((1.5, 4.4, 2.8), pos=(s * 4.5, 13.3, 3.0), mat=yellow, bevel=0.2, segs=2, panel=0.05)
        # 胴の横板と放熱口
        f.box((0.6, 6.4, 5.6), pos=(s * 5.0, 15.6, 0.6), mat=yellow, bevel=0.15, segs=2, panel=0.05)
        f.vents((s * 5.32, 15.2, -0.6), (2.2, 2.4), 6, axis='z', normal=(s, 0, 0), mat=dark, frame=black)
        stripes_side(f, s, 5.32, 12.9, 13.7, -1.6, 2.6, yellow, black)
        # 肩へ行く配管（正面図で胸と肩の間）
        hose(f, (s * 4.2, 14.6, 3.6), (s * 6.6, 13.2, 2.6), 0.6, black, r=0.18)
        hose(f, (s * 4.4, 15.6, 3.2), (s * 6.8, 14.6, 1.6), 0.5, dark, r=0.15)
        hose(f, (s * 4.6, 12.2, 3.0), (s * 7.2, 12.8, 0.6), 0.9, black, r=0.2)
    # 檻の枠（開口 x ±3.9 / y 11.2〜15.4）
    f.box((8.2, 0.8, 1.2), pos=(0, 15.45, 4.4), mat=dark, bevel=0.15, segs=2)
    f.box((8.2, 0.8, 1.2), pos=(0, 11.15, 4.4), mat=dark, bevel=0.15, segs=2)
    for s in (-1, 1):
        f.box((0.8, 5.0, 1.2), pos=(s * 3.95, 13.3, 4.4), mat=dark, bevel=0.15, segs=2)
        f.bolts([(s * 3.95, y, 5.02) for y in (11.6, 12.6, 13.6, 14.6)], (0, 0, 1), r=0.12, mat=steel)
    f.bolts([(x, 15.45, 5.02) for x in (-3, -1.5, 0, 1.5, 3)], (0, 0, 1), r=0.12, mat=steel)
    f.bolts([(x, 11.15, 5.02) for x in (-3, -1.5, 0, 1.5, 3)], (0, 0, 1), r=0.12, mat=steel)
    # 檻の奥（暗い空洞と、炉心へ伸びる導管）
    f.box((7.4, 4.0, 0.3), pos=(0, 13.3, 1.95), mat=black, bevel=0.05, segs=1)
    for s in (-1, 1):
        f.box((0.3, 4.0, 2.6), pos=(s * 3.6, 13.3, 3.1), mat=black, bevel=0.03, segs=1)
        for k, y in enumerate((12.0, 13.3, 14.6)):
            f.tube([(s * 3.4, y, 2.4), (s * 2.0, y + 0.2 * (1 - k), 2.6), (s * 1.3, 13.8, 2.9)], 0.13, steel, segs=6)
    # 胸の下の帯と腹（正面図 y 563〜704）
    f.box((8.2, 1.2, 5.0), pos=(0, 10.9, 1.6), mat=dark, bevel=0.2, segs=2)
    f.box((5.8, 3.0, 4.6), pos=(0, 9.2, 1.0), mat=yellow, bevel=0.3, segs=2, taper=(1.15, 1.0), panel=0.05)
    f.box((3.2, 1.9, 0.4), pos=(0, 9.0, 3.4), mat=yel2, bevel=0.1, segs=2, panel=0.04)
    f.bolts([(x, y, 3.62) for x in (-1.3, 1.3) for y in (8.3, 9.7)], (0, 0, 1), r=0.1, mat=steel)
    for s in (-1, 1):
        f.box((0.9, 1.4, 1.2), pos=(s * 2.2, 10.2, 3.6), mat=dark, bevel=0.08, segs=1)
        piston(f, (s * 2.2, 10.0, 3.4), (s * 2.0, 7.4, 2.0), steel, chrome, r=0.18)
    f.cyl(2.2, 2.2, 1.0, pos=(0, 7.7, 0.4), mat=dark, segs=32)
    # 首（運転席の受け）
    f.box((3.2, 1.2, 2.2), pos=(0, 16.6, 4.0), mat=dark, bevel=0.1, segs=1)
    # 上の甲板と手すり
    f.box((8.4, 0.5, 6.6), pos=(0, 20.1, -0.6), mat=dark, bevel=0.1, segs=1, panel=0.04)
    for s in (-1, 1):
        rail(f, [(s * 2.6, 20.3, 3.6), (s * 2.6, 21.2, 3.6), (s * 2.6, 21.2, 0.4), (s * 2.6, 20.3, 0.4)], steel)
    # 背中のブロック（側面図 z -2.1〜-5.8 / y 12.8〜18.4）
    f.box((8.6, 5.6, 3.8), pos=(0, 15.6, -3.9), mat=yellow, bevel=0.3, segs=2, panel=0.06)
    f.vents((0, 16.0, -5.86), (1.6, 3.4), 12, axis='x', normal=(0, 0, -1), mat=dark, frame=black)
    for s in (-1, 1):
        f.box((2.4, 3.6, 0.4), pos=(s * 2.6, 15.6, -5.85), mat=yel2, bevel=0.1, segs=2, panel=0.04)
        f.bolts([(s * (2.6 + dx), 15.6 + dy, -6.07) for dx in (-0.9, 0.9) for dy in (-1.5, 1.5)], (0, 0, -1), r=0.1, mat=steel)
        # 背中の配管の束（後ろ図の胴の下）
        for k in range(3):
            x = s * (1.2 + k * 0.7)
            f.tube([(x, 13.4, -5.9), (x, 12.4, -5.6), (x * 0.8, 11.0, -3.6)], 0.14, black if k % 2 else dark, segs=6)
        f.box((0.5, 1.2, 2.4), pos=(s * 4.1, 18.9, -2.2), mat=dark, bevel=0.06, segs=1)   # タービンの台
        f.box((1.6, 0.4, 3.0), pos=(s * 4.6, 19.4, -2.2), mat=steel, bevel=0.06, segs=1)
    # 排気筒 2 本（正面図 x 528〜598 / 655〜722、頂 y 30）
    for s in (-1, 1):
        x, z = s * 1.45, -4.6
        f.cyl(0.78, 0.78, 6.2, pos=(x, 20.8, z), mat=rust, segs=20, bevel=0.03)
        f.cyl(0.92, 0.92, 0.35, pos=(x, 23.75, z), mat=dark, segs=20)
        for y in (19.2, 21.0, 22.6):
            f.torus(0.84, 0.07, pos=(x, y, z), mat=dark, segs=20, rsegs=6)
        f.cyl(1.0, 1.1, 1.0, pos=(x, 18.2, z), mat=dark, segs=20)
        f.box((0.5, 0.8, 0.9), pos=(x, 19.8, z + 0.85), mat=dark, bevel=0.05, segs=1)
    p.finish()


def stripes_side(f, s, x, y0, y1, z0, z1, yellow, black):
    """x 向きの面の縞（胴の横）。"""
    f.box((0.1, y1 - y0 + 0.14, z1 - z0 + 0.14), pos=(s * x, (y0 + y1) / 2, (z0 + z1) / 2), mat=black, bevel=0.02, segs=1)
    w, h = z1 - z0, y1 - y0
    n = 6
    step = w / n
    for i in range(-3, n + 3):
        a0 = z0 + i * step
        band = [(a0, y0), (a0 + step * 0.5, y0), (a0 + step * 0.5 + h * 0.9, y1), (a0 + h * 0.9, y1)]
        poly = _clip(band, z0, z1, y0, y1)
        if len(poly) < 3:
            continue
        f.prism(poly, 0.05, axis='x', pos=(s * (x + 0.06), 0, 0), mat=yellow, bevel=0.0)


def build_cab(M):
    yellow, yel2, steel, dark, black, chrome, lamp = (M[k] for k in ('yellow', 'yel2', 'steel', 'dark', 'black', 'chrome', 'lamp'))
    p = Piece('dr_cab')
    f = F(p, inv(CAB))
    # 運転席の箱（正面図 x 542〜704 / y 183〜345、側面図 z 4.7〜7.2）
    f.box((3.7, 3.4, 2.6), pos=(0, 18.5, 5.8), mat=yellow, bevel=0.25, segs=2, taper=(0.88, 0.82), panel=0.04)
    f.box((3.9, 0.6, 1.5), pos=(0, 20.0, 6.4), rot=(0.28, 0, 0), mat=yel2, bevel=0.12, segs=2)
    # 窓の溝と 3 つの灯（y 275）
    f.box((2.9, 0.95, 0.4), pos=(0, 18.3, 7.0), mat=black, bevel=0.08, segs=1)
    for x in (-0.68, 0.0, 0.68):
        f.cyl(0.3, 0.3, 0.2, pos=(x, 18.3, 7.12), rot=(PI / 2, 0, 0), mat=dark, segs=16, bevel=0.02)
        f.sphere(0.21, pos=(x, 18.3, 7.2), mat=lamp, segs=16, rings=8)
    # 窓の下の格子（正面図 y 205〜250 の籠）
    for x in (-1.2, -0.8, -0.4, 0.0, 0.4, 0.8, 1.2):
        f.tube([(x, 17.75, 7.25), (x, 17.0, 7.2), (x, 16.55, 6.8)], 0.06, steel, segs=6)
    f.tube([(-1.35, 17.75, 7.25), (1.35, 17.75, 7.25)], 0.08, steel, segs=6)
    f.tube([(-1.35, 17.0, 7.2), (1.35, 17.0, 7.2)], 0.08, steel, segs=6)
    for s in (-1, 1):
        # 頬の油圧筒と、横の小窓
        piston(f, (s * 1.85, 19.4, 5.2), (s * 1.75, 17.0, 6.6), steel, chrome, r=0.16)
        f.box((0.3, 0.9, 1.2), pos=(s * 1.75, 18.5, 5.6), mat=black, bevel=0.05, segs=1)
        f.bolts([(s * 1.7, 19.6, z) for z in (4.9, 5.8, 6.6)], (s, 0, 0), r=0.08, mat=steel)
    # 屋根の手すりと灯
    rail(f, [(-1.4, 20.1, 4.9), (-1.4, 20.7, 4.9), (-1.4, 20.7, 6.6), (1.4, 20.7, 6.6), (1.4, 20.7, 4.9), (1.4, 20.1, 4.9)], steel)
    f.cyl(0.18, 0.22, 0.3, pos=(0.9, 20.35, 5.6), mat=dark, segs=10)
    f.tube([(-0.9, 20.2, 5.0), (-1.0, 21.5, 4.8)], 0.04, steel, segs=5)
    p.finish()


def build_core(M):
    p = Piece('dr_core')
    f = F(p, inv(CORE))
    f.cyl(1.7, 1.7, 0.4, pos=(0, 13.8, 2.3), rot=(PI / 2, 0, 0), mat=M['black'], segs=28)
    f.torus(1.35, 0.22, pos=(0, 13.8, 3.1), rot=(PI / 2, 0, 0), mat=M['dark'], segs=32, rsegs=8)
    for i in range(6):
        a = 2 * PI * i / 6
        f.box((0.2, 0.9, 0.3), pos=(math.sin(a) * 1.45, 13.8 + math.cos(a) * 1.45, 2.9), rot=(0, 0, -a), mat=M['steel'], bevel=0.03, segs=1)
    f.sphere(0.95, pos=CORE, mat=M['core'], segs=28, rings=14)
    f.torus(1.08, 0.06, pos=CORE, rot=(PI / 2, 0, 0), mat=M['core'], segs=32, rsegs=6)
    p.finish()


def build_grille(M):
    p = Piece('dr_grille')
    f = F(p, inv(GRILLE))
    bar = M['steel']
    y0, y1 = 11.45, 15.2

    def bulge(x, y):
        return 4.5 + 1.9 * math.sin(PI * (y - y0) / (y1 - y0)) * (1 - 0.55 * (x / 4.0) ** 2)
    xs = [-3.4 + 0.62 * i for i in range(12)]
    for x in xs:
        pts = [(x, y0 + (y1 - y0) * t / 8, bulge(x, y0 + (y1 - y0) * t / 8)) for t in range(9)]
        f.tube(pts, 0.1, bar, segs=6)
    for y in (12.35, 13.3, 14.3):
        pts = [(x, y, bulge(x, y) + 0.05) for x in [-3.5 + 7.0 * t / 10 for t in range(11)]]
        f.tube(pts, 0.13, M['dark'], segs=6)
    # 蝶番
    for x in (-2.6, 0, 2.6):
        f.cyl(0.22, 0.22, 0.8, pos=(x, 15.25, 4.6), rot=(0, 0, PI / 2), mat=M['dark'], segs=10)
    p.finish()


def build_turbine(M):
    yellow, steel, dark, black, chrome, rust = (M[k] for k in ('yellow', 'steel', 'dark', 'black', 'chrome', 'rust'))
    p = Piece('dr_turbine')
    f = F(p, Matrix.Identity(4))   # 原点＝タービンの中心、軸は z
    R = 2.65
    rx = (PI / 2, 0, 0)
    f.cyl(R, R, 3.4, pos=(0, 0, 0), rot=rx, mat=steel, segs=44, cap=False)
    f.cyl(R - 0.25, R - 0.25, 3.4, pos=(0, 0, 0), rot=rx, mat=black, segs=44, cap=False)
    for z in (1.7, -1.7):
        f.torus(R - 0.05, 0.3, pos=(0, 0, z), rot=rx, mat=dark, segs=44, rsegs=10)
        f.bolts([(math.sin(a) * (R - 0.05), math.cos(a) * (R - 0.05), z + (0.3 if z > 0 else -0.3)) for a in [2 * PI * i / 20 for i in range(20)]],
                (0, 0, 1 if z > 0 else -1), r=0.08, mat=chrome)
    for z in (0.65, -0.65):
        f.torus(R + 0.06, 0.1, pos=(0, 0, z), rot=rx, mat=dark, segs=44, rsegs=6)
    # 後ろの静翼と軸受け
    f.cyl(0.65, 0.65, 2.4, pos=(0, 0, -0.5), rot=rx, mat=dark, segs=16)
    for i in range(8):
        a = 2 * PI * i / 8
        f.box((0.12, R - 0.6, 0.4), pos=(math.sin(a) * (R / 2 + 0.1), math.cos(a) * (R / 2 + 0.1), -1.2), rot=(0, 0, -a), mat=dark, bevel=0.02, segs=1)
    # 外側の帯金と手すり（正面図の上の手すり）
    for s in (-1, 1):
        rail(f, [(s * 1.7, R - 0.2, z) for z in (1.3,)] + [(s * 1.9, R + 0.7, 1.3), (s * 1.9, R + 0.7, -1.3), (s * 1.7, R - 0.2, -1.3)], steel)
        f.box((0.5, 0.9, 3.0), pos=(s * (R + 0.15), -0.4, 0), mat=dark, bevel=0.08, segs=1)
    f.box((1.4, 1.6, 2.6), pos=(0, -R - 0.5, 0), mat=dark, bevel=0.1, segs=1)
    p.finish()


def build_fan(M):
    p = Piece('dr_fan')
    f = F(p, Matrix.Identity(4))
    f.cyl(0.85, 0.85, 0.7, pos=(0, 0, 0.5), rot=(PI / 2, 0, 0), mat=M['steel'], segs=24)
    f.cyl(0.18, 0.8, 0.9, pos=(0, 0, 1.25), rot=(PI / 2, 0, 0), mat=M['steel'], segs=24, bevel=0.03)
    for i in range(20):
        a = 2 * PI * i / 20
        g = F(p, xform((0, 0, 0.45), (0, 0, a)))
        g.box((0.55, 1.55, 0.06), pos=(0, 1.55, 0), rot=(0, 0.55, 0), mat=M['fan'], bevel=0.01, segs=1)
    p.finish()


def build_shoulder(M, s):
    yellow, yel2, steel, dark, black, chrome = (M[k] for k in ('yellow', 'yel2', 'steel', 'dark', 'black', 'chrome'))
    name = 'dr_shoulder_L' if s > 0 else 'dr_shoulder_R'
    p = Piece(name)
    f = F(p, inv((s * SHOULDER[0], SHOULDER[1], SHOULDER[2])))
    # 肩の装甲（正面図 x 141〜408 / y 232〜479、側面図 z -1.85〜4.4）
    f.box((6.2, 5.2, 6.2), pos=(s * 8.3, 16.7, 1.3), mat=yellow, bevel=1.0, segs=1, panel=0.06)
    f.box((4.6, 0.8, 4.8), pos=(s * 8.1, 19.25, 1.2), rot=(0, 0, -s * 0.12), mat=yel2, bevel=0.3, segs=1, panel=0.05)
    f.box((1.0, 3.0, 4.8), pos=(s * 10.7, 18.4, 1.2), rot=(0, 0, s * 0.7), mat=yel2, bevel=0.15, segs=1, panel=0.04)
    f.box((5.0, 3.6, 0.45), pos=(s * 8.3, 16.7, 4.3), rot=(-0.06, 0, 0), mat=yellow, bevel=0.15, segs=2, panel=0.05)
    f.box((0.45, 4.2, 5.2), pos=(s * 11.05, 16.4, 1.2), rot=(0, 0, s * 0.1), mat=yellow, bevel=0.15, segs=2, panel=0.05)
    f.box((5.6, 0.7, 5.8), pos=(s * 8.2, 14.0, 1.3), mat=dark, bevel=0.12, segs=1)
    stripes(f, s * 8.3 - 2.4, s * 8.3 + 2.4, 14.35, 15.55, 4.55, 6, yellow, black)
    stripes(f, s * 8.3 - 2.4, s * 8.3 + 2.4, 14.35, 15.4, -1.75, 6, yellow, black, face=-1)
    f.bolts([(s * 8.3 + dx, y, 4.55) for dx in (-2.2, 2.2) for y in (16.2, 18.1)], (0, 0, 1), r=0.12, mat=steel)
    if s < 0:
        text(f, '03', 1.7, (-7.4, 17.25, 4.56), (-0.06, 0, 0), black, depth=0.04)
        f.vents((-11.3, 17.0, 1.2), (1.2, 1.6), 5, axis='z', normal=(-1, 0, 0), mat=dark, frame=black)
    else:
        f.vents((9.6, 17.6, 4.58), (0.5, 1.2), 5, axis='x', normal=(0, 0, 1), mat=dark, frame=black)
        f.vents((11.3, 17.0, 1.2), (1.2, 1.6), 5, axis='z', normal=(1, 0, 0), mat=dark, frame=black)
        text(f, '03', 1.0, (11.3, 15.5, 1.6), (0, PI / 2, 0), black, depth=0.04)
    # 後ろの小窓と手すり
    f.vents((s * 9.4, 17.4, -1.72), (0.5, 1.2), 5, axis='x', normal=(0, 0, -1), mat=dark, frame=black)
    rail(f, [(s * 10.2, 19.6, 3.4), (s * 10.6, 20.5, 3.4), (s * 10.6, 20.5, 0.2), (s * 10.2, 19.6, 0.2)], steel)
    f.cyl(1.3, 1.3, 1.6, pos=(s * 6.0, 16.2, 1.0), rot=(0, 0, PI / 2), mat=dark, segs=20)
    p.finish()


def build_uarm(M, s):
    steel, dark, black, chrome, yellow = (M[k] for k in ('steel', 'dark', 'black', 'chrome', 'yellow'))
    name = 'dr_uarm_L' if s > 0 else 'dr_uarm_R'
    p = Piece(name)
    sh = Vector((s * SHOULDER[0], SHOULDER[1], SHOULDER[2]))
    el = Vector((s * ELBOW[0], ELBOW[1], ELBOW[2]))
    f = F(p, inv(tuple(sh)))
    a = sh + Vector((s * 1.4, -1.0, 0))
    f.cyl(1.15, 1.15, 2.2, pos=tuple(a), rot=(0, 0, PI / 2), mat=dark, segs=20)
    f.tube([tuple(a), tuple(el)], 0.75, steel, segs=12)
    # 筋の束（油圧筒 2 本と配線）
    for dz in (-0.75, 0.75):
        piston(f, tuple(a + Vector((0, 0.2, dz))), tuple(el + Vector((0, 0.9, dz))), dark, chrome, r=0.26)
    hose(f, tuple(a + Vector((-s * 0.4, 0, 0.9))), tuple(el + Vector((-s * 0.6, 0.6, 0.8))), 0.5, black, r=0.13)
    for k in range(3):
        c = a.lerp(el, 0.25 + k * 0.25)
        e = Vector((0, 1, 0)).rotation_difference((el - a).normalized()).to_euler('ZYX')
        f.cyl(0.95, 0.95, 0.45, pos=tuple(c), rot=(e.x, e.y, e.z), mat=dark, segs=16)
    f.cyl(1.15, 1.15, 2.4, pos=tuple(el), rot=(0, 0, PI / 2), mat=dark, segs=20)
    f.cyl(0.5, 0.5, 2.7, pos=tuple(el), rot=(0, 0, PI / 2), mat=chrome, segs=12)
    p.finish()


def build_drill_arm(M):
    yellow, yel2, steel, dark, black, chrome = (M[k] for k in ('yellow', 'yel2', 'steel', 'dark', 'black', 'chrome'))
    p = Piece('dr_drill_arm')
    f = F(p, Matrix.Identity(4))   # 原点＝肘。ドリルは -y へ
    f.box((2.0, 1.6, 2.2), pos=(0, -0.3, 0), mat=dark, bevel=0.12, segs=1)
    # 黄色い八角の筒（正面図 x 28〜289 / y 521〜662）
    f.cyl(2.85, 2.85, 2.4, pos=(0, -1.2, 0), mat=yellow, segs=8, bevel=0.12)
    f.cyl(3.0, 3.0, 0.35, pos=(0, -2.45, 0), mat=dark, segs=8, bevel=0.05)
    f.cyl(2.5, 2.7, 0.4, pos=(0, 0.15, 0), mat=dark, segs=8, bevel=0.05)
    for i in range(8):
        a = 2 * PI * (i + 0.5) / 8
        r = 2.85 * math.cos(PI / 8) + 0.08
        f.box((1.7, 1.7, 0.16), pos=(math.sin(a) * r, -1.2, math.cos(a) * r), rot=(0, a, 0), mat=yel2, bevel=0.06, segs=1)
        f.bolts([(math.sin(a) * (r + 0.08) + math.cos(a) * dx, -1.2 + dy, math.cos(a) * (r + 0.08) - math.sin(a) * dx) for dx in (-0.65, 0.65) for dy in (-0.65, 0.65)],
                (math.sin(a), 0, math.cos(a)), r=0.08, mat=steel)
    for s in (-1, 1):
        piston(f, (s * 0.9, 1.4, 0.9), (s * 1.6, -0.6, 1.9), dark, chrome, r=0.2)
    p.finish()


def build_drill(M):
    steel, dark, drill = M['steel'], M['dark'], M['drill']
    p = Piece('dr_drill')
    f = F(p, Matrix.Identity(4))   # 原点＝回転軸の付け根、-y へ 8.8（先は y 1.2）
    L = 8.2
    f.cyl(2.6, 2.7, 0.8, pos=(0, -0.35, 0), mat=dark, segs=32)
    f.cyl(2.0, 0.3, L - 0.7, pos=(0, -0.7 - (L - 0.7) / 2, 0), mat=drill, segs=28, bevel=0.0)
    f.cyl(0.34, 0.0, 0.8, pos=(0, -L - 0.35, 0), mat=steel, segs=12, bevel=0.0)
    # ねじの羽根（外へ下がる板。4.5 巻き）
    t = bmesh.new()
    turns, steps = 6.0, 6.0 * 40
    rings = []
    for i in range(int(steps) + 1):
        u = i / steps
        a = 2 * PI * turns * u
        y = -0.6 - (L - 1.1) * u
        r_in = (2.0 + (0.3 - 2.0) * ((y + 0.7) / -(L - 0.7))) * 0.9
        r_out = 2.95 - 2.45 * u
        drop = 0.85 * (1 - u * 0.55)
        th = 0.32
        c, s_ = math.sin(a), math.cos(a)
        ring = [t.verts.new((c * r_in, y + th, s_ * r_in)), t.verts.new((c * r_out, y + th - drop, s_ * r_out)),
                t.verts.new((c * r_out, y - drop, s_ * r_out)), t.verts.new((c * r_in, y, s_ * r_in))]
        rings.append(ring)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(4):
            k = (j + 1) % 4
            t.faces.new((r0[j], r0[k], r1[k], r1[j]))
    t.faces.new(list(reversed(rings[0])))
    t.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    f.merge(t, drill, Matrix.Identity(4))
    # 刃の縁の歯
    for i in range(0, int(steps), 10):
        u = i / steps
        a = 2 * PI * turns * u
        y = -0.6 - (L - 1.1) * u - 0.85 * (1 - u * 0.55)
        r_out = 2.95 - 2.45 * u
        f.box((0.25, 0.3, 0.35), pos=(math.sin(a) * (r_out + 0.05), y, math.cos(a) * (r_out + 0.05)), rot=(0, a, 0), mat=steel, bevel=0.04, segs=1)
    p.finish()


def build_claw_arm(M):
    yellow, yel2, steel, dark, black, chrome = (M[k] for k in ('yellow', 'yel2', 'steel', 'dark', 'black', 'chrome'))
    p = Piece('dr_claw_arm')
    f = F(p, Matrix.Identity(4))   # 原点＝肘、手首は -y へ 3.5
    f.box((2.0, 1.6, 2.2), pos=(0, -0.3, 0), mat=dark, bevel=0.12, segs=1)
    f.box((4.4, 3.4, 4.4), pos=(0.25, -2.0, 0), mat=yellow, bevel=0.6, segs=1, panel=0.06)
    f.box((3.4, 1.9, 0.4), pos=(0.25, -1.6, 2.3), rot=(-0.1, 0, 0), mat=yel2, bevel=0.1, segs=2, panel=0.04)
    f.box((0.4, 1.9, 3.4), pos=(2.55, -1.6, 0), mat=yel2, bevel=0.1, segs=2, panel=0.04)
    stripes(f, -1.5, 2.0, -3.45, -2.8, 2.2, 5, yellow, black)
    f.bolts([(x, y, 2.52) for x in (-1.2, 1.7) for y in (-0.9, -2.3)], (0, 0, 1), r=0.11, mat=steel)
    f.cyl(2.1, 2.3, 0.6, pos=(0, WRIST_DY + 0.25, 0), mat=dark, segs=20)
    f.cyl(1.0, 1.0, 0.8, pos=(0, WRIST_DY - 0.2, 0), mat=steel, segs=16)
    for (x, z) in FINGERS:
        piston(f, (x * 0.7, -2.2, z * 0.7 + 0.0), (x * 1.05, WRIST_DY + 0.1, z * 1.05), dark, chrome, r=0.18)
    rail(f, [(-1.5, -0.4, -1.9), (-1.5, 0.3, -2.1), (1.7, 0.3, -2.1), (1.7, -0.4, -1.9)], steel)
    p.finish()


def build_finger(M):
    yellow, steel, dark, chrome, drill = (M[k] for k in ('yellow', 'steel', 'dark', 'chrome', 'drill'))
    p = Piece('dr_finger')
    f = F(p, Matrix.Identity(4))   # 原点＝付け根の蝶番。-y へ伸び、先は +z（爪の中心）へ曲がる
    f.cyl(0.75, 0.75, 1.6, pos=(0, 0, 0), rot=(0, 0, PI / 2), mat=dark, segs=16)
    f.cyl(0.32, 0.32, 1.9, pos=(0, 0, 0), rot=(0, 0, PI / 2), mat=chrome, segs=10)
    secs = [(-0.3, 0.85, 0.85, 0, -0.15), (-2.4, 0.95, 0.95, 0, -0.1), (-4.3, 0.85, 0.82, 0, 0.35),
            (-5.9, 0.62, 0.6, 0, 0.8), (-7.0, 0.3, 0.26, 0, 1.3), (-7.5, 0.06, 0.06, 0, 1.6)]
    f.loft(secs, mat=drill, segs=16, power=3.5)
    # 外側の黄色い装甲と、背の筋
    f.box((1.85, 3.2, 0.35), pos=(0, -1.9, -1.05), rot=(0.03, 0, 0), mat=yellow, bevel=0.1, segs=2, panel=0.03)
    f.box((1.5, 1.6, 0.3), pos=(0, -4.3, -0.72), rot=(0.3, 0, 0), mat=yellow, bevel=0.08, segs=2)
    f.tube([(0, -0.6, -0.98), (0, -3.0, -1.0), (0, -4.6, -0.45), (0, -6.0, 0.45), (0, -7.1, 1.3)], 0.14, steel, segs=6)
    f.bolts([(x, y, -1.25) for x in (-0.6, 0.6) for y in (-0.8, -3.0)], (0, 0, -1), r=0.1, mat=chrome)
    # 内側の歯
    for y, z in ((-3.0, 0.85), (-4.1, 1.15), (-5.1, 1.5), (-6.0, 1.75)):
        f.box((1.2, 0.36, 0.36), pos=(0, y, z), rot=(0.6, 0, 0), mat=steel, bevel=0.05, segs=1)
    p.finish()


def materials():
    return {
        'yellow': material('dr_yellow', 0xd2a52a, metal=0.25, rough=0.6),
        'yel2': material('dr_yellow2', 0xb8901f, metal=0.25, rough=0.62),
        'steel': material('dr_steel', 0x7d786e, metal=0.6, rough=0.5),
        'dark': material('dr_dark', 0x3c3a35, metal=0.6, rough=0.55),
        'black': material('dr_black', 0x1d1c1a, metal=0.5, rough=0.6),
        'tread': material('dr_tread', 0x5a534a, metal=0.55, rough=0.65),
        'rust': material('dr_rust', 0x6e5038, metal=0.45, rough=0.65),
        'chrome': material('dr_chrome', 0xb8b4aa, metal=0.9, rough=0.25),
        'drill': material('dr_drill', 0x8a8274, metal=0.7, rough=0.42),
        'fan': material('dr_fan', 0x4a4740, metal=0.7, rough=0.45),
        'lamp': material('dr_lamp', 0x60fff0, metal=0, rough=0.3, emit=0x50fff0, strength=6),
        'core': material('dr_core', 0x60ffe8, metal=0, rough=0.3, emit=0x40ffe0, strength=8),
    }


def build():
    M = materials()
    build_track(M)
    build_pelvis(M)
    build_hull(M)
    build_cab(M)
    build_core(M)
    build_grille(M)
    build_turbine(M)
    build_fan(M)
    for s in (-1, 1):
        build_shoulder(M, s)
        build_uarm(M, s)
    build_drill_arm(M)
    build_drill(M)
    build_claw_arm(M)
    build_finger(M)


def finger_frames(wrist):
    out = []
    for (x, z) in FINGERS:
        th = math.atan2(-x, -z)
        out.append(wrist @ xform((x, 0, z), (0, th, 0)) @ xform((0, 0, 0), (FINGER_OPEN, 0, 0)))
    return out


def layout():
    waist = xform(WAIST)
    rel = lambda w: waist @ xform((w[0], w[1] - WAIST[1], w[2]))
    shR, shL = rel((-SHOULDER[0], SHOULDER[1], SHOULDER[2])), rel((SHOULDER[0], SHOULDER[1], SHOULDER[2]))
    elR = shR @ xform((-(ELBOW[0] - SHOULDER[0]), ELBOW[1] - SHOULDER[1], ELBOW[2] - SHOULDER[2]), (FORE_ROT[0], 0, -FORE_ROT[2]))
    elL = shL @ xform((ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1], ELBOW[2] - SHOULDER[2]), (FORE_ROT[0], 0, FORE_ROT[2]))
    wrist = elL @ xform((0, WRIST_DY, 0))
    return [
        ('dr_track', [xform((-TRACK[0], 0, TRACK[2])), xform((TRACK[0], 0, TRACK[2]))]),
        ('dr_pelvis', [xform((0, 0, 0))]),
        ('dr_hull', [waist]),
        ('dr_cab', [rel(CAB)]),
        ('dr_core', [rel(CORE)]),
        ('dr_grille', [rel(GRILLE)]),
        ('dr_turbine', [rel((-TURB[0], TURB[1], TURB[2])), rel(TURB)]),
        ('dr_fan', [rel((-TURB[0], TURB[1], TURB[2])), rel(TURB)]),
        ('dr_shoulder_R', [shR]),
        ('dr_shoulder_L', [shL]),
        ('dr_uarm_R', [shR]),
        ('dr_uarm_L', [shL]),
        ('dr_drill_arm', [elR]),
        ('dr_drill', [elR @ xform((0, DRILL_DY, 0))]),
        ('dr_claw_arm', [elL]),
        ('dr_finger', finger_frames(wrist)),
    ]


PREVIEW = dict(cam_pos=(-30, 16, 36), target=(0, 11, 0), world_color=(0.6, 0.65, 0.75))
