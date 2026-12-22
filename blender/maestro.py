"""マエストロ（空に浮かぶ指揮官機）とドローン。三面図 /mnt/project-files/concept-art/bosses/maestro-{front,side-left,back}-draft.png の
画素を単位に、kit.py と skin.py（曲がった装甲・太さの変わる骨）で組む。座標は画素（X: 機体の左が+、Y: 後ろが+、Z: 上、原点は腰）。
1 画素 = KPX。正面図の x=499、側面図の x=308、縦 765 が原点。

どの部品も「三面図の姿勢のまま」の座標で組み、joint() が関節の行列の逆を掛けて部品の座標に戻す。
関節の位置と、三面図の姿勢の角度は src/bosses/maestro.js の JOINTS と同じ値にする。"""
import math
from mathutils import Matrix as M, Vector as V
from kit import Kit
from kitx import plate, onface, finalize, mats as kmats
from skin import skin, ruled, sweep, curve, keyed
from lib import xform, G2B

PI = math.pi
KPX = 0.0205
AO_DIST = 3.0
EDGE_R = 0.08
NOISE = 2.0
WEAR = 0.6
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

# ---------- 関節（src/bosses/maestro.js の JOINTS と同じ値。原点は腰） ----------
CHEST = (0, 5.6, 0)
HEAD = (0, 3.3, 0.0)            # 胸から（首の付け根）
SHOULDER = (5.37, 0.66, -0.86)  # 胸から
UARM = 4.7
FARM = 4.57
SH_L, SH_R = (0.10, 0.227), (-0.36, -0.22)     # 肩の角度 (x, z)
EL_L, EL_R = (-0.56, 0.18), (-0.33, -0.18)    # ひじの角度 (x, z)
RIB_HINGE = (0.45, 0.0, -2.3)   # 胸から（背骨の横）
POD = (4.6, -0.6, 0)
RINGS = [(-4.8, 6.7), (-7.15, 4.95), (-8.7, 3.05)]  # (高さ, 半径)
BATON = (0.0, -1.1, 0.53)       # 右手から
BATON_ROT = (1.03, 0.0, 0.5)
BATON_LEN = 6.2
P = lambda u: u / KPX

# 役割 → 色（yellow=金、yellow2=黒い装甲、tread=金と黒のまだら、chrome=明るい金、rust=赤紫の内側、
# glow=マゼンタ、lamp=桃色、drill=弱いマゼンタの光）
COL = dict(yellow=0xb48c48, yellow2=0x35302c, dark=0x1f1c1c, steel=0x5c544a, grey=0x3e3934, rust=0x5a2048, rubber=0x191616,
           black=0x0a0909, glow=0xff48c4, chrome=0xd4b066, tread=0x6b5534, drill=0xa02888, lamp=0xffa0ea)


def arm_mats(s):
    """肩・ひじ・手の行列（腰から、ゲームの座標）。s=+1 が左（+x）。"""
    a, b = (SH_L, EL_L) if s > 0 else (SH_R, EL_R)
    sh = xform(CHEST) @ xform((s * SHOULDER[0], SHOULDER[1], SHOULDER[2]), (a[0], 0, a[1]))
    el = sh @ xform((0, -UARM, 0), (b[0], 0, b[1]))
    return sh, el, el @ xform((0, -FARM, 0))


def px(m):
    """ゲームの行列 → 画素の座標の行列"""
    return M.Scale(1 / KPX, 4) @ G2B @ m @ G2B.inverted() @ M.Scale(KPX, 4)


def joint(K, name, m, mirror=False):
    """部品 name を、関節 m（ゲームの行列）の座標で組み始める。mirror: 左の部品を右に写す（関節の座標で左右反転）"""
    K.bone = name
    K.flip = mirror
    K.T = px(m).inverted()


def ball(K, c, r, mat='yellow2', ax=LT, n=20, sq=1):
    K.lathe([(-r * sq * math.cos(PI * i / 8), r * math.sin(PI * i / 8)) for i in range(9)], c, ax, mat, n, 0)


def gem(K, c, ax, r, ring='yellow', mat='drill', w=1.6):
    """金の輪の中の宝石"""
    K.lathe([(-4, r * w), (r * .35, r * w), (r * .5, r * (w * .5 + .55)), (r * .3, r * 1.02), (-4, r * 1.02), (-4, r * w)], c, ax, ring, 24, .5, cap=False)
    K.lathe([(-3, r * 1.02), (r * .2, r * .95), (r * .55, r * .6), (r * .7, 0)], c, ax, mat, 18, 0)
    if mat == 'drill':      # 玉の芯の光
        K.lathe([(r * .55, r * .52), (r * .72, r * .34), (r * .8, 0)], c, ax, 'glow', 12, 0)


def coil(K, a, b, r, n, mats=('yellow2', 'dark')):
    a, b = V(a), V(b); L = (b - a).length; w = L / n
    prof = []; ms = []
    for i in range(n):
        prof += [(i * w, r * .86), (i * w + w * .2, r), (i * w + w * .75, r), (i * w + w * .95, r * .86)]; ms += [mats[i % len(mats)]] * 4
    K.lathe(prof, a, b - a, mats[0], 20, 0, mats=ms[:-1])


# ---------- 胴の外形 ----------
# 高さ → 半幅, 前, 後ろ（三面図の正面と側面の輪郭から）
TORSO = keyed([(470, 60, 40, 34), (445, 84, 58, 56), (420, 128, 88, 78), (400, 166, 110, 96), (365, 180, 130, 120), (330, 185, 142, 136),
               (270, 187, 140, 143), (210, 171, 124, 133), (150, 124, 98, 104), (120, 88, 88, 86), (100, 78, 84, 78)])
TP = 2.25


def tor(a, z, lift=0.0, k=1.0):
    """胴の面の点。a: 0=前, 90=左, 180=後ろ（度）。lift だけ外へ。"""
    w, f, b = TORSO(z); r = math.radians(a); s, c = math.sin(r), math.cos(r)
    x = math.copysign(abs(s) ** (2 / TP), s) * (w * k + lift); y = -math.copysign(abs(c) ** (2 / TP), c) * ((f if c > 0 else b) * k + lift)
    return V((x, y, z))


def tang(x, z, back=True):
    """胴の面で、横の位置が x になる角度"""
    w = TORSO(z)[0]; a = math.degrees(math.asin(min(abs(x) / w, 1) ** (TP / 2)))
    a = 180 - a if back else a
    return a if x >= 0 else 360 - a if back else -a


def strip(K, x0, x1, z0, z1, lift, th, mat, nu=3, nv=14, back=True, **kw):
    """胴の背中（前）の縦の帯。x0, x1: 高さの割合 → 横の位置"""
    def f(u, v):
        z = z0 + (z1 - z0) * v; x = curve(x0, v) + (curve(x1, v) - curve(x0, v)) * u
        return tor(tang(x, z, back), z, lift)
    skin(K, f, th, mat, nu, nv, out=(BK if back else FWD), **kw)


