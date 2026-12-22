"""マエストロ（空に浮かぶ指揮官機）とドローン。三面図 /mnt/project-files/concept-art/bosses/maestro-{front,side-left,back}-draft.png の
画素を単位に、07号機 手作り版と同じ道具（kit.py）で組む。座標は画素（X: 機体の左が+、Y: 後ろが+、Z: 上）。1 画素 = KPX。
脚のない人型の上半身。金と黒の装甲、骨のような腕。肋骨の籠の中にマゼンタの核、頭上に角の並んだ光輪、腰の左右にレンズ形の
格納ポッド、下へ細くなる胴に正円の輪が 3 つ、右手に指揮棒。部品の原点は src/bosses/maestro.js の関節に合わせてある。"""
import math
from mathutils import Matrix as M, Vector as V
from kit import Kit
from kitx import RS, quad, outw, face, plate, piston, onface, finalize, mats as kmats
from lib import xform

PI = math.pi
KPX = 0.0205
AO_DIST = 3.0
EDGE_R = 0.08
NOISE = 2.0
WEAR = 0.6
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

# 関節（maestro.js と同じ値。原点は腰）
CHEST = (0, 5.6, 0)
HEAD = (0, 3.7, 0.2)          # 胸から
SHOULDER = (4.6, 2.0, 0)      # 胸から
UARM = 5.6
FARM = 3.7
ARM_OUT = 0.33
ELBOW_OUT = 0.22
RIB_HINGE = (0.45, 0.0, -2.3)  # 胸から（背骨の横）
POD = (4.6, -0.6, 0)
RINGS = [(-4.8, 6.8), (-7.2, 5.0), (-8.8, 3.1)]  # (高さ, 半径)
BATON = (0, -0.9, 0.55)       # 右手から
BATON_LEN = 6.2
P = lambda u: u / KPX

# 役割 → 色（yellow=金、yellow2=黒い装甲、chrome=明るい金、rust=赤紫の内側、glow=マゼンタ、lamp=桃色）
COL = dict(yellow=0xb48c48, yellow2=0x2c2724, dark=0x1b1918, steel=0x5c544a, grey=0x3a3430, rust=0x5a2048, rubber=0x161414,
           black=0x0a0909, glow=0xff58d0, chrome=0xd4b066, tread=0x24201e, drill=0x7a6a52, lamp=0xff8ae0)


def tube(K, pts, r, mat='yellow', n=10):
    K.tube([V(p) for p in pts], r, mat, n, 4)


def rod(K, a, b, r, mat='yellow', n=10, bevel=.6):
    K.cyl(a, b, r, mat, n, bevel=bevel)


def joint(K, c, r, ax=LT):
    """黒い玉の関節に金の帯とマゼンタの点"""
    c = V(c)
    K.lathe([(-r, 0), (-r * .9, r * .45), (-r * .6, r * .8), (0, r), (r * .6, r * .8), (r * .9, r * .45), (r, 0)], c, ax, 'yellow2', 20, 0)
    K.lathe([(-r * .18, r * 1.03), (r * .18, r * 1.03)], c, ax, 'yellow', 20, .5)
    K.lathe([(0, r * .28), (r * .1, r * .22), (r * .14, 0)], c + V(ax) * r * .98, ax, 'glow', 10, 0)


