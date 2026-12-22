"""自機。三面図 /mnt/project-files/concept-art/player/player-{front,side-left,back}-draft.png の画素を単位に、
07号機 手作り版と同じ道具（kit.py）で組む。座標は画素（X: 正面図 x-386 で機体の左が+、Y: 側面図 x-160 で後ろが+、
Z: 1095-縦）。1 画素 = KPX 単位。温かい灰色の装甲＋黒い骨格＋シアンの光、翼形の肩、腰に後ろ向きの推進器2基、
右手にライフル、左腕にブレード。胴・頭・腰・肩は組み上げた姿の座標で書き、腕と脚は関節の向きで書く。"""
import math
import bmesh
import bpy
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit, frame
from lib import material, xform

PI = math.pi
KPX = 0.0059
AO_DIST = 0.6
WEAR = 0.7
EDGE_R = 0.03
NOISE = 7.0

# 関節（ゲームの単位。src/player.js と同じ値）
PELVIS = (0.0, 625 * KPX, 0.0)
HIP = (86 * KPX, 550 * KPX, -30 * KPX)       # 股関節（左右は x の符号）
LEG_SPREAD = 0.24
LEG_BEND = (-0.12, 0.26, -0.14)   # 立ち姿の股・膝・足首の前後の曲げ（ゲームの player.js と同じ）
KNEE = (0.0, -97 * KPX, -5 * KPX)            # 股関節から膝
ANKLE = (0.0, -275 * KPX, -20 * KPX)         # 膝から足首（足は水平に戻す）
TORSO = (0.0, 760 * KPX, 0.0)
HEAD = (0.0, 185 * KPX, 40 * KPX)            # 胴から首
SHOULDER = (110 * KPX, 150 * KPX, -20 * KPX)  # 胴から（肩の装甲と翼）
ARM = (120 * KPX, 145 * KPX, -20 * KPX)      # 胴から（腕の付け根）
ARM_OUT = 0.58                               # 三面図の立ち姿の腕の開き
ELBOW = (0.0, -150 * KPX, 0.0)               # 肩から肘
ELBOW_IN = 0.24                              # 三面図の肘の曲がり（内へ）
BLADE = (34 * KPX, -30 * KPX, 0.0)           # 左の肘から（ブレードの付け根）
BLADE_TILT = -0.4
MUZZLE = (0.0, -560 * KPX, 40 * KPX)         # 右の肘から銃口

FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)
COL = dict(yellow=0xb4ad9f, yellow2=0x8f8a80, dark=0x2b2c2f, steel=0x5c5e62, grey=0x74757a, rust=0x6a5040, rubber=0x222326,
           black=0x101113, glow=0x3fe0ff, chrome=0x9c9ea2, tread=0x3a3b3e, drill=0x6c6d70, lamp=0x3a7bff)


def mats():
    out = {}
    for n in kit.MATS:
        metal = 0.7 if n in ('dark', 'steel', 'chrome', 'grey', 'tread', 'drill') else 0.25
        rough = 0.32 if n == 'chrome' else 0.5
        emit = {'glow': (0x3fe0ff, 2.6), 'lamp': (0x3a7bff, 3.0)}.get(n)
        out[n] = material('pl_' + n, COL[n], metal=metal, rough=rough, emit=emit[0] if emit else None, strength=emit[1] if emit else 1)
    return out


def RS(cx, w, f, b, z, p=2.4, cy=None):
    """丸みのある 16 角の輪（超楕円）。0〜2 が前、4〜6 が +X、8〜10 が後ろ、12〜14 が -X。"""
    m, d = (f + b) / 2, (b - f) / 2; out = []
    for i in range(16):
        a = math.radians(-112.5 + 22.5 * i); c, s_ = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / p), c); y = math.copysign(abs(s_) ** (2 / p), s_)
        out.append(V((cx + x * w, m + y * d, z)))
    return out


def RY(cx, cz, rx, rz, y, p=2.2, n=16):
    """Y 軸（前後）まわりの輪。推進器などに使う。"""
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
    """輪郭（外側の面の点）に厚みをつけた板。out は外向き。"""
    o = V(out).normalized()
    K.hull([V(p) for p in pts] + [V(p) - o * th for p in pts], mat, bevel)