def build_body(K):
    K.bone = 'mae_body'; K.T = M.Identity(4); K.flip = False
    # ---- 背中 ----
    # 内側の暗い胴（肋骨の奥の壁）
    skin(K, lambda u, v: tor(78 + 204 * u, 425 - 330 * v, 0, .86), 8, 'dark', 24, 16, inner='rust', out=lambda p: (0, 1, 0), bevel=0)
    for s in (-1, 1):       # 肩の下のわき（肋骨の扉の後ろ）
        skin(K, lambda u, v: tor(s * (36 + 52 * u), 412 - 104 * v, 0), 8, 'tread', 6, 7, out=(s, -.3, 0), edge='yellow')
        skin(K, lambda u, v: tor(s * (84 + 30 * u), 400 - 110 * v, -2), 8, 'tread', 4, 7, out=(s, 0, 0), edge='yellow')
    # 中央の金の背骨の板
    strip(K, [-21, -21, -18, -15], [21, 21, 18, 15], 428, 112, 12, 10, 'yellow', 4, 16)
    gem(K, tor(180, 368, 13), BK, 11)
    for s in (-1, 1):
        strip(K, [s * 24, s * 23, s * 19], [s * 29, s * 28, s * 23], 345, 150, 0, 4, 'drill', 1, 10, bevel=0)
        strip(K, [s * 31, s * 31, s * 24], [s * 60, s * 58, s * 42], 432, 118, 7, 9, 'yellow2', 3, 14)
        strip(K, [s * 63, s * 63, s * 50, s * 45], [s * 98, s * 94, s * 72, s * 60], 425, 122, 6, 9, 'grey', 3, 14)
        # 肩から腰へ流れる金の帯（側面図の背中の輪郭）
        strip(K, [s * 104, s * 118, s * 108, s * 76, s * 58], [s * 146, s * 154, s * 142, s * 102, s * 72], 415, 128, 13, 12, 'tread', 4, 18, edge='yellow')
        strip(K, [s * 101, s * 113, s * 102, s * 72], [s * 106, s * 118, s * 108, s * 77], 410, 145, 16, 8, 'yellow', 1, 14)
        # 肩甲骨の外側の板
        strip(K, [s * 150, s * 160, s * 152], [s * 170, s * 177, s * 172], 405, 285, 8, 9, 'tread', 3, 8, edge='yellow')
        # わきの骨（腕の後ろに見える曲がった棒）
        for i in range(7):
            z = 318 - i * 27
            sweep(K, [tor(s * (92 + 9 * j), z - 14 + 4.2 * j * (1 if i < 5 else .6), 0, .97) for j in range(6)], [6, 6.5, 6, 5], [4, 4.5, 4, 3], 'yellow' if i % 2 else 'yellow2', n=6)
        for i in range(5):
            z = 300 - i * 34
            sweep(K, [tor(s * (88 + 12 * j), z + 10 * math.sin(j * 1.7 + i), 0, .92) for j in range(5)], 3.4, None, 'rust', n=6)
    # ---- 肩の上の板（鎖骨）と襟 ----
    for s in (-1, 1):
        K.flip = s < 0
        rows = [[(52, -134, 378), (100, -128, 372), (146, -112, 366), (176, -84, 372)],
                [(50, -122, 402), (100, -112, 402), (148, -94, 400), (179, -66, 398)],
                [(62, -84, 420), (104, -76, 420), (148, -60, 416), (178, -38, 410)],
                [(84, -36, 432), (116, -28, 430), (150, -16, 424), (178, 0, 414)],
                [(88, 20, 436), (118, 26, 432), (150, 34, 424), (178, 42, 412)],
                [(80, 66, 432), (112, 74, 424), (146, 80, 412), (174, 84, 396)]]
        rows = [[V(p) for p in r] for r in rows]
        full = lambda u, v, rows=rows: curve([curve(r, u) for r in rows], v)
        skin(K, lambda u, v: full(u * .60, v), 13, 'tread', 7, 14, out=(0, -.5, 1), edge='yellow', bevel=2)
        skin(K, lambda u, v: full(.56 + u * .44, .02 + v * .96) + V((1, -3, 6)), 14, 'yellow', 6, 14, out=(0, -.5, 1), bevel=2)
        # 縁の盛り上がり
        sweep(K, [full(0, v / 8) + V((2, -2, 3)) for v in range(9)], 5, 4, 'yellow', n=6)
        sweep(K, [full(u / 6, 0) + V((0, -1, 2)) for u in range(7)], 5, 5, 'yellow', n=6)
        for k in range(3):
            sweep(K, [full(.12 + .13 * k + .03 * j, .28 + .13 * j) + V((0, 0, 3)) for j in range(5)], [2, 5, 5, 2], [2, 3.4, 3.4, 2], 'yellow2', n=6)
        # 襟（首の両わきに立つ板）
        A = [(122, -34, 414), (120, 0, 424), (118, 40, 426), (108, 78, 416)]; B = [(92, -24, 436), (80, 2, 470), (78, 32, 468), (84, 66, 440)]
        skin(K, ruled(A, B, 7, lambda p: (1, 0, .6)), 11, 'yellow', 9, 5, out=(1, 0, .5), bevel=2)
        skin(K, lambda u, v: ruled(A, B, 7, lambda p: (1, 0, .6))(.2 + .5 * u, .25 + .5 * v) + V((3, 0, 2)), 4, 'yellow2', 6, 4, out=(1, 0, .5))
        # 首の付け根へ流れる黒と金の筋
        for i in range(5):
            t = i / 4
            sweep(K, [(30 + 42 * t, -112 + 10 * t, 398 + 6 * t), (42 + 38 * t, -86 + 14 * t, 418), (50 + 30 * t, -62 + 30 * t, 434)], [5, 6, 4], [4, 5, 3], ('yellow', 'yellow2', 'dark')[i % 3], n=6)
        for x, y, z in ((160, -106, 386), (120, -128, 384), (172, -70, 402), (168, 20, 424), (140, 60, 424)):
            K.bolt((x, y - 2, z + 4), (0, -.7, .7), 3, 'steel')
        # 肩の軸（蛇腹）
        coil(K, (158, 30, 322), (236, 40, 312), 37, 6)
        K.flip = False
    # 胸の上の飾り（菱形の台に宝石）
    K.hull([V(p) for p in ((0, -150, 406), (26, -142, 384), (22, -140, 352), (0, -148, 334), (-22, -140, 352), (-26, -142, 384), (30, -126, 384), (-30, -126, 384), (0, -128, 410), (0, -128, 332))], 'yellow', 2)
    gem(K, (0, -148, 372), FWD, 9, 'chrome')
    skin(K, lambda u, v: (-56 + 112 * u, -132 + abs(u - .5) * 8, 400 - 22 * v), 10, 'yellow', 6, 2, out=FWD)
    # 背骨と、みぞおちの筋
    for i in range(11):
        z = 402 - i * 30
        K.lathe([(-11, 24), (-6, 29), (8, 29), (12, 22)], (0, 72, z), UP, 'yellow2' if i % 2 else 'grey', 14, 1.2)
    for i in range(16):
        a = 2 * PI * i / 16; c, s_ = math.cos(a), math.sin(a)
        sweep(K, [(s_ * 112, -c * 78 + 6, 150), (s_ * 84, -c * 72 + 3, 118), (s_ * 76, -c * 74, 88), (s_ * 96, -c * 92, 60)], [5, 9, 9, 7], [5, 7, 7, 6],
              ('dark', 'yellow2', 'rust', 'yellow2')[i % 4] if i % 8 else 'yellow', up=(s_, -c, 0), n=7)
    K.lathe([(-60, 60), (-20, 64), (20, 60), (60, 74)], (0, 0, 108), UP, 'dark', 24, 0)
    build_hip(K)
    build_column(K)


BELT = keyed([(92, 114, 114), (78, 126, 127), (44, 140, 139), (34, 138, 137), (10, 110, 111)])


def belt(a, z, lift=0):
    w, d = BELT(z); r = math.radians(a); s, c = math.sin(r), math.cos(r); p = 3.2
    return V((math.copysign(abs(s) ** (2 / p), s) * (w + lift), -math.copysign(abs(c) ** (2 / p), c) * (d * (1 if c > 0 else .76) + lift), z))


# 前垂れ: 高さ → 半幅, 前への出（側面図の前の輪郭）
TAB = keyed([(92, 50, 128), (62, 60, 144), (30, 76, 152), (0, 74, 157), (-40, 66, 156), (-80, 60, 148), (-120, 53, 132), (-150, 42, 118), (-170, 16, 108)])


def build_hip(K):
    # 腰の帯（六角に張り出す黒い帯に金の縁）
    n = 8
    for i in range(n):
        a0 = 360 / n * i + .6 - 22.5; a1 = a0 + 360 / n - 1.2
        skin(K, lambda u, v: belt(a0 + (a1 - a0) * u, 86 - 66 * v, 2), 12, 'yellow2', 6, 6, out=lambda p: (p.x, p.y, 0), edge='yellow')
    for z, d, r in ((90, 0, 6), (14, 0, 5)):
        sweep(K, [belt(a * 15, z, d) for a in range(25)], r, r * .8, 'yellow', n=6, sub=2)
    K.lathe([(-60, 70), (-30, 104), (0, 108), (0, 0)], (0, 0, 84), UP, 'dark', 28, 0)
    for s in (1, -1):           # 前と後ろの垂れ
        def tab(u, z, lift=0, s=s):
            w, d = TAB(z); x = (u * 2 - 1) * w
            return V((x, -s * (d * (1 if s > 0 else .73) + lift - abs(x) ** 1.6 * .028), z))
        o = (0, -s, 0)
        skin(K, lambda u, v: tab(u, 92 - 256 * v), 12, 'yellow2', 10, 18, out=o, edge='yellow', bevel=2)
        for q in (0, 1):
            e = lambda u, v, q=q: tab((.0 + .17 * u) if q == 0 else (.83 + .17 * u), 90 - 250 * v, 5)
            skin(K, e, 7, 'yellow', 2, 18, out=o, bevel=1.4)
            e = lambda u, v, q=q: tab((.235 + .11 * u) if q == 0 else (.655 + .11 * u), 20 - 150 * v, 4)
            skin(K, e, 5, 'tread', 2, 12, out=o, edge='yellow')
        # 中央の金の柱（稜線が立つ）と光の筋
        skin(K, lambda u, v: tab(.5 + (u - .5) * (.40 - .10 * v), 96 - 262 * v, 9 + (9 * (1 - abs(u * 2 - 1)) if abs(u - .5) > .1 else 2)), 10, 'yellow', 10, 18, out=o, bevel=1.4)
        skin(K, lambda u, v: tab(.5 + (u - .5) * .036, 12 - 170 * v, 12.5), 3, 'glow', 1, 14, out=o, bevel=0)
        gem(K, (0, -159 if s > 0 else 117, 40), o, 13, 'yellow2', w=2.0)
        K.lathe([(0, 30), (7, 30), (7, 24), (0, 24), (0, 30)], (0, -156 if s > 0 else 114, 40), o, 'yellow', 24, .8, cap=False)
    # 腰の横の玉と、ポッドへの軸
    for s in (-1, 1):
        K.flip = s < 0
        ball(K, (98, 0, -32), 29, 'yellow2'); K.lathe([(-6, 30.5), (6, 30.5)], (98, 0, -32), UP, 'yellow', 24, 1)
        for y in (-1, 1):
            skin(K, lambda u, v: V((98, 0, -32)) + V((math.sin((u - .5) * 1.6), y * math.cos((u - .5) * 1.6) * math.cos(v * 1.2 - .1), math.sin(v * 1.2 - .1))) * 33, 5, 'yellow', 5, 5, out=(0, y, .4))
            K.bolt((98, y * 33, -26), (0, y, 0), 6, 'dark')
        coil(K, (120, 0, -31), (166, 0, -30), 20, 4)
        for i, (y, d) in enumerate(((-26, 0), (24, 10), (-6, 26))):
            sweep(K, [(104, y, -52), (122, y * 1.3, -84 - d), (112, y * 1.4, -116 - d), (90, y, -124 - d)], [9, 10, 8, 7], None, ('yellow2', 'dark', 'grey')[i], n=8)
            K.lathe([(-6, 13), (6, 13)], (120, y * 1.35, -92 - d), (.2, 0, 1), 'yellow', 12, 1.4)
        # 柱の横にぶら下がる機構
        for i in range(4):
            y = -48 + 32 * i
            sweep(K, [(86, y, -60), (104, y, -110), (106, y * .95, -160), (98, y * .9, -204)], [10, 14, 12, 8], [8, 10, 9, 6], ('yellow2', 'grey', 'yellow2', 'dark')[i], up=LT, n=8, sq=3)
            sweep(K, [(100, y + 8, -86), (118, y + 8, -140), (109, y + 6, -196)], [3.5, 5, 3], [3, 4, 3], 'yellow', up=LT, n=6)
        K.flip = False