# ---------- 胴（腰が原点） ----------
def build_body(K):
    K.bone = 'mae_body'
    # 腰の T 字の金の板（中央に桃色の宝石）
    K.loft([RS(0, 92, -66, 58, z, 2.6) for z in (-60, 60)], 'yellow2', th=0, bevel=3)
    plate(K, [(-112, -70, 80), (112, -70, 80), (104, -72, 44), (44, -72, 36), (40, -72, -86), (0, -72, -96), (-40, -72, -86), (-44, -72, 36), (-104, -72, 44)], 14, FWD, 'yellow', 2.4)
    plate(K, [(-90, -74, 74), (90, -74, 74), (84, -76, 52), (-84, -76, 52)], 4, FWD, 'yellow2', 1)
    plate(K, [(-16, -74, 26), (16, -74, 26), (12, -76, -70), (-12, -76, -70)], 4, FWD, 'yellow2', 1)
    K.lathe([(0, 20), (6, 18), (10, 0)], (0, -84, 46), FWD, 'yellow', 16, .8)
    K.lathe([(0, 11), (4, 9), (7, 0)], (0, -92, 46), FWD, 'glow', 12, 0)
    K.box((0, -77, -10), (5, 3, 70), 'glow', bevel=.5, seg=1)
    for s in (-1, 1):
        K.rivets([(s * 104, -72, 48), (s * 110, -72, 78), (s * 50, -72, 78), (s * 50, -72, 40)], FWD, step=18, ins=5, r=2)
    plate(K, [(-100, 62, 80), (100, 62, 80), (90, 64, 40), (40, 64, -80), (-40, 64, -80), (-90, 64, 40)], 12, BK, 'yellow', 2)
    for x in (-50, -20, 20, 50):
        K.box((x, 70, 0), (14, 6, 120), 'yellow2', bevel=1.5)
    # 腰の左右の玉の関節（ポッドの付け根）
    for s in (-1, 1):
        joint(K, (s * 110, 0, -20), 30, (s, 0, 0))
        rod(K, (s * 90, 0, -20), (s * 160, 0, -30), 12, 'steel')
        for k in range(3):
            K.lathe([(0, 16), (12, 16), (14, 12)], (s * 70, -30 + k * 30, -70), DN, 'yellow2', 12, 1)
    # 下へ細くなる柱（鱗のような黒い板、金の帯、前の中央にマゼンタの筋）
    COLM = [RS(0, 86, -60, 60, -60, 2.2), RS(0, 84, -62, 62, -180, 2.1), RS(0, 70, -54, 54, -300, 2.0), RS(0, 56, -46, 46, -400, 2.0),
            RS(0, 44, -40, 40, -470, 2.0), RS(0, 30, -30, 30, -520, 2.0)]
    K.loft(COLM, 'yellow2', th=0, bevel=2)
    for k in range(5):
        for i in range(16):
            q = quad(COLM, k, i); o = outw(COLM, k, i)
            for t in (.25, .75):
                c = q[0].lerp(q[1], .5).lerp(q[3].lerp(q[2], .5), t)
                f = K.at(K.basis(q, o))
                f.box((0, (t - .5) * (q[0] - q[3]).length * .9, 2), ((q[0] - q[1]).length * .86, (q[0] - q[3]).length * .4, 5), 'yellow2' if (i + k) % 3 else 'grey', bevel=1.6)
    for z, w in ((-120, 86), (-250, 78), (-360, 63), (-450, 50)):
        K.loft([RS(0, w + 4, -(w * .72 + 4), w * .72 + 4, z + d, 2.1) for d in (-6, 6)], 'yellow', th=0, bevel=1)
    for z0, z1, y in ((-70, -470, -64),):
        K.hull([V(p) for p in ((-6, y, z0), (6, y, z0), (-5, -42, z1), (5, -42, z1), (0, y - 4, z0), (0, -46, z1))], 'glow', .6)
    # 先のマゼンタの棘
    K.lathe([(0, 32), (20, 26), (40, 18), (60, 8), (90, 0)], (0, 0, -520), DN, 'yellow2', 16, 1)
    for i in range(8):
        a = 2 * PI * i / 8
        K.box((math.cos(a) * 30, math.sin(a) * 30, -540), (8, 8, 30), 'yellow', rot=(0, 0, math.degrees(a)), bevel=1.5)
    K.lathe([(0, 18), (30, 12), (60, 5), (82, 0)], (0, 0, -560), DN, 'glow', 12, 0)
    # 胸から上（背中と首まわりの装甲、肩をつなぐ横木）。胸の高さは +273
    SP = [RS(0, 58, -34, 46, 60, 2.2), RS(0, 70, -24, 60, 170, 2.2), RS(0, 120, -10, 96, 290, 2.6), RS(0, 160, -4, 108, 380, 2.8),
          RS(0, 150, 0, 96, 430, 2.6), RS(0, 70, 0, 60, 470, 2.3)]
    K.loft(SP, 'yellow2', th=10, bevel=2.4, cap=(False, True))
    for k in range(1, 5):
        for i in range(16):
            if 5 <= i <= 11 and i % 2:
                K.rivets(quad(SP, k, i), outw(SP, k, i), step=22, ins=6, r=2, skip=.4)
    # 背中の金の縦の板（三面図の背中の縦縞）と中央の宝石
    for x, w, m in ((0, 46, 'yellow'), (-62, 26, 'yellow'), (62, 26, 'yellow'), (-110, 20, 'yellow'), (110, 20, 'yellow')):
        plate(K, [(x - w / 2, 100 + abs(x) * .1, 440), (x + w / 2, 100 + abs(x) * .1, 440), (x + w / 2 * .8, 90, 150), (x - w / 2 * .8, 90, 150)], 8, BK, m, 1.8)
    K.lathe([(0, 18), (6, 16), (10, 0)], (0, 116, 400), BK, 'yellow', 14, .8)
    K.lathe([(0, 10), (4, 8), (6, 0)], (0, 124, 400), BK, 'glow', 12, 0)
    # 首のまわりの襟（金）と鎖骨
    for s in (-1, 1):
        plate(K, [(s * 30, -40, 430), (s * 150, -20, 400), (s * 170, 10, 440), (s * 60, -10, 480)], 12, (0, -.6, 1), 'yellow', 2.4)
        plate(K, [(s * 40, 20, 470), (s * 70, 60, 470), (s * 66, 40, 540), (s * 40, 10, 520)], 8, (s, .3, .3), 'yellow', 1.6)
        rod(K, (s * 60, 10, 400), (s * 224, 10, 410), 22, 'yellow2', 14)
    # 背骨（胸の中で肋骨の付け根になる）
    for z in range(100, 420, 26):
        K.lathe([(-10, 26), (10, 26), (13, 20)], (0, 60, z), UP, 'yellow2' if z % 52 else 'yellow', 14, 1.5)