def strip(K, a, b, w=3.5, mat='glow', out=FWD):
    """光の線（細い箱）"""
    a, b = V(a), V(b); d = b - a; o = V(out)
    x = d.normalized(); z = o - x * o.dot(x); z.normalize(); y = z.cross(x)
    B = M(((x.x, y.x, z.x, (a.x + b.x) / 2), (x.y, y.y, z.y, (a.y + b.y) / 2), (x.z, y.z, z.z, (a.z + b.z) / 2), (0, 0, 0, 1)))
    K.at(B).box((0, 0, 0), (d.length, w, 3), mat, bevel=.6, seg=1)


def piston(K, a, b, r=5, outer='dark', rod='chrome'):
    a, b = V(a), V(b); m = a.lerp(b, .55)
    K.cyl(a, m, r, outer, 12, bevel=1)
    K.cyl(m - (m - a).normalized() * 3, b, r * .55, rod, 10, bevel=.5)


# ---------- 頭 ----------
def build_head(K):
    K.bone = 'pl_head'
    HR = [RS(0, 22, -78, -8, 942, 2.2), RS(0, 40, -100, 6, 960, 2.4), RS(0, 50, -108, 14, 983, 2.6), RS(0, 50, -101, 16, 1006, 2.6),
          RS(0, 40, -86, 10, 1025, 2.4), RS(0, 20, -60, -6, 1039, 2.2)]
    K.loft(HR, 'yellow', th=0, bevel=1.8)
    for k in (2, 3):
        for i in (4, 5, 6, 12, 13, 14, 8, 9, 10):
            K.rivets(quad(HR, k, i), outw(HR, k, i), step=18, ins=4, r=1.5)
    # 目の帯（黒い溝とシアンの光）、額の溝、あご
    K.tube([V((x, -106 + abs(x) * .22, 985 - abs(x) * .05)) for x in range(-46, 47, 8)], 7, 'black', 8, 3)
    K.tube([V((x, -110 + abs(x) * .22, 986 - abs(x) * .05)) for x in range(-30, 31, 6)], 2.6, 'glow', 6, 3)
    K.box((0, -99, 1014), (16, 10, 22), 'black', bevel=1.5)
    K.box((0, -97, 1014), (24, 6, 30), 'dark', bevel=1.2)
    K.box((0, -80, 948), (30, 22, 22), 'dark', bevel=3)
    for x in (-8, 0, 8):
        K.box((x, -92, 950), (4, 4, 14), 'steel', bevel=.6, seg=1)
    K.hull([V(p) for p in ((-26, -104, 998), (26, -104, 998), (0, -112, 1030), (-18, -96, 1032), (18, -96, 1032))], 'yellow2', 1.2)
    # 耳の円盤とアンテナ、後頭部の黒い骨
    for s in (-1, 1):
        K.lathe([(-6, 16), (6, 16), (8, 10)], (s * 48, -46, 986), (s, 0, 0), 'steel', 16, .8)
        K.lathe([(0, 9), (4, 9), (6, 0)], (s * 55, -46, 986), (s, 0, 0), 'dark', 12, .4)
        K.cyl((s * 30, -52, 1002), (s * 68, 24, 1072), 2.6, 'dark', 8, r2=1.2, bevel=0)
        K.box((s * 34, -40, 1028), (10, 18, 10), 'dark', bevel=1.5)
    K.box((0, 10, 980), (54, 16, 50), 'dark', bevel=3)
    for z in (962, 976, 990):
        K.box((0, 18, z), (46, 4, 5), 'steel', bevel=.6, seg=1)
    K.box((0, 20, 1010), (8, 4, 24), 'glow', bevel=.5, seg=1)


