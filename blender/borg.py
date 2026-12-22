"""ボルグ（四脚の移動要塞）。三面図 /mnt/project-files/concept-art/bosses/borg-{front,side-left,back}-draft.png の画素を
単位に、07号機 手作り版と同じ道具（kit.py）で組む。座標は画素（X: 正面図 x-384 で機体の左が+、Y: 側面図 x-797 で後ろが+、
Z: 1040-縦）。1 画素 = KPX 単位。錆びた赤と灰色の装甲、黄と黒の警告縞。脚は胴の下の四隅から柱のように伸び、足は台形。
腹の下に檻に入った炉心、前に連装主砲、その後ろの左右にミサイル箱、中心線に煙突 3 本、後ろに後部砲塔。
部品の原点は src/bosses/borg.js の関節（Group）に合わせてある。"""
import math
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit, frame
from kitx import RS, quad, outw, face, plate, piston, hose, rail, stripes, boxd, onface, finalize, mats as kmats, _clip  # noqa: F401
from lib import xform

PI = math.pi
KPX = 0.0196
AO_DIST = 2.5
EDGE_R = 0.12
NOISE = 1.4
WEAR = 1.0
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

BODY_Y = 13.0
HIP = (4.4, -4.1, 9.4)     # 胴から股関節（x, z は左右・前後の符号を掛ける）
KNEE = (0.0, -3.2, 0.0)    # 股関節から膝（膝から地面まで 5.7）
TURRET = (0.0, 2.3, 8.8)
BARREL = (0.0, 0.3, 2.1)
POD = (3.9, 2.5, 4.0)
GUN = (0.0, 2.0, -9.8)     # 後部砲塔（ゲームでは後ろ向きに回して置く）
CORE = (0.0, -5.0, 0.0)

# 役割 → 色（yellow=錆びた赤の塗装、yellow2=灰色の塗装、tread=警告縞の黄、glow=炉心と灯りの橙）
COL = dict(yellow=0x7e3a2c, yellow2=0x6c6a64, dark=0x2e2b28, steel=0x77736b, grey=0x55524d, rust=0x6a4630, rubber=0x231f1c,
           black=0x100e0d, glow=0xffa040, chrome=0xa09a90, tread=0xc8a02a, drill=0x8a857c, lamp=0xffc070)


def px(g):
    return V((g[0] / KPX, -g[2] / KPX, g[1] / KPX))


BODY = px((0, BODY_Y, 0))