def build_core(K):
    """肋骨の籠の中の核。原点は胸。"""
    K.bone = 'mae_core'
    c = V((0, -20, 0))
    K.lathe([(-78, 0), (-72, 30), (-55, 55), (-30, 72), (0, 78), (30, 72), (55, 55), (72, 30), (78, 0)], c, FWD, 'glow', 32, 0)
    K.box((0, -98, 0), (16, 12, 200), 'glow', bevel=2)
    K.box((0, -98, 10), (150, 12, 16), 'glow', bevel=2)
    K.lathe([(0, 22), (8, 18), (12, 0)], (0, -100, 10), FWD, 'lamp', 16, 0)
    K.lathe([(-50, 64), (50, 64)], (0, 20, 0), UP, 'rust', 28, 2)


def build_rib(K, s):
    """左右に分かれる肋骨。原点は背骨の横の蝶番 (±22, 112, 0)。"""
    K.bone = 'mae_rib_L' if s > 0 else 'mae_rib_R'
    K.flip = s < 0
    hx, hy = 22, 112
    for k, z in enumerate(range(130, -150, -32)):
        w = 170 * math.sqrt(max(1 - ((z + 10) / 190) ** 2, .15))
        pts = []
        for i in range(10):
            a = PI * i / 9      # 0 = 背中、PI = 前
            x = 16 + (w - 16) * math.sin(a)
            y = 100 * math.cos(a) - 30 * (1 - math.cos(a)) * .5 - 30 * (i / 9) ** 2
            zz = z - 18 * math.sin(a) ** 2 * (1 if z > 0 else -.4)
            pts.append((x - hx, y - hy, zz))
        tube(K, pts, 9 if k % 2 == 0 else 7.5, 'yellow')
    # 前の縁（ハート形の金の枠の半分）と蝶番の柱
    rim = [(10 - hx, -142 - hy, 150), (90 - hx, -112 - hy, 150), (150 - hx, -84 - hy, 90), (172 - hx, -64 - hy, -10), (140 - hx, -70 - hy, -110), (60 - hx, -100 - hy, -160), (14 - hx, -120 - hy, -170)]
    tube(K, rim, 11, 'yellow', 12)
    tube(K, [(p[0] + 4, p[1] - 6, p[2]) for p in rim[1:-1]], 4, 'glow', 8)
    rod(K, (0, 0, 150), (0, 0, -160), 14, 'yellow2', 12)
    K.flip = False


