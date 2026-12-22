"""自機。三面図 /mnt/project-files/concept-art/player/player-{front,side-left,back}-draft.png の画素で組む（v6: 全身の組み直し）。

座標は画素: X = 正面図の x-386（機体の左が +）、Y = 側面図の x-160（後ろが +）、Z = 1095-縦（地面が 0）。1 画素 = KPX。
どの部品も三面図の立ち姿で書く。胴・頭・腰・肩は組み上げた姿の座標で書き、腕・脚・ブレードは関節の向き（骨の座標:
原点が関節、-Z が骨の先、Y が後ろ、X が外）で書く。joint() が関節の行列の逆を掛けて部品の座標に戻す。
左右の部品は機体の左として書き、右は鏡に写す。関節の値は src/player.js と同じにする（js_consts() が書き出す）。

温かい灰色の装甲＋黒い骨格＋シアンの光。胸は前へ大きく張り、腰はくびれる。腰の左右に卵形の推進器（後ろ下へ噴く）、
翼形の肩、右手にライフル、左の前腕の外にブレード。"""
import math
import bmesh
import bpy
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit
from kitx import finalize
from skin import skin, sweep, curve
from lib import material, xform, G2B

PI = math.pi
KPX = 0.0059
AO_DIST = 0.6
WEAR = 0.7
EDGE_R = 0.03
NOISE = 7.0
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

COL = dict(yellow=0xb4ad9f, yellow2=0x8f8a80, dark=0x2b2c2f, steel=0x5c5e62, grey=0x74757a, rust=0x6a5040, rubber=0x222326,
           black=0x101113, glow=0x3fe0ff, chrome=0x9c9ea2, tread=0x3a3b3e, drill=0x6c6d70, lamp=0x3a7bff)

# ---------- 関節（三面図の画素。機体の左） ----------
PELVIS_O = V((0, 0, 625))
TORSO_O = V((0, 0, 760))
HEAD_O = V((0, -40, 945))
SHOULDER_O = V((130, 10, 905))     # 肩の装甲と翼
ARM_O = V((140, 10, 895))          # 腕の付け根
ELBOW_P = V((189, 37, 783))        # 三面図の肘
HAND_P = V((278, 8, 592))          # 三面図の拳
ELBOW_RP, HAND_RP = V((205, 37, 783)), V((264, 8, 576))   # 右腕（左に写した値。三面図の右腕は少し内寄り）
RIFLE_A, RIFLE_B = V((250, -34, 772)), V((366, -44, 214))   # ライフルの尻と銃口（左に写した値）
BLADE_R, BLADE_T = V((262, 52, 752)), V((370, -78, 286))   # ブレードの付け根と先
HIP_P = V((106, 18, 552))
KNEE_P = V((139, 36, 464))
ANKLE_P = V((178, 56, 164))
UARM = (ELBOW_P - ARM_O).length
UARM_R = (ELBOW_RP - ARM_O).length
FARM = (HAND_P - ELBOW_P).length
THIGH = (KNEE_P - HIP_P).length
SHIN = (ANKLE_P - KNEE_P).length
BLADE_LEN = (BLADE_T - BLADE_R).length


def g(v):
    """画素の座標 → ゲームの座標"""
    return V((v.x * KPX, v.z * KPX, -v.y * KPX))


def bone(o, tip, hint=(1, 0, 0)):
    """ゲームの行列: 原点 o、ローカルの -y が tip の向き、x は hint に近い向き（画素で渡す）。"""
    y = -(g(V(tip)) - g(V(o))).normalized(); h = g(V(hint)); x = (h - y * h.dot(y)).normalized(); z = x.cross(y)
    m = M.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], g(V(o))[i]
    return m


def at(o):
    return M.Translation(g(V(o)))


def px(m):
    """ゲームの行列 → 画素の座標の行列"""
    return M.Scale(1 / KPX, 4) @ G2B @ m @ G2B.inverted() @ M.Scale(KPX, 4)


def frames():
    """三面図の立ち姿の、部品ごとの行列（ゲームの座標。機体の左）"""
    f = dict(pelvis=at(PELVIS_O), torso=at(TORSO_O), head=at(HEAD_O), shoulder=at(SHOULDER_O),
             uarm=bone(ARM_O, ELBOW_P), farm=bone(ELBOW_P, HAND_P), uarmR=bone(ARM_O, ELBOW_RP), farmR=bone(ELBOW_RP, HAND_RP), blade=bone(BLADE_R, BLADE_T),
             thigh=bone(HIP_P, KNEE_P), shin=bone(KNEE_P, ANKLE_P), foot=at(ANKLE_P))
    return f


MIR = M.Diagonal((-1, 1, 1, 1))


def joint(K, name, m, mirror=False, local=False):
    """部品 name を関節 m の座標で組み始める。local=True なら骨の座標（原点が関節）で書く。"""
    K.bone = name; K.flip = mirror; K.T = M.Identity(4) if local else px(m).inverted()


def mats():
    out = {}
    for n in kit.MATS:
        metal = 0.7 if n in ('dark', 'steel', 'chrome', 'grey', 'tread', 'drill') else 0.25
        rough = 0.32 if n == 'chrome' else 0.5
        emit = {'glow': (0x3fe0ff, 2.6), 'lamp': (0x3a7bff, 3.0)}.get(n)
        out[n] = material('pl_' + n, COL[n], metal=metal, rough=rough, emit=emit[0] if emit else None, strength=emit[1] if emit else 1)
    return out