COLM = keyed([(0, 86, 66), (-60, 92, 70), (-160, 98, 74), (-205, 100, 76), (-262, 90, 74), (-325, 80, 72), (-385, 72, 68), (-440, 68, 66), (-470, 56, 54), (-505, 26, 26)])


def colm(a, z, lift=0):
    w, d = COLM(z); r = math.radians(a)
    return V((math.sin(r) * (w + lift), -math.cos(r) * (d + lift), z))


def build_column(K):
    K.loft([[colm(360 * i / 24, z, -9) for i in range(24)] for z in (0, -100, -205, -262, -325, -385, -440, -470, -500)], 'dark', th=0, bevel=0)
    # 縦の鱗板（段ごとに長さと出が違う）。前後左右の真ん中は光の筋のために空ける
    R = K.rng
    rows = [(-40, -138), (-132, -218), (-212, -282), (-276, -346), (-340, -402), (-396, -446)]
    for j, (z0, z1) in enumerate(rows):
        for q in range(4):
            cuts = [9, 9 + 24 + R.uniform(-4, 4), 57 + R.uniform(-4, 4), 81]
            for a0, a1 in zip(cuts, cuts[1:]):
                l = R.uniform(3 if a0 < 10 or a1 > 80 else -1, 7); d0, d1 = R.uniform(-6, 6), R.uniform(-9, 9); b0, b1 = q * 90 + a0 + .7, q * 90 + a1 - .7
                m = R.choice(['yellow2', 'yellow2', 'grey', 'tread'])
                skin(K, lambda u, v: colm(b0 + (b1 - b0) * u, z0 + d0 + (z1 + d1 - z0 - d0) * v, l + 5 * v), 8, m, 3, 4, out=lambda p: (p.x, p.y, 0), edge='yellow' if R.random() < .3 else m)
    for q in range(4):
        a = q * 90; o = (math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)
        skin(K, lambda u, v: colm(a - 5.5 + 11 * u, -40 - 420 * v, -3), 5, 'yellow2', 2, 16, out=o)
        for z0, z1, w, m in ((-150, -196, 6, 'yellow'), (-196, -262, 2.4, 'glow'), (-262, -318, 5, 'yellow'), (-318, -388, 2.4, 'glow'), (-388, -436, 5, 'yellow')):
            skin(K, lambda u, v: colm(a - w + 2 * w * u, z0 + (z1 - z0) * v, 4 if m == 'yellow' else .6), 5, m, 2, 3, out=o)
        skin(K, lambda u, v: colm(a - .9 + 1.8 * u, -110 - 340 * v, 1.4), 3, 'glow', 1, 12, out=o, bevel=0)
    # 首（下の輪の付け根）と、すぼまる鱗
    K.lathe([(-8, 60), (-8, 76), (-2, 80), (6, 80), (10, 72), (10, 60)], (0, 0, -440), UP, 'yellow2', 32, 1.4)
    K.lathe([(-3, 81.5), (3, 81.5)], (0, 0, -438), UP, 'yellow', 32, .8)
    for j, (z0, z1, l) in enumerate(((-444, -482, 8), (-462, -500, 6), (-480, -516, 5))):
        n = 12
        for i in range(n):
            a0 = 360 / n * (i + .5 * (j % 2)); L = R.uniform(-4, 8)
            def f(u, v):
                w = (u - .5) * (1 - .45 * v); p = colm(a0 + w * 360 / n * 1.02, z0 + (z1 - L - z0) * v, l + 3); return p
            skin(K, f, 7, R.choice(['yellow2', 'grey', 'yellow2', 'rust']), 3, 4, out=lambda p: (p.x, p.y, 0))
    # 先の光の棘
    K.lathe([(0, 12), (18, 23), (34, 20), (104, 0)], (0, 0, -488), DN, 'glow', 8, 0)


# ---------- 核 ----------
def build_core(K):
    """縦に薄い円盤（横から見ると大きな光の円、正面から見ると十字の縦の線）と、玉と、横の羽。"""
    joint(K, 'mae_core', xform(CHEST))
    c = V((0, -62, 233))
    K.lathe([(-12, 0), (-11, 40), (-9, 72), (-4, 96), (0, 101), (4, 96), (9, 72), (11, 40), (12, 0)], c, LT, 'drill', 48, 0)
    R = K.rng
    for s in (-1, 1):       # 円盤の面の中の光の筋
        fx = lambda r: s * (12.6 - 8.5 * (r / 100) ** 2)
        q = lambda a, r: c + V((fx(r), math.cos(a) * r, math.sin(a) * r))
        for r in (52, 78):
            sweep(K, [q(2 * PI * i / 24, r) for i in range(25)], 1.1, None, 'glow', up=LT, n=5, sub=2)
        for i in range(22):
            a = 2 * PI * i / 22 + R.uniform(-.1, .1); r0 = R.uniform(18, 50)
            sweep(K, [q(a + R.uniform(-.16, .16), r0 + (97 - r0) * j / 5) for j in range(6)], [.6, 1.5, .5], None, 'glow' if i % 3 else 'lamp', up=LT, n=5, sub=2)
        for i in range(12):
            a = R.uniform(0, 2 * PI); r = R.uniform(58, 86); K.lathe([(-.4, R.uniform(5, 11)), (.5, R.uniform(3, 6))], q(a, r), (s, 0, 0), 'rust', 7, 0)
    ball(K, (0, -112, 247), 48, 'drill', UP, 28)
    for i in range(14):
        a = 2 * PI * i / 14; sweep(K, [V((0, -112, 247)) + V((math.cos(a + j * .12) * math.sin(t), -math.cos(t), math.sin(a + j * .12) * math.sin(t))) * 48.4 for j, t in enumerate((.3, .7, 1.1, 1.5))], [.5, 1.2, .5], None, 'glow', n=5, sub=2)
    K.lathe([(-1.5, 49), (1.5, 49)], (0, -112, 247), UP, 'glow', 40, 0)
    K.lathe([(-1.2, 101.6), (1.2, 101.6), (1.2, 98), (-1.2, 98), (-1.2, 101.6)], c, LT, 'glow', 64, 0, cap=False)
    skin(K, lambda u, v: (-68 + 136 * u, -166 + 46 * v + 34 * abs(u * 2 - 1) ** 2, 247), 6, 'glow', 14, 3, out=UP, bevel=1)
    skin(K, lambda u, v: (-70 + 140 * u, -168 + 34 * abs(u * 2 - 1) ** 2, 245.5 - 3 * v), 3, 'lamp', 14, 1, out=FWD, bevel=0)
    gem(K, (0, -158, 247), FWD, 9, 'glow', 'lamp', 1.3)


# ---------- 肋骨（左右の扉） ----------
STRAP_I = [(44, -146, 372), (98, -140, 361), (134, -128, 338), (158, -112, 298), (166, -96, 250), (159, -74, 205), (140, -46, 165), (112, -14, 134)]
STRAP_O = [(60, -118, 398), (126, -100, 400), (170, -76, 380), (190, -50, 325), (195, -30, 264), (189, -10, 212), (165, 12, 172), (118, 4, 128)]