# ---------- 胴 ----------
def build_torso(K):
    K.bone = 'pl_torso'
    # 腹（黒い節）
    AB = [RS(0, 38, -38, 46, 752, 2.4), RS(0, 40, -42, 50, 800, 2.4), RS(0, 50, -52, 58, 846, 2.4)]
    K.loft(AB, 'dark', th=0, bevel=1.5)
    for z in (772, 792, 812, 832):
        K.lathe([(-4, 50 + (z - 772) * .12), (4, 50 + (z - 772) * .12)], (0, 4, z), UP, 'steel', 20, .6)
        K.box((0, -50 - (z - 772) * .1, z), (36, 8, 10), 'dark', bevel=1.5)
    for s in (-1, 1):
        piston(K, (s * 30, -40, 760), (s * 44, -56, 846), 4)
    # 胸の殻
    CH = [RS(0, 56, -62, 72, 842, 2.3), RS(0, 84, -84, 92, 866, 2.4), RS(0, 96, -92, 100, 896, 2.5), RS(0, 94, -88, 98, 924, 2.4), RS(0, 60, -62, 70, 946, 2.2)]
    K.loft(CH, 'yellow', th=8, bevel=2, cap=(True, True))
    for k in range(4):
        for i in range(16):
            if i in (0, 1, 2) and k < 3:
                continue
            K.rivets(quad(CH, k, i), outw(CH, k, i), step=22, ins=5, r=1.8)
    for i in (4, 12):
        face(K, CH, 1, i).grille(26, 18, 3, 2, 3, 4, 'steel')
        f = face(K, CH, 2, i); f.box((0, 0, 1.2), (30, 22, 3), 'yellow2', bevel=1.2)
    # 胸の V 字の装甲（左右）と真ん中の黒い背骨、シアンの灯り
    for s in (-1, 1):
        K.flip = s < 0
        top = [(8, -98, 940), (88, -92, 932), (98, -88, 905), (74, -100, 872), (8, -108, 846)]
        plate(K, top, 12, FWD, 'yellow', 2.2)
        plate(K, [(16, -111, 928), (70, -104, 924), (64, -108, 892), (16, -112, 868)], 4, FWD, 'yellow2', 1)
        K.rivets([V((14, -112, 930)), V((80, -104, 926)), V((66, -110, 878)), V((14, -114, 856))], FWD, step=16, ins=4, r=1.5)
        strip(K, (40, -112, 913), (60, -110, 913), 3, 'glow')
        # 首の横の装甲（上に青い灯り）
        K.box((78, -22, 922), (34, 64, 54), 'yellow', bevel=4)
        K.box((78, -56, 930), (22, 6, 26), 'dark', bevel=1.5)
        K.box((78, -60, 935), (12, 3, 8), 'glow', bevel=.5, seg=1)
        K.box((78, -22, 951), (26, 46, 6), 'yellow2', bevel=1.5)
        # 脇の黒い板と通気口
        K.box((100, -10, 860), (14, 70, 50), 'dark', bevel=2)
        for z in (848, 860, 872):
            K.box((107, -10, z), (3, 54, 5), 'black', bevel=.5, seg=1)
    K.flip = False
    K.box((0, -104, 890), (16, 12, 92), 'dark', bevel=2)
    for z in (862, 878, 894, 910):
        K.box((0, -111, z), (12, 4, 6), 'steel', bevel=.6, seg=1)
    K.box((0, -112, 922), (14, 3, 5), 'glow', bevel=.4, seg=1)
    K.box((0, -110, 852), (20, 3, 4), 'glow', bevel=.4, seg=1)
    K.cyl((0, -30, 936), (0, -36, 962), 20, 'dark', 16, bevel=1.5)
    for z in (942, 950, 958):
        K.lathe([(-1.5, 22), (1.5, 22)], (0, -33, z), UP, 'steel', 16, .3)
    # 背中: 背負い板・放熱口・青い灯り・背骨
    BP = [RS(0, 66, 70, 128, 838, 3), RS(0, 74, 74, 134, 870, 3), RS(0, 74, 74, 134, 928, 3), RS(0, 60, 70, 122, 948, 3)]
    K.loft(BP, 'yellow', th=0, bevel=2)
    for k in range(3):
        for i in (7, 8, 9, 10, 11):
            K.rivets(quad(BP, k, i), outw(BP, k, i), step=20, ins=5, r=1.7)
    bk = face(K, BP, 1, 9)
    bk.grille(36, 44, 7, 2, 4, 5, 'steel', 0, 4)
    K.box((0, 136, 850), (34, 4, 7), 'lamp', bevel=.5, seg=1)
    K.box((0, 133, 850), (44, 6, 14), 'dark', bevel=1.5)
    for s in (-1, 1):
        K.flip = s < 0
        K.box((48, 132, 900), (20, 6, 34), 'yellow2', bevel=1.5)
        K.box((48, 136, 905), (8, 3, 8), 'glow', bevel=.4, seg=1)
    K.flip = False
    K.box((0, 70, 800), (36, 40, 90), 'dark', bevel=3)
    for z in (770, 790, 810, 830):
        K.box((0, 92, z), (30, 6, 8), 'steel', bevel=.8, seg=1)