# ---------- 形の道具 ----------
def RS(cx, w, f, b, z, p=2.4, n=16, cy=0, wl=None):
    """水平な輪（超楕円）。f: 前の端の Y、b: 後ろの端の Y、w: 横の半幅（wl を渡すと -X 側の半幅）。0〜2 が前、4〜6 が +X。"""
    m, d = (f + b) / 2, (b - f) / 2; out = []
    for i in range(n):
        a = -PI / 2 - PI / n + 2 * PI * i / n; c, s_ = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / p), c); y = math.copysign(abs(s_) ** (2 / p), s_)
        out.append(V((cx + x * (w if x >= 0 or wl is None else wl), m + y * d, z)))
    return out


def RY(cx, cz, rx, rz, y, p=2.2, n=20):
    """Y 軸（前後）まわりの輪。"""
    out = []
    for i in range(n):
        a = 2 * PI * i / n; c, s_ = math.cos(a), math.sin(a)
        out.append(V((cx + math.copysign(abs(c) ** (2 / p), c) * rx, y, cz + math.copysign(abs(s_) ** (2 / p), s_) * rz)))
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


def strip(K, a, b, w=3.5, mat='glow', out=FWD, d=3):
    a, b = V(a), V(b); dd = b - a; o = V(out)
    x = dd.normalized(); z = o - x * o.dot(x); z.normalize(); y = z.cross(x)
    B = M(((x.x, y.x, z.x, (a.x + b.x) / 2), (x.y, y.y, z.y, (a.y + b.y) / 2), (x.z, y.z, z.z, (a.z + b.z) / 2), (0, 0, 0, 1)))
    K.at(B).box((0, 0, 0), (dd.length, w, d), mat, bevel=.6, seg=1)


def piston(K, a, b, r=5, outer='dark', rod='chrome'):
    a, b = V(a), V(b); m = a.lerp(b, .55)
    K.cyl(a, m, r, outer, 12, bevel=1)
    K.cyl(m - (m - a).normalized() * 3, b, r * .55, rod, 10, bevel=.5)


def disc(K, c, ax, r, w=10, mat='dark', bolts=8):
    """関節の円盤（側面図の丸い関節）"""
    ax = V(ax).normalized(); c = V(c)
    K.lathe([(-w, r * .9), (-w * .4, r), (w * .4, r), (w, r * .85), (w + 2, r * .55)], c, ax, mat, 28, .8)
    K.lathe([(w, r * .5), (w + 4, r * .42), (w + 6, r * .2), (w + 7, 0)], c, ax, 'steel', 20, .5)
    K.lathe([(w - 1, r * .74), (w + 1.5, r * .74), (w + 1.5, r * .66), (w - 1, r * .66)], c, ax, 'steel', 28, .3)
    u = ax.orthogonal().normalized(); v = ax.cross(u)
    for i in range(bolts):
        a = 2 * PI * i / bolts
        K.bolt(c + ax * (w + .5) + (u * math.cos(a) + v * math.sin(a)) * r * .6, ax, 1.5, 'steel')


def shell(K, rings, mat='yellow', th=7, rivet=(), step=20, panels=(), slots=(), cap=(True, True)):
    K.loft(rings, mat, th=th, bevel=2, cap=cap)
    for k, i in rivet:
        K.rivets(quad(rings, k, i), outw(rings, k, i), step=step, ins=4.5, r=1.6, skip=.35)
    for k, i, w, h in panels:
        face(K, rings, k, i).box((0, 0, 1), (w, h, 3), 'yellow2', bevel=1)
    for k, i, w, h in slots:
        face(K, rings, k, i).slot(0, 0, w, h)


# ---------- 頭（組み上げた姿） ----------
def build_head(K, F):
    joint(K, 'pl_head', F['head'])
    # 兜: 前へとがる（側面図の目の位置 Y=-106）、上は細い。下は黒いあご
    HR = [RS(0, 30, -76, -6, 934, 2.0), RS(0, 44, -98, 6, 956, 2.2), RS(0, 52, -108, 14, 978, 2.4),
          RS(0, 52, -100, 16, 1000, 2.5), RS(0, 46, -78, 12, 1016, 2.4), RS(0, 32, -54, 4, 1029, 2.2), RS(0, 12, -36, -10, 1038, 2)]
    for r in HR:          # 前の 3 点をとがらせる（兜の鼻すじ）
        r[0].y -= 6; r[15].y -= 2; r[1].y -= 2
    K.loft(HR, 'yellow', th=0, bevel=1.6)
    for k in (1, 2, 3, 4):
        for i in (4, 5, 6, 7, 9, 10, 11, 12):
            K.rivets(quad(HR, k, i), outw(HR, k, i), step=18, ins=4, r=1.4, skip=.5)
    # 目: 黒い帯に細いシアン（正面図の V 字の目）
    for s in (-1, 1):
        K.flip = s < 0
        K.tube([V((x, -112 + x * .25, 986 - x * .22)) for x in range(2, 48, 6)], 6, 'black', 8, 3)
        K.tube([V((x, -116 + x * .25, 987 - x * .22)) for x in range(4, 36, 4)], 2.2, 'glow', 6, 3)
        # 頬の板と耳の円盤、アンテナ（後ろ上へ伸びる）
        plate(K, [(36, -86, 962), (52, -60, 958), (52, -30, 940), (40, -70, 940)], 6, LT, 'yellow2', 1)
        K.lathe([(-6, 15), (6, 15), (8, 9)], (50, -42, 990), LT, 'dark', 16, .6)
        K.lathe([(0, 8), (4, 8), (6, 0)], (57, -42, 990), LT, 'steel', 12, .3)
        K.cyl((44, -44, 998), (74, 30, 1068), 2.8, 'dark', 8, r2=1.2, bevel=0)
        K.box((40, -30, 1022), (10, 22, 12), 'dark', bevel=1.5)
    K.flip = False
    # 鼻すじの稜線、額の黒い窓、あご
    K.hull([V(p) for p in ((-6, -114, 978), (6, -114, 978), (0, -100, 1036), (-10, -96, 1030), (10, -96, 1030), (0, -118, 990))], 'yellow', 1)
    K.box((0, -92, 1026), (16, 8, 14), 'black', bevel=1.5)
    K.box((0, -95, 1026), (8, 4, 6), 'glow', bevel=.4, seg=1)
    K.hull([V(p) for p in ((-26, -88, 948), (26, -88, 948), (0, -100, 944), (-18, -60, 928), (18, -60, 928), (0, -86, 932))], 'dark', 1.4)
    for x in (-8, 0, 8):
        K.box((x, -94, 944), (3, 4, 10), 'steel', bevel=.5, seg=1)
    # 後頭部: 黒い骨と縦のシアン（背面図）
    K.box((0, 10, 985), (60, 18, 70), 'dark', bevel=4)
    K.box((0, 20, 990), (6, 4, 34), 'glow', bevel=.5, seg=1)
    K.box((0, -10, 1046), (22, 30, 6), 'dark', bevel=1.5)
    # 首
    K.cyl((0, -36, 905), (0, -40, 940), 20, 'dark', 16, bevel=1.5)