def build_hull(K):
    K.bone = 'borg_hull'
    Z0, Z1 = 546, 742     # 胴の箱の下と上
    # 胴は前後 5 区画。真ん中は低くまで垂れ、両端は下が広い台形（三面図の正面で外へ張り出す）
    segs = [(-662, -440, 345, 500, 722, 'yellow', .93), (-440, -150, 330, 530, 738, 'yellow2', 1), (-150, 230, 338, 505, 748, 'yellow', 1),
            (230, 440, 330, 530, 738, 'yellow2', 1), (440, 662, 345, 500, 722, 'yellow', .93)]
    for y0, y1, w, za, zb, m, tp in segs:
        K.box((0, (y0 + y1) / 2, (za + zb) / 2), (2 * w, y1 - y0 - 6, zb - za), m, bevel=5, taper=(tp, 1))
        for e in (y0 + 3, y1 - 3):
            q = [(-w, e, za + 4), (w, e, za + 4), (w * tp, e, zb - 4), (-w * tp, e, zb - 4)]
            if (e < 0 and y0 == -662) or (e > 0 and y1 == 662):
                K.rivets(q, (0, 1 if e > 0 else -1, 0), step=30, ins=7, r=2.6); K.seam(q, (0, 1 if e > 0 else -1, 0), .5, .04, .5, .96)
        K.rivets([(-w * tp, y0 + 3, zb), (w * tp, y0 + 3, zb), (w * tp, y1 - 3, zb), (-w * tp, y1 - 3, zb)], UP, step=34, ins=8, r=2.6)
        for s_ in (-1, 1):
            K.rivets([(s_ * w, y0 + 6, za + 8), (s_ * w, y1 - 6, za + 8), (s_ * w * tp, y1 - 6, zb - 8), (s_ * w * tp, y0 + 6, zb - 8)], (s_, 0, 0), step=30, ins=7, r=2.6)
        # 横の面の板・放熱口・留め金・小さな箱
        for s_ in (-1, 1):
            f = onface(K, (s_ * (w * (1 + tp) / 2 + 1), (y0 + y1) / 2, (za + zb) / 2 - 10), (s_, 0, 0))
            f.box((0, 0, 3), (y1 - y0 - 50, 70, 7), 'yellow2' if m == 'yellow' else 'yellow', bevel=2)
            f.box((-(y1 - y0) / 4, -(zb - za) / 2 + 30, 6), ((y1 - y0) / 3, 30, 14), 'dark', bevel=3)
            f.latch(-(y1 - y0) / 2 + 40, 50, 10, 16); f.latch((y1 - y0) / 2 - 40, 50, 10, 16)
            f.grille(50, 30, 4, 3, 4, 5, 'steel', (y1 - y0) / 4, -40, int(y0))
            for z in (za + 20, zb - 20):
                K.lathe([(0, 7), (3, 6), (5, 0)], (s_ * (w + 2), (y1 + y0) / 2 + 60, z), (s_, 0, 0), 'lamp', 10, 0)
    # 前の中央の高い装甲（正面図で肩の間にそびえる）
    boxd(K, (0, -560, 650), (270, 210, 230), 'yellow', bevel=6, step=26, seam=True)
    boxd(K, (0, -600, 560), (200, 150, 60), 'dark', bevel=4, step=20)
    # 中央の区画の横に張り出した装甲（側面図の真ん中の赤い板）
    for s_ in (-1, 1):
        boxd(K, (s_ * 350, 40, 640), (30, 330, 190), 'yellow', bevel=5, step=28, sides=('x', '-x', 'y', '-y', 'z'))
    # 警告縞（側面の前・中・後ろ、正面の左右）
    for s in (-1, 1):
        for yc, L in ((-560, 150), (0, 200), (560, 150)):
            stripes(onface(K, (s * (366 if yc == 0 else 342), yc, 660 if yc == 0 else 690), (s, 0, 0)), L, 40 if yc else 60, 5, mat='tread')
        stripes(onface(K, (s * 250, -664, 640), FWD), 120, 46, 4, mat='tread')
    # 胴の下の骨組み（黒）と配管、ピストン
    boxd(K, (0, 0, 515), (430, 1180, 62), 'dark', bevel=6, step=40, sides=('x', '-x', 'y', '-y', '-z'))
    for s in (-1, 1):
        for y in (-380, -120, 120, 380):
            piston(K, (s * 200, y, 500), (s * 300, y + 40, 548), 9)
        hose(K, (s * 140, -520, 500), (s * 140, 520, 500), 40, 9)
        hose(K, (s * 180, -300, 492), (s * 180, 300, 492), 30, 7, 'rubber', ('dark',))
    # 上の甲板: 網、手すり、ハッチ、小さな箱
    K.box((0, 0, Z1 + 8), (560, 1180, 8), 'dark', bevel=2)
    for i in range(18):
        K.box((-250 + i * 29.4, 120, Z1 + 13), (4, 520, 3), 'steel', bevel=.5, seg=1)
    for s in (-1, 1):
        rail(K, [(s * 300, -360, Z1 + 12), (s * 300, -360, Z1 + 46), (s * 300, 380, Z1 + 46), (s * 300, 380, Z1 + 12)])
        for y in (-200, 0, 200):
            K.cyl((s * 300, y, Z1 + 12), (s * 300, y, Z1 + 46), 2.4, 'steel', 6, bevel=0)
        boxd(K, (s * 220, 300, Z1 + 30), (80, 110, 44), 'yellow2', bevel=4, step=20)
        K.lathe([(0, 30), (6, 30), (8, 24), (8, 0)], (s * 220, 540, Z1 + 10), UP, 'dark', 20, 1.2)
        K.box((s * 220, 540, Z1 + 20), (50, 8, 6), 'steel', bevel=1)
    # 煙突 3 本（中心線に前後一列）
    for y in (-45, 75, 172):
        K.box((0, y, Z1 + 30), (90, 90, 50), 'dark', bevel=5)
        prof = [(0, 38), (12, 38), (12, 33), (90, 33), (90, 37), (98, 37), (98, 33), (150, 33), (150, 38), (160, 38), (160, 28)]
        K.lathe(prof, (0, y, Z1 + 30), UP, 'rust', 24, 1)
        K.lathe([(0, 26), (2, 26)], (0, y, Z1 + 190), UP, 'black', 24, 0)
        for z in (Z1 + 80, Z1 + 130):
            for s in (-1, 1):
                K.box((s * 36, y, z), (8, 14, 20), 'dark', bevel=1.5)
    # 主砲の台（前）と後部砲塔の台
    K.lathe([(0, 120), (16, 120), (20, 110)], (0, -449, Z1 + 2), UP, 'dark', 40, 2)
    K.lathe([(0, 90), (14, 90), (18, 80)], (0, 500, Z1 + 2), UP, 'dark', 32, 2)
    # 正面: 灯り、放熱口、装甲の板、牽引の鉤
    f = onface(K, (0, -666, 640), FWD)
    f.box((0, 0, 2), (220, 150, 8), 'yellow2', bevel=3)
    f.grille(140, 60, 6, 4, 5, 6, 'steel', 0, 20)
    for x in (-80, 80):
        f.lathe([(0, 16), (6, 16), (8, 10)], (x, -40, 6), UP, 'dark', 16, .8)
        f.lathe([(0, 10), (4, 9), (6, 0)], (x, -40, 12), UP, 'lamp', 14, 0)
    for s in (-1, 1):
        K.box((s * 120, -680, 520), (40, 40, 30), 'dark', bevel=4)
    # 背面: 板と梯子、灯り
    b = onface(K, (0, 664, 640), BK)
    b.box((0, 0, 2), (300, 140, 8), 'yellow2', bevel=3)
    b.grille(200, 70, 7, 5, 5, 6, 'steel', 0, 0)
    for x in (-130, 130):
        b.lathe([(0, 10), (4, 9), (6, 0)], (x, 50, 6), UP, 'lamp', 14, 0)
    for z in range(560, 740, 24):
        K.box((-260, 672, z), (40, 4, 4), 'steel', bevel=1, seg=1)