# ---------- 腰と推進器 ----------
def build_pelvis(K):
    K.bone = 'pl_pelvis'
    K.box((0, 14, 702), (112, 86, 56), 'dark', bevel=5)
    for y in (-10, 14, 38):
        K.box((0, y, 732), (90, 8, 6), 'steel', bevel=.8, seg=1)
    for s in (-1, 1):
        K.lathe([(-14, 32), (14, 32), (16, 26)], (s * 70, 24, 610), (s, 0, 0), 'dark', 20, 1.2)
        K.lathe([(0, 18), (6, 16), (8, 0)], (s * 86, 24, 610), (s, 0, 0), 'steel', 14, .6)
    # 股の前垂れ（下へとがる）と後ろの板
    front = [(-60, -58, 752), (60, -58, 752), (56, -64, 700), (40, -62, 620), (0, -50, 530), (-40, -62, 620), (-56, -64, 700)]
    plate(K, front, 22, FWD, 'yellow', 2.6)
    plate(K, [(-34, -66, 740), (34, -66, 740), (28, -68, 680), (0, -64, 600), (-28, -68, 680)], 5, FWD, 'yellow2', 1.2)
    K.rivets([V((-50, -66, 745)), V((50, -66, 745)), V((10, -58, 560)), V((-10, -58, 560))], FWD, step=20, ins=6, r=1.8)
    K.box((0, -70, 690), (4, 3, 36), 'glow', bevel=.4, seg=1)
    back = [(-58, 58, 748), (58, 58, 748), (50, 64, 680), (34, 64, 590), (0, 56, 500), (-34, 64, 590), (-50, 64, 680)]
    plate(K, back, 20, BK, 'yellow', 2.6)
    K.box((0, 66, 640), (4, 3, 22), 'glow', bevel=.4, seg=1)
    # 推進器（卵形の殻、後ろ下を向く噴射口）
    for s in (-1, 1):
        cx = s * 140
        TILT = .28    # 後ろへ行くほど下がる（側面図の噴射口は後ろ下を向く）
        cz = lambda y: 640 + (y + 74) * -TILT
        prof = [(-74 + 70 * (1 - math.cos(t)), max(.16, math.sin(t))) for t in (0.18, .45, .7, .95, 1.2, 1.45)] + [(0, .995), (50, 1.0), (100, .95), (140, .87), (166, .8)]
        rings = [RY(cx, cz(y), 56 * k, 100 * k, y, 2.0) for y, k in prof]
        K.loft(rings, 'yellow', th=0, bevel=2)
        for kk in range(1, len(rings) - 2):
            for i in range(16):
                if i % 2 == 0:
                    q = quad(rings, kk, i); c = sum(q, V()) / 4
                    K.rivets(q, c - V((cx, c.y, cz(c.y))), step=24, ins=5, r=1.8, skip=.5)
        # 帯と継ぎ目、上の黒い窓、横のシアン
        for y in (-20, 100):
            K.loft([RY(cx, cz(y + d), 57 * (.995 if y > 0 else .99), 101 * (.995 if y > 0 else .99), y + d, 2.0) for d in (-3, 3)], 'dark', th=0, bevel=.6)
        K.box((cx, 30, 742 + 10), (26, 60, 10), 'dark', rot=(-8 + 6, 0, 0), bevel=2)
        K.box((cx, 30, 748 + 10), (14, 40, 4), 'black', rot=(-8 + 6, 0, 0), bevel=.6)
        K.box((cx - s * 20, -60, 560), (40, 10, 16), 'black', bevel=2)    # 正面の下の溝（取っ手）
        # 噴射口: 筒の口と同じだ円の黒い輪（溝つき）、奥に青い光
        y0, k0 = 166, .8
        NZ = [(0, 1.0), (6, 1.04), (14, 1.04), (18, .98), (26, .98), (30, 1.03), (40, 1.03), (44, .9)]
        K.loft([RY(cx, cz(y0 + d), 56 * k0 * f, 100 * k0 * f, y0 + d, 2.0) for d, f in NZ], 'dark', th=0, bevel=1)
        K.loft([RY(cx, cz(y0 + d), 56 * k0 * f, 100 * k0 * f, y0 + d, 2.0) for d, f in ((44, .9), (40, .74), (20, .7))], 'black', th=0, bevel=0)
        K.loft([RY(cx, cz(y0 + 22), 56 * k0 * f, 100 * k0 * f, y0 + 22, 2.0) for f in (.7, .02)], 'lamp', th=0, bevel=0)
        for i in range(10):
            a = 2 * PI * i / 10
            K.bolt(V((cx + math.cos(a) * 56 * k0 * 1.04, y0 + 10, cz(y0 + 10) + math.sin(a) * 100 * k0 * 1.04)), V((math.cos(a), 0, math.sin(a))), 1.8, 'steel')
        # 腰とつなぐ支え
        K.box((s * 78, 20, 660), (36, 70, 60), 'dark', bevel=4)
        piston(K, (s * 70, 50, 700), (s * 110, 90, 690), 5)