# ---------- 胴（組み上げた姿） ----------
def build_torso(K, F):
    joint(K, 'pl_torso', F['torso'])
    # 腹: 黒い節（くびれ）
    AB = [RS(0, 36, -40, 42, 742, 2.4), RS(0, 34, -44, 40, 770, 2.4), RS(0, 42, -56, 48, 800, 2.4), RS(0, 58, -76, 58, 826, 2.4)]
    K.loft(AB, 'dark', th=0, bevel=1.5)
    for z in (752, 772, 792, 812):
        w = 38 + (z - 752) * .25
        K.lathe([(-3.5, w), (3.5, w)], (0, 0, z), UP, 'steel', 20, .5)
        K.box((0, -42 - (z - 752) * .3, z), (30, 8, 9), 'black', bevel=1.5)
    for s in (-1, 1):
        piston(K, (s * 30, -36, 744), (s * 50, -66, 826), 4)
        piston(K, (s * 30, 36, 744), (s * 46, 52, 826), 4)
    # 胸: 前へ大きく張った逆三角（側面図で Y=-150 まで出る）
    CH = [RS(0, 62, -84, 60, 812, 2.2), RS(0, 92, -128, 72, 840, 2.4), RS(0, 106, -150, 82, 866, 2.6), RS(0, 110, -146, 86, 892, 2.6),
          RS(0, 104, -128, 86, 918, 2.5), RS(0, 84, -100, 76, 938, 2.3), RS(0, 52, -68, 56, 950, 2.1)]
    for r in CH:          # 前をとがらせる（胸の稜線）
        r[0].y -= 8; r[15].y -= 8; r[1].y -= 3; r[14].y -= 3
    shell(K, CH, 'yellow', 8, rivet=[(k, i) for k in range(5) for i in (3, 4, 5, 6, 10, 11, 12, 13)], step=22,
          panels=[(2, 4, 30, 22), (2, 12, 30, 22)])
    # 胸の前: V 字の板、真ん中の黒い背骨と灯り、肩口の箱（正面図の上の角にシアンの窓）
    for s in (-1, 1):
        K.flip = s < 0
        plate(K, [(6, -160, 902), (60, -146, 920), (94, -126, 906), (78, -142, 872), (6, -162, 848)], 6, FWD, 'yellow2', 1.4)
        strip(K, (30, -158, 880), (64, -146, 880), 3, 'glow', FWD)
        strip(K, (18, -160, 864), (40, -154, 858), 2.5, 'glow', FWD)
        K.box((86, -60, 922), (40, 70, 58), 'yellow', bevel=4)
        K.box((86, -96, 926), (24, 6, 30), 'dark', bevel=1.5)
        K.box((86, -100, 930), (10, 3, 14), 'glow', bevel=.5, seg=1)
        K.box((86, -60, 952), (30, 52, 6), 'yellow2', bevel=1.5)
        # 脇の黒い板と通気口（正面図の胸の左右の黒い格子）
        K.box((104, -50, 868), (14, 70, 40), 'dark', bevel=2)
        for z in (858, 868, 878):
            K.box((111, -50, z), (3, 54, 5), 'glow' if z == 868 else 'black', bevel=.5, seg=1)
    K.flip = False
    K.box((0, -150, 878), (14, 18, 70), 'dark', bevel=2)
    for z in (852, 866, 880, 894):
        K.box((0, -160, z), (10, 4, 6), 'steel', bevel=.6, seg=1)
    K.box((0, -160, 910), (16, 3, 5), 'glow', bevel=.4, seg=1)
    K.box((0, -110, 822), (40, 10, 8), 'glow', bevel=.5, seg=1)
    K.hull([V(p) for p in ((-40, -96, 840), (40, -96, 840), (0, -108, 790), (-30, -60, 840), (30, -60, 840), (0, -60, 790))], 'dark', 2)
    # 背中: 背負い板、真ん中の放熱口（背面図の格子）と青い灯り
    BP = [RS(0, 70, 60, 110, 832, 3), RS(0, 80, 64, 118, 868, 3), RS(0, 80, 64, 118, 922, 3), RS(0, 62, 58, 104, 944, 3)]
    K.loft(BP, 'yellow', th=0, bevel=2)
    for k in range(3):
        for i in (7, 8, 9, 10, 11):
            K.rivets(quad(BP, k, i), outw(BP, k, i), step=20, ins=5, r=1.7)
    face(K, BP, 1, 8).grille(34, 40, 7, 2, 4, 5, 'steel', 0, 6)
    K.box((0, 120, 852), (34, 4, 8), 'lamp', bevel=.5, seg=1)
    K.box((0, 117, 852), (46, 6, 16), 'dark', bevel=1.5)
    K.box((0, 100, 800), (40, 30, 50), 'dark', bevel=3)
    for z in (785, 800, 815):
        K.box((0, 116, z), (32, 4, 7), 'steel', bevel=.8, seg=1)
    for s in (-1, 1):
        K.flip = s < 0
        K.box((54, 116, 900), (22, 6, 34), 'yellow2', bevel=1.5)
        K.box((54, 120, 904), (8, 3, 8), 'glow', bevel=.4, seg=1)
    K.flip = False