def build_head(K):
    """首と頭と光輪。原点は (0, -10, +180) 胸から。"""
    K.bone = 'mae_head'
    # 首（黒い節に金の輪）
    for z in range(-130, 0, 22):
        K.lathe([(-9, 28), (9, 28), (12, 22)], (0, 10, z), UP, 'yellow2', 14, 1.5)
        K.lathe([(-3, 30), (3, 30)], (0, 10, z + 10), UP, 'yellow', 14, .5)
    # 頭（縦長の兜）
    HR = [RS(0, 36, -44, 50, 0, 2.2), RS(0, 44, -56, 60, 50, 2.3), RS(0, 44, -58, 60, 110, 2.3), RS(0, 34, -48, 50, 150, 2.2), RS(0, 16, -24, 26, 172, 2)]
    K.loft(HR, 'yellow2', th=0, bevel=2)
    # 顔の金の面（とがった顎）、縦に並ぶ目、頬の板
    plate(K, [(-40, -54, 120), (40, -54, 120), (34, -58, 40), (14, -60, -16), (0, -58, -34), (-14, -60, -16), (-34, -58, 40)], 10, FWD, 'yellow', 2)
    for z, r in ((88, 18), (140, 12)):
        K.lathe([(0, r + 6), (4, r + 5), (8, r)], (0, -62, z), FWD, 'yellow2', 18, .8)
        K.lathe([(0, r), (6, r * .8), (10, 0)], (0, -66, z), FWD, 'glow', 16, 0)
    for s in (-1, 1):
        plate(K, [(s * 44, -30, 20), (s * 48, 30, 30), (s * 44, 40, 130), (s * 40, -40, 120)], 8, (s, 0, 0), 'yellow', 1.6)
        K.hull([V(p) for p in ((s * 40, 20, 130), (s * 46, 40, 120), (s * 44, 30, 150), (s * 60, 50, 210))], 'yellow', .8)
    plate(K, [(-20, 56, 150), (20, 56, 150), (16, 60, 20), (-16, 60, 20)], 8, BK, 'yellow', 1.6)
    # 光輪（頭上の輪に長短の角が並ぶ）
    hz = 240
    K.lathe([(-8, 128), (8, 128), (8, 116), (-8, 116)], (0, 20, hz), UP, 'yellow', 64, 1.2)
    K.lathe([(-3, 134), (3, 134)], (0, 20, hz), UP, 'chrome', 64, .5)
    for i in range(22):
        a = 2 * PI * i / 22
        h = 50 + 60 * (.5 + .5 * math.cos(a * 3)) * (1 if i % 2 else .55)
        c = V((math.sin(a) * 122, 20 - math.cos(a) * 122, hz + 6))
        K.lathe([(0, 6), (h * .3, 4.5), (h * .8, 2.5), (h, 0)], c, UP, 'yellow', 8, .3)
        K.lathe([(-2, 8), (2, 8)], c + V((0, 0, 4)), UP, 'chrome', 8, .3)
    rod(K, (0, 40, 150), (0, 40, hz - 10), 8, 'yellow2')
    K.lathe([(0, 14), (5, 12), (8, 0)], (0, -104, hz), FWD, 'glow', 12, 0)