# ---------- 脚（関節の向き。原点は関節、下が -Z） ----------
def build_thigh(K):
    K.bone = 'pl_thigh'
    K.lathe([(-28, 0), (-20, 22), (0, 30), (20, 22), (28, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    TR = [RS(0, 26, -24, 26, -12, 3), RS(0, 28, -26, 30, -60, 3), RS(0, 26, -24, 28, -90, 3)]
    K.loft(TR, 'dark', th=0, bevel=1.4)
    plate(K, [(-30, -30, -20), (30, -30, -20), (32, -36, -70), (0, -40, -92), (-32, -36, -70)], 10, FWD, 'yellow', 2)
    for s in (-1, 1):
        plate(K, [(s * 30, -20, -18), (s * 30, 24, -18), (s * 34, 20, -80), (s * 32, -24, -84)], 8, (s, 0, 0), 'yellow2', 1.6)
    piston(K, (0, 30, -10), (0, 32, -86), 6)
    K.lathe([(-34, 26), (34, 26)], (0, 5, -97), LT, 'dark', 20, 1.5)
    for s in (-1, 1):
        K.lathe([(0, 32), (5, 30), (8, 22), (9, 12)], (s * 34, 5, -97), (s, 0, 0), 'dark', 20, .6)
        K.lathe([(-1, 24), (1, 24)], (s * 43, 5, -97), (s, 0, 0), 'steel', 20, .3)
        K.lathe([(0, 11), (3, 10), (5, 0)], (s * 42, 5, -97), (s, 0, 0), 'steel', 12, .3)
        for i in range(6):
            a = 2 * PI * i / 6
            K.bolt(V((s * 42, 5 + math.cos(a) * 18, -97 + math.sin(a) * 18)), (s, 0, 0), 1.6, 'steel')


def build_shin(K):
    K.bone = 'pl_shin'
    # 膝当て（上がとがる）
    plate(K, [(-26, -30, -40), (26, -30, -40), (22, -38, -6), (0, -40, 18), (-22, -38, -6)], 12, FWD, 'yellow', 2)
    SH = [RS(0, 36, -38, 44, -24, 2.1), RS(0, 44, -44, 70, -64, 2.1), RS(0, 38, -38, 66, -116, 2.1), RS(0, 28, -28, 40, -172, 2.0),
          RS(0, 22, -22, 26, -228, 2.0), RS(0, 22, -24, 28, -262, 2.0)]
    K.loft(SH, 'yellow', th=8, bevel=2, cap=(True, True))
    for k in range(5):
        for i in range(16):
            if i % 2 == 0:
                K.rivets(quad(SH, k, i), outw(SH, k, i), step=20, ins=5, r=1.7, skip=.4)
    for k, i in ((1, 1), (3, 1), (2, 9)):
        f = face(K, SH, k, i); f.box((0, 0, 1.2), (24, 34, 3), 'yellow2', bevel=1.2)
    face(K, SH, 2, 1).slot(0, -20, 14, 8)
    # ふくらはぎの横のひれ（正面図で外へ張り出す）と黒い筋、シアン
    for s in (-1, 1):
        plate(K, [(s * 48, -20, -40), (s * 56, 30, -50), (s * 54, 36, -120), (s * 44, -10, -140)], 8, (s, 0, 0), 'yellow', 1.8)
        K.box((s * 30, -32, -150), (6, 4, 60), 'dark', bevel=1)
    # 後ろの骨格とピストン（開いた所から見える）
    K.box((0, 40, -150), (26, 20, 180), 'dark', bevel=3)
    for s in (-1, 1):
        piston(K, (s * 12, 52, -40), (s * 12, 48, -240), 4.5)
    K.lathe([(-28, 22), (28, 22)], (0, 20, -275), LT, 'dark', 20, 1.2)
    for s in (-1, 1):
        K.lathe([(0, 18), (5, 16), (7, 8)], (s * 28, 20, -275), (s, 0, 0), 'steel', 14, .5)


def build_foot(K):
    """足（足首が原点。水平）。地面は Z = -190。前へとがった靴と、左右の板、かかとの蹴爪。"""
    K.bone = 'pl_foot'
    g = -190
    K.lathe([(-22, 0), (-16, 18), (0, 24), (16, 18), (22, 0)], (0, 0, 0), LT, 'steel', 16, 0)
    K.box((0, 6, -40), (34, 44, 56), 'dark', bevel=4)
    # 甲（足首の前から、つま先へ細く下がる）
    top = [(-24, -24, -24), (24, -24, -24), (18, -100, g + 46), (0, -172, g + 8), (-18, -100, g + 46)]
    plate(K, top, 9, (0, -.6, .8), 'yellow', 1.6)
    plate(K, [(-14, -40, -48), (14, -40, -48), (10, -100, g + 54), (0, -140, g + 30), (-10, -100, g + 54)], 3, (0, -.6, .8), 'yellow2', .8)
    K.hull([V(p) for p in ((-26, -40, g), (26, -40, g), (0, -178, g), (-22, -50, g + 34), (22, -50, g + 34), (0, -168, g + 8), (-18, -24, -30), (18, -24, -30))], 'dark', 1.4)
    for s in (-1, 1):
        # 足首の丸い当て（側面図の足首の円）と、甲の横の小さな板、つま先の爪
        K.lathe([(0, 26), (5, 24), (8, 16), (9, 8)], (s * 26, 0, 0), (s, 0, 0), 'dark', 18, .5)
        K.lathe([(0, 12), (3, 10), (5, 0)], (s * 34, 0, 0), (s, 0, 0), 'steel', 12, .3)
        plate(K, [(s * 30, -30, -26), (s * 30, 30, -26), (s * 34, 36, -92), (s * 36, -20, -112), (s * 34, -60, -96)], 6, (s, 0, .1), 'yellow', 1.4)
        plate(K, [(s * 34, -10, -52), (s * 34, 20, -54), (s * 37, 22, -86), (s * 37, -10, -96)], 3, (s, 0, .1), 'yellow2', .8)
        K.hull([V(p) for p in ((s * 22, -70, g), (s * 34, -70, g), (s * 28, -140, g), (s * 26, -74, g + 22), (s * 32, -74, g + 18))], 'dark', 1)
    # かかとの蹴爪と噴射口
    plate(K, [(-22, 20, -40), (22, 20, -40), (18, 86, g + 40), (0, 104, g + 6), (-18, 86, g + 40)], 10, BK, 'yellow', 1.6)
    K.box((0, 34, g + 16), (30, 34, 26), 'dark', bevel=3)
    K.lathe([(0, 10), (6, 10), (8, 6)], (0, 34, g + 2), DN, 'lamp', 14, .3)
    K.box((0, -40, g + 5), (40, 90, 10), 'dark', bevel=2)


# ---------- 肩と翼（組み上げた姿の座標。右は鏡写し） ----------
def build_shoulder(K, s):
    K.bone = 'pl_shoulder_L' if s > 0 else 'pl_shoulder_R'
    K.flip = s < 0
    K.box((104, 12, 930), (46, 80, 56), 'yellow', bevel=4)
    K.box((104, 12, 960), (36, 60, 6), 'yellow2', bevel=1.5)
    K.rivets([V((82, -28, 905)), V((127, -28, 905)), V((127, -28, 955)), V((82, -28, 955))], FWD, step=14, ins=4, r=1.5)
    K.box((104, -30, 935), (14, 3, 5), 'glow', bevel=.4, seg=1)
    # 翼: 前の上の縁が外へ下がりながら後ろへ流れ、先がとがる
    A, B, C = V((96, -46, 1004)), V((364, 272, 884)), V((130, 152, 912))
    A2, C2, B2 = V((112, -34, 930)), V((132, 150, 884)), V((356, 266, 872))
    K.hull([A, B, C, A2, C2, B2] + [p + V((-14, 6, -10)) for p in (A, C, A2, C2)], 'yellow', 2.4)
    n = (B - A).cross(C - A).normalized()
    if n.z < 0:
        n = -n
    m = (A2 - A).cross(B - A).normalized()
    if m.y > 0:
        m = -m
    # 前の面の板と溝、上の面のボルト、下の縁の光
    K.hull([A.lerp(A2, .12) + m * 1, A.lerp(B, .85) + m * 1, A2.lerp(B2, .85) + m * 1, A2.lerp(A, .12) + m * 1,
            A.lerp(A2, .12) + m * 5, A.lerp(B, .85) + m * 5, A2.lerp(B2, .85) + m * 5, A2.lerp(A, .12) + m * 5], 'yellow2', 1)
    K.rivets([A, B, C, C], n, step=26, ins=10, r=1.9)
    K.seam([A, B, C, A.lerp(C, .5)], n, .2, .3, .8, .3)
    K.tube([A2.lerp(B2, .2) + m * 4, A2.lerp(B2, .96) + m * 4], 2.4, 'glow', 6, 3)
    K.tube([A.lerp(B, .3) + m * 6 + V((0, 0, -12)), A.lerp(B, .6) + m * 6 + V((0, 0, -16))], 2, 'glow', 6, 3)
    K.hull([A2, B2, C2, A2 + V((10, 20, -16)), C2 + V((0, -10, -12)), B2 + V((-20, -12, -4))], 'dark', 1.5)
    # 肩の関節（円盤）
    K.lathe([(-16, 40), (16, 40), (20, 32)], (118, 20, 905), LT, 'dark', 28, 1.2)
    K.lathe([(0, 26), (6, 24), (10, 12)], (136, 20, 905), LT, 'steel', 20, .6)
    for i in range(8):
        a = 2 * PI * i / 8
        K.bolt((136, 20 + math.cos(a) * 32, 905 + math.sin(a) * 32), LT, 1.8, 'steel')
    K.flip = False


# ---------- 腕（関節の向き。原点は関節、下が -Z） ----------
def build_uarm(K):
    K.bone = 'pl_uarm'
    K.lathe([(-24, 0), (-18, 22), (0, 28), (18, 22), (24, 0)], (0, 0, 0), LT, 'steel', 20, 0)
    UA = [RS(0, 28, -30, 30, -14, 2.2), RS(0, 32, -33, 33, -56, 2.3), RS(0, 29, -30, 30, -104, 2.3), RS(0, 22, -24, 24, -126, 2.2)]
    K.loft(UA, 'yellow', th=6, bevel=2, cap=(True, True))
    for k in range(3):
        for i in range(0, 16, 2):
            K.rivets(quad(UA, k, i), outw(UA, k, i), step=18, ins=4, r=1.6, skip=.4)
    for i in (5, 13):
        face(K, UA, 1, i).box((0, 0, 1), (18, 30, 3), 'yellow2', bevel=1)
    K.box((0, 0, -136), (30, 32, 20), 'dark', bevel=2)
    K.lathe([(-24, 22), (24, 22)], (0, 0, -150), LT, 'dark', 20, 1.2)
    for s in (-1, 1):
        K.lathe([(0, 18), (5, 16), (7, 8)], (s * 24, 0, -150), (s, 0, 0), 'steel', 14, .5)


def forearm(K, s):
    FA = [RS(0, 26, -27, 27, -16, 2.2), RS(0, 34, -33, 33, -62, 2.3), RS(0, 32, -31, 31, -126, 2.3), RS(0, 24, -24, 24, -172, 2.2)]
    K.loft(FA, 'yellow', th=6, bevel=2, cap=(True, True))
    for k in range(3):
        for i in range(0, 16, 2):
            K.rivets(quad(FA, k, i), outw(FA, k, i), step=18, ins=4, r=1.6, skip=.4)
    f = face(K, FA, 1, 5 if s > 0 else 13); f.box((0, 0, 1), (22, 50, 3), 'yellow2', bevel=1)
    face(K, FA, 1, 1).slot(0, 10, 16, 10)
    # 手（拳）
    K.box((0, 0, -186), (32, 36, 28), 'dark', bevel=4)
    K.box((0, 0, -212), (30, 38, 28), 'dark', bevel=5)
    for i in range(4):
        K.box((-11 + i * 7.5, -18, -212), (6, 6, 24), 'steel', bevel=1.2)
    K.box((s * -18, -8, -198), (7, 16, 22), 'steel', bevel=2)


def build_forearms(K):
    K.bone = 'pl_forearmL'
    forearm(K, 1)
    K.box((26, 0, -50), (14, 44, 70), 'dark', bevel=2)       # ブレードの台
    K.bone = 'pl_forearmR'
    forearm(K, -1)
    # ライフル（腕に沿って下へ。銃口は MUZZLE）
    o = -40   # 腕の前（-Y）に寄せる
    K.box((0, o, -150), (24, 40, 70), 'dark', bevel=3)          # 床尾
    K.box((0, o, -270), (30, 48, 190), 'dark', bevel=3)          # 機関部
    K.box((0, o - 26, -260), (18, 10, 120), 'grey', bevel=2)
    K.box((0, o, -420), (24, 36, 120), 'dark', bevel=2.5)        # 銃身の覆い
    for i in range(5):
        K.box((0, o, -380 - i * 18), (26, 38, 4), 'steel', bevel=.8, seg=1)
    K.cyl((0, o, -470), (0, o, -548), 8, 'steel', 14, bevel=.6)
    K.lathe([(0, 12), (16, 12), (18, 8)], (0, o, -540), DN, 'dark', 14, .8)
    K.box((0, o + 30, -250), (14, 22, 40), 'dark', rot=(-15, 0, 0), bevel=2)   # 弾倉
    K.box((0, o - 34, -300), (12, 16, 60), 'dark', bevel=2)                     # 照準
    K.lathe([(0, 6), (8, 6)], (0, o - 34, -268), DN, 'black', 10, .3)
    for x in (-16, 16):
        K.box((x, o, -320), (3, 6, 110), 'glow', bevel=.4, seg=1)
    K.box((0, o + 25, -210), (10, 10, 26), 'steel', bevel=1.5)                 # 握り


def build_blade(K):
    K.bone = 'pl_blade'   # 原点は付け根。-Z へ 495 画素
    secs = [(10, 8, 30), (-40, 12, 40), (-200, 11, 38), (-360, 9, 30), (-440, 5, 16), (-495, .6, 1.2)]
    rings = [[V((x * w, y * d, z)) for x, y in ((0, -1), (1, -.25), (1, .35), (0, 1), (-1, .35), (-1, -.25))] for z, w, d in secs]
    K.loft(rings, 'yellow2', th=0, bevel=.8)
    # 背の黒い筋と、刃の両面のシアンの溝
    K.loft([[V((x * w * 1.1, 22 + y * 5, z)) for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0))] for z, w, d in secs[:4]], 'dark', th=0, bevel=.5)
    for s in (-1, 1):
        K.box((s * 10, -8, -210), (2, 4, 300), 'glow', bevel=.3, seg=1)
    K.box((0, 4, 8), (30, 60, 40), 'dark', bevel=3)
    K.box((0, 4, 30), (24, 44, 10), 'steel', bevel=1.5)


def build():
    MT = mats()
    K = Kit()
    build_head(K); build_torso(K); build_pelvis(K)
    build_thigh(K); build_shin(K); build_foot(K)
    for s in (-1, 1):
        build_shoulder(K, s)
    build_uarm(K); build_forearms(K); build_blade(K)
    # 部品の原点（画素）。組み上げた姿の座標で書いた部品だけ
    torso = V((0, 0, 760))
    origins = {'pl_torso': torso, 'pl_pelvis': V((0, 0, 625)), 'pl_head': torso + V((0, -40, 185)),
               'pl_shoulder_L': torso + V((110, 20, 150)), 'pl_shoulder_R': torso + V((-110, 20, 150))}
    for name, b in K.b.items():
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=.05)
        o = origins.get(name, V((0, 0, 0)))
        bmesh.ops.transform(b, matrix=M.Scale(KPX, 4) @ M.Translation(-o), verts=b.verts)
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