# ---------- 腰と推進器（組み上げた姿） ----------
POD_F, POD_N = V((139, -146, 640)), V((166, 186, 596))   # 卵形の推進器の前の端と噴射口の中心


def pod_frame():
    d = (POD_N - POD_F).normalized(); x = V((1, 0, 0)); x = (x - d * x.dot(d)).normalized(); z = d.cross(x)
    if z.z < 0:
        z = -z
    return d, x, z


def build_pelvis(K, F):
    joint(K, 'pl_pelvis', F['pelvis'])
    # 腰の芯（黒）と左右の股関節
    K.box((0, 0, 690), (104, 80, 76), 'dark', bevel=6)
    for y in (-24, 0, 24):
        K.box((0, y, 730), (90, 8, 6), 'steel', bevel=.8, seg=1)
    for s in (-1, 1):
        K.flip = s < 0
        K.lathe([(-16, 30), (16, 30), (18, 24)], (74, 10, 690), LT, 'dark', 20, 1.2)
        K.lathe([(0, 16), (6, 14), (8, 0)], (92, 10, 690), LT, 'steel', 14, .6)
        K.box((60, -40, 742), (36, 30, 34), 'dark', bevel=3)   # 正面図の腰の黒い関節
    K.flip = False
    for s in (-1, 1):
        K.flip = s < 0
        K.box((66, -10, 640), (30, 60, 110), 'dark', bevel=4)          # 推進器と股の間の黒い骨（正面図）
        for z in (600, 630, 660, 690):
            K.box((80, -10, z), (4, 50, 12), 'steel', bevel=1)
        piston(K, (62, -40, 720), (70, -40, 560), 6)
    K.flip = False
    # 股の前垂れ: V 字で下へとがる（正面図 Z 540〜755）
    front = [(-56, -66, 756), (56, -66, 756), (60, -72, 700), (44, -74, 620), (0, -66, 538), (-44, -74, 620), (-60, -72, 700)]
    plate(K, front, 24, FWD, 'yellow', 2.6)
    plate(K, [(-36, -76, 742), (36, -76, 742), (30, -78, 676), (0, -76, 600), (-30, -78, 676)], 4, FWD, 'yellow2', 1.2)
    K.rivets([V((-48, -74, 748)), V((48, -74, 748)), V((10, -70, 560)), V((-10, -70, 560))], FWD, step=20, ins=6, r=1.8)
    K.box((0, -80, 650), (4, 3, 40), 'glow', bevel=.4, seg=1)
    for s in (-1, 1):
        strip(K, (s * 22, -80, 720), (s * 30, -78, 700), 2.4, 'glow', FWD)
    # 後ろの板（背面図の大きな V 字。縦のシアン）
    back = [(-62, 50, 760), (62, 50, 760), (58, 58, 690), (40, 60, 590), (0, 54, 518), (-40, 60, 590), (-58, 58, 690)]
    plate(K, back, 22, BK, 'yellow', 2.6)
    K.box((0, 62, 690), (5, 3, 30), 'glow', bevel=.4, seg=1)
    K.box((0, 60, 610), (5, 3, 26), 'glow', bevel=.4, seg=1)
    K.box((0, 58, 760), (60, 30, 30), 'dark', bevel=3)
    # 卵形の推進器（左右）
    d, x, z = pod_frame(); L = (POD_N - POD_F).length
    def pr(t, rx, rz, a):
        return POD_F + d * (t * L) + x * (math.cos(a) * rx) + z * (math.sin(a) * rz)
    # (t, 横の半径, 縦の半径, 上へのずれ)
    PROF = [(0.0, 8, 14, 0), (.02, 30, 52, 4), (.06, 46, 80, 6), (.13, 56, 98, 6), (.24, 60, 106, 4), (.38, 60, 100, 2),
            (.52, 58, 92, 2), (.66, 56, 84, 6), (.8, 54, 70, 6), (.9, 52, 58, 2)]
    for s in (-1, 1):
        K.flip = s < 0
        rings = [[pr(t, rx, rz, 2 * PI * i / 20) + z * dz for i in range(20)] for t, rx, rz, dz in PROF]
        K.loft(rings, 'yellow', th=0, bevel=2)
        for k in range(2, len(rings) - 1):
            for i in range(0, 20, 2):
                q = quad(rings, k, i); c = sum(q, V()) / 4
                K.rivets(q, c - (POD_F + d * (c - POD_F).dot(d)), step=26, ins=5, r=1.7, skip=.55)
        # 帯（黒い継ぎ目）
        for t0 in (.3, .62):
            t, rx, rz, dz = next((p for p in PROF if p[0] >= t0), PROF[-1])
            K.loft([[pr(t0 + e, rx * 1.01, rz * 1.01, 2 * PI * i / 20) + z * dz for i in range(20)] for e in (-.008, .008)], 'dark', th=0, bevel=.4)
        # 正面の横の溝（正面図の卵の「口」）
        K.box((POD_F.x, POD_F.y + 16, 606), (56, 12, 14), 'black', rot=(0, 0, 0), bevel=3)
        K.box((POD_F.x, POD_F.y + 20, 612), (40, 6, 4), 'glow', bevel=.5, seg=1)
        # 上の黒い窓と横のシアン
        K.box((150, -40, 742), (30, 50, 10), 'dark', rot=(-6, 0, 0), bevel=2)
        strip(K, (198, -60, 660), (199, 20, 650), 3, 'glow', LT)
        # 噴射口: 黒い輪（溝つき）と奥の青い光
        t, rx, rz, dz = PROF[-1]
        c0 = pr(t, 0, 0, 0) + z * dz; r0 = (rx + rz) / 2
        K.lathe([(0, r0), (5, r0 * 1.05), (14, r0 * 1.05), (16, r0 * .98), (24, r0 * .98), (26, r0 * 1.04), (34, r0 * 1.04), (37, r0 * .9),
                 (34, r0 * .76), (12, r0 * .72)], c0, d, 'dark', 28, .8, cap=False)
        K.lathe([(12, r0 * .72), (16, r0 * .5), (18, r0 * .2), (19, 0)], c0, d, 'lamp', 28, 0)
        K.lathe([(17, r0 * .3), (24, r0 * .26), (26, 0)], c0, d, 'black', 16, 0)
        for i in range(12):
            a = 2 * PI * i / 12
            K.bolt(c0 + d * 9 + (x * math.cos(a) + z * math.sin(a)) * r0 * 1.05, x * math.cos(a) + z * math.sin(a), 1.7, 'steel')
        # 腰とつなぐ支え
        K.box((96, 20, 670), (40, 70, 64), 'dark', bevel=4)
        piston(K, (80, 50, 712), (130, 100, 690), 5)
    K.flip = False