def build_rib(K, s):
    joint(K, 'mae_rib_L' if s > 0 else 'mae_rib_R', xform(CHEST) @ xform((RIB_HINGE[0], RIB_HINGE[1], RIB_HINGE[2])), s < 0)
    o = lambda p: (p.x, p.y * .7, 0)
    f = ruled(STRAP_I, STRAP_O, 7, o)
    skin(K, f, 12, 'tread', 24, 4, out=lambda p: (1, -.4, 0), edge='yellow', inner='dark', bevel=2)
    skin(K, lambda u, v: f(.08 + .84 * u, .32 + .40 * v) + V((3, -2, 0)), 5, 'yellow2', 18, 3, out=lambda p: (1, -.4, 0), edge='yellow')
    sweep(K, [V(p) + V((-2, -3, 0)) for p in STRAP_I], 5, 6, 'yellow', n=6)
    sweep(K, [V(p) + V((-9, 0, 0)) for p in STRAP_I], 4, 5, 'drill', n=6)
    for i in range(9):
        K.bolt(f(.06 + .11 * i, .14) + V((4, -4, 0)), (.7, -.7, 0), 2.4, 'steel')
    # 前へ伸びる肋骨: 先（前・中央寄り）→ 横 → 後ろ
    tz = [306, 280, 252, 224, 198, 174, 152]; tx = [38, 52, 66, 58, 58, 48, 46]
    dm = [20, 13, 4, -4, -9, -12, -12]; ds = [6, -2, -16, -28, -36, -36, -28]; dr = [30, 24, 14, 6, 2, 0, 0]
    for k in range(7):
        z = tz[k]; zm, zs, zr = z + dm[k], z + ds[k], z + dr[k]
        w1, f1, _ = TORSO(zm); w2, _, _ = TORSO(zs); w3, _, b3 = TORSO(zr)
        y0 = -146 + (k > 3) * (k - 3) * 9
        pts = [(tx[k], y0, z), (tx[k] + (w1 - tx[k]) * .50, y0 + 14, zm), (w1 * .86, y0 * .60, (zm + zs) / 2), (w2 * .93, -22, zs), (w2 * .90, 34, zs + 4), (w3 * .74, 84, zr)]
        sweep(K, pts, [.8, 5, 6, 6, 6, 5], [1.6, 8.5, 9.5, 9, 8, 6], 'chrome', n=8, sub=5, sq=2.6)
        sweep(K, [V(p) * .97 + V((0, 0, -5)) for p in pts[1:5]], [2, 3, 3, 2], [2, 3.4, 3.4, 2], 'dark', n=6)
    # 肋骨の奥の筋（赤紫と桃色）
    for k in range(9):
        z = 330 - k * 22; w = TORSO(z)[0]
        sweep(K, [(w * .82, -40 + 8 * math.sin(k), z), (w * .72, 0, z - 12), (w * .60, 40, z + 6 * math.cos(k * 2)), (w * .3, 78, z)], 3.6, None, 'drill' if k % 4 == 1 else 'rust', n=6)
    K.flip = False


# ---------- 頭 ----------
def sk(a, e, k=1.0, lift=0):
    """頭骨の面。a: 0=前, 90=左。e: 仰角（度）"""
    A, E = math.radians(a), math.radians(e); c = math.cos(E)
    return V((math.sin(A) * c * (43 * k + lift), -40 - math.cos(A) * c * (62 * k + lift), 532 + math.sin(E) * (47 * k + lift)))


NECK = keyed([(530, 34, 34, 26), (495, 40, 52, 32), (465, 47, 58, 38), (440, 62, 66, 52), (415, 92, 82, 68), (395, 104, 90, 72)])


def neck(a, z, lift=0):
    w, f, b = NECK(z); r = math.radians(a); s, c = math.sin(r), math.cos(r)
    return V((s * (w + lift), -c * ((f if c > 0 else b) + lift), z))


def build_head(K):
    joint(K, 'mae_head', xform(CHEST) @ xform(HEAD))
    # 首: 暗い芯に、金と黒の腱を格子に編む
    K.loft([[neck(15 * i, z, -7) for i in range(24)] for z in (530, 495, 465, 440, 415, 395)], 'dark', th=0, bevel=0)
    for i in range(20):
        a = 18 * i + 9; m = 'yellow' if i % 2 else 'yellow2'
        sweep(K, [neck(a, z, 1) for z in (522, 495, 465, 440, 415, 396)], [3, 4, 4.5, 5.5, 7, 7], [3, 4, 4, 4, 4, 4], m, up=(math.sin(math.radians(a)), -math.cos(math.radians(a)), 0), n=6)
        if i % 2:
            for j, (z0, z1) in enumerate(((505, 478), (478, 450), (450, 424))):
                for d in (-18, 18):
                    sweep(K, [neck(a, z0, 0), neck(a + d * .5, (z0 + z1) / 2, 1), neck(a + d, z1, 0)], 2.4, None, 'yellow', n=5, sub=2)
    skin(K, lambda u, v: neck(180 - 13 + 26 * u, 532 - 134 * v, 7), 8, 'yellow', 3, 12, out=BK)
    for i in range(6):
        K.lathe([(-6, 17), (0, 20), (6, 17)], (0, -58 - i * 3.6, 470 - i * 15), (0, .25, 1), 'dark', 14, 1)
    # 頭骨
    G = [[sk(15 * i, e) for i in range(24)] for e in (-50, -30, -10, 10, 30, 50, 68, 82)]
    K.loft(G, 'yellow2', th=0, bevel=0)
    # 額から頭頂へ回る金の板、後頭部の帯、頭の横の黒い板
    skin(K, lambda u, v: sk((-58 + 116 * u) * (1 - .1 * v), 2 + 24 * abs(u * 2 - 1) ** 2 * .3 + (62 - 10 * abs(u * 2 - 1)) * v, 1, 6), 7, 'yellow', 12, 8, out=(0, -1, .6), bevel=1.6)
    skin(K, lambda u, v: sk((-14 + 28 * u), 60 + 118 * v, 1, 8), 6, 'yellow', 3, 12, out=UP)
    skin(K, lambda u, v: sk(112 + 136 * u, 12 - 24 * v, 1, 5), 6, 'yellow', 12, 3, out=BK)
    for s in (-1, 1):
        K.flip = s < 0
        for a0, a1, e0, e1 in ((62, 100, 24, 60), (104, 150, 20, 62), (60, 84, -8, 18), (112, 146, -40, -16)):
            skin(K, lambda u, v: sk(a0 + (a1 - a0) * u, e0 + (e1 - e0) * v, 1, 4), 5, 'grey', 5, 5, out=(1, 0, .3))
        sweep(K, [sk(a, 20 + (a - 55) * .22, 1, 6) for a in (55, 75, 95, 115, 135, 155)], 4, 5, 'yellow', n=6)
        # 耳の円盤（金の輪と宝石）と小さな角
        c = V((42, -35, 523))
        K.lathe([(0, 26), (10, 26), (15, 23), (15, 15), (8, 13), (0, 13)], c, LT, 'yellow', 28, 1)
        K.lathe([(0, 14), (9, 14), (13, 9), (15, 0)], c, LT, 'yellow2', 20, 0)
        K.lathe([(0, 10), (5, 8), (8, 0)], c + V((12, 0, 0)), LT, 'drill', 16, 0); K.lathe([(6, 5), (8, 3.6), (9, 0)], c + V((12, 0, 0)), LT, 'glow', 12, 0)
        sweep(K, [(53, -30, 545), (56, -26, 560), (55, -20, 580)], [5, 4, .4], [4, 3, .4], 'yellow', n=6)
        # 目の横に走る光の筋
        sweep(K, [(16, -106, 524), (32, -92, 522), (42, -66, 524), (44, -58, 525)], [1.6, 2, 2, 1], [1.4, 1.8, 1.8, 1], 'glow', n=6)
        # 頬: 黒い板と金の縁
        skin(K, ruled([(30, -92, 517), (41, -66, 516), (43, -42, 505)], [(20, -92, 492), (33, -66, 470), (37, -44, 474)], 3, lambda p: (1, -.3, 0)), 7, 'grey', 7, 4, out=(1, -.3, 0), edge='yellow')
        # 下あご: 首から前へかぎ形に出る
        sweep(K, [(36, -40, 492), (32, -62, 470), (20, -84, 454), (7, -100, 440), (1, -108, 434)], [4, 5, 5, 4, 1], [6, 7, 6.5, 5, 1.2], 'yellow2', n=7, sq=3)
        sweep(K, [(35, -48, 474), (28, -70, 460), (14, -90, 445), (1, -109, 432)], [3, 3.4, 3, 1], [3, 3.4, 3, 1], 'yellow', n=6)
        K.flip = False
    # くちばし形の面（上）
    K.hull([V(p) for p in ((-34, -88, 517), (34, -88, 517), (-17, -108, 512), (17, -108, 512), (0, -113, 508), (-24, -80, 500), (24, -80, 500), (-8, -106, 482), (8, -106, 482), (0, -113, 460), (0, -99, 472))], 'yellow', 1.8)
    K.hull([V(p) for p in ((-4, -114, 504), (4, -114, 504), (0, -117, 500), (0, -115, 466), (-2, -108, 470), (2, -108, 470))], 'chrome', .8)
    for z in (498, 488):
        for s in (-1, 1):
            K.box((s * 14, -106, z), (12, 3, 2.4), 'black', rot=(0, s * 24, s * 24), bevel=0)
    # 額の一つ目
    K.lathe([(0, 21), (7, 20), (10, 14), (4, 12)], (0, -99, 524), FWD, 'yellow2', 24, 1)
    ball(K, (0, -102, 524), 12, 'drill', FWD, 18); K.lathe([(0, 7), (2.4, 5), (3.4, 0)], (0, -112.2, 524), FWD, 'glow', 14, 0)
    # 額から光輪へ上がる刃
    K.hull([V(p) for p in ((-11, -106, 592), (11, -106, 592), (-14, -84, 592), (14, -84, 592), (-6, -104, 545), (6, -104, 545), (-9, -92, 550), (9, -92, 550), (0, -110, 566))], 'yellow', 1.6)
    # 光輪: 角ばった帯に鋲、正面に菱形の飾り
    c = V((0, 2, 589)); r = 124
    K.lathe([(-11, r - 11), (-11, r), (-7, r + 3), (7, r + 3), (11, r), (11, r - 11), (-11, r - 11)], c, UP, 'yellow', 72, 0, cap=False)
    K.lathe([(-12.5, r - 3), (-12.5, r + 1), (-10, r + 1), (-10, r - 3), (-12.5, r - 3)], c, UP, 'yellow2', 72, 0, cap=False)
    for i in range(24):
        a = 2 * PI * (i + .5) / 24; o = V((math.sin(a), -math.cos(a), 0)); K.bolt(c + o * (r + 3), o, 3, 'yellow2' if i % 3 else 'steel')
    for a in (PI / 2, PI, 3 * PI / 2):
        o = V((math.sin(a), -math.cos(a), 0)); K.lathe([(0, 7), (4, 7), (8, 4), (10, 0)], c + o * (r + 2), o, 'yellow2', 12, .5)
    R = K.rng; n = 40
    for i in range(n):          # 角: 前が高く、後ろへ低くなる。長短を交ぜる
        a = 2 * PI * (i + .5) / n; t = abs((a + PI) % (2 * PI) - PI) / PI
        h = (120 - 80 * t) * (1, .40, .74, .28)[i % 4] * R.uniform(.88, 1.06); w = 4.6 if i % 2 == 0 else 3.6
        p = c + V((math.sin(a) * (r - 6), -math.cos(a) * (r - 6), 8))
        K.lathe([(0, w * 1.3), (h * .12, w), (h * .44, w * .8), (h * .45, w * 1.15), (h * .49, w * 1.15), (h * .5, w * .7), (h * .97, w * .42), (h, 0)], p, UP, 'chrome', 8, 0)
    f = V((0, -132, 592))
    K.hull([f + V(p) for p in ((0, 6, 38), (24, 8, 0), (0, 6, -34), (-24, 8, 0), (0, -6, 26), (14, -6, 0), (0, -6, -24), (-14, -6, 0), (0, 18, 0))], 'yellow', 1.8)
    gem(K, f + V((0, -7, 0)), FWD, 9, 'yellow2')
    K.lathe([(0, 2.4), (12, 1.6), (18, 0)], f + V((0, -12, 0)), FWD, 'yellow', 8, 0)
    K.lathe([(0, 9), (14, 6), (30, 3.6), (32, 5), (36, 3), (74, 0)], f + V((0, 10, 28)), UP, 'yellow', 8, 0)