def layout():
    """組み上げた姿（三面図の立ち姿。ゲームの関節と同じ）。"""
    torso = xform(TORSO)
    out = [
        ('pl_pelvis', [xform(PELVIS)]),
        ('pl_torso', [torso]),
        ('pl_head', [torso @ xform(HEAD)]),
        ('pl_shoulder_L', [torso @ xform(SHOULDER)]),
        ('pl_shoulder_R', [torso @ xform((-SHOULDER[0], SHOULDER[1], SHOULDER[2]))]),
    ]
    uarms, fores = [], {}
    for s, side in ((-1, 'R'), (1, 'L')):
        sh = torso @ xform((s * ARM[0], ARM[1], ARM[2]), (0, 0, s * ARM_OUT))
        uarms.append(sh)
        fores[side] = sh @ xform(ELBOW, (0, 0, -s * ELBOW_IN))
    out += [('pl_uarm', uarms), ('pl_forearmL', [fores['L']]), ('pl_forearmR', [fores['R']]),
            ('pl_blade', [fores['L'] @ xform(BLADE, (BLADE_TILT, 0, 0))])]
    thighs, shins, feet = [], [], []
    for s in (-1, 1):
        hip = xform((s * HIP[0], HIP[1], HIP[2]), (LEG_BEND[0], 0, s * LEG_SPREAD))
        thighs.append(hip)
        kn = hip @ xform(KNEE, (LEG_BEND[1], 0, 0))
        shins.append(kn)
        feet.append(kn @ xform(ANKLE, (LEG_BEND[2], 0, -s * LEG_SPREAD)))
    out += [('pl_thigh', thighs), ('pl_shin', shins), ('pl_foot', feet)]
    return out


PREVIEW = dict(cam_pos=(5.5, 5.0, 10.5), target=(0, 3.0, 0))
