"""ヴェスパー（剣士型の人型）。三面図 /mnt/project-files/concept-art/bosses/vesper-{front,side-right,back}-draft.png の画素を
単位に、07号機 手作り版と同じ道具（kit.py）で組む。座標は画素（X: 機体の左が+、Y: 後ろが+、Z: 地面から上）。
白い装甲＋紫の装甲と布＋黒い骨格＋シアンの光。背中に上へ伸びる推進翼 2 枚、肩から左右 2 枚のぼろぼろのマント、
腰に花びらのように重なる草摺、右手に光の剣。部品の原点は src/bosses/vesper.js の関節（Group）に合わせてある。"""
import math
import bmesh
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit
from kitx import RS, quad, outw, face, plate, piston, rail, onface, finalize, mats as kmats
from lib import xform

PI = math.pi
KPX = 0.0138
AO_DIST = 2.0
EDGE_R = 0.07
NOISE = 2.5
WEAR = 0.55
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

HIPS_Y = 10.2
HIP = (1.25, -0.5, 0)
KNEE = (0, -4.4, 0)
TORSO = (0, 0.9, 0)
CHEST = (0, 1.8, 0)
SHOULDER = (2.9, 2.2, 0)
ELBOW = (0, -3.2, 0)
HAND = (0, -2.3, 0)
GRIP = (0, -0.5, 0)
BLADE = (0, 0, 1.4)
BLADE_LEN = 10.6
HEAD = (0, 3.4, 0.1)
CAPE = (0, 2.6, -1.5)
WING = (1.3, 1.8, -1.3)
WING_ROT = (-0.2, 0, -0.57)
PLATE = (2.2, 1.6, 1.05)
P = lambda u: u / KPX   # ゲームの長さ → 画素

# 役割 → 色（yellow=白い装甲、yellow2=紫の装甲、grey=紫の布、rust=濃い紫の縁、glow=シアン、lamp=青）
COL = dict(yellow=0xd9d5cd, yellow2=0x4c3d60, dark=0x1d1c22, steel=0x56575e, grey=0x45345a, rust=0x35283f, rubber=0x18171b,
           black=0x0b0a0d, glow=0x5fe2ff, chrome=0x9a9ca6, tread=0x2b2932, drill=0x6b6d76, lamp=0x4a8cff)


def strip(K, a, b, w=4, mat='glow', out=FWD, d=3):
    a, b = V(a), V(b); dv = b - a; o = V(out)
    x = dv.normalized(); z = o - x * o.dot(x); z.normalize(); y = z.cross(x)
    B = M(((x.x, y.x, z.x, (a.x + b.x) / 2), (x.y, y.y, z.y, (a.y + b.y) / 2), (x.z, y.z, z.z, (a.z + b.z) / 2), (0, 0, 0, 1)))
    K.at(B).box((0, 0, 0), (dv.length, w, d), mat, bevel=.6, seg=1)


def leaf(K, root, tip, W, out, th=8, mat='yellow', mid=.55, wmid=.45, ridge=None):
    """根元の幅 W から先がとがる板（草摺・肩の花びら）。out は外向き。"""
    r, t, o = V(root), V(tip), V(out).normalized()
    d = (t - r); a = d.cross(o).normalized()
    m = r + d * mid
    pts = [r - a * W / 2, r + a * W / 2, m + a * W * wmid, t, m - a * W * wmid]
    plate(K, pts, th, o, mat, 2)
    if ridge:
        q = [p + o * 2 for p in (r - a * W * .16, r + a * W * .16, m + a * W * .1, t + (r - t) * .12, m - a * W * .1)]
        plate(K, q, 3, o, ridge, 1)
    for p in (r.lerp(m, .3) + a * W * .32, r.lerp(m, .3) - a * W * .32):
        K.bolt(p + o * 1, o, 2.2, 'steel')