# ---------- 肩当て（外へ開いた殻） ----------
PAD_I = [(238, -54, 262), (212, -58, 320), (186, -44, 374), (173, -14, 414), (170, 38, 432), (173, 86, 430), (180, 118, 398), (200, 128, 332), (236, 124, 258)]
PAD_O = [(288, -36, 268), (290, -14, 306), (296, 14, 350), (322, 60, 386), (358, 100, 410), (379, 132, 416), (377, 178, 385), (356, 195, 325), (324, 182, 248)]


def build_pad(K, s):
    J = xform(CHEST) @ xform(SHOULDER)
    joint(K, 'mae_pad_L' if s > 0 else 'mae_pad_R', J, s < 0)
    o = lambda p: (p.x - 262, p.y - 60, p.z - 300)
    f = ruled(PAD_I, PAD_O, 13, o)
    skin(K, f, 13, 'tread', 32, 9, inner='yellow2', edge='yellow', out=(0, 0, 1), bevel=2.4)
    # 内側の縁の太い金の帯と、外の縁の細い金の縁、上の板の重なり
    skin(K, lambda u, v: f(.01 + .98 * u, .22 * v) + V(o(f(u, 0))).normalized() * (5 - 3 * v), 7, 'yellow', 30, 2, out=(0, 0, 1), bevel=1.8)
    sweep(K, [f(i / 16, 1) for i in range(17)], 5, 6, 'yellow', up=LT, n=6, sub=2)
    for u0, u1, v0, v1, m in ((.03, .17, .28, .92, 'yellow2'), (.19, .36, .26, .94, 'tread'), (.38, .60, .30, .92, 'yellow2'), (.64, .80, .28, .94, 'yellow2'), (.83, .97, .28, .92, 'yellow2')):
        skin(K, lambda u, v: f(u0 + (u1 - u0) * u, v0 + (v1 - v0) * v) + V(o(f(u0 + (u1 - u0) * u, .5))).normalized() * 4, 6, m, 8, 5, out=lambda p: o(p), edge='yellow', bevel=1.4)
    for i in range(12):
        p = f(.05 + .08 * i, .12); K.bolt(p + V(o(p)).normalized() * 6, o(p), 3.2, 'steel')
    # 上に立つ小さな角
    K.hull([V(p) for p in ((206, 62, 426), (216, 112, 424), (262, 104, 418), (258, 74, 414), (269, 98, 470), (262, 92, 466))], 'grey', 2)
    sweep(K, [(206, 62, 428), (238, 82, 450), (269, 98, 471)], [4, 4, 2], None, 'yellow', n=6)
    sweep(K, [(264, 106, 418), (268, 104, 446), (269, 98, 471)], [4, 4, 2], None, 'yellow', n=6)
    # 殻の内側の骨と赤紫の筋
    for i in range(6):
        u = .22 + .12 * i
        sweep(K, [f(u, v) - V(o(f(u, v))).normalized() * 16 for v in (.08, .35, .65, .9)], [5, 5, 4, 3], [3, 4, 3, 2], 'grey', n=6)
        if i > 2:
            sweep(K, [f(u + .05 + .02 * math.sin(v * 9), v) - V(o(f(u, v))).normalized() * 14 for v in (.15, .4, .65, .85)], 1.5, None, 'drill', n=5)
    K.flip = False


# ---------- 腕 ----------
def bone_frame(a, b, out=(1, 0, 0)):
    """a→b を -Z とし、外（out）を +X とする枠"""
    a, b = V(a), V(b); z = (a - b).normalized(); x = V(out); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    return M(((x.x, y.x, z.x, a.x), (x.y, y.y, z.y, a.y), (x.z, y.z, z.z, a.z), (0, 0, 0, 1))), (b - a).length


def limb(K, L, tab, mat, k0, k1, a0, a1, lift, th, nu, nv, edge=None):
    """腕の装甲の一枚。tab: 割合 → 半幅X, 半幅Y。a は 0=外(+X)、90=前(-Y)"""
    def f(u, v):
        t = k0 + (k1 - k0) * v; w, d = tab(t); r = math.radians(curve(a0, v) + (curve(a1, v) - curve(a0, v)) * u)
        return V((math.cos(r) * (w + lift), -math.sin(r) * (d + lift), -L * t))
    m = math.radians((curve(a0, .5) + curve(a1, .5)) / 2)
    skin(K, f, th, mat, nu, nv, out=(math.cos(m), -math.sin(m), 0), edge=edge, bevel=1.3)