# ---------- 肩と翼（組み上げた姿） ----------
def build_shoulder(K, F, s):
    joint(K, 'pl_shoulder_L' if s > 0 else 'pl_shoulder_R', F['shoulder'], mirror=s < 0)
    # 肩当て: 丸い兜のような装甲（側面図 Y -40〜80、Z 890〜980）
    SR = [RS(150, 30, -26, 60, 880, 2.2), RS(150, 40, -40, 74, 905, 2.3), RS(150, 42, -44, 78, 935, 2.4), RS(148, 36, -36, 70, 962, 2.3),
          RS(144, 22, -20, 50, 980, 2.1)]
    shell(K, SR, 'yellow', 7, rivet=[(k, i) for k in range(3) for i in (2, 4, 5, 6, 8, 10)], step=18, panels=[(1, 5, 24, 20)])
    K.box((150, -46, 940), (18, 6, 12), 'dark', bevel=1.5)
    K.box((150, -49, 940), (10, 3, 6), 'glow', bevel=.4, seg=1)
    # 肩の関節の円盤（正面図・側面図の大きな丸）
    disc(K, (178, 12, 900), LT, 40, 10)
    # 翼: 内の前 A、内の後ろ B、先 C、外の前 D（上の面）。下に黒い羽根を重ね、前の縁にシアン
    A, B, C, D = V((116, -6, 998)), V((138, 150, 1018)), V((362, 270, 890)), V((300, 58, 892))
    n = (B - A).cross(D - A).normalized()
    if n.z < 0:
        n = -n
    top = [A, B, C, D]; th = 20
    K.hull(top + [p - n * th for p in top] + [A.lerp(B, .5) + n * 6, A.lerp(C, .45) + n * 8], 'yellow', 2.4)
    # 上の面の板と継ぎ目、ボルト
    K.hull([A.lerp(C, .1) + n * 6, A.lerp(B, .55).lerp(C, .2) + n * 6, B.lerp(C, .5) + n * 2, D.lerp(C, .4) + n * 2,
            A.lerp(C, .1) + n * 9, A.lerp(B, .55).lerp(C, .2) + n * 9, B.lerp(C, .5) + n * 5, D.lerp(C, .4) + n * 5], 'yellow2', 1)
    K.rivets([A, B, C, D], n, step=28, ins=12, r=1.8, skip=.4)
    K.seam([A, B, C, D], n, .3, .5, .9, .5)
    # 下の黒い羽根（2 枚）と縁のシアン
    for k, (o, sh) in enumerate(((V((0, 4, -14)), .93), (V((-4, 8, -24)), .8))):
        a2, c2, d2 = A + o, A.lerp(C, sh) + o, A.lerp(D, .95) + o
        b2 = A.lerp(B, .7) + o
        K.hull([a2, b2, c2, d2, a2 - n * 8, b2 - n * 8, c2 - n * 8, d2 - n * 8], 'dark', 1.2)
        if k == 0:
            K.tube([d2.lerp(c2, .1) + V((0, -3, -3)), d2.lerp(c2, .9) + V((0, -3, -3))], 2, 'glow', 6, 3)
    K.tube([A.lerp(D, .55) + n * 7 + V((0, -4, 0)), A.lerp(D, .85).lerp(C, .2) + n * 7], 2, 'glow', 6, 3)
    # 翼の付け根と、後ろの小さな推進器（側面図の翼の下の黒い箱とシアン）
    K.box((140, 60, 930), (40, 90, 40), 'dark', bevel=3)
    K.box((150, 122, 872), (40, 40, 90), 'dark', rot=(-8, 0, 0), bevel=4)
    K.box((150, 142, 862), (6, 4, 40), 'glow', rot=(-8, 0, 0), bevel=.6, seg=1)
    K.box((150, 112, 918), (46, 44, 14), 'yellow', rot=(-8, 0, 0), bevel=3)