# ---------- 腕（骨のような金の棒） ----------
def build_uarm(K, s):
    K.bone = 'mae_uarm_L' if s > 0 else 'mae_uarm_R'
    K.flip = s < 0
    joint(K, (0, 0, 0), 40, LT)
    L = P(UARM)
    for y in (-14, 14):
        rod(K, (0, y, -30), (0, y, -L + 30), 8, 'yellow')
    rod(K, (0, 0, -40), (0, 0, -L + 40), 14, 'yellow2')
    for z in (-80, -150, -220):
        K.lathe([(-5, 20), (5, 20)], (0, 0, z), UP, 'yellow', 12, .6)
    joint(K, (0, 0, -L), 26, LT)
    # 肩当て（腕の傾きを打ち消して立てる）: 黒い角ばった箱に金の板
    S = K.at(M.Rotation(ARM_OUT, 4, 'Y') @ M.Translation((-40, 0, -6)))
    S.hull([V(p) for p in ((30, -90, 70), (30, 90, 70), (150, -80, 100), (150, 80, 100), (180, -70, 40), (180, 70, 40), (160, -60, -90), (160, 60, -90), (40, -70, -50), (40, 70, -50))], 'yellow2', 4)
    plate(S, [(150, -82, 102), (150, 82, 102), (34, 92, 74), (34, -92, 74)], 8, UP, 'yellow', 2)
    plate(S, [(182, -72, 40), (182, 72, 40), (162, 62, -90), (162, -62, -90)], 8, LT, 'yellow', 2)
    plate(S, [(176, -40, 10), (176, 40, 10), (166, 30, -60), (166, -30, -60)], 3, LT, 'yellow2', 1)
    for y in (-1, 1):
        plate(S, [(40, y * 72, -48), (150, y * 82, 100), (180, y * 72, 40), (160, y * 62, -90)], 6, (0, y, 0), 'yellow', 1.6)
    S.hull([V(p) for p in ((120, -20, 100), (120, 20, 100), (150, 0, 104), (110, 0, 150))], 'yellow', 1)
    S.rivets([(150, -82, 102), (150, 82, 102), (34, 92, 74), (34, -92, 74)], UP, step=24, ins=8, r=2.4)
    S.lathe([(0, 14), (5, 12), (8, 0)], (184, 0, -20), LT, 'glow', 12, 0)
    K.flip = False


def build_farm(K):
    K.bone = 'mae_farm'   # 原点は肘
    L = P(FARM)
    for x in (-12, 12):
        rod(K, (x, 0, -20), (x * .6, 0, -L + 16), 7.5, 'yellow')
    rod(K, (0, 6, -20), (0, 6, -100), 12, 'yellow2')
    plate(K, [(-18, -16, -30), (18, -16, -30), (14, -18, -110), (-14, -18, -110)], 6, FWD, 'yellow2', 1.4)
    for z in (-40, -120):
        K.lathe([(-4, 16), (4, 16)], (0, 0, z), UP, 'yellow', 12, .5)
    K.box((0, -20, -70), (4, 3, 50), 'glow', bevel=.4, seg=1)
    joint(K, (0, 0, -L), 18, LT)


def build_hand(K, s):
    K.bone = 'mae_hand_L' if s > 0 else 'mae_hand_R'
    K.flip = s < 0
    K.box((0, -2, -30), (46, 26, 50), 'yellow2', bevel=5)
    plate(K, [(-22, -16, -10), (22, -16, -10), (20, -18, -50), (-20, -18, -50)], 5, FWD, 'yellow', 1.2)
    for i, x in enumerate((-18, -6, 6, 18)):
        L = (36, 42, 40, 32)[i]
        a = V((x, -4, -58)); b = a + V((x * .1, -8, -L)); c = b + V((0, -14, -L * .8)); d = c + V((0, -14, -L * .5))
        for p, q, r in ((a, b, 5.5), (b, c, 4.5), (c, d, 3.5)):
            rod(K, p, q, r, 'yellow', 8, .4)
            K.lathe([(0, r + 2), (3, r + 1), (5, 0)], p, UP, 'yellow2', 8, .3)
    rod(K, (24, -8, -36), (34, -26, -64), 5.5, 'yellow', 8, .4)
    rod(K, (34, -26, -64), (30, -40, -90), 4.5, 'yellow', 8, .4)
    K.flip = False