def build_upper(K, s):
    """股関節から膝まで。原点は股関節。左右で別の部品（外側に光る円盤）。"""
    K.bone = 'borg_upper_L' if s > 0 else 'borg_upper_R'
    K.flip = s < 0
    # 股関節の円盤（外側に橙の輪）
    K.lathe([(-60, 70), (60, 70), (64, 62)], (0, 0, 0), LT, 'dark', 36, 2)
    K.lathe([(0, 58), (8, 56), (12, 40), (14, 0)], (64, 0, 0), LT, 'steel', 32, 1)
    K.lathe([(-1, 50), (1, 50)], (78, 0, 0), LT, 'glow', 40, 0)
    K.lathe([(0, 22), (6, 18), (8, 0)], (80, 0, 0), LT, 'lamp', 16, 0)
    for i in range(12):
        a = 2 * PI * i / 12
        K.bolt((78, math.cos(a) * 62, math.sin(a) * 62), LT, 3, 'steel')
    # 腿の装甲（前後と外の板、内は骨組み）
    boxd(K, (0, 0, -45), (150, 196, 190), 'yellow', bevel=6, step=24, seam=True)
    boxd(K, (8, 0, -40), (160, 150, 40), 'yellow2', bevel=4, step=24, sides=('x', 'y', '-y', 'z'))
    stripes(onface(K, (81, 0, -110), LT), 110, 30, 4, mat='tread')
    K.box((96, 0, -40), (26, 200, 230), 'yellow', rot=(0, -8, 0), bevel=5)
    K.rivets([(110, -98, -150), (110, 98, -150), (110, 98, 70), (110, -98, 70)], LT, step=26, ins=8, r=3)
    K.seam([(110, -98, -150), (110, 98, -150), (110, 98, 70), (110, -98, 70)], LT, .5, .05, .5, .95, 2)
    for y in (-110, 110):
        boxd(K, (20, y, -60), (120, 24, 160), 'yellow2', bevel=4, step=22, sides=('x', 'y', '-y'))
    for y in (-60, 60):
        piston(K, (40, y, -40), (40, y * .8, -150), 9)
    K.box((0, 0, -150), (110, 120, 60), 'dark', bevel=5)
    for z in (-130, -150, -170):
        K.box((0, 0, z), (116, 126, 6), 'steel', bevel=1, seg=1)
    K.lathe([(-60, 46), (60, 46)], (0, 0, -163), LT, 'dark', 28, 2)
    K.flip = False


