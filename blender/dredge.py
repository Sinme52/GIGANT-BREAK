"""ドレッジ（採掘機）。三面図 /mnt/project-files/concept-art/bosses/dredge-*-draft.png の画素を単位に、
07号機 手作り版と同じ道具（kit.py）で組む。座標は三面図の画素（X: 正面図 x-625 で機体の左が+、Y: 側面図 x-330 で後ろが+、
Z: 1066-縦）。1 画素 = KPX 単位。各部品は関節（src/bosses/dredge.js の Group）を原点にして書き出す。
黄色い重機の装甲、右腕（-X）にドリル、左腕（+X）に三本爪、脚はキャタピラ、背中に吸気タービン 2 基と排気筒 2 本、
胸の檻の奥にシアンの炉心、頭は運転席。"""
import math
import bmesh
import bpy
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit, frame
from lib import material, xform
from borg import _clip

PI = math.pi
KPX = 0.02312                       # 1 画素の大きさ（ゲームの単位）
AO_DIST = 2.5
EDGE_R = 0.1
NOISE = 1.6
WEAR = 1.0

# 関節（ゲームの単位、src/bosses/dredge.js と同じ）
TRACK = (5.0, 0.0, -0.8)
WAIST = (0.0, 7.2, 0.0)
CAB = (0.0, 16.8, 4.6)
CORE = (0.0, 13.8, 3.4)
GRILLE = (0.0, 15.6, 4.5)
TURB = (4.95, 21.2, -2.2)
SHOULDER = (7.4, 16.2, 1.0)
ELBOW = (10.8, 12.2, 1.6)
DRILL_DY = -2.2
WRIST_DY = -3.9
FORE_ROT = (-0.2, 0.0, 0.12)
FINGERS = [(-1.35, 0.0), (0.7, 1.2), (0.7, -1.2)]
FINGER_OPEN = -0.5

FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)


def px(g):
    """ゲームの座標 → 画素の座標（X 左, Y 後ろ, Z 上）。"""
    return V((g[0] / KPX, -g[2] / KPX, g[1] / KPX))


COL = dict(yellow=0xd2a52a, yellow2=0xb98f20, dark=0x3b3934, steel=0x7a766c, grey=0x5a5852, rust=0x6a4c36, rubber=0x2a2622,
           black=0x121110, glow=0x60ffe8, chrome=0xb6b2a8, tread=0x4e4740, drill=0x8a8274, lamp=0x60fff0)


def mats():
    out = {}
    for n in kit.MATS:
        name = {'glow': 'dr_core', 'lamp': 'dr_lamp'}.get(n, 'dr_' + n)
        metal = 0.65 if n in ('dark', 'steel', 'chrome', 'drill', 'tread', 'grey', 'rust') else 0.25
        rough = 0.3 if n == 'chrome' else (0.45 if n in ('steel', 'drill') else 0.62)
        emit = {'glow': (0x40ffe0, 8), 'lamp': (0x50fff0, 6)}.get(n)
        out[n] = material(name, COL[n], metal=metal, rough=rough, emit=emit[0] if emit else None, strength=emit[1] if emit else 1)
    return out


# ---------- 形の道具 ----------
def R16(cx, w, f, b, z):
    """16 角の輪（角を落とした四角）。w: 横幅の半分、f/b: 前後の面の Y。0〜2 が前、4〜6 が +X 側、8〜10 が後ろ、12〜14 が -X 側。"""
    m, d = (f + b) / 2, (b - f) / 2
    pts = [(-.42, -1), (0, -1), (.42, -1), (.80, -.76), (1, -.34), (1, 0), (1, .34), (.80, .76), (.45, 1), (0, 1), (-.45, 1), (-.80, .76), (-1, .34), (-1, 0), (-1, -.34), (-.80, -.76)]
    return [V((cx + x * w, m + y * d, z)) for x, y in pts]


def RS(cx, w, f, b, z, p=2.6):
    """丸みのある 16 角の輪（超楕円）。番号の向きは R16 と同じ。"""
    m, d = (f + b) / 2, (b - f) / 2; out = []
    for i in range(16):
        a = math.radians(-112.5 + 22.5 * i); c, s_ = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / p), c); y = math.copysign(abs(s_) ** (2 / p), s_)
        out.append(V((cx + x * w, m + y * d, z)))
    return out


def R8(cx, w, f, b, z, c=.3):
    """8 角の輪。0 が前、2 が +X 側、4 が後ろ、6 が -X 側。"""
    m, d = (f + b) / 2, (b - f) / 2
    pts = [(-1 + c, -1), (1 - c, -1), (1, -1 + c), (1, 1 - c), (1 - c, 1), (-1 + c, 1), (-1, 1 - c), (-1, -1 + c)]
    return [V((cx + x * w, m + y * d, z)) for x, y in pts]


def quad(R, k, i):
    n = len(R[0]); j = (i + 1) % n
    return (R[k + 1][i], R[k + 1][j], R[k][j], R[k][i])


def outw(R, k, i):
    c = sum(R[k], V()) / len(R[k]); q = quad(R, k, i); o = sum(q, V()) / 4 - c; o.z = 0
    return o


def dress(K, R, k, i, **kw):
    K.rivets(quad(R, k, i), outw(R, k, i), **kw)


def face(K, R, k, i):
    return K.at(K.basis(quad(R, k, i), outw(R, k, i)))


def stripes(k, w, h, n=6, x=0, y=0, z=0.6):
    """面の枠（at の中）に黄黒の斜め縞の板を貼る。"""
    k.box((x, y, z), (w + 5, h + 5, 2.4), 'black', bevel=.6, seg=1)
    step = w / n
    for i in range(-3, n + 3):
        a0 = -w / 2 + i * step
        band = [(a0, -h / 2), (a0 + step * .5, -h / 2), (a0 + step * .5 + h * .9, h / 2), (a0 + h * .9, h / 2)]
        poly = _clip(band, -w / 2, w / 2, -h / 2, h / 2)
        if len(poly) < 3:
            continue
        k.hull([V((x + a, y + b, z + zz)) for a, b in poly for zz in (1.0, 2.6)], 'yellow', bevel=0)