def build_uarm(K, s):
    sh, el, _ = arm_mats(1)
    joint(K, 'mae_uarm_L' if s > 0 else 'mae_uarm_R', sh, s < 0)
    c, e = px(sh).to_translation(), px(el).to_translation()
    # 肩の玉（歯車と小さな玉が詰まった機械）
    ball(K, c, 42, 'dark', LT, 28)
    for i in range(3):
        K.lathe([(-5, 42), (-3, 44.5), (3, 44.5), (5, 42)], c, V((.35, math.cos(i * 1.05), math.sin(i * 1.05))), ('steel', 'yellow2', 'yellow')[i], 28, 1.4)
    for i, (y, z, r) in enumerate(((-18, -20, 14), (12, -22, 14), (-2, 4, 16), (24, 4, 13), (-25, 8, 13), (4, 27, 13))):
        ball(K, c + V((25 if abs(y) + abs(z) > 30 else 33, y, z)), r, ('steel', 'yellow2', 'grey')[i % 3], LT, 14); K.lathe([(0, r * .5), (3, r * .4), (4, 0)], c + V(((25 if abs(y) + abs(z) > 30 else 33) + r * .9, y, z)), LT, 'drill' if i == 2 else 'yellow2', 10, 0)
    F, L = bone_frame(c, e)
    B = K.at(F)
    tab = keyed([(.12, 20, 30), (.2, 24, 35), (.35, 22, 31), (.55, 19, 26), (.72, 19, 27), (.86, 22, 31), (.93, 20, 27)])
    B.loft([[V((math.cos(2 * PI * i / 16) * (tab(t)[0] - 5), math.sin(2 * PI * i / 16) * (tab(t)[1] - 5), -L * t)) for i in range(16)] for t in (.12, .2, .35, .55, .72, .86, .93)], 'dark', th=0, bevel=0)
    # 縦に長い金と黒の板（外から見て、中央の金が下へ細くなる）
    limb(B, L, tab, 'yellow', .17, .80, [-34, -26, -14, -4], [30, 20, 10, 4], 4, 7, 5, 10)
    limb(B, L, tab, 'yellow2', .19, .90, [-86, -62, -44, -34], [-37, -29, -17, -8], 2, 7, 4, 10, 'yellow')
    limb(B, L, tab, 'yellow2', .24, .90, [33, 24, 14, 8], [84, 66, 50, 40], 2, 7, 4, 10, 'yellow')
    limb(B, L, tab, 'yellow', .18, .88, [90, 74, 62, 66], [138, 130, 122, 128], 3, 7, 4, 10)
    limb(B, L, tab, 'yellow', .20, .86, [-138, -128, -118, -112], [-92, -72, -56, -48], 3, 7, 4, 10)
    limb(B, L, tab, 'grey', .2, .88, [142, 136, 130, 136], [218, 226, 232, 226], 2, 7, 5, 10)
    limb(B, L, tab, 'tread', .82, .93, [-60, -56], [60, 56], 5, 7, 6, 3, 'yellow')
    limb(B, L, tab, 'yellow2', .83, .935, [70, 74], [290, 286], 5, 7, 9, 3, 'yellow')
    for y in (-10, 10):
        B.box((26, y, -L * .19), (5, 7, 12), 'steel', bevel=1.2)
    # ひじ: 横向きの樽に、輪と宝石
    K.lathe([(-31, 0), (-31, 14), (-26, 22), (-14, 28), (0, 30), (14, 28), (26, 22), (31, 14), (31, 0)], e, LT, 'yellow2', 28, 1.2)
    for x in (-13, 13):
        K.lathe([(-3, 30), (3, 30)], e + V((x, 0, 0)), LT, 'steel', 28, 1)
    K.lathe([(-1.5, 31), (1.5, 31)], e, LT, 'yellow', 28, .5)
    K.lathe([(0, 23), (4, 23), (6, 19), (6, 15), (2, 13)], e + V((27, 0, 0)), LT, 'steel', 24, .8)
    gem(K, e + V((28, 0, 0)), LT, 9, 'yellow2'); gem(K, e + V((-31, 0, 0)), RT, 8, 'yellow2')
    K.flip = False


def build_farm(K, s):
    _, el, hd = arm_mats(1)
    joint(K, 'mae_farm_L' if s > 0 else 'mae_farm_R', el, s < 0)
    a, b = px(el).to_translation(), px(hd).to_translation()
    F, L = bone_frame(a, b); B = K.at(F)
    # ひじを両側からはさむ金の股と、2本の骨
    for x in (-1, 1):
        sweep(B, [(x * 24, 4, -14), (x * 23, 2, -34), (x * 14, 0, -54)], [5, 6, 6], [10, 12, 10], 'yellow', up=(0, 1, 0), n=8, sq=3)
    sweep(B, [(0, -5, -26), (0, -4, -52), (0, -2, -100), (0, 0, -150), (0, 0, -L + 14)], [18, 15, 10, 8.5, 12], [20, 16, 11, 9.5, 14], 'yellow', up=(0, 1, 0), n=10, sq=2.8)
    sweep(B, [(3, 21, -30), (3, 21, -64), (1, 16, -120), (0, 9, -L + 16)], [9, 9, 6, 6], [9, 8.5, 6, 6], 'yellow2', up=(0, 1, 0), n=8, sq=2.6)
    sweep(B, [(6, 27, -30), (7, 26, -70), (4, 19, -124), (2, 11, -L + 22)], [4, 5, 3.6, 3], [4, 4, 3, 3], 'yellow', up=(0, 1, 0), n=6)
    sweep(B, [(-2, -20, -34), (-1, -19, -80), (0, -14, -132), (0, -9, -L + 22)], [8, 7, 5.5, 5], [6, 6, 5, 4], 'yellow2', up=(0, 1, 0), n=8, sq=2.6)
    skin(B, lambda u, v: V((15 - 6 * v - abs(u - .5) * 6, (u - .5) * (22 - 8 * v), -34 - 92 * v)), 4, 'yellow', 4, 6, out=LT)
    skin(B, lambda u, v: V((-15 + 6 * v + abs(u - .5) * 6, (u - .5) * (22 - 8 * v), -34 - 92 * v)), 4, 'yellow2', 4, 6, out=RT, edge='yellow')
    sweep(B, [(9, 9, -60), (7, 9, -110), (6, 6, -160)], 1.8, None, 'drill', n=5)
    B.lathe([(-4, 15), (4, 15)], (0, 2, -L * .82), UP, 'steel', 14, 1)
    # 手首の輪
    ball(K, b, 17, 'yellow2', LT, 18)
    K.lathe([(-16, 17), (-14, 21), (14, 21), (16, 17)], b, LT, 'yellow', 20, 1)
    gem(K, b + V((15, 0, 0)), LT, 8, 'yellow2', w=1.7)
    K.flip = False


def digit(K, pts, r=5.6, plate=True, up=LT):
    """指: 金の骨を節でつなぐ。最初の節（手の甲）には黒い板をかぶせる"""
    pts = [V(p) for p in pts]; n = len(pts) - 1
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        q = r * (1 - .16 * i); d = (b - a).normalized()
        last = i == n - 1
        sweep(K, [a + d * q * .5, a.lerp(b, .3), a.lerp(b, .7), b - (d * q * .4 if not last else V())], [q * .95, q * .7, q * .75, q * .95 if not last else .6], None, 'chrome', up=up, n=7)
        if i:
            ball(K, a, q * 1.18, 'yellow2', up, 10); K.lathe([(-q * 1.2, q * .6), (q * 1.2, q * .6)], a, up, 'yellow', 8, .4)
        if i < 2:
            o = V(up); o = (o - d * o.dot(d)).normalized()
            sweep(K, [a.lerp(b, .12) + o * q * .7, a.lerp(b, .5) + o * q * .95, a.lerp(b, .86) + o * q * .7], [q * .5, q * .85, q * .5], [1.6, 2.4, 1.4], 'yellow2', up=up, n=6)


def build_hand_L(K):
    """開いた左手。側面図で 5 本の指が下へ扇に開く"""
    _, _, hd = arm_mats(1)
    joint(K, 'mae_hand_L', hd)
    w = px(hd).to_translation()
    S = lambda x, y: (140 + x / 3.5 - 308, 765 - (640 + y / 3.5))       # 側面図の拡大図の画素 → Y, Z
    o = V((0, *S(455, 770))); d = w - V((0, o.y, o.z))                    # 手首のずれを合わせる
    d.x = 0
    F = [([(408, 850), (300, 985), (240, 1060), (180, 1132)], (-4, -14, -20, -24)),
         ([(415, 865), (290, 1040), (215, 1200), (135, 1382)], (2, 8, 14, 0)),
         ([(440, 870), (340, 1080), (280, 1250), (218, 1438)], (3, 14, 20, 2)),
         ([(468, 868), (410, 1090), (372, 1235), (305, 1448)], (3, 14, 20, 2)),
         ([(495, 860), (470, 1080), (450, 1215), (410, 1388)], (2, 8, 14, 0))]
    for i, (ps, xs) in enumerate(F):
        digit(K, [V((w.x + x, *S(*p))) + d for p, x in zip(ps, xs)], (6.6, 7.6, 8, 7.6, 6.8)[i])
    # 手の甲
    y0, z0 = S(450, 850); y1, z1 = S(380, 1000)
    skin(K, lambda u, v: V((w.x + 9 + 5 * v, *S(395 + 105 * u - (70 - 20 * u) * v, 835 + 150 * v))) + d, 8, 'yellow2', 5, 5, out=LT, edge='yellow')
    skin(K, lambda u, v: V((w.x - 9 + 2 * v, *S(395 + 105 * u - (70 - 20 * u) * v, 835 + 130 * v))) + d, 6, 'dark', 4, 4, out=RT)
    ball(K, w + V((0, -4, -16)), 13, 'dark', LT, 14)