def build_lower(K):
    """膝から足まで。原点は膝。地面は Z = -296。"""
    K.bone = 'borg_lower'
    g = -291
    # 膝の筒、脛の機械（ピストンとシリンダーの束）
    K.lathe([(-70, 40), (70, 40)], (0, 0, 0), LT, 'steel', 28, 2)
    K.box((0, 0, -50), (120, 120, 70), 'dark', bevel=6)
    for x in (-50, -18, 18, 50):
        K.cyl((x, -40, -20), (x, -40, -110), 10, 'chrome' if abs(x) < 30 else 'steel', 12, bevel=1)
        K.cyl((x, 40, -20), (x, 40, -110), 10, 'steel', 12, bevel=1)
    for s in (-1, 1):
        piston(K, (s * 64, 0, -10), (s * 70, 0, -110), 12)
        hose(K, (s * 40, -60, -30), (s * 50, -70, -100), 10, 6)
    boxd(K, (0, 0, -100), (150, 150, 30), 'yellow2', bevel=4, step=24)
    for n_, c_, sz in ((FWD, (0, -78, -50), (110, 20, 100)), (BK, (0, 78, -50), (110, 20, 100)), (LT, (78, 0, -40), (20, 120, 120)), (RT, (-78, 0, -40), (20, 120, 120))):
        boxd(K, c_, sz, 'yellow', bevel=4, step=20, sides=('x', '-x', 'y', '-y', 'z'))
    # 足（台形）: 下が広い。面ごとに板とボルト、下は泥で汚れる
    T, B = (78, 92), (140, 176)
    pts = [V((sx * T[0], sy * T[1], -112)) for sx in (-1, 1) for sy in (-1, 1)] + [V((sx * B[0], sy * B[1], g + 20)) for sx in (-1, 1) for sy in (-1, 1)]
    K.hull(pts, 'yellow', 4)
    K.box((0, 0, g + 10), (290, 360, 20), 'dark', bevel=3)
    for n, (u, w0, w1) in {'x': ((1, 0, 0), T[1], B[1]), '-x': ((-1, 0, 0), T[1], B[1]), 'y': ((0, 1, 0), T[0], B[0]), '-y': ((0, -1, 0), T[0], B[0])}.items():
        u = V(u); side = V((-u.y, u.x, 0))
        tc = V((u.x * T[0], u.y * T[1], -112)); bc = V((u.x * B[0], u.y * B[1], g + 20))
        q = [bc - side * w1, bc + side * w1, tc + side * w0, tc - side * w0]
        K.rivets(q, u, step=24, ins=8, r=3)
        K.seam(q, u, .5, .05, .5, .95, 2)
        K.seam(q, u, .05, .5, .95, .5, 2)
        f = K.at(K.basis(q, u))
        f.box((0, 10, 2), (w0 * 1.2, 50, 6), 'yellow2', bevel=2)
        f.latch(-w0 * .4, 40, 10, 16)