def text(k, s, size, x=0, y=0, z=1.2, mat='black', depth=1.4):
    cu = bpy.data.curves.new('txt', 'FONT'); cu.body = s; cu.size = size; cu.extrude = depth / 2; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    try:
        cu.font = bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', check_existing=True)
    except Exception:
        pass
    ob = bpy.data.objects.new('txt', cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    t = bmesh.new(); t.from_mesh(me)
    bmesh.ops.translate(t, verts=t.verts, vec=(x, y, z))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
    k.add(t, mat)


def piston(K, a, b, r=9, outer='dark', rod='chrome'):
    a, b = V(a), V(b); m = a.lerp(b, .55)
    K.cyl(a, m, r, outer, 14, bevel=1.2)
    K.cyl(m - (m - a).normalized() * 4, b, r * .55, rod, 12, bevel=.6)
    K.lathe([(-3, r * 1.25), (3, r * 1.25)], m - (m - a).normalized() * 2, b - a, 'steel', 14, .6)
    for p in (a, b):
        K.lathe([(-r * .9, r * .9), (r * .9, r * .9)], p, (1, 0, 0), 'steel', 12, .8)


def hose(K, a, b, sag, r=6, mat='rubber', ribs=('steel',)):
    a, b = V(a), V(b); pts = []
    for i in range(6):
        t = i / 5; q = a.lerp(b, t); q.z -= sag * math.sin(PI * t); pts.append(q)
    K.tube(pts, r, mat, 10, 5, ribs=list(ribs), every=4)


def rail(K, pts, r=2.6):
    K.tube([V(p) for p in pts], r, 'steel', 8, 3)


def wheel(K, c, r, w, rim='steel', face_='dark', hub='chrome', bolts=6, teeth=0):
    """X 向きの車輪。"""
    c = V(c)
    K.lathe([(-w / 2, r * .25), (-w / 2, r * .78), (-w / 2 + 2, r * .82), (-w / 2 + 2, r), (w / 2 - 2, r), (w / 2 - 2, r * .82), (w / 2, r * .78), (w / 2, r * .25)], c, LT, rim, 32, 1.0)
    for s in (-1, 1):
        K.lathe([(0, r * .72), (3, r * .7), (3, r * .3), (0, r * .28)], c + V((s * w / 2, 0, 0)), (s, 0, 0), face_, 28, .6)
        K.lathe([(0, r * .26), (6, r * .24), (9, r * .14), (10, 0)], c + V((s * w / 2, 0, 0)), (s, 0, 0), hub, 16, .6)
        for i in range(bolts):
            a = 2 * PI * i / bolts
            K.bolt(c + V((s * (w / 2 + 3), math.cos(a) * r * .5, math.sin(a) * r * .5)), (s, 0, 0), max(2, r * .06), 'chrome')
    for i in range(teeth):
        a = 2 * PI * (i + .5) / teeth
        K.box(c + V((0, math.cos(a) * (r + 4), math.sin(a) * (r + 4))), (w * .55, 13, 11), rim, rot=(math.degrees(a), 0, 0), bevel=2, seg=1)


def hull2d(pts):
    pts = sorted(set(pts))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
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
    for i in range(len(poly)):
        a, b = V(poly[i]), V(poly[(i + 1) % len(poly)]); segs.append((a, b, (b - a).length))
    L = sum(s[2] for s in segs); m = max(8, int(L / step)); out = []
    for k in range(m):
        d = L * k / m
        for a, b, l in segs:
            if d <= l:
                out.append((a.lerp(b, d / l if l else 0), (b - a).normalized())); break
            d -= l
    return out


# ---------- 部品 ----------
def build_track(K):
    """キャタピラ。原点＝接地面の中心（ゲームでは機体の中心から X ±216 に置く）。"""
    K.bone = 'dr_track'
    W = 182
    idler, sprocket, rear = (-169, 67, 54), (108, 225, 76), (177, 63, 48)
    roads = [(y, 37, 27) for y in (-99, -43, 13, 69, 121)]
    circ = [idler, sprocket, rear] + roads
    samples = []
    for (y, z, r) in circ:
        for i in range(90):
            a = 2 * PI * i / 90
            samples.append((round(y + math.cos(a) * (r + 10), 3), round(z + math.sin(a) * (r + 10), 3)))
    path = hull2d(samples)
    for q, t in resample(path, 25):
        ang = math.degrees(math.atan2(t.y, t.x))
        k2 = K.at(M.Translation(V((0, q.x, q.y))) @ M.Rotation(math.radians(ang), 4, 'X'))
        g = 1   # 輪郭は反時計回りなので、外向きは部品の +z
        cz = sum(c[1] for c in circ) / len(circ); cy = sum(c[0] for c in circ) / len(circ)
        nz = V((-t.y, t.x))
        if nz.dot(V((q.x - cy, q.y - cz))) < 0:
            g = -1
        k2.box((0, 0, 0), (W, 22, 12), 'tread', bevel=2.2, seg=1)
        k2.box((0, 2, g * 9), (W - 14, 7, 8), 'tread', bevel=1.4, seg=1)
        k2.box((0, -6, g * 7), (W - 40, 4, 5), 'dark', bevel=.8, seg=1)
        for sx in (-1, 1):
            k2.lathe([(-6, 5), (6, 5)], (sx * (W / 2 + 1), 11, 0), LT, 'steel', 8, .5)
        k2.box((0, 0, -g * 11), (22, 12, 12), 'dark', bevel=2, seg=1)
    wheel(K, (0, idler[0], idler[1]), idler[2], 120, 'steel', 'dark', 'chrome', 6)
    wheel(K, (0, sprocket[0], sprocket[1]), sprocket[2], 120, 'dark', 'yellow', 'steel', 8, teeth=16)
    wheel(K, (0, rear[0], rear[1]), rear[2], 120, 'steel', 'dark', 'chrome', 6)
    for (y, z, r) in roads:
        for sx in (-1, 1):
            wheel(K, (sx * 44, y, z), r, 40, 'steel', 'dark', 'chrome', 4)
    # 枠: 下の転輪の梁、斜めの補強、張りの油圧筒
    for sx in (-1, 1):
        K.box((sx * 70, 10, 62), (14, 330, 34), 'dark', bevel=3)
        K.box((sx * 78, 10, 62), (4, 300, 22), 'yellow2', bevel=1.2)
        for y in (-120, -60, 0, 60, 120):
            K.bolt((sx * 80, y, 62), (sx, 0, 0), 3.6, 'chrome')
        K.cyl((sx * 66, -150, 70), (sx * 66, 95, 205), 10, 'dark', 12, bevel=1.5)
        K.cyl((sx * 66, 160, 70), (sx * 66, 115, 200), 10, 'dark', 12, bevel=1.5)
        piston(K, (sx * 60, -150, 78), (sx * 60, -40, 82), 8)
    K.box((0, 10, 95), (110, 200, 40), 'dark', bevel=6)
    K.box((0, 110, 205), (110, 90, 70), 'dark', bevel=8)
    # 泥除け（前の斜めの黄色い板）と、腰へ渡す台
    fk = K.at(frame((0, -112, 158), rx=-38))
    fk.box((0, 0, 0), (W + 14, 120, 10), 'yellow', bevel=3)
    fk.box((0, 0, 6), (W - 10, 100, 4), 'yellow2', bevel=2)
    for sx in (-1, 1):
        for yy in (-48, -16, 16, 48):
            fk.bolt((sx * 92, yy, 6), UP, 3)
    fk.box((0, -64, 0), (W + 18, 8, 16), 'black', bevel=1.5)
    stripes(fk.at(frame((0, -42, 8))), W - 20, 18, 7)
    K.box((0, 30, 196), (150, 80, 36), 'dark', bevel=5)


def build_pelvis(K):
    K.bone = 'dr_pelvis'
    K.box((0, 10, 255), (190, 175, 100), 'dark', bevel=10)
    pf = K.at(frame((0, -78, 262), rx=90))
    pf.box((0, 0, 0), (140, 70, 12), 'yellow', bevel=4)
    stripes(pf.at(frame((0, -18, 7))), 120, 20, 6)
    pf.grille(60, 22, 4, 3, 4, 5, 'steel', 0, 14)
    for sx in (-1, 1):
        pf.bolt((sx * 62, 28, 7), UP, 3.4); pf.bolt((sx * 62, -28, 7), UP, 3.4)
    # 左右のキャタピラへの車軸
    K.lathe([(-150, 34), (150, 34)], (0, 56, 199), LT, 'steel', 24, 1.5)
    for sx in (-1, 1):
        K.lathe([(0, 54), (18, 54), (22, 46), (22, 30)], (sx * 100, 56, 199), (sx, 0, 0), 'dark', 24, 1.5)
        for i in range(8):
            a = 2 * PI * i / 8
            K.bolt((sx * 122, 56 + math.cos(a) * 38, 199 + math.sin(a) * 38), (sx, 0, 0), 3.4, 'chrome')
        # 履帯の上の黄色い箱（正面図 x 373〜465 / y 648〜690）
        b = K.at(frame((sx * 205, -60, 352)))
        b.box((0, 0, 0), (86, 78, 44), 'yellow', bevel=5)
        b.box((0, 0, 26), (54, 46, 10), 'dark', bevel=2)
        K.rivets([V((sx * 164, -100, 335)), V((sx * 246, -100, 335)), V((sx * 246, -100, 372)), V((sx * 164, -100, 372))], FWD, step=20, ins=5, r=2.4)
        K.cyl((sx * 205, -60, 330), (sx * 216, 0, 220), 11, 'dark', 12)
        piston(K, (sx * 86, -70, 285), (sx * 180, -60, 340), 8)
        hose(K, (sx * 70, 60, 290), (sx * 190, 20, 330), 26, 6)
    # 腰の旋回輪（歯のついた輪）
    K.lathe([(0, 104), (22, 104), (26, 98), (34, 98), (34, 92)], (0, 17, 285), UP, 'steel', 48, 1.2)
    for i in range(40):
        a = 2 * PI * i / 40
        K.box((math.cos(a) * 106, 17 + math.sin(a) * 106, 296), (6, 5, 14), 'dark', rot=(0, 0, math.degrees(a)), bevel=.8, seg=1)


def build_hull(K):
    K.bone = 'dr_hull'
    # ===== 胴（16 角の殻）。輪は上から =====
    TR = [R16(0, 196, -150, 150, 880), R16(0, 214, -168, 176, 858), R16(0, 222, -172, 186, 760), R16(0, 214, -166, 178, 610), R16(0, 176, -146, 140, 520)]
    K.loft(TR, 'yellow', th=12, bevel=2.4, cap=(True, False))
    for k in range(4):
        for i in range(16):
            if k >= 1 and i in (0, 1, 2):
                continue   # 前は檻と胸板で隠れる
            dress(K, TR, k, i, step=26, r=2.4)
            if i in (4, 12, 8) and k in (1, 2):
                K.seam(quad(TR, k, i), outw(TR, k, i), .5, .03, .5, .97)
    for i in (4, 6, 12, 14):
        f = face(K, TR, 1, i); f.latch(K.rng.uniform(-10, 10), 22, 9, 15); f.handle(0, -20, 18)
    for i in (5, 13):
        face(K, TR, 2, i).grille(60, 70, 6, 3, 5, 6, 'steel', 0, 10)
    for i in (8, 10):
        face(K, TR, 1, i).slot(0, 10, 30, 14)
    # 上の甲板（網と手すり）
    K.box((0, 0, 884), (360, 260, 10), 'dark', bevel=2)
    for i in range(12):
        K.box((-150 + i * 27, 0, 890), (4, 240, 3), 'steel', bevel=.6, seg=1)
    for sx in (-1, 1):
        rail(K, [(sx * 112, -160, 884), (sx * 112, -160, 916), (sx * 112, -20, 916), (sx * 112, -20, 884)])
    # ===== 胸: 運転席の左右の胸板（正面図 x 423〜542 / y 232〜423）=====
    for sx in (-1, 1):
        K.flip = sx < 0
        pts = [V(p) for p in ((84, -168, 844), (205, -168, 832), (84, -200, 820), (210, -196, 808),
                              (84, -200, 650), (214, -196, 650), (84, -168, 640), (214, -168, 640))]
        K.hull(pts, 'yellow', bevel=3)
        pq = (V((86, -201, 652)), V((210, -198, 652)), V((210, -198, 806)), V((86, -201, 818)))
        K.rivets(pq, FWD, step=22, ins=6, r=2.4)
        K.seam(pq, FWD, .02, .55, .98, .55)
        pk = K.at(K.basis(pq, FWD))
        pk.grille(54, 30, 4, 3, 4, 5, 'steel', 10, 40)
        pk.latch(-35, -30, 9, 14); pk.handle(20, -40, 20)
        # 檻の左右の柱
        K.box((196, -180, 572), (56, 44, 142), 'yellow', bevel=5)
        K.rivets([V((170, -203, 505)), V((222, -203, 505)), V((222, -203, 640)), V((170, -203, 640))], FWD, step=20, ins=6, r=2.2)
        # 肩の付け根
        K.lathe([(0, 74), (30, 74), (36, 66), (60, 66), (66, 58)], (214, -43, 701), LT, 'dark', 32, 1.5)
        for i in range(10):
            a = 2 * PI * i / 10
            K.bolt((246, -43 + math.cos(a) * 60, 701 + math.sin(a) * 60), LT, 3.4, 'chrome')
        # 肩へ行く配管（正面図で胸と肩の間）
        hose(K, (182, -190, 640), (300, -120, 600), 30, 7)
        hose(K, (196, -170, 700), (300, -80, 640), 26, 6, 'rubber', ('dark',))
        hose(K, (210, -120, 560), (320, -40, 580), 36, 8)
        hose(K, (205, 60, 640), (310, 20, 620), 20, 6)
    K.flip = False
    # 檻の枠（開口 x ±3.9 / y 11.2〜15.4）
    K.box((0, -197, 668), (390, 40, 36), 'dark', bevel=6)
    K.box((0, -197, 482), (390, 40, 36), 'dark', bevel=6)
    for sx in (-1, 1):
        K.box((sx * 172, -197, 575), (34, 40, 190), 'dark', bevel=6)
    for x in range(-160, 161, 40):
        K.bolt((x, -218, 668), FWD, 3.6, 'chrome'); K.bolt((x, -218, 482), FWD, 3.6, 'chrome')
    for z in (510, 545, 580, 615, 645):
        for sx in (-1, 1):
            K.bolt((sx * 172, -218, z), FWD, 3.6, 'chrome')
    # 檻の奥（暗い空洞、導管、補強）
    K.box((0, -150, 575), (320, 12, 170), 'black', bevel=2)
    for sx in (-1, 1):
        K.box((sx * 156, -172, 575), (12, 46, 170), 'black', bevel=1)
        for zz, d in ((520, 40), (575, 0), (630, -40)):
            K.tube([V((sx * 150, -160, zz)), V((sx * 90, -158, zz + d * .4)), V((sx * 58, -165, 597))], 6, 'steel', 8, 4, ribs=['dark'], every=3)
    for zz in (510, 640):
        K.box((0, -158, zz), (300, 10, 8), 'dark', bevel=1.5, seg=1)
    # ===== 胸の下の帯と腹（正面図 y 563〜704）=====
    K.box((0, -10, 488), (370, 300, 40), 'dark', bevel=6)
    AB = [R16(0, 140, -150, 112, 470), R16(0, 132, -146, 108, 420), R16(0, 120, -130, 100, 372), R16(0, 104, -110, 86, 345)]
    K.loft(AB, 'yellow', th=10, bevel=2.2, cap=(False, True))
    for k in range(3):
        for i in range(16):
            dress(K, AB, k, i, step=22, r=2.2)
    fa = face(K, AB, 0, 1)
    fa.box((0, -8, 2), (90, 46, 6), 'yellow2', bevel=2); fa.grille(56, 22, 3, 3, 4, 5, 'steel', 0, -8)
    stripes(face(K, AB, 1, 1).at(frame((0, 0, 1))), 70, 16, 5)
    for sx in (-1, 1):
        K.flip = sx < 0
        K.box((96, -140, 450), (34, 24, 40), 'dark', bevel=3)
        piston(K, (96, -136, 440), (90, -100, 330), 8)
        for i in range(4):
            hose(K, (44 + i * 18, -120 + i * 12, 372), (115 + i * 16, -70 + i * 22, 330), 22, 5, 'rubber' if i % 2 else 'dark')
        piston(K, (128, 60, 470), (96, 40, 330), 10)
    K.flip = False
    K.lathe([(0, 98), (40, 98), (44, 92)], (0, 17, 320), UP, 'dark', 40, 1.5)
    # 首（運転席の受け）
    K.box((0, -175, 718), (140, 60, 50), 'dark', bevel=4)
    # ===== 背中のブロック（側面図 z -2.1〜-5.8 / y 12.8〜18.4）=====
    BB = [R16(0, 186, 150, 250, 800), R16(0, 196, 150, 256, 780), R16(0, 196, 150, 256, 600), R16(0, 182, 150, 244, 552)]
    K.loft(BB, 'yellow', th=10, bevel=2.4, cap=(True, True))
    for k in range(3):
        for i in range(16):
            if i in (0, 1, 2, 3, 15):
                continue
            dress(K, BB, k, i, step=24, r=2.3)
    bk = face(K, BB, 1, 9)
    bk.box((0, 0, 1), (90, 170, 8), 'steel', bevel=3); bk.grille(66, 150, 12, 3, 5, 7, 'steel')
    for i in (8, 10):
        sk = face(K, BB, 1, i)
        sk.box((0, 0, 1.5), (60, 150, 6), 'yellow2', bevel=2.5)
        sk.latch(0, 50, 10, 16); sk.handle(0, -10, 22); sk.slot(0, -55, 30, 12)
    # 背中の梯子
    for z in range(570, 790, 26):
        K.box((150, 262, z), (36, 4, 4), 'steel', bevel=1, seg=1)
    for x in (132, 168):
        K.box((x, 262, 680), (4, 6, 230), 'steel', bevel=1, seg=1)
    # 背中の配管の束（後ろ図の胴の下）
    for sx in (-1, 1):
        for k in range(3):
            x = sx * (50 + k * 30)
            K.tube([V((x, 250, 590)), V((x, 266, 545)), V((x * .8, 210, 470)), V((x * .7, 120, 400))], 6, 'rubber' if k % 2 else 'dark', 10, 5, ribs=['steel'], every=4)
    # ===== 排気筒 2 本（正面図 x 528〜598 / 655〜722、頂 y 30）=====
    for sx in (-1, 1):
        x, y = sx * 63, 199
        prof = [(0, 42), (10, 42), (10, 34), (120, 34), (120, 38), (128, 38), (128, 34), (200, 34), (200, 38), (208, 38), (208, 34), (252, 34), (252, 42), (262, 42), (262, 30)]
        K.lathe(prof, (x, y, 775), UP, 'rust', 24, 1)
        K.lathe([(0, 28), (2, 28)], (x, y, 1037), UP, 'black', 24, 0)
        for z in (850, 960):
            K.box((x, y - 38, z), (16, 12, 26), 'dark', bevel=2)
        K.box((x, y + 30, 1040), (60, 10, 6), 'dark', rot=(-25, 0, 0), bevel=1.5)
        K.box((x, y - 30, 820), (30, 50, 60), 'dark', bevel=4)
    # タービンの台
    for sx in (-1, 1):
        K.box((sx * 180, 95, 836), (20, 104, 60), 'dark', bevel=3)
        K.box((sx * 214, 95, 852), (80, 130, 16), 'steel', bevel=3)


def build_cab(K):
    K.bone = 'dr_cab'
    CR = [R8(0, 64, -288, -208, 884, .35), R8(0, 80, -304, -204, 862, .3), R8(0, 84, -312, -200, 770, .3), R8(0, 76, -304, -200, 722, .35)]
    K.loft(CR, 'yellow', th=8, bevel=2.2, cap=(True, True))
    for k in range(3):
        for i in range(8):
            if k == 1 and i == 0:
                continue
            dress(K, CR, k, i, step=18, r=1.9, ins=5)
    # 窓の溝と 3 つの灯（y 275）
    K.box((0, -312, 792), (140, 14, 40), 'black', bevel=4)
    K.box((0, -316, 818), (170, 24, 14), 'yellow2', rot=(-20, 0, 0), bevel=3)
    for x in (-30, 0, 30):
        K.lathe([(0, 13), (4, 13), (4, 10), (2, 10)], (x, -318, 791), FWD, 'dark', 20, .6)
        K.lathe([(0, 9), (5, 8), (8, 0)], (x, -320, 791), FWD, 'lamp', 20, 0)
    # 窓の下の籠（正面図 y 205〜250）
    for x in range(-54, 55, 18):
        K.tube([V((x, -322, 768)), V((x, -324, 745)), V((x, -312, 722))], 2.4, 'steel', 6, 3)
    for z in (768, 745):
        K.cyl((-60, -323, z), (60, -323, z), 3, 'steel', 8, bevel=.5)
    for sx in (-1, 1):
        K.flip = sx < 0
        piston(K, (82, -230, 850), (78, -300, 740), 6)
        K.box((84, -262, 800), (8, 50, 34), 'black', bevel=1.5)
        K.bolt((86, -220, 760), LT, 2.4); K.bolt((86, -300, 760), LT, 2.4)
        K.box((88, -290, 840), (8, 14, 30), 'dark', bevel=1.2)
        K.tube([V((70, -214, 884)), V((70, -214, 906)), V((70, -300, 906)), V((70, -300, 884))], 2.6, 'steel', 8, 3)
    K.flip = False
    K.lathe([(0, 9), (12, 9), (14, 6), (18, 0)], (38, -250, 886), UP, 'dark', 14, .6)
    K.lathe([(0, 6), (8, 6), (10, 0)], (38, -250, 898), UP, 'lamp', 12, 0)
    K.cyl((-40, -220, 886), (-46, -210, 950), 1.6, 'steel', 6, bevel=0)


def build_core(K):
    K.bone = 'dr_core'
    c = px(CORE)
    K.lathe([(0, 74), (16, 74), (16, 0)], c + V((0, 48, 0)), FWD, 'black', 32, 1)
    K.lathe([(-6, 58), (0, 66), (6, 58), (0, 50), (-6, 58)], c + V((0, 12, 0)), FWD, 'dark', 40, .6, cap=False)
    for i in range(8):
        a = 2 * PI * i / 8
        K.box(c + V((math.cos(a) * 62, 20, math.sin(a) * 62)), (10, 22, 36), 'steel', rot=(0, math.degrees(-a), 0), bevel=1.5)
    K.lathe([(-41, 0), (-38, 18), (-28, 32), (-14, 40), (0, 41), (14, 40), (28, 32), (38, 18), (41, 0)], c, FWD, 'glow', 32, 0)
    K.lathe([(-2, 47), (2, 47)], c, FWD, 'glow', 40, 0)


def build_grille(K):
    K.bone = 'dr_grille'
    z0, z1 = 495, 657

    def bulge(x, z):
        return -197 - 82 * math.sin(PI * (z - z0) / (z1 - z0)) * (1 - .55 * (x / 175) ** 2)
    for i in range(12):
        x = -147 + i * 26.7
        K.tube([V((x, bulge(x, z0 + (z1 - z0) * t / 8), z0 + (z1 - z0) * t / 8)) for t in range(9)], 4.2, 'steel', 8, 3)
    for z in (535, 575, 618):
        K.tube([V((x, bulge(x, z) - 3, z)) for x in [-152 + 304 * t / 10 for t in range(11)]], 5.5, 'dark', 8, 3, ribs=['steel'], every=6)
    for x in (-112, 0, 112):
        K.lathe([(-16, 10), (16, 10)], (x, -199, 659), LT, 'dark', 12, 1)


def build_turbine(K):
    """原点＝タービンの中心。軸は Y（前が -Y）。"""
    K.bone = 'dr_turbine'
    loop = [(-74, 100), (-78, 112), (-72, 126), (-62, 120), (-30, 120), (-30, 125), (-24, 125), (-24, 120), (24, 120), (24, 125), (30, 125), (30, 120),
            (62, 120), (72, 126), (78, 112), (74, 100), (-74, 100)]
    K.lathe(loop, (0, 0, 0), BK, 'steel', 48, 1, cap=False)
    for yy, s in ((-76, -1), (76, 1)):
        for i in range(20):
            a = 2 * PI * i / 20
            K.bolt((math.cos(a) * 118, yy, math.sin(a) * 118), (0, s, 0), 2.8, 'chrome')
    # 後ろの静翼と軸受け
    K.lathe([(0, 30), (60, 30), (70, 24), (80, 0)], (0, -10, 0), BK, 'dark', 20, 1)
    for i in range(9):
        a = 2 * PI * i / 9
        K.box((math.cos(a) * 64, 40, math.sin(a) * 64), (72, 14, 6), 'dark', rot=(0, math.degrees(-a), 0), bevel=1, seg=1)
    # 外の帯金・手すり・台
    for sx in (-1, 1):
        K.box((sx * 124, 0, -14), (16, 120, 44), 'dark', bevel=3)
        K.bolt((sx * 133, -30, -14), (sx, 0, 0), 3); K.bolt((sx * 133, 30, -14), (sx, 0, 0), 3)
        K.tube([V((sx * 76, -56, 108)), V((sx * 86, -56, 142)), V((sx * 86, 56, 142)), V((sx * 76, 56, 108))], 2.8, 'steel', 8, 3)
    K.box((0, 0, -132), (70, 110, 40), 'dark', bevel=4)
    K.box((0, 0, -112), (110, 124, 10), 'steel', bevel=2)


def build_fan(K):
    K.bone = 'dr_fan'
    K.lathe([(0, 36), (20, 36), (34, 26), (46, 10), (50, 0)], (0, -18, 0), FWD, 'steel', 28, 1)
    K.lathe([(0, 38), (30, 38)], (0, 12, 0), FWD, 'dark', 28, .8)
    for i in range(20):
        a = 2 * PI * i / 20
        B = M.Rotation(a, 4, 'Y') @ M.Translation(V((0, -6, 66))) @ M.Rotation(math.radians(32), 4, 'Z')
        K.at(B).box((0, 0, 0), (22, 3, 62), 'grey', bevel=.6, seg=1)
    K.lathe([(-6, 98), (6, 98), (6, 94), (-6, 94), (-6, 98)], (0, -4, 0), FWD, 'dark', 40, .6, cap=False)


def build_shoulder(K, s):
    """肩の装甲。s=-1 が右（03 の数字）、+1 が左。"""
    K.bone = 'dr_shoulder_L' if s > 0 else 'dr_shoulder_R'
    cx = s * 352
    SR = [RS(cx - s * 6, 92, -130, 30, 884, 2.2), RS(cx - s * 2, 132, -176, 72, 862, 2.5), RS(cx + s * 4, 150, -196, 90, 800, 2.8),
          RS(cx + s * 10, 156, -200, 94, 690, 2.8), RS(cx + s * 16, 150, -194, 90, 590, 2.6)]
    K.loft(SR, 'yellow', th=12, bevel=2.6, cap=(True, False))
    for k in range(4):
        for i in range(16):
            dress(K, SR, k, i, step=24, r=2.5)
            if k == 2 and i in (2, 6, 10, 14):
                K.seam(quad(SR, k, i), outw(SR, k, i), .5, .04, .5, .96)
            if k == 3:
                K.seam(quad(SR, k, i), outw(SR, k, i), .02, .7, .98, .7)
    # 上の板と、外側の斜めの板
    K.lathe([(0, 70), (6, 70), (8, 60)], (cx - s * 6, -50, 884), UP, 'yellow2', 24, 2)
    # 前と後ろの縞
    stripes(face(K, SR, 3, 1).at(frame((0, -20, 7))), 90, 40, 4)
    stripes(face(K, SR, 3, 3 if s > 0 else 15).at(frame((0, -20, 7))), 110, 40, 4)
    stripes(face(K, SR, 3, 9).at(frame((0, -20, 7))), 90, 36, 4)
    if s < 0:
        tk = face(K, SR, 1, 1)
        text(tk, '03', 66, x=-30, y=10, z=4, depth=2.4)
        tk.handle(70, 20, 20)
    else:
        face(K, SR, 1, 2).grille(24, 56, 5, 2, 4, 5, 'steel', 0, 4)
        face(K, SR, 1, 0).latch(0, 0, 10, 16)
    # 外の面の放熱口・留め金・取っ手
    face(K, SR, 1, 5 if s > 0 else 13).grille(60, 70, 6, 3, 5, 6, 'steel', 0, 4)
    face(K, SR, 2, 4 if s > 0 else 14).latch(0, 10, 10, 16)
    face(K, SR, 2, 6 if s > 0 else 12).handle(0, 0, 22)
    face(K, SR, 1, 9).grille(24, 56, 5, 2, 4, 5, 'steel', 30, 4)
    # 上の手すりと、下の縁
    rail(K, [(cx - s * 40, -130, 884), (cx - s * 40, -130, 916), (cx - s * 40, 20, 916), (cx - s * 40, 20, 884)])
    K.lathe([(0, 152), (14, 152), (16, 140)], (cx + s * 16, -52, 596), DN, 'dark', 16, 3)


def build_uarm(K, s):
    K.bone = 'dr_uarm_L' if s > 0 else 'dr_uarm_R'
    sh = px((s * SHOULDER[0], SHOULDER[1], SHOULDER[2]))
    el = px((s * ELBOW[0], ELBOW[1], ELBOW[2]))
    a = sh + V((s * 60, 0, -40))
    K.lathe([(-50, 52), (50, 52)], a, LT, 'dark', 28, 2)
    K.lathe([(-56, 30), (56, 30)], a, LT, 'chrome', 16, 1)
    d = el - a
    K.cyl(a, el, 44, 'steel', 20, bevel=2)
    for k in range(7):
        K.lathe([(-10, 56), (-6, 60), (6, 60), (10, 56)], a.lerp(el, .12 + k * .12), d, 'dark', 24, 1.2)
    for dz in (-34, 34):
        piston(K, a + V((0, dz, 12)), el + V((0, dz, 40)), 11)
    hose(K, a + V((-s * 20, -40, 0)), el + V((-s * 26, -36, 20)), 20, 6)
    hose(K, a + V((-s * 10, 38, 10)), el + V((-s * 20, 40, 26)), 26, 5, 'rubber', ('dark',))
    # 上腕の外の小さな装甲
    ak = K.at(K.basis((a + V((s * 34, -40, -10)), el + V((s * 34, -40, 40)), el + V((s * 34, 40, 40)), a + V((s * 34, 40, -10))), (s, 0, 0)))
    ak.box((0, 0, 2), (60, 70, 10), 'yellow', bevel=3)
    for bx in (-20, 20):
        for by in (-24, 24):
            ak.bolt((bx, by, 8), UP, 2.6)
    K.lathe([(-55, 50), (55, 50)], el, LT, 'dark', 28, 2)
    K.lathe([(-62, 22), (62, 22)], el, LT, 'chrome', 16, 1)
    for sx in (-1, 1):
        for i in range(8):
            ang = 2 * PI * i / 8
            K.bolt(el + V((sx * 56, math.cos(ang) * 38, math.sin(ang) * 38)), (sx, 0, 0), 2.8, 'chrome')


def build_drill_arm(K):
    K.bone = 'dr_drill_arm'      # 原点＝肘、ドリルは -Z へ
    K.box((0, 0, -12), (86, 92, 70), 'dark', bevel=6)
    DR = [R8(0, 134, -134, 134, 6, .42), R8(0, 150, -150, 150, -10, .42), R8(0, 150, -150, 150, -118, .42), R8(0, 140, -140, 140, -132, .42)]
    K.loft(DR, 'yellow', th=12, bevel=2.4, cap=(True, True))
    for i in range(8):
        dress(K, DR, 1, i, step=22, r=2.5, ins=6)
        f = face(K, DR, 1, i)
        f.box((0, 0, 1.5), (84, 84, 5), 'yellow2', bevel=2)
        if i % 2 == 0:
            f.latch(0, 18, 9, 14)
        else:
            f.slot(0, -14, 30, 10)
    K.lathe([(0, 158), (16, 158), (16, 150)], (0, 0, -134), DN, 'dark', 8, 2)
    K.lathe([(0, 136), (12, 136), (14, 128)], (0, 0, 6), UP, 'dark', 8, 2)
    for sx in (-1, 1):
        piston(K, (sx * 40, -40, 60), (sx * 70, -80, -30), 9)


def build_drill(K):
    K.bone = 'dr_drill'          # 原点＝回転の付け根、-Z へ 8.2 単位
    L = 430
    K.lathe([(0, 132), (30, 132), (34, 124), (38, 118)], (0, 0, -2), DN, 'dark', 40, 2)
    for i in range(12):
        a = 2 * PI * i / 12
        K.bolt((math.cos(a) * 114, math.sin(a) * 114, -36), DN, 3.6, 'chrome')
    K.lathe([(0, 104), (L - 30, 14)], (0, 0, -30), DN, 'drill', 32, 0)
    K.lathe([(0, 15), (36, 0)], (0, 0, -L), DN, 'steel', 16, 0)
    # ねじの羽根（外へ下がる板、6 巻き）
    t = bmesh.new(); turns, steps = 6.0, 240; rings = []
    for i in range(steps + 1):
        u = i / steps; a = 2 * PI * turns * u
        z = -26 - (L - 48) * u
        r_in = (104 + (14 - 104) * ((-z - 30) / (L - 30))) * .9
        r_out = 156 - 132 * u
        drop = 36 * (1 - u * .55); th = 14
        c, s_ = math.cos(a), math.sin(a)
        rings.append([t.verts.new((c * r_in, s_ * r_in, z + th)), t.verts.new((c * r_out, s_ * r_out, z + th - drop)),
                      t.verts.new((c * r_out, s_ * r_out, z - drop)), t.verts.new((c * r_in, s_ * r_in, z))])
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(4):
            k = (j + 1) % 4
            t.faces.new((r0[j], r0[k], r1[k], r1[j]))
    t.faces.new(list(reversed(rings[0]))); t.faces.new(rings[-1])
    K.add(t, 'drill')
    for i in range(0, steps, 8):
        u = i / steps; a = 2 * PI * turns * u
        z = -26 - (L - 48) * u - 36 * (1 - u * .55); r_out = 156 - 132 * u
        K.box((math.cos(a) * (r_out + 2), math.sin(a) * (r_out + 2), z), (12, 14, 12), 'steel', rot=(0, 0, math.degrees(a)), bevel=1.6, seg=1)


def build_claw_arm(K):
    K.bone = 'dr_claw_arm'       # 原点＝肘、手首は -Z へ 3.9 単位
    K.box((0, 0, -12), (86, 92, 70), 'dark', bevel=6)
    CR = [RS(10, 118, -118, 118, 0, 3), RS(10, 128, -128, 128, -16, 3), RS(10, 128, -128, 128, -140, 3), RS(10, 116, -116, 116, -158, 3)]
    K.loft(CR, 'yellow', th=12, bevel=2.4, cap=(True, True))
    for k in range(3):
        for i in range(16):
            dress(K, CR, k, i, step=22, r=2.4, ins=6)
    f1 = face(K, CR, 1, 1)
    stripes(f1.at(frame((0, -40, 2))), 150, 24, 6)
    f1.grille(40, 36, 4, 3, 4, 5, 'steel', -40, 24); f1.latch(40, 24, 9, 14)
    f5 = face(K, CR, 1, 5)
    f5.box((0, 0, 1.5), (80, 90, 5), 'yellow2', bevel=2); f5.handle(0, 30, 20)
    face(K, CR, 1, 9).slot(0, 0, 40, 14)
    face(K, CR, 1, 13).latch(0, 0, 10, 15)
    K.lathe([(0, 116), (24, 120), (28, 110)], (0, 0, -160), DN, 'dark', 24, 2)
    K.lathe([(0, 44), (34, 44)], (0, 0, -150), DN, 'steel', 20, 1.2)
    for (x, z) in FINGERS:
        piston(K, (x / KPX * .55, -z / KPX * .55, -110), (x / KPX, -z / KPX, -165), 7)
    rail(K, [(-60, 98, -10), (-60, 108, 20), (70, 108, 20), (70, 98, -10)])


def build_finger(K):
    K.bone = 'dr_finger'         # 原点＝蝶番。-Z へ伸び、先は -Y（爪の中心）へ曲がる
    K.lathe([(-34, 32), (34, 32)], (0, 0, 0), LT, 'dark', 20, 1.5)
    K.lathe([(-40, 14), (40, 14)], (0, 0, 0), LT, 'chrome', 12, .8)
    secs = [(-12, 46, 44, 6), (-120, 52, 50, 4), (-225, 47, 44, -20), (-310, 34, 32, -46), (-368, 16, 15, -72), (-396, 4, 4, -88)]
    rings = []
    for z, w, d, yc in secs:
        rings.append([V((w * x, yc + d * y, z)) for x, y in [(-.7, -1), (.7, -1), (1, -.5), (1, .5), (.7, 1), (-.7, 1), (-1, .5), (-1, -.5)]])
    K.loft(rings, 'drill', th=0, bevel=1.6)
    for k in range(3):
        for i in (4, 2, 6):
            dress(K, rings, k, i, step=20, r=2.2, ins=5)
    # 外側の黄色い装甲と、背の筋、内側の歯
    ok = K.at(K.basis((rings[2][4], rings[2][5], rings[0][5], rings[0][4]), BK))
    ok.box((0, 0, 3), (92, 200, 10), 'yellow', bevel=3)
    ok.box((0, 0, 8), (64, 160, 4), 'yellow2', bevel=1.5)
    for bx in (-24, 24):
        for by in (-60, 60):
            ok.bolt((bx, by, 10), UP, 2.6)
    K.tube([V((0, 52, -20)), V((0, 56, -140)), V((0, 42, -240)), V((0, 14, -320)), V((0, -22, -370))], 5, 'steel', 8, 4)
    for z, y in ((-150, -48), (-205, -62), (-255, -76), (-305, -90)):
        K.box((0, y, z), (62, 16, 16), 'steel', rot=(35, 0, 0), bevel=2, seg=1)


def build():
    MT = mats()
    K = Kit()
    build_track(K)
    build_pelvis(K)
    build_hull(K)
    build_cab(K)
    build_core(K)
    build_grille(K)
    build_turbine(K)
    build_fan(K)
    for s in (-1, 1):
        build_shoulder(K, s)
        build_uarm(K, s)
    build_drill_arm(K)
    build_drill(K)
    build_claw_arm(K)
    build_finger(K)
    # 部品の原点（画素）。ここに書いていない部品は 0 を原点にして書いてある
    origins = {
        'dr_hull': px(WAIST), 'dr_cab': px(CAB), 'dr_core': px(CORE), 'dr_grille': px(GRILLE),
        'dr_shoulder_R': px((-SHOULDER[0], SHOULDER[1], SHOULDER[2])), 'dr_shoulder_L': px(SHOULDER),
        'dr_uarm_R': px((-SHOULDER[0], SHOULDER[1], SHOULDER[2])), 'dr_uarm_L': px(SHOULDER),
    }
    for name, b in K.b.items():
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=.05)
        o = origins.get(name, V((0, 0, 0)))
        bmesh.ops.transform(b, matrix=M.Scale(KPX, 4) @ M.Translation(-V(o)), verts=b.verts)
        me = bpy.data.meshes.new(name); b.to_mesh(me); b.free()
        mi = [p.material_index for p in me.polygons]
        used = sorted(set(mi)); remap = {old: new for new, old in enumerate(used)}
        for i in used:
            me.materials.append(MT[kit.MATS[i]])
        me.polygons.foreach_set('material_index', [remap[i] for i in mi])
        me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(50))
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        w = ob.modifiers.new('w', 'WEIGHTED_NORMAL'); w.weight = 100; w.keep_sharp = True
        bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier='w')
        print('PIECE', name, len(me.polygons))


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