def build_baton(K):
    """指揮棒。原点は握り、ゲームの +Y（画素の +Z）へ 302。"""
    K.bone = 'mae_baton'
    L = P(BATON_LEN)
    K.cyl((0, 0, -40), (0, 0, 30), 8, 'yellow2', 12)
    for z in (-30, -10, 10):
        K.lathe([(-3, 9), (3, 9)], (0, 0, z), UP, 'yellow', 12, .4)
    K.lathe([(0, 12), (6, 10), (12, 0)], (0, 0, -40), DN, 'yellow', 12, .5)
    K.lathe([(0, 20), (8, 20), (14, 6)], (0, 0, 30), UP, 'yellow', 16, .8)
    K.lathe([(0, 5), (L - 60, 2.2), (L - 40, 1)], (0, 0, 44), UP, 'chrome', 10, .3)
    for z in (80, 130):
        K.lathe([(-2, 6), (2, 6)], (0, 0, z), UP, 'yellow', 10, .3)


def build_ring(K, i, r):
    K.bone = 'mae_ring%d' % (i + 1)
    h = (20, 17, 15)[i]
    w = (34, 30, 26)[i]
    K.lathe([(-h, r - w), (-h, r), (h, r), (h, r - w)], (0, 0, 0), UP, 'yellow2', 128, 2)
    K.lathe([(-h - 2, r + 2), (-h * .55, r + 4), (h * .55, r + 4), (h + 2, r + 2)], (0, 0, 0), UP, 'yellow', 128, 1.2, cap=False)
    K.lathe([(-h * .25, r + 4.6), (h * .25, r + 4.6)], (0, 0, 0), UP, 'yellow2', 128, .4, cap=False)
    for z in (-h - 1, h + 1):
        K.lathe([(-2, r - w * .55), (2, r - w * .55), (2, r - w * .35), (-2, r - w * .35)], (0, 0, z), UP, 'yellow', 128, .4)
    n = int(2 * PI * r / 60)
    for k in range(n):
        a = 2 * PI * k / n
        c = V((math.cos(a) * (r + 4), math.sin(a) * (r + 4), 0))
        f = K.at(M(((-math.sin(a), 0, math.cos(a), c.x), (math.cos(a), 0, math.sin(a), c.y), (0, 1, 0, 0), (0, 0, 0, 1))))
        f.box((0, 0, .5), (3, h * 1.1, 3), 'yellow2', bevel=.5, seg=1)
        if i == 2 and k % 2 == 0:
            f.box((14, 0, 1), (16, h * .5, 3), 'glow', bevel=.6, seg=1)
        elif k % 3 == 0:
            K.bolt(c + V((math.cos(a), math.sin(a), 0)) * 1 + V((0, 0, h * .7)), (math.cos(a), math.sin(a), 0), 2.2, 'steel')


def build_turret(K):
    K.bone = 'mae_turret'   # 原点は上の輪の下。先は -78
    K.lathe([(0, 26), (10, 26), (20, 20), (30, 12)], (0, 0, 0), DN, 'yellow2', 16, 1)
    K.lathe([(-3, 28), (3, 28)], (0, 0, -6), UP, 'yellow', 16, .5)
    K.cyl((0, 0, -30), (0, 0, -70), 7, 'yellow', 10)
    K.lathe([(0, 8), (4, 6), (6, 0)], (0, 0, -70), DN, 'glow', 10, 0)