def build_turret(K):
    K.bone = 'borg_turret'   # 原点は砲塔の回転の中心
    boxd(K, (0, -10, 20), (190, 190, 80), 'yellow', bevel=6, step=22, seam=True)
    K.hull([V(p) for p in ((-95, -100, -20), (95, -100, -20), (-80, -130, 20), (80, -130, 20), (-95, -100, 56), (95, -100, 56))], 'yellow', 4)
    boxd(K, (0, 20, 70), (130, 120, 26), 'yellow2', bevel=4, step=20)
    K.lathe([(0, 22), (10, 22), (12, 16)], (40, 30, 83), UP, 'dark', 16, 1)
    K.box((-40, 40, 90), (20, 30, 20), 'dark', bevel=2)
    K.box((-40, 26, 92), (14, 3, 8), 'lamp', bevel=.5, seg=1)
    for s in (-1, 1):
        f = onface(K, (s * 96, -10, 20), (s, 0, 0)); f.grille(60, 30, 4, 3, 4, 5, 'steel', 0, 0); f.handle(0, -26, 30)
    stripes(onface(K, (0, 86, 20), BK), 120, 26, 4, mat='tread')


def build_barrel(K):
    K.bone = 'borg_barrel'   # 原点は砲身の付け根。前が -Y
    boxd(K, (0, 10, 0), (110, 60, 70), 'dark', bevel=5, step=18)
    for x in (-25, 25):
        K.lathe([(0, 18), (40, 18), (44, 14), (160, 12), (160, 16), (190, 16), (190, 12), (210, 12), (214, 16), (236, 16), (240, 10)], (x, -20, 0), FWD, 'steel', 18, 1)
        K.lathe([(0, 8), (4, 8)], (x, -258, 0), FWD, 'black', 14, 0)
        for d in (60, 100):
            K.lathe([(-4, 20), (4, 20)], (x, -20 - d, 0), FWD, 'dark', 18, .8)


def build_pod(K):
    K.bone = 'borg_pod'      # 原点は箱の中心。9 本の筒が前を向く
    boxd(K, (0, 0, 0), (104, 104, 98), 'yellow2', bevel=5, step=20)
    K.box((0, -54, 0), (96, 6, 90), 'dark', bevel=2)
    for ix in (-1, 0, 1):
        for iz in (-1, 0, 1):
            c = V((ix * 30, -56, iz * 28))
            K.lathe([(0, 12), (8, 12), (10, 9), (10, 0)], c, FWD, 'steel', 14, .6)
            K.lathe([(0, 8), (2, 8)], c + V((0, -9, 0)), FWD, 'black', 12, 0)
            K.lathe([(0, 4), (3, 3), (4, 0)], c + V((0, -4, 0)), FWD, 'glow', 10, 0)
    for s in (-1, 1):
        K.box((s * 56, 0, 0), (8, 90, 80), 'dark', bevel=2)
        rail(K, [(s * 40, 40, 50), (s * 40, 40, 62), (s * 40, -40, 62), (s * 40, -40, 50)], 2.2)
    K.box((0, 20, -60), (60, 60, 24), 'dark', bevel=3)


def build_gun_base(K):
    K.bone = 'borg_gun_base'   # 原点は後部砲塔の回転の中心。この部品の前（-Y）がゲームでは機体の後ろを向く
    boxd(K, (0, 0, 10), (120, 150, 60), 'yellow', bevel=5, step=20, seam=True)
    K.hull([V(p) for p in ((-60, -75, -20), (60, -75, -20), (-50, -95, 20), (50, -95, 20), (-60, -75, 40), (60, -75, 40))], 'yellow', 3)
    K.box((0, 30, 50), (70, 60, 18), 'yellow2', bevel=3)
    K.lathe([(0, 10), (6, 10), (8, 6)], (25, 40, 59), UP, 'dark', 12, .6)
    stripes(onface(K, (61, 0, 10), LT), 100, 20, 4, mat='tread')
    stripes(onface(K, (-61, 0, 10), RT), 100, 20, 4, mat='tread')