def baton_axis():
    m = px(arm_mats(-1)[2] @ xform(BATON, BATON_ROT)); return m, m.to_translation(), (m.to_3x3() @ V((0, 0, 1))).normalized()


def build_hand_R(K):
    """指揮棒を握る右手"""
    _, _, hd = arm_mats(-1)
    joint(K, 'mae_hand_R', hd)
    w = px(hd).to_translation(); _, g, d = baton_axis()
    back = (w - g); back = (back - d * back.dot(d)).normalized(); side = d.cross(back)   # back: 棒から手首の側
    if side.x > 0:
        side = -side                                                                    # side: 機体の外側（右）
    at = lambda a, b, c: g + d * a + back * b + side * c
    K.hull([at(a, b, c) for a in (-30, 32) for b, c in ((16, 12), (16, -12), (38, 10), (38, -10))] + [w + V((0, 0, 0)) + side * c + d * a for c in (-10, 10) for a in (-10, 10)], 'yellow2', 4)
    skin(K, lambda u, v: at(-28 + 58 * u, 38 - 24 * v, 15 + 3 * math.sin(PI * v)), 5, 'yellow2', 5, 4, out=side, edge='yellow')
    for i in range(4):
        h = 27 - 18.5 * i; k = 1 - .06 * abs(i - 1)
        # 甲から外側を通って棒の前へ巻く
        pts = [at(h, 26, 15), at(h + 1, 2, 24 * k), at(h, -20 * k, 17), at(h - 1, -24 * k, -4), at(h - 1, -10, -19), at(h, 6, -15)]
        for j, (a, b) in enumerate(zip(pts, pts[1:])):
            sweep(K, [a, a.lerp(b, .5), b], [6.4, 5.4, 5.8], None, 'yellow2' if j < 3 else 'grey', n=8)
            ball(K, a, 7.6, 'yellow2' if j % 2 else 'dark', d, 12)
            K.lathe([(-1.6, 7.9), (1.6, 7.9)], a, (b - a), 'yellow', 12, .4)
    sweep(K, [at(28, 30, -10), at(38, 6, -22), at(34, -14, -14), at(30, -22, 0)], [7, 6.4, 5.6, 4], None, 'yellow2', n=8)
    ball(K, at(38, 6, -22), 7.6, 'yellow', d, 12)
    sweep(K, [at(-30, 30, 0), at(-42, 34, 8), at(-52, 28, 14)], [5, 4, 1], None, 'yellow2', n=6)


def build_baton(K):
    """指揮棒。原点は握り、ゲームの +Y（画素の +Z）へ 302。"""
    K.bone = 'mae_baton'; K.T = M.Identity(4); K.flip = False
    L = P(BATON_LEN)
    K.cyl((0, 0, -46), (0, 0, 40), 8, 'yellow2', 12)
    for z in (-36, -18, 0, 18):
        K.lathe([(-2.5, 9), (2.5, 9)], (0, 0, z), UP, 'yellow', 12, .4)
    K.lathe([(0, 9), (4, 14), (12, 13), (20, 6), (30, 0)], (0, 0, -44), DN, 'yellow', 12, .5)
    K.lathe([(0, 9), (4, 17), (12, 17), (18, 10), (24, 13), (30, 12), (38, 6), (52, 5)], (0, 0, 36), UP, 'yellow', 16, .6)
    K.lathe([(0, 5), (L - 92, 2.2), (L - 76, .8)], (0, 0, 76), UP, 'chrome', 10, 0)


# ---------- 輪 ----------
def build_ring(K, i, r):
    K.bone = 'mae_ring%d' % (i + 1); K.T = M.Identity(4); K.flip = False
    h = (22, 18, 14)[i]; w = (46, 40, 34)[i]; b = h * .48; c = h * .75
    K.lathe([(-h, r - w), (-h, r - c), (-b, r), (-b, r - 3), (b, r - 3), (b, r), (h, r - c), (h, r - w), (-h, r - w)], (0, 0, 0), UP, 'yellow', 128, 0,
            mats=['tread', 'yellow', 'yellow', 'yellow2', 'yellow', 'yellow', 'tread', 'dark'], cap=False)
    for z in (-h, h):
        K.lathe([(-1.5, r - w + 5), (1.5, r - w + 5), (1.5, r - w + 11), (-1.5, r - w + 11), (-1.5, r - w + 5)], (0, 0, z), UP, 'yellow', 128, 0, cap=False)
    n = int(2 * PI * r / 74)
    for k in range(n):          # 帯の継ぎ目と鋲
        a = 2 * PI * (k + .5) / n; o = V((math.sin(a), -math.cos(a), 0)); f = onface(K, o * (r - 3), o)
        f.box((0, 0, .8), (2, b * 2, 2), 'black', bevel=0)
        for z in (-1, 1):
            K.bolt(o * (r - c * .45) + V((0, 0, z * (b + (h - b) * .55))), (o.x, o.y, z * .8), 2.4, 'steel')
        q = a + PI / n * .7; o2 = V((math.sin(q), -math.cos(q), 0)); K.bolt(o2 * (r - 3), o2, 2.2, 'yellow')
    if i == 2:                  # 前後左右の光の窓と、両わきの菱形の留め具
        for q in range(4):
            a = q * PI / 2
            pt = lambda t, z, l=0: V((math.sin(a + t / r) * (r + l), -math.cos(a + t / r) * (r + l), z))
            sweep(K, [pt(t, 0, 0) for t in (-32, -28, -14, 0, 14, 28, 32)], [2, 5, 5, 5, 5, 5, 2], [3, 6.5, 6.5, 6.5, 6.5, 6.5, 3], 'glow', n=8)
            for z in (-9, 9):
                sweep(K, [pt(t, z, 1) for t in (-34, -12, 12, 34)], 4, 2.4, 'yellow', n=6)
            for t in (-1, 1):
                K.hull([pt(t * 42 + x, z, l) for x, z, l in ((-14, 0, 1), (14, 0, 1), (0, 17, 1), (0, -17, 1), (0, 0, 9), (-14, 0, -8), (14, 0, -8), (0, 17, -8), (0, -17, -8))], 'yellow', 1.2)
                K.bolt(pt(t * 42, 0, 9), (math.sin(a), -math.cos(a), 0), 4, 'yellow2')