# ---------- 腕（骨の座標: 原点は関節、-Z が骨の先、Y が後ろ、X が外） ----------
def build_uarm(K, F, s):
    joint(K, 'pl_uarm_' + ('L' if s > 0 else 'R'), F['uarm' if s > 0 else 'uarmR'], mirror=s < 0, local=True)
    K.lathe([(-24, 0), (-18, 20), (0, 26), (18, 20), (24, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    L = UARM if s > 0 else UARM_R
    UA = [RS(0, 30, -32, 36, -12, 2.2, wl=24), RS(0, 38, -38, 42, -40, 2.3, wl=28), RS(0, 36, -36, 40, -78, 2.3, wl=26), RS(0, 28, -30, 34, -L + 22, 2.2, wl=22)]
    shell(K, UA, 'yellow', 6, rivet=[(k, i) for k in range(3) for i in range(0, 16, 2)], step=18, panels=[(1, 5, 18, 26), (1, 13, 18, 26)])
    strip(K, (0, -38, -36), (0, -37, -70), 2.5, 'glow', FWD)
    # 肘: 丸い関節（側面図の円盤）
    K.box((0, 2, -L + 10), (32, 40, 22), 'dark', bevel=3)
    disc(K, (24, 2, -L), LT, 26, 6, 'dark', 6)
    disc(K, (-24, 2, -L), RT, 22, 5, 'dark', 6)
    K.lathe([(-24, 20), (24, 20)], (0, 2, -L), LT, 'dark', 20, 1.2)


def forearm(K, s):
    L = FARM if s > 0 else (HAND_RP - ELBOW_RP).length
    FA = [RS(0, 30, -28, 30, -14, 2.2), RS(0, 42, -36, 36, -58, 2.3, wl=34), RS(0, 40, -34, 34, -112, 2.3, wl=32), RS(0, 30, -26, 28, -L + 40, 2.2),
          RS(0, 22, -22, 24, -L + 22, 2.1)]
    shell(K, FA, 'yellow', 6, rivet=[(k, i) for k in range(4) for i in range(0, 16, 2)], step=18,
          panels=[(1, 5 if s > 0 else 13, 22, 48)], slots=[(1, 1, 16, 10)])
    strip(K, (0, -36, -70), (0, -35, -120), 2.5, 'glow', FWD)
    K.box((0, 0, -L + 16), (30, 34, 18), 'dark', bevel=3)
    # 手（拳）
    K.box((0, 0, -L - 2), (32, 38, 28), 'dark', bevel=4)
    K.box((0, -2, -L - 26), (30, 38, 28), 'dark', bevel=5)
    for i in range(4):
        K.box((-11 + i * 7.5, -20, -L - 26), (6, 6, 24), 'steel', bevel=1.2)
    K.box((-18, -8, -L - 12), (7, 16, 22), 'steel', bevel=2)


def build_forearms(K, F):
    joint(K, 'pl_forearmL', F['farm'], local=True)
    forearm(K, 1)
    # ブレードの台（前腕の外）
    K.box((30, 6, -40), (16, 46, 64), 'dark', bevel=2)
    K.box((36, 6, -40), (6, 30, 40), 'steel', bevel=1)
    joint(K, 'pl_forearmR', F['farmR'], mirror=True)
    forearm(K.at(px(F['farmR'])), -1)
    # ライフル（拳を通って下へ。三面図の銃の向き）: 尻 RIFLE_A から銃口 RIFLE_B
    d = (RIFLE_B - RIFLE_A).normalized(); x = V((1, 0, 0)); x = (x - d * x.dot(d)).normalized(); y = d.cross(x)
    if y.y > 0:
        y = -y        # y は前向き
    B = M(((x.x, -y.x, -d.x, RIFLE_A.x), (x.y, -y.y, -d.y, RIFLE_A.y), (x.z, -y.z, -d.z, RIFLE_A.z), (0, 0, 0, 1)))
    R = K.at(B); Lr = (RIFLE_B - RIFLE_A).length   # 銃の座標: -Z が銃口、-Y が前
    R.box((0, 0, -30), (22, 36, 60), 'dark', bevel=3)
    R.box((0, 0, -150), (30, 50, 170), 'dark', bevel=3)
    R.box((0, -28, -140), (18, 10, 110), 'grey', bevel=2)
    R.box((0, 0, -320), (24, 38, 160), 'dark', bevel=2.5)
    for i in range(7):
        R.box((0, 0, -265 - i * 18), (26, 40, 4), 'steel', bevel=.8, seg=1)
    R.cyl((0, 0, -400), (0, 0, -Lr + 8), 8, 'steel', 14, bevel=.6)
    R.lathe([(0, 12), (18, 12), (20, 8)], (0, 0, -Lr + 16), DN, 'dark', 14, .8)
    R.box((0, 32, -110), (14, 22, 40), 'dark', rot=(-15, 0, 0), bevel=2)
    R.box((0, -36, -180), (12, 16, 60), 'dark', bevel=2)
    R.lathe([(0, 6), (8, 6)], (0, -36, -148), DN, 'black', 10, .3)
    for xx in (-16, 16):
        R.box((xx, 0, -220), (3, 6, 140), 'glow', bevel=.4, seg=1)




def build_blade(K, F):
    joint(K, 'pl_blade', F['blade'], local=True)
    L = BLADE_LEN
    # 刃: 平らな面が外（X）を向く。幅は前後（Y）
    secs = [(10, 7, 26), (-30, 9, 30), (-140, 9, 28), (-300, 8, 22), (-420, 5, 12), (-L + 30, 3, 6), (-L, .6, 1)]
    rings = [[V((x * w, y * d, z)) for x, y in ((0, -1), (1, -.3), (1, .45), (0, 1), (-1, .45), (-1, -.3))] for z, w, d in secs]
    K.loft(rings, 'yellow', th=0, bevel=.8)
    K.loft([[V((x * w * 1.1, d * .8 + y * 5, z)) for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0))] for z, w, d in secs[:5]], 'dark', th=0, bevel=.5)
    for s in (-1, 1):
        K.box((s * 9, -6, -200), (2, 4, 260), 'glow', bevel=.3, seg=1)
        for z in (-60, -90):
            K.box((s * 9.5, 4, z), (2, 6, 10), 'glow', bevel=.3, seg=1)
    K.box((0, 6, 6), (26, 56, 40), 'dark', bevel=3)
    K.box((0, 6, 28), (20, 40, 10), 'steel', bevel=1.5)


# ---------- 脚（骨の座標） ----------
def build_thigh(K, F, s):
    joint(K, 'pl_thigh_' + ('L' if s > 0 else 'R'), F['thigh'], mirror=s < 0, local=True)
    L = THIGH
    K.lathe([(-30, 0), (-22, 24), (0, 32), (22, 24), (30, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    TR = [RS(0, 32, -32, 32, -10, 2.6, wl=40), RS(0, 36, -36, 36, -50, 2.6, wl=44), RS(0, 34, -32, 34, -L + 6, 2.6, wl=40)]
    K.loft(TR, 'dark', th=0, bevel=1.4)
    plate(K, [(-42, -36, -26), (36, -36, -26), (38, -42, -70), (-4, -46, -L), (-44, -42, -70)], 10, FWD, 'yellow', 2)
    plate(K, [(-44, -24, -20), (-44, 26, -20), (-48, 22, -80), (-46, -26, -84)], 8, RT, 'yellow2', 1.6)
    plate(K, [(34, -24, -20), (34, 26, -20), (38, 22, -80), (36, -26, -84)], 8, LT, 'yellow2', 1.6)
    piston(K, (0, 32, -10), (0, 34, -L + 6), 6)
    # 膝の円盤（側面図 r35）
    K.lathe([(-34, 28), (34, 28)], (0, 2, -L), LT, 'dark', 20, 1.5)
    disc(K, (34, 2, -L), LT, 34, 6, 'dark', 8)
    disc(K, (-34, 2, -L), RT, 28, 5, 'dark', 6)


def build_shin(K, F, s):
    joint(K, 'pl_shin_' + ('L' if s > 0 else 'R'), F['shin'], mirror=s < 0, local=True)
    L = SHIN
    # 膝当て（上がとがる）
    plate(K, [(-28, -34, -46), (28, -34, -46), (24, -44, -8), (0, -48, 20), (-24, -44, -8)], 12, FWD, 'yellow', 2)
    K.box((0, -50, -18), (8, 3, 12), 'glow', bevel=.4, seg=1)
    # すね: 前は S 字、後ろはふくらはぎが張る（側面図）
    SH = [RS(0, 32, -40, 52, -28, 2.1), RS(0, 40, -50, 74, -64, 2.1), RS(0, 40, -50, 64, -110, 2.1), RS(0, 34, -46, 46, -170, 2.0),
          RS(0, 28, -48, 30, -220, 2.0), RS(0, 26, -52, 22, -258, 2.0), RS(0, 24, -44, 24, -L + 22, 2.0)]
    shell(K, SH, 'yellow', 8, rivet=[(k, i) for k in range(6) for i in range(0, 16, 2)], step=20,
          panels=[(1, 1, 24, 34), (3, 1, 22, 40), (2, 9, 26, 40)], slots=[(2, 1, 14, 8)])
    # 正面の黒い筋とシアン（正面図のすねの V 字）
    for x in (-1, 1):
        strip(K, (x * 14, -54, -60), (x * 4, -52, -120), 3, 'dark', FWD, 4)
        strip(K, (x * 12, -56, -70), (x * 5, -54, -112), 1.8, 'glow', FWD)
    # ふくらはぎの横のひれ（正面図で外へ張り出す。外側が大きい）
    plate(K, [(50, -26, -40), (62, 36, -54), (60, 40, -128), (46, -6, -150)], 8, LT, 'yellow', 1.8)
    plate(K, [(-44, -20, -44), (-52, 30, -56), (-50, 34, -120), (-40, -4, -140)], 7, RT, 'yellow', 1.8)
    K.box((0, 62, -110), (36, 14, 90), 'dark', bevel=3)
    # 後ろの骨格とピストン
    K.box((0, 30, -180), (26, 22, 140), 'dark', bevel=3)
    for x in (-1, 1):
        piston(K, (x * 12, 44, -40), (x * 12, 34, -260), 4.5)
    K.lathe([(-28, 22), (28, 22)], (0, 4, -L), LT, 'dark', 20, 1.2)


def build_foot(K, F, s):
    """足（足首が原点。水平）。地面は Z = -164。とがったつま先、重なった甲、かかとの板と噴射口。"""
    joint(K, 'pl_foot_' + ('L' if s > 0 else 'R'), F['foot'], mirror=s < 0, local=True)
    g_ = -ANKLE_P.z
    disc(K, (28, 0, 0), LT, 30, 6, 'dark', 8)
    disc(K, (-28, 0, 0), RT, 26, 5, 'dark', 6)
    K.box((0, 4, -36), (40, 50, 60), 'dark', bevel=4)
    # 甲: 足首の前から、つま先へ細く下がる。板が 3 枚重なる
    for k, (y0, z0, y1, z1, w0, w1) in enumerate(((-30, -20, -110, g_ + 62, 30, 22), (-84, g_ + 80, -140, g_ + 34, 26, 18),
                                                 (-120, g_ + 44, -170, g_ + 8, 20, 6))):
        top = [(-w0, y0, z0), (w0, y0, z0), (w1, y1, z1), (0, y1 - 8, z1 - 4), (-w1, y1, z1)]
        plate(K, top, 10, (0, -.55, .83), 'yellow' if k != 1 else 'yellow2', 1.6)
    K.hull([V(p) for p in ((-30, -40, g_), (30, -40, g_), (0, -178, g_), (-24, -60, g_ + 34), (24, -60, g_ + 34), (0, -170, g_ + 8),
                           (-20, -24, -40), (20, -24, -40))], 'dark', 1.4)
    strip(K, (12, -128, g_ + 40), (18, -150, g_ + 22), 2, 'glow', (0, -.5, .85))
    # 横の板（正面図の足の左右の羽）とつま先の爪
    plate(K, [(36, -30, -26), (36, 40, -26), (52, 46, -100), (56, -20, -128), (50, -76, -112)], 7, LT, 'yellow', 1.4)
    plate(K, [(40, -10, -50), (40, 30, -50), (50, 34, -90), (52, -6, -104)], 3, LT, 'yellow2', .8)
    plate(K, [(-32, -30, -26), (-32, 34, -26), (-36, 40, -96), (-38, -20, -114)], 5, RT, 'yellow', 1.4)
    for x in (-1, 1):
        K.hull([V(p) for p in ((x * 20, -80, g_), (x * 34, -80, g_), (x * 30, -150, g_), (x * 26, -84, g_ + 22), (x * 32, -84, g_ + 18))], 'dark', 1)
    # かかと: 大きな板（側面図）と黒い箱、青い噴射口（背面図）
    plate(K, [(-26, 20, -20), (26, 20, -20), (28, 62, -110), (0, 70, -140), (-28, 62, -110)], 10, BK, 'yellow', 1.8)
    K.box((0, 46, g_ + 30), (40, 44, 56), 'dark', bevel=4)
    K.box((0, 69, g_ + 36), (26, 4, 26), 'black', bevel=1.5)
    K.lathe([(0, 9), (4, 9), (6, 5)], (0, 69, g_ + 36), BK, 'lamp', 14, .3)
    K.box((0, -30, g_ + 5), (44, 130, 10), 'dark', bevel=2)


HEEL_LOCAL = V((0, 72, -ANKLE_P.z + 36))


def build():
    MT = mats()
    K = Kit(); F = frames()
    build_head(K, F); build_torso(K, F); build_pelvis(K, F); build_forearms(K, F); build_blade(K, F)
    for s in (1, -1):
        build_shoulder(K, F, s); build_uarm(K, F, s); build_thigh(K, F, s); build_shin(K, F, s); build_foot(K, F, s)
    K.T = M.Identity(4); K.flip = False
    finalize(K, MT, KPX, {}, 'pl_', sharp=50)


def layout():
    """三面図の立ち姿（ゲームの座標）。右は鏡写し。"""
    F = frames(); r = lambda m: MIR @ m @ MIR
    out = [('pl_pelvis', [F['pelvis']]), ('pl_torso', [F['torso']]), ('pl_head', [F['head']]),
           ('pl_shoulder_L', [F['shoulder']]), ('pl_shoulder_R', [r(F['shoulder'])]),
           ('pl_forearmL', [F['farm']]), ('pl_forearmR', [r(F['farmR'])]), ('pl_blade', [F['blade']])]
    out += [('pl_uarm_L', [F['uarm']]), ('pl_uarm_R', [r(F['uarmR'])])]
    for n in ('thigh', 'shin', 'foot'):
        out += [('pl_%s_L' % n, [F[n]]), ('pl_%s_R' % n, [r(F[n])])]
    return out


def js_consts():
    """src/player.js に書く関節の値（親の座標での位置と XYZ の角度）"""
    F = frames(); f = lambda v: '[' + ', '.join('%.3f' % c for c in v) + ']'
    rel = lambda p, c: p.inverted() @ c
    def pr(n, m):
        print('JS', n, 'pos', f(m.to_translation()), 'rot', f(m.to_euler('XYZ')))
    pr('pelvis', F['pelvis']); pr('torso', F['torso']); pr('head', rel(F['torso'], F['head'])); pr('shoulder', rel(F['torso'], F['shoulder']))
    pr('arm', rel(F['torso'], F['uarm'])); pr('elbow(len)', M.Translation((0, -UARM * KPX, 0)))
    pr('armR', rel(F['torso'], F['uarmR'])); print('JS elbowR len %.3f' % (UARM_R * KPX))
    pr('blade', rel(F['farm'], F['blade']))
    mz = px(F['farmR']).inverted() @ RIFLE_B; print('JS muzzle (right forearm, game)', f(V((-mz.x, mz.z, -mz.y)) * KPX))
    pr('hip', F['thigh']); pr('knee', rel(F['thigh'], F['shin'])); pr('ankle', rel(F['shin'], F['foot']))
    print('JS heel game', f(V((HEEL_LOCAL.x, HEEL_LOCAL.z, -HEEL_LOCAL.y)) * KPX))
    print('JS pod nozzle game', f(g(POD_N) - g(PELVIS_O)), 'pod dir', f((g(POD_N) - g(POD_F)).normalized()))
    print('JS lens', 'uarm %.3f farm %.3f blade %.3f' % (UARM * KPX, FARM * KPX, BLADE_LEN * KPX))


PREVIEW = dict(cam_pos=(5.5, 5.0, 10.5), target=(0, 3.0, 0))