def build_gun_barrels(K):
    K.bone = 'borg_gun_barrels'   # 原点は回る砲身の付け根。前（-Y）へ 184 画素
    K.lathe([(0, 26), (20, 26), (24, 20)], (0, 0, 0), FWD, 'dark', 20, 1)
    for i in range(6):
        a = 2 * PI * i / 6
        o = V((math.cos(a) * 14, 0, math.sin(a) * 14))
        K.cyl(o, o + V((0, -184, 0)), 5, 'steel', 10, bevel=.5)
    for d in (60, 140, 176):
        K.lathe([(-4, 24), (4, 24)], (0, -d, 0), FWD, 'dark', 20, .8)


def build_core(K):
    K.bone = 'borg_core'   # 原点は炉心の中心。檻と光る球
    K.lathe([(-62, 0), (-58, 22), (-44, 44), (-22, 58), (0, 62), (22, 58), (44, 44), (58, 22), (62, 0)], (0, 0, 0), UP, 'glow', 32, 0)
    for i in range(12):
        a = 2 * PI * i / 12
        pts = [V((math.cos(a) * 110 * math.sin(t), math.sin(a) * 110 * math.sin(t), 110 * math.cos(t) * .8)) for t in [k * PI / 8 for k in range(1, 8)]]
        K.tube(pts, 4, 'dark', 8, 3)
    for z in (-50, 0, 50):
        r = math.sqrt(max(110 ** 2 - (z / .8) ** 2, 10))
        K.lathe([(-4, r + 2), (4, r + 2)], (0, 0, z), UP, 'steel', 32, .6, cap=False)
    K.lathe([(0, 70), (20, 70), (28, 40), (34, 0)], (0, 0, 86), UP, 'dark', 24, 2)
    K.lathe([(0, 20), (10, 14), (30, 4), (40, 0)], (0, 0, -90), DN, 'dark', 16, 1)


def build():
    MT = kmats('bg_', COL, {'glow': (0xffa040, 6), 'lamp': (0xffc070, 4)})
    K = Kit()
    build_hull(K)
    for s in (-1, 1):
        build_upper(K, s)
    build_lower(K); build_turret(K); build_barrel(K); build_pod(K); build_gun_base(K); build_gun_barrels(K); build_core(K)
    # 三面図の脚は太い。腿と脛を横と前後に太らせる（足の台は広がりすぎないよう脛は控えめ）
    import bmesh as _bm
    for n_, sc in (('borg_upper_L', (1.25, 1.15, 1)), ('borg_upper_R', (1.25, 1.15, 1)), ('borg_lower', (1.18, 1.06, 1))):
        _bm.ops.scale(K.b[n_], vec=sc, verts=K.b[n_].verts)
    finalize(K, MT, KPX, {'borg_hull': BODY}, 'bg_')


def layout():
    body = xform((0, BODY_Y, 0))
    uppers = {'borg_upper_L': [], 'borg_upper_R': []}
    lowers = []
    for s in (-1, 1):
        for z in (-1, 1):
            hip = body @ xform((s * HIP[0], HIP[1], z * HIP[2]))
            uppers['borg_upper_L' if s > 0 else 'borg_upper_R'].append(hip)
            lowers.append(hip @ xform(KNEE))
    turret = body @ xform(TURRET)
    gun = body @ xform(GUN, (0, PI, 0))
    return [
        ('borg_hull', [body]),
        ('borg_core', [body @ xform(CORE)]),
        ('borg_upper_L', uppers['borg_upper_L']),
        ('borg_upper_R', uppers['borg_upper_R']),
        ('borg_lower', lowers),
        ('borg_turret', [turret]),
        ('borg_barrel', [turret @ xform(BARREL)]),
        ('borg_pod', [body @ xform((POD[0], POD[1], POD[2])), body @ xform((-POD[0], POD[1], POD[2]))]),
        ('borg_gun_base', [gun]),
        ('borg_gun_barrels', [gun @ xform((0, 0.15, 1.3))]),
    ]


PREVIEW = dict(cam_pos=(-34, 16, 38), target=(0, 10, 0), world_color=(0.6, 0.65, 0.75))