def sheet(K, Pf, nu, nv, th, mat):
    """Pf(u, v) の曲面に厚みをつけた布（マント）。"""
    t = bmesh.new(); e = 1e-3
    def nrm(u, v):
        du = Pf(min(u + e, 1), v) - Pf(max(u - e, 0), v); dv = Pf(u, min(v + e, 1)) - Pf(u, max(v - e, 0))
        return du.cross(dv).normalized()
    A = [[t.verts.new(Pf(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    B = [[t.verts.new(Pf(i / nu, j / nv) - nrm(i / nu, j / nv) * th) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            t.faces.new((A[j][i], A[j][i + 1], A[j + 1][i + 1], A[j + 1][i]))
            t.faces.new((B[j][i], B[j + 1][i], B[j + 1][i + 1], B[j][i + 1]))
    for j in range(nv):
        for i in (0, nu):
            t.faces.new((A[j][i], A[j + 1][i], B[j + 1][i], B[j][i]))
    for i in range(nu):
        for j in (0, nv):
            t.faces.new((A[j][i], B[j][i], B[j][i + 1], A[j][i + 1]))
    K.add(t, mat, 0)


# ---------- 腰と草摺 ----------
def build_pelvis(K):
    K.bone = 'ves_pelvis'   # 原点は腰（地面から 739 画素）
    R = [RS(0, 56, -44, 42, -50, 2.2), RS(0, 72, -52, 50, -10, 2.4), RS(0, 70, -50, 48, 30, 2.4)]
    K.loft(R, 'dark', th=0, bevel=1.5)
    # 帯（白）と前の留め具（シアン）
    K.loft([RS(0, 76, -56, 54, z, 2.6) for z in (8, 34)], 'yellow', th=6, bevel=1.5)
    K.loft([RS(0, 77, -57, 55, z, 2.6) for z in (14, 28)], 'rust', th=0, bevel=.6)
    K.lathe([(0, 16), (4, 14), (7, 0)], (0, -58, 21), FWD, 'dark', 12, .6)
    K.lathe([(0, 8), (3, 6), (4, 0)], (0, -64, 21), FWD, 'glow', 10, 0)
    # 股の板
    plate(K, [(-30, -46, -20), (30, -46, -20), (16, -40, -80), (0, -36, -96), (-16, -40, -80)], 10, FWD, 'yellow2', 2)
    # 草摺: 前は白い長い板、その両脇に紫、外へ白と紫が広がる。後ろは短い板
    leaf(K, (0, -66, 20), (0, -90, -240), 96, (0, -1, -.12), 9, 'yellow', ridge='yellow')
    for s in (-1, 1):
        leaf(K, (s * 46, -62, 18), (s * 110, -84, -220), 78, (s * .3, -1, -.15), 8, 'yellow2', ridge='rust')
        leaf(K, (s * 66, -50, 22), (s * 190, -80, -236), 92, (s * .7, -.8, -.15), 9, 'yellow', ridge='yellow')
        leaf(K, (s * 80, -14, 20), (s * 250, -30, -200), 80, (s * 1, -.25, -.2), 8, 'yellow2', ridge='rust')
        leaf(K, (s * 76, 24, 20), (s * 200, 60, -190), 80, (s * .8, .6, -.2), 8, 'yellow', ridge='yellow')
        leaf(K, (s * 36, 52, 18), (s * 70, 78, -160), 58, (s * .3, 1, -.15), 8, 'yellow2')
    for s in (-1, 1):
        K.lathe([(-8, 30), (8, 30)], (s * 90, 0, -36), LT, 'steel', 20, 1)


# ---------- 脚 ----------
def build_thigh(K):
    K.bone = 'ves_thigh'   # 原点は股関節。膝まで 319
    K.lathe([(-34, 0), (-26, 26), (0, 36), (26, 26), (34, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    TR = [RS(0, 50, -48, 48, -20, 2.4), RS(0, 56, -56, 52, -110, 2.4), RS(0, 46, -50, 46, -230, 2.3), RS(0, 38, -40, 40, -300, 2.2)]
    K.loft(TR, 'dark', th=0, bevel=1.4)
    plate(K, [(-46, -56, -40), (46, -56, -40), (50, -62, -150), (36, -54, -260), (0, -50, -290), (-36, -54, -260), (-50, -62, -150)], 12, FWD, 'yellow', 2.4)
    plate(K, [(-20, -62, -70), (20, -62, -70), (16, -64, -200), (0, -64, -230), (-16, -64, -200)], 4, FWD, 'yellow2', 1.2)
    for s in (-1, 1):
        plate(K, [(s * 56, -40, -50), (s * 56, 44, -60), (s * 60, 36, -200), (s * 48, -36, -230)], 10, (s, 0, 0), 'yellow', 2)
        strip(K, (s * 61, -20, -110), (s * 61, -20, -170), 5, 'glow', (s, 0, 0))
        K.rivets([(s * 57, -34, -60), (s * 57, 38, -66), (s * 59, 30, -190), (s * 50, -30, -220)], (s, 0, 0), step=26, ins=7, r=2)
    piston(K, (0, 46, -30), (0, 44, -280), 9)
    K.rivets([(-46, -56, -40), (46, -56, -40), (50, -62, -150), (-50, -62, -150)], FWD, step=24, ins=7, r=2)
    K.lathe([(-40, 30), (40, 30)], (0, 0, -319), LT, 'dark', 20, 1.5)


def build_shin(K):
    K.bone = 'ves_shin'   # 原点は膝。地面は -384
    g = -384
    for s in (-1, 1):
        K.lathe([(0, 26), (6, 24), (9, 12)], (s * 40, 0, 0), (s, 0, 0), 'steel', 16, .6)
    # 膝当て（上がとがる）
    plate(K, [(-34, -50, -50), (34, -50, -50), (28, -60, 0), (0, -64, 44), (-28, -60, 0)], 14, FWD, 'yellow', 2.4)
    SH = [RS(0, 44, -48, 44, -30, 2.2), RS(0, 54, -56, 70, -110, 2.2), RS(0, 44, -46, 54, -210, 2.2), RS(0, 34, -36, 38, -290, 2.1),
          RS(0, 32, -34, 34, -330, 2.0)]
    K.loft(SH, 'yellow', th=8, bevel=2, cap=(True, True))
    for k in range(4):
        for i in range(16):
            if i % 3 == 0:
                K.rivets(quad(SH, k, i), outw(SH, k, i), step=20, ins=5, r=1.8, skip=.4)
    # 前の紫の筋、すねのシアンの光（三面図の膝下の青い光）
    plate(K, [(-12, -58, -120), (12, -58, -120), (8, -48, -280), (-8, -48, -280)], 4, FWD, 'yellow2', 1)
    for s in (-1, 1):
        K.hull([V(p) for p in ((s * 40, -30, -40), (s * 52, -40, -60), (s * 58, -36, -120), (s * 44, -30, -110), (s * 46, -20, -70))], 'rust', 1.2)
        strip(K, (s * 50, -46, -54), (s * 56, -40, -110), 7, 'glow', (s * .6, -.8, 0), 4)
        leaf(K, (s * 50, 20, -40), (s * 86, 60, -170), 46, (s, .3, 0), 7, 'yellow2')
    # 足（先のとがった鉄靴）
    K.hull([V(p) for p in ((-36, -24, g), (36, -24, g), (-30, -110, g), (30, -110, g), (0, -158, g), (-34, 52, g), (34, 52, g),
                           (-30, 40, g + 46), (30, 40, g + 46), (-30, -30, g + 60), (30, -30, g + 60), (-20, -100, g + 26), (20, -100, g + 26), (0, -140, g + 10))], 'yellow', 3)
    K.box((0, -40, g + 6), (74, 210, 12), 'dark', bevel=3)
    K.hull([V(p) for p in ((-16, 50, g + 10), (16, 50, g + 10), (0, 86, g + 4), (0, 60, g + 40))], 'yellow2', 1.5)
    plate(K, [(-16, -60, g + 50), (16, -60, g + 50), (10, -120, g + 26), (-10, -120, g + 26)], 4, (0, -.5, 1), 'yellow2', 1)
    K.rivets([(-30, -30, g + 60), (30, -30, g + 60), (30, -100, g + 30), (-30, -100, g + 30)], (0, -.5, 1), step=20, ins=6, r=1.8)


# ---------- 胴 ----------
def build_waist(K):
    K.bone = 'ves_waist'   # 原点は胴（804）。胸まで 131
    for i, z in enumerate((6, 40, 74, 108)):
        K.loft([RS(0, 46 + i * 3, -40, 36, z + d, 2.4) for d in (-10, 12)], 'dark', th=0, bevel=2)
        K.loft([RS(0, 48 + i * 3, -42, 37, z + d, 2.4) for d in (-4, 6)], 'yellow' if i % 2 else 'yellow2', th=0, bevel=1)
    K.cyl((0, 0, -10), (0, 0, 132), 30, 'steel', 16)
    # 腹の白い竜骨（胸の弱点から下へ伸びる V）
    plate(K, [(-26, -48, 120), (26, -48, 120), (10, -50, 40), (0, -52, 10), (-10, -50, 40)], 8, FWD, 'yellow', 1.6)


def build_chest(K):
    K.bone = 'ves_chest'   # 原点は胸（935）。弱点の光は前の (0, -88, 116)
    CH = [RS(0, 54, -42, 40, -4, 2.4), RS(0, 84, -62, 50, 60, 2.6), RS(0, 128, -80, 58, 120, 2.8), RS(0, 142, -74, 62, 165, 2.8),
          RS(0, 122, -56, 56, 200, 2.6), RS(0, 70, -40, 40, 228, 2.4)]
    K.loft(CH, 'yellow2', th=10, bevel=2, cap=(True, True))
    for k in range(5):
        for i in range(16):
            if i % 4 == 2:
                K.rivets(quad(CH, k, i), outw(CH, k, i), step=22, ins=6, r=2, skip=.4)
    # 鎖骨と首まわりの白い襟
    for s in (-1, 1):
        plate(K, [(s * 20, -58, 200), (s * 120, -56, 196), (s * 130, -40, 226), (s * 40, -36, 246)], 10, (0, -1, .6), 'yellow', 2)
        plate(K, [(s * 40, -20, 230), (s * 70, 20, 236), (s * 60, 40, 290), (s * 34, 0, 280)], 8, (s, -.3, .3), 'yellow', 1.6)
        # 脇の白い板（胸の両脇から背中へ）
        plate(K, [(s * 130, -60, 120), (s * 142, -10, 110), (s * 136, 40, 150), (s * 126, -50, 180)], 10, (s, 0, 0), 'yellow', 2)
        K.rivets([(s * 131, -56, 126), (s * 142, -10, 116), (s * 137, 36, 150), (s * 128, -46, 176)], (s, 0, 0), step=22, ins=6, r=2)
    # 弱点まわりの黒い枠と光の筋（V 字）
    K.lathe([(0, 46), (6, 46), (10, 36), (12, 0)], (0, -70, 116), FWD, 'dark', 24, 1)
    for s in (-1, 1):
        strip(K, (s * 34, -82, 92), (s * 70, -76, 46), 4, 'glow', (s * .2, -1, -.3))
        strip(K, (s * 40, -80, 142), (s * 96, -72, 176), 4, 'glow', (s * .2, -1, .2))
    # 背中: 黒い背骨と放熱口、翼の付け根
    K.box((0, 60, 120), (70, 24, 200), 'dark', bevel=5)
    b = onface(K, (0, 72, 130), BK); b.grille(44, 80, 6, 3, 4, 5, 'steel', 0, 0)
    for s in (-1, 1):
        K.box((s * 94, 70, 130), (70, 50, 70), 'dark', bevel=6)
        K.lathe([(0, 26), (10, 26), (14, 18)], (s * 94, 92, 130), BK, 'steel', 16, 1)


def build_core(K):
    K.bone = 'ves_core'   # 原点は胸（935）
    c = V((0, -88, 116))
    K.lathe([(-28, 0), (-26, 12), (-18, 22), (0, 28), (18, 22), (26, 12), (28, 0)], c + V((0, 6, 0)), FWD, 'glow', 24, 0)
    for i in range(6):
        a = 2 * PI * i / 6 + PI / 6
        d = V((math.cos(a), 0, math.sin(a)))
        K.hull([c + d * 26 + V((0, -6, 0)), c + d * 46 + V((0, 4, 0)), c + d * 30 + V((0, 6, 0)) + V((-d.z, 0, d.x)) * 8, c + d * 30 + V((0, 6, 0)) - V((-d.z, 0, d.x)) * 8], 'dark', 1)


def build_plate(K, s):
    """胸の弱点を覆う胸板（外の端が蝶番）。原点は蝶番 (±159, -76, 1051)。"""
    K.bone = 'ves_plate_L' if s > 0 else 'ves_plate_R'
    K.flip = s < 0
    pts = [(0, 0, -60), (0, -8, 70), (-60, -22, 84), (-112, -30, 40), (-128, -26, -10), (-96, -14, -54)]
    plate(K, pts, 14, (0, -1, 0), 'yellow', 3)
    plate(K, [(-20, -24, -40), (-20, -30, 50), (-70, -38, 56), (-100, -36, 10), (-80, -28, -36)], 4, (0, -1, 0), 'yellow', 1.4)
    K.rivets([(-10, -16, -46), (-10, -22, 60), (-90, -40, 40), (-100, -34, -36)], FWD, step=22, ins=8, r=2)
    strip(K, (-110, -34, 30), (-60, -32, 70), 3.5, 'glow', FWD)
    K.cyl((4, 0, -50), (4, 0, 60), 8, 'steel', 12)
    K.flip = False


def build_head(K):
    K.bone = 'ves_head'   # 原点は頭（1181）
    HR = [RS(0, 24, -36, 30, -24, 2.2), RS(0, 32, -46, 38, 12, 2.4), RS(0, 32, -46, 38, 44, 2.4), RS(0, 24, -34, 32, 68, 2.2), RS(0, 10, -14, 16, 82, 2)]
    K.loft(HR, 'yellow', th=0, bevel=1.8)
    # 顔の V 字の黒い面と目の光
    K.hull([V(p) for p in ((-30, -40, 34), (30, -40, 34), (0, -52, -30), (-22, -46, 10), (22, -46, 10), (0, -44, 40))], 'dark', 1.2)
    strip(K, (-22, -50, 18), (0, -55, 6), 3.5, 'glow', FWD)
    strip(K, (22, -50, 18), (0, -55, 6), 3.5, 'glow', FWD)
    strip(K, (0, -50, 50), (0, -38, 82), 3, 'glow', (0, -1, .5))
    # 頬当て（紫）、とさか（中央に長い角、左右と後ろに細い角）
    for s in (-1, 1):
        plate(K, [(s * 30, -30, -24), (s * 34, 10, -20), (s * 36, 20, 30), (s * 32, -36, 30)], 6, (s, 0, 0), 'yellow2', 1.2)
        K.hull([V(p) for p in ((s * 14, -6, 60), (s * 26, 6, 58), (s * 20, 0, 76), (s * 46, 16, 170))], 'yellow', .8)
        K.hull([V(p) for p in ((s * 22, 18, 50), (s * 30, 30, 46), (s * 26, 26, 64), (s * 62, 52, 130))], 'yellow2', .6)
    K.hull([V(p) for p in ((-8, -20, 70), (8, -20, 70), (0, -10, 90), (0, 0, 192), (-6, 6, 76), (6, 6, 76))], 'yellow', .8)
    K.hull([V(p) for p in ((-6, 20, 70), (6, 20, 70), (0, 30, 84), (0, 70, 160))], 'yellow', .6)
    K.cyl((0, 6, -80), (0, 6, -20), 22, 'dark', 14)


def build_cape(K):
    """肩の後ろから垂れる左右 2 枚のマント。原点は (0, 109, 1123)。裾はぎざぎざに裂けている。"""
    K.bone = 'ves_cape'
    for s in (-1, 1):
        def Pf(u, v, s=s):
            jag = 1 - .10 * abs(math.sin(u * PI * 7.3 + s)) - .06 * abs(math.sin(u * PI * 17.1 + 2 * s)) - .05 * (1 - u)
            vv = v * jag
            x = s * ((30 + 150 * u) * (1 - vv) + (50 + 300 * u) * vv)
            y = -10 + 30 * math.sin(PI * u) * (1 - vv) + (60 + 70 * u) * vv ** 1.3 - 60 * u * vv * (1 - vv) * 2 + 16 * math.sin(u * PI * 5) * vv
            z = -10 * u - 690 * vv
            return V((x, y, z))
        sheet(K, Pf, 28, 20, 7, 'grey')
        # 肩の留め具（紫の装甲と丸い金具）
        K.box((s * 100, -6, -6), (150, 30, 24), 'yellow2', bevel=4)
        K.lathe([(0, 18), (6, 16), (8, 8)], (s * 60, -22, -6), FWD, 'steel', 14, .6)


def build_thruster(K):
    """背中から上へ伸びる推進翼。原点は付け根、+Z 方向へ 390。下の端に噴射口。"""
    K.bone = 'ves_thruster'
    L = 390
    secs = [(-30, 26, 16), (0, 34, 20), (120, 46, 24), (250, 40, 20), (340, 22, 12), (390, 2, 3)]
    rings = [[V((x * w, y * d, z)) for x, y in ((0, -1.2), (1, -.3), (1, .4), (0, 1), (-1, .4), (-1, -.3))] for z, w, d in secs]
    K.loft(rings, 'yellow2', th=0, bevel=2)
    # 光の溝（前の面）と縁の白い板
    strip(K, (0, -27, 40), (0, -30, 300), 12, 'glow', FWD, 4)
    K.box((0, -24, 170), (22, 6, 280), 'dark', bevel=1.5)
    for s in (-1, 1):
        plate(K, [(s * 34, -8, 0), (s * 46, -8, 120), (s * 40, -6, 250), (s * 22, -4, 340), (s * 28, 6, 250), (s * 36, 6, 120)], 6, (s, 0, 0), 'yellow', 1.4)
    K.rivets([(-30, -24, 20), (30, -24, 20), (30, -24, 300), (-30, -24, 300)], FWD, step=26, ins=6, r=2)
    # 付け根の黒い金具と噴射口
    K.box((0, 0, -10), (60, 50, 60), 'dark', bevel=5)
    K.lathe([(0, 22), (8, 22), (26, 16), (30, 12)], (0, 0, -36), DN, 'steel', 16, .8)
    K.lathe([(0, 12), (3, 12)], (0, 0, -64), DN, 'glow', 14, 0)


# ---------- 腕 ----------
def build_upperarm(K, s):
    K.bone = 'ves_upperarm_L' if s > 0 else 'ves_upperarm_R'
    K.flip = s < 0
    K.lathe([(-36, 0), (-28, 26), (0, 36), (28, 26), (36, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    K.loft([RS(0, 28, -28, 28, z, 2.2) for z in (-20, -120, -220)], 'dark', th=0, bevel=1.4)
    # 肩当て: 丸い殻の外側に、下へとがる白い花びらを重ねる
    SP = [RS(16, 36, -40, 40, 86, 2.0), RS(20, 72, -68, 64, 66, 2.0), RS(24, 88, -78, 74, 26, 2.1), RS(26, 84, -76, 70, -20, 2.1)]
    K.loft(SP, 'yellow', th=10, bevel=2.4, cap=(True, False))
    for k in range(3):
        for i in range(16):
            if i % 3 == 1:
                K.rivets(quad(SP, k, i), outw(SP, k, i), step=22, ins=6, r=2.2, skip=.4)
    leaf(K, (86, -40, 20), (120, -60, -90), 64, (1, -.5, -.2), 9, 'yellow', ridge='yellow')
    leaf(K, (94, 10, 10), (136, 16, -104), 70, (1, 0, -.2), 9, 'yellow', ridge='yellow')
    leaf(K, (84, 52, 16), (118, 80, -84), 60, (1, .6, -.2), 9, 'yellow2', ridge='rust')
    leaf(K, (30, -74, 10), (40, -88, -70), 60, (.2, -1, -.2), 8, 'yellow2')
    f = onface(K, (100, 0, 30), LT); f.lathe([(0, 20), (5, 18), (8, 10)], (0, 0, 0), UP, 'dark', 16, .6); f.lathe([(0, 9), (3, 8), (4, 0)], (0, 0, 8), UP, 'glow', 12, 0)
    # 二の腕を白い装甲で覆う（三面図の腕は白い）
    UA = [RS(0, 34, -34, 34, -40, 2.3), RS(0, 38, -38, 38, -110, 2.3), RS(0, 32, -32, 32, -200, 2.2)]
    K.loft(UA, 'yellow', th=6, bevel=2, cap=(False, True))
    for k in range(2):
        for i in range(16):
            if i % 4 == 1:
                K.rivets(quad(UA, k, i), outw(UA, k, i), step=20, ins=5, r=1.8, skip=.4)
    # 二の腕の外の白い板
    plate(K, [(38, -26, -60), (38, 26, -60), (44, 20, -200), (40, -22, -200)], 8, LT, 'yellow', 1.6)
    plate(K, [(-38, -24, -80), (-38, 24, -80), (-42, 20, -190), (-40, -20, -190)], 6, RT, 'yellow2', 1.2)
    K.lathe([(-30, 26), (30, 26)], (0, 0, -232), LT, 'dark', 18, 1.5)
    K.flip = False


def build_forearm(K):
    K.bone = 'ves_forearm'   # 原点は肘。手首まで 167
    FA = [RS(0, 34, -34, 34, -6, 2.2), RS(0, 44, -40, 42, -60, 2.4), RS(0, 38, -36, 38, -130, 2.3), RS(0, 30, -30, 30, -166, 2.2)]
    K.loft(FA, 'yellow', th=7, bevel=2, cap=(True, True))
    for k in range(3):
        for i in range(16):
            if i % 4 == 0:
                K.rivets(quad(FA, k, i), outw(FA, k, i), step=20, ins=5, r=1.8, skip=.4)
    for s in (-1, 1):
        # 肘の外へ突き出すひれ（三面図の肘のとげ）
        K.hull([V(p) for p in ((s * 34, 10, -20), (s * 40, 30, -50), (s * 36, 40, -10), (s * 70, 66, 26))], 'yellow', 1)
        plate(K, [(s * 42, -20, -70), (s * 44, 24, -70), (s * 38, 20, -140), (s * 36, -18, -140)], 5, (s, 0, 0), 'yellow2', 1.2)
        strip(K, (s * 46, 0, -80), (s * 42, 0, -124), 4, 'glow', (s, 0, 0))
    K.lathe([(-6, 32), (6, 32)], (0, 0, -100), UP, 'rust', 16, .6)


def build_hand(K):
    K.bone = 'ves_hand'   # 原点は手首
    K.lathe([(-26, 0), (-20, 20), (0, 26), (20, 20), (26, 0)], (0, 0, 0), LT, 'steel', 16, 0)
    K.box((0, -4, -36), (50, 40, 52), 'dark', bevel=6)
    plate(K, [(-24, -26, -14), (24, -26, -14), (22, -28, -54), (-22, -28, -54)], 6, FWD, 'yellow', 1.4)
    for i, x in enumerate((-18, -6, 6, 18)):
        K.cyl((x, -10, -60), (x, -16, -86), 6.5, 'dark', 10)
        K.cyl((x, -16, -86), (x, -8, -104), 5.5, 'steel', 10)
    K.cyl((26, -16, -30), (32, -30, -60), 6.5, 'dark', 10)


def build_hilt(K):
    """柄。原点は握り。刃は -Y（ゲームの +Z）へ伸びる。"""
    K.bone = 'ves_hilt'
    K.cyl((0, 40, 0), (0, -60, 0), 12, 'dark', 14)
    for y in (24, 4, -16, -36):
        K.lathe([(-4, 13.5), (4, 13.5)], (0, y, 0), FWD, 'rust', 14, .5)
    K.lathe([(0, 0), (6, 16), (16, 16), (24, 6)], (0, 44, 0), BK, 'yellow', 14, .8)
    # 鍔: 横へ張り出し前へ反る爪、中央にシアン
    K.box((0, -70, 0), (110, 20, 30), 'yellow', bevel=5)
    for s in (-1, 1):
        K.hull([V(p) for p in ((s * 50, -62, -12), (s * 50, -62, 12), (s * 56, -80, 0), (s * 88, -110, 0), (s * 44, -80, -10), (s * 44, -80, 10))], 'yellow', 1)
        K.hull([V(p) for p in ((s * 20, -78, -10), (s * 20, -78, 10), (s * 26, -100, 0), (s * 36, -120, 0))], 'yellow2', .6)
    K.lathe([(0, 10), (4, 8), (6, 0)], (0, -80, 0), FWD, 'glow', 12, 0)


def build_blade(K):
    """光の剣。原点は刃の根元、-Y へ 768（BLADE_LEN）。"""
    K.bone = 'ves_blade'
    L = P(BLADE_LEN)
    secs = [(0, 30, 8), (-60, 34, 8), (-L * .6, 32, 7), (-L * .88, 24, 6), (-L, 1, 1)]
    rings = [[V((x * w, y, z * d)) for x, z in ((1, 0), (.7, 1), (-.7, 1), (-1, 0), (-.7, -1), (.7, -1))] for y, w, d in secs]
    K.loft(rings, 'steel', th=0, bevel=1)
    # 中央の光る芯（両面に出る）と根元の黒い金具
    core = [[V((x * w * .55, y, z * (d + 1.5))) for x, z in ((1, 0), (.7, 1), (-.7, 1), (-1, 0), (-.7, -1), (.7, -1))] for y, w, d in secs[:4]]
    K.loft(core + [[V((0, -L * .97, 0))] * 6], 'glow', th=0, bevel=.4)
    K.box((0, -8, 0), (70, 24, 22), 'dark', bevel=4)


def build():
    MT = kmats('vs_', COL, {'glow': (0x5fe2ff, 4.5), 'lamp': (0x4a8cff, 3)})
    K = Kit()
    build_pelvis(K); build_thigh(K); build_shin(K); build_waist(K); build_chest(K); build_core(K)
    for s in (-1, 1):
        build_plate(K, s); build_upperarm(K, s)
    build_head(K); build_cape(K); build_thruster(K); build_forearm(K); build_hand(K); build_hilt(K); build_blade(K)
    finalize(K, MT, KPX, {}, 'vs_')


def layout():
    hips = xform((0, HIPS_Y, 0))
    torso = hips @ xform(TORSO)
    chest = torso @ xform(CHEST)
    out = [
        ('ves_pelvis', [hips]),
        ('ves_waist', [torso]),
        ('ves_chest', [chest]),
        ('ves_core', [chest]),
        ('ves_plate_L', [chest @ xform(PLATE)]),
        ('ves_plate_R', [chest @ xform((-PLATE[0], PLATE[1], PLATE[2]))]),
        ('ves_head', [chest @ xform(HEAD)]),
        ('ves_cape', [chest @ xform(CAPE)]),
        ('ves_thruster', [chest @ xform((s * WING[0], WING[1], WING[2]), (WING_ROT[0], 0, s * WING_ROT[2])) for s in (-1, 1)]),
    ]
    thighs, shins = [], []
    for s in (-1, 1):
        hip = hips @ xform((s * HIP[0], HIP[1], HIP[2]))
        thighs.append(hip)
        shins.append(hip @ xform(KNEE))
    out += [('ves_thigh', thighs), ('ves_shin', shins)]
    forearms, hands = [], []
    for s in (-1, 1):
        sh = chest @ xform((s * SHOULDER[0], SHOULDER[1], 0), (0, 0, s * 0.12))
        out.append(('ves_upperarm_L' if s > 0 else 'ves_upperarm_R', [sh]))
        el = sh @ xform(ELBOW, (-0.25 if s < 0 else -0.1, 0, 0))
        forearms.append(el)
        hand = el @ xform(HAND)
        hands.append(hand)
        if s < 0:
            grip = hand @ xform(GRIP, (PI / 2 - 0.1, 0, 0))
            out.append(('ves_hilt', [grip]))
            out.append(('ves_blade', [grip @ xform(BLADE)]))
    out += [('ves_forearm', forearms), ('ves_hand', hands)]
    return out


PREVIEW = dict(cam_pos=(-20, 12, 36), target=(0, 9.5, 0), world_color=(0.75, 0.55, 0.45), sun_dir=(-0.5, -0.4, -0.6))