def build_clam(K):
    """腰の左右のレンズ形の格納ポッド。原点は中心。軸は左右（X）。"""
    K.bone = 'mae_clam'
    prof = [(-72, 0), (-66, 50), (-52, 92), (-30, 120), (-10, 131), (10, 131), (30, 120), (52, 92), (66, 50), (72, 0)]
    K.lathe(prof, (0, 0, 0), LT, 'yellow2', 48, 2)
    K.lathe([(-8, 134), (8, 134), (8, 126), (-8, 126)], (0, 0, 0), LT, 'yellow', 48, 1)
    # 両面の金の十字と宝石、桃色の内側の筋（貝の溝）
    pos = [(x, r) for x, r in prof if x >= 0][::-1]     # 外の面の (x, 半径)、半径の小さい順
    def sx(r):
        r = abs(r)
        for (x0, r0), (x1, r1) in zip(pos, pos[1:]):
            if r0 <= r <= r1:
                return x0 + (x1 - x0) * (r - r0) / max(r1 - r0, 1e-6)
        return pos[-1][0]
    for s in (-1, 1):
        # 両面の金の十字（面に沿って曲がる）と宝石、桃色の内側の筋（貝の溝）
        for ax in ((0, 1, 0), (0, 0, 1)):
            pts = [V((s * (sx(t) + 3), ax[1] * t, ax[2] * t)) for t in range(-118, 119, 16)]
            K.tube(pts, 7, 'yellow', 8, 3)
        K.lathe([(0, 24), (6, 22), (12, 0)], (s * (sx(0) - 2), 0, 0), (s, 0, 0), 'yellow', 16, .8)
        K.lathe([(0, 13), (4, 11), (7, 0)], (s * (sx(0) + 8), 0, 0), (s, 0, 0), 'glow', 12, 0)
        for k in range(8):
            a = 2 * PI * k / 8 + PI / 8
            pts = [V((s * (sx(t) + 1), math.cos(a) * t, math.sin(a) * t)) for t in range(34, 120, 14)]
            K.tube(pts, 5, 'rust', 6, 2)
            K.tube([p + V((s * 2.5, 0, 0)) for p in pts], 2.6, 'glow', 6, 2)
    K.lathe([(0, 40), (10, 40), (30, 20)], (0, 0, -126), DN, 'yellow', 16, 1)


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
    MT = kmats('ms_', COL, {'glow': (0xff50c8, 6), 'lamp': (0xff8ae0, 4)})
    K = Kit()
    build_body(K); build_core(K)
    for s in (-1, 1):
        build_rib(K, s); build_uarm(K, s); build_hand(K, s)
    build_head(K); build_farm(K); build_baton(K)
    for i, (y, r) in enumerate(RINGS):
        build_ring(K, i, P(r))
    build_turret(K); build_clam(K); build_pod(K); build_drone(K)
    finalize(K, MT, KPX, {}, 'ms_')


def arm_chain(chest, s):
    """肩・ひじ・手の行列。s=+1 が左（+x）。"""
    sh = chest @ xform((s * SHOULDER[0], SHOULDER[1], SHOULDER[2]), (0, 0, s * ARM_OUT))
    el = sh @ xform((0, -UARM, 0), (0, 0, s * ELBOW_OUT))
    hand = el @ xform((0, -FARM, 0))
    return sh, el, hand


def layout():
    up = xform((0, 14, 0))
    body = up
    chest = body @ xform(CHEST)
    out = [('mae_body', [body]), ('mae_core', [chest]), ('mae_head', [chest @ xform(HEAD)])]
    out.append(('mae_rib_L', [chest @ xform(RIB_HINGE)]))
    out.append(('mae_rib_R', [chest @ xform((-RIB_HINGE[0], RIB_HINGE[1], RIB_HINGE[2]))]))
    farms = []
    for s in (-1, 1):
        sh, el, hand = arm_chain(chest, s)
        out.append(('mae_uarm_L' if s > 0 else 'mae_uarm_R', [sh]))
        farms.append(el)
        out.append(('mae_hand_L' if s > 0 else 'mae_hand_R', [hand]))
        if s < 0:
            out.append(('mae_baton', [hand @ xform(BATON, (0, 0, 0.35))]))
    out.append(('mae_farm', farms))
    for i, (y, r) in enumerate(RINGS):
        out.append(('mae_ring%d' % (i + 1), [body @ xform((0, y, 0))]))
    r1y, r1 = RINGS[0]
    out.append(('mae_turret', [body @ xform((math.sin(a) * (r1 - 0.2), r1y - 0.45, math.cos(a) * (r1 - 0.2))) for a in [i / 4 * 2 * PI + PI / 4 for i in range(4)]]))
    out.append(('mae_clam', [body @ xform((s * POD[0], POD[1], POD[2])) for s in (-1, 1)]))
    out.append(('mae_pod', [up @ xform((math.sin(a) * 20, 0, math.cos(a) * 20)) for a in [i / 3 * 2 * PI + PI / 6 for i in range(3)]]))
    out.append(('drone', [up @ xform((14, -8, 14))]))
    return out


PREVIEW = dict(cam_pos=(-30, 26, 40), target=(0, 12, 0), world_color=(0.25, 0.25, 0.4), sun_dir=(0.3, -0.7, -0.5))