# ---------- 腰の左右の格納ポッド ----------
def build_clam(K, s):
    J = xform(POD)
    joint(K, 'mae_clam_L' if s > 0 else 'mae_clam_R', J, s < 0)
    c = px(J).to_translation(); RR = 137.0
    pt = lambda a, r, x: c + V((x, math.sin(a) * r, math.cos(a) * r))       # a: 0=上, 90度=後ろ
    dome = lambda r, l=0: 2 + (68 + l) * max(1 - (r / (RR + 2)) ** 2, 0) ** .85
    # 下地（割れ目から見える赤紫の光）
    K.lathe([(dome(r) - 9, r) for r in (130, 112, 90, 60, 30, 0)], c, LT, 'rust', 48, 0)
    # 外の黒い殻: 4 つに分かれ、それぞれ割れた板の寄せ集め
    R = K.rng
    for q in range(4):
        A0, A1 = q * PI / 2 + .06, (q + 1) * PI / 2 - .06
        for r0, r1, n in ((46, 74 + R.uniform(-5, 5), 2), (0, 100 + R.uniform(-4, 4), 3), (0, 119, 3)):
            r0 = r0 or last; last = r1
            cut = [0] + sorted((k + R.uniform(-.22, .22)) / n for k in range(1, n)) + [1]
            for t0, t1 in zip(cut, cut[1:]):
                l = R.uniform(-2, 3); j0, j1 = R.uniform(-.03, .03), R.uniform(-.03, .03); g = 1.1
                def f(u, v):
                    r = r0 + g + (r1 - r0 - 2 * g) * v; e0 = A0 + (A1 - A0) * t0 + (g / r if t0 else 0) + j0 * v * (t0 > 0); e1 = A0 + (A1 - A0) * t1 - (g / r if t1 < 1 else 0) + j1 * v * (t1 < 1)
                    return pt(e0 + (e1 - e0) * u, r, dome(r) + l)
                skin(K, f, 8, R.choice(['yellow2', 'yellow2', 'grey']), 5, 4, out=LT, bevel=1.2)
        # 十字の光の溝と、縁の金の留め具
        a = q * PI / 2
        sweep(K, [pt(a, r, dome(r) + .5) for r in (46, 64, 82, 100)], [2.4, 2.8, 2.8, 2.4], None, 'glow', up=LT, n=6)
        for r in (58, 72, 86):
            K.lathe([(-2, 4.6), (2, 4.6)], pt(a, r, dome(r)), pt(a, 1, 0) - c, 'rust', 10, .4)
        K.hull([pt(a + t / r, r, dome(min(r, 136)) + l) for t, r, l in ((0, 94, 5), (13, 108, 3), (-13, 108, 3), (13, 122, 5), (-13, 122, 5), (22, 134, 3), (-22, 134, 3), (0, 141, 6), (0, 118, 12), (10, 112, -8), (-10, 112, -8), (0, 138, -8))], 'yellow', 1.8)
        K.bolt(pt(a, 126, dome(126) + 12), LT, 3.2, 'dark')
    # 中心の金の輪と宝石
    K.lathe([(56, 46), (66, 47), (74, 42), (77, 36), (72, 30), (60, 29)], c, LT, 'yellow', 36, 1.2)
    K.lathe([(70, 45), (72, 45)], c, LT, 'glow', 36, 0)
    K.lathe([(60, 30), (72, 27), (81, 18), (85, 0)], c, LT, 'drill', 28, 0)
    K.lathe([(80, 20), (82, 17), (81, 14)], c, LT, 'glow', 28, 0, cap=False)
    # 縁の金の帯。前と後ろで幅が広く、とがる（正面図の菱形の稜線）
    def rim(u, v):
        a = 2 * PI * u; k = abs(math.sin(a)); hw = 3.5 + 21 * k ** 3.2; x = (v * 2 - 1) * hw
        return pt(a, RR + 3 - abs(x) * .40, 1 + x)
    for q in range(8):
        skin(K, lambda u, v: rim((q + .01 + .98 * u) / 8, v), 11, 'yellow', 9, 4, out=lambda p: p - c, bevel=1.4)
    skin(K, lambda u, v: pt(2 * PI * u, 118 + 17 * v, dome(118 + 17 * v) + 3.5), 8, 'yellow', 64, 2, out=LT, bevel=1)
    for i in range(24):
        a = 2 * PI * (i + .5) / 24; K.bolt(pt(a, 127, dome(127) + 5), LT, 2.6, 'steel')
    # 内側: 開いた骨のかごと、中の光
    K.lathe([(-70, 0), (-66, 34), (-50, 58), (-30, 78), (-8, 96), (4, 104)], c, LT, 'rust', 36, 0)
    back = lambda r: -4 - 76 * max(1 - (r / 134) ** 1.5, 0)                 # 内側の殻の形（軸へすぼまる）
    for top in (0, 1):      # 上下は黒い殻、前と後ろは開いて中が見える
        for i in range(3):
            a0 = top * PI + (-.86 + .575 * i) + .015; a1 = a0 + .545
            for r0, r1 in ((132, 92), (90, 52)):
                l = R.uniform(-2, 3)
                skin(K, lambda u, v: pt(a0 + (a1 - a0) * u, r0 + (r1 - r0) * v, back(r0 + (r1 - r0) * v) - l), 8, R.choice(['yellow2', 'grey', 'tread']), 5, 4, out=RT, edge='yellow')
    for f in (1, -1):
        for i in range(7):
            a = f * PI / 2 + (i - 3) * .19; m = 'yellow' if i % 2 else 'yellow2'
            sweep(K, [pt(a, r, back(r) - 2) for r in (130, 110, 84, 58, 34)], [4, 5, 5, 4, 3], [3, 5, 5, 4, 3], m, up=pt(a, 1, 0) - c, n=6)
            K.lathe([(0, 6), (4, 5), (6, 0)], pt(a + .1, 97, -26 - 3 * (i % 3)), pt(a, 1, -.2) - c, 'glow' if i % 2 else 'drill', 10, 0)
            sweep(K, [pt(a + .1, 114, -12), pt(a + .14, 96, -34), pt(a + .08, 70, -54)], 2, None, 'drill', n=5)
        for e in (-.9, .9):
            sweep(K, [pt(f * PI / 2 + e * .82, r, back(r) - 4) for r in (134, 110, 84, 58, 40)], 5, 6, 'yellow', up=pt(f * PI / 2, 1, 0) - c, n=6)
    for r, x in ((92, -36), (54, -62)):
        K.lathe([(-3, r + 3), (3, r + 3), (3, r - 3), (-3, r - 3), (-3, r + 3)], c + V((x, 0, 0)), LT, 'yellow', 48, 0, cap=False)
    K.lathe([(-2, 30), (6, 34), (14, 28)], c + V((-88, 0, 0)), LT, 'yellow', 24, 1.5)
    K.flip = False


def build_turret(K):
    K.bone = 'mae_turret'   # 原点は上の輪の下。先は -78
    K.lathe([(0, 26), (10, 26), (20, 20), (30, 12)], (0, 0, 0), DN, 'yellow2', 16, 1)
    K.lathe([(-3, 28), (3, 28)], (0, 0, -6), UP, 'yellow', 16, .5)
    K.cyl((0, 0, -30), (0, 0, -70), 7, 'yellow', 10)
    K.lathe([(0, 8), (4, 6), (6, 0)], (0, 0, -70), DN, 'glow', 10, 0)


def build_pod(K):
    """防壁ビット（周りを回る小さな機械）。"""
    K.bone = 'mae_pod'
    K.hull([V(p) for p in ((0, 0, 110), (70, 0, 0), (-70, 0, 0), (0, 70, 0), (0, -70, 0), (0, 0, -110))], 'yellow2', 3)
    for s in (-1, 1):
        plate(K, [(0, -72, 0), (s * 72, 0, 0), (0, 0, s * 110)], 6, (s * .7, -.7, s * .5), 'yellow', 2)
    K.lathe([(-14, 40), (14, 40)], (0, 0, 0), UP, 'yellow', 24, 1.5)
    K.lathe([(0, 22), (10, 18), (16, 0)], (0, -60, 0), FWD, 'glow', 14, 0)


def build_drone(K):
    K.bone = 'drone'
    K.lathe([(-34, 0), (-30, 40), (-14, 64), (0, 68), (14, 64), (30, 40), (34, 0)], (0, 0, 0), UP, 'yellow2', 20, 1)
    K.lathe([(-3, 70), (3, 70)], (0, 0, 0), UP, 'yellow', 24, .6)
    K.lathe([(0, 12), (5, 10), (8, 0)], (0, -66, 0), FWD, 'glow', 12, 0)
    for s in (-1, 1):
        K.box((s * 80, 0, 0), (44, 20, 6), 'yellow', rot=(0, s * 12, 0), bevel=1.5)


def build():
    MT = kmats('ms_', COL, {'glow': (0xff34bc, 1.5), 'lamp': (0xff90e4, 2.6), 'drill': (0x9c1c86, .8)})
    K = Kit()
    build_body(K); build_core(K)
    for s in (-1, 1):
        build_rib(K, s); build_pad(K, s); build_uarm(K, s); build_farm(K, s); build_clam(K, s)
    build_head(K); build_hand_L(K); build_hand_R(K); build_baton(K)
    for i, (y, r) in enumerate(RINGS):
        build_ring(K, i, P(r))
    K.T = M.Identity(4); K.flip = False
    build_turret(K); build_pod(K); build_drone(K)
    finalize(K, MT, KPX, {}, 'ms_')


def layout():
    body = up = xform((0, 14, 0))
    chest = body @ xform(CHEST)
    out = [('mae_body', [body]), ('mae_core', [chest]), ('mae_head', [chest @ xform(HEAD)])]
    for s, n in ((1, 'L'), (-1, 'R')):
        sh, el, hand = (body @ m for m in arm_mats(s))
        out += [('mae_rib_' + n, [chest @ xform((s * RIB_HINGE[0], RIB_HINGE[1], RIB_HINGE[2]))]),
                ('mae_pad_' + n, [chest @ xform((s * SHOULDER[0], SHOULDER[1], SHOULDER[2]))]),
                ('mae_uarm_' + n, [sh]), ('mae_farm_' + n, [el]), ('mae_hand_' + n, [hand]),
                ('mae_clam_' + n, [body @ xform((s * POD[0], POD[1], POD[2]))])]
        if s < 0:
            out.append(('mae_baton', [hand @ xform(BATON, BATON_ROT)]))
    for i, (y, r) in enumerate(RINGS):
        out.append(('mae_ring%d' % (i + 1), [body @ xform((0, y, 0))]))
    r1y, r1 = RINGS[0]
    out.append(('mae_turret', [body @ xform((math.sin(a) * 6.3, r1y - 0.45, math.cos(a) * 6.3)) for a in [i / 4 * 2 * PI + PI / 4 for i in range(4)]]))
    out.append(('mae_pod', [up @ xform((math.sin(a) * 20, 0, math.cos(a) * 20)) for a in [i / 3 * 2 * PI + PI / 6 for i in range(3)]]))
    out.append(('drone', [up @ xform((14, -8, 14))]))
    return out


PREVIEW = dict(cam_pos=(-30, 26, 40), target=(0, 12, 0), world_color=(0.25, 0.25, 0.4), sun_dir=(0.3, -0.7, -0.5))
