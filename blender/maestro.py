"""マエストロ（空に浮かぶ指揮官機）とドローン。三面図 concept-art/bosses/maestro-* に合わせた形。
脚のない人型の上半身。肋骨の籠の中にマゼンタの核、頭上に角の並んだ光輪、腰の左右に二枚貝の格納ポッド、
下へ細くなる胴に正円の輪が3つ、右手に指揮棒。背中側は装甲で、核は前からだけ見える。
部品の原点は src/bosses/maestro.js の関節に合わせてある（下の定数を両方で揃える）。"""
import math
import random
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 3.0
EDGE_R = 0.08
NOISE = 2.0
WEAR = 0.6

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


def mats():
    return dict(
        black=material('ms_black', 0x2a2624, metal=0.8, rough=0.4, coat=0.2),
        plum=material('ms_plum', 0x3a1830, metal=0.5, rough=0.45),
        gold=material('ms_gold', 0xc49a4c, metal=0.95, rough=0.3),
        frame=material('ms_frame', 0x4b4552, metal=0.85, rough=0.35),
        pink=material('ms_pink', 0xff60d0, metal=0, rough=0.3, emit=0xff50c8, strength=6),
        core=material('ms_core', 0xff80e0, metal=0, rough=0.3, emit=0xff40d0, strength=7),
        inner=material('ms_inner', 0x6a2058, metal=0.3, rough=0.5, emit=0xc02090, strength=0.9),
        blue=material('ms_blue', 0x90b0ff, metal=0, rough=0.3, emit=0x7090ff, strength=8),
    )


def rib_arc(rx, rz, y, a0, a1, n=9, hinge=(0, 0, 0)):
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        dy = -0.9 * max(0.0, math.cos(a)) ** 2
        pts.append((rx * math.sin(a) - hinge[0], y + dy - hinge[1], rz * math.cos(a) - hinge[2]))
    return pts


def build():
    m = mats()
    K, P, Gd, F, Pk, C = m['black'], m['plum'], m['gold'], m['frame'], m['pink'], m['core']
    rnd = random.Random(3)

    # ---- 胴体（腰の装甲、下へ細くなる柱、胸の骨組みと背中の装甲） ----
    p = Piece('mae_body')
    # 腰の箱
    p.box((5.4, 3.8, 3.8), (0, -0.4, 0), mat=K, bevel=0.15, taper=(1.12, 1.1))
    p.box((5.9, 0.7, 4.2), (0, 1.5, 0), mat=Gd, bevel=0.12)
    p.box((1.5, 4.4, 0.5), (0, -0.5, 1.95), mat=Gd, bevel=0.1, taper=(0.75, 1.0))
    p.sphere(0.42, (0, 0.6, 2.25), Pk, segs=12, rings=8)
    p.box((1.5, 4.4, 0.5), (0, -0.5, -1.95), mat=Gd, bevel=0.1, taper=(0.75, 1.0))
    p.sphere(0.42, (0, 0.6, -2.25), Pk, segs=12, rings=8)
    for s in (-1, 1):
        p.box((0.5, 3.6, 3.0), (s * 2.75, -0.4, 0), mat=Gd, bevel=0.08, taper=(1.0, 0.85))
        # ポッドへの腕
        p.cyl(0.55, 0.55, 2.0, (s * 3.4, -0.6, 0), (0, 0, PI / 2), F, segs=12)
        p.torus(0.7, 0.12, (s * 3.0, -0.6, 0), (0, 0, PI / 2), Gd, segs=16, rsegs=6)
    # 下へ細くなる柱と、その先の光る針
    p.loft([(-2.3, 2.2, 2.0), (-4.0, 2.1, 1.95), (-6.0, 1.8, 1.7), (-8.0, 1.4, 1.35), (-9.8, 0.9, 0.9), (-10.9, 0.5, 0.5)], mat=K, segs=16, power=2.2)
    for y, r in ((-3.6, 2.12), (-5.6, 1.86), (-7.6, 1.5), (-9.4, 1.0)):
        p.torus(r, 0.12, (0, y, 0), mat=Gd, segs=20, rsegs=6)
    for a in (0, PI):
        p.box((0.14, 7.5, 0.1), (0, -6.4, math.cos(a) * 1.55), rot=(math.cos(a) * -0.2, 0, 0), mat=Pk, bevel=0.0)
    p.cyl(0.0, 0.42, 1.9, (0, -11.8, 0), (PI, 0, 0), Pk, segs=8, bevel=0.0)
    # 胸の芯: 背骨、胸骨の上下、鎖骨
    p.cyl(0.55, 0.7, 7.0, (0, 5.4, -2.2), mat=Gd, segs=10)
    p.box((1.0, 1.2, 0.6), (0, 8.4, 1.9), mat=Gd, bevel=0.1, taper=(0.7, 1.0))
    p.sphere(0.32, (0, 8.4, 2.25), Pk, segs=10, rings=6)
    p.box((0.9, 1.0, 0.5), (0, 2.6, 2.0), mat=Gd, bevel=0.08)
    for s in (-1, 1):
        p.box((3.4, 0.6, 0.7), (s * 2.1, 8.6, 0.4), rot=(0, 0, s * 0.15), mat=Gd, bevel=0.1)
    # 胸の奥の暗い部屋（核の後ろ）
    p.sphere(2.6, (0, 5.8, -1.3), P, segs=18, rings=10, scale=(1.15, 1.2, 0.6))
    p.sphere(2.2, (0, 5.9, -0.4), m['inner'], segs=18, rings=10, scale=(1.1, 1.15, 0.5))
    # 背中の装甲（縦の板を何枚も）
    for k, x in enumerate((-2.6, -1.6, -0.6, 0.6, 1.6, 2.6)):
        h = 6.2 - abs(x) * 0.6
        p.box((0.95, h, 0.7), (x, 5.6, -2.7 + abs(x) * 0.25), rot=(0, x * -0.15, 0), mat=Gd if k % 2 else K, bevel=0.1, taper=(0.9, 1.0))
    p.box((1.0, 6.4, 0.5), (0, 5.8, -3.05), mat=Gd, bevel=0.1)
    p.sphere(0.35, (0, 7.6, -3.3), Pk, segs=10, rings=6)
    # 首（背骨の続き）
    for k in range(4):
        p.cyl(0.55 - k * 0.04, 0.6 - k * 0.04, 0.4, (0, 9.0 + k * 0.5, 0.0 + k * 0.05), mat=K if k % 2 else Gd, segs=10)
    p.finish()

    # ---- 核（マゼンタの球と十字の光） ----
    p = Piece('mae_core')
    p.sphere(1.3, (0, 0.5, 0.9), C, segs=20, rings=12)
    p.box((0.36, 5.4, 0.36), (0, 0.5, 1.7), mat=C, bevel=0.0)
    p.box((5.0, 0.36, 0.36), (0, 0.5, 1.6), mat=C, bevel=0.0)
    p.torus(1.45, 0.1, (0, 0.5, 1.2), (PI / 2, 0, 0), Gd, segs=24, rsegs=6)
    p.finish()

    # ---- 肋骨（左右に分かれ、背骨の横の蝶番で前へ開く） ----
    for name, s in (('mae_rib_L', 1), ('mae_rib_R', -1)):
        p = Piece(name)
        hinge = (s * RIB_HINGE[0], RIB_HINGE[1], RIB_HINGE[2])
        for k in range(7):
            y = -2.6 + k * 0.85
            w = 1.0 - ((y - 0.6) / 4.2) ** 2
            rx, rz = 2.6 + 1.0 * w, 2.0 + 0.55 * w
            pts = rib_arc(rx, rz, y, s * 0.28, s * (PI - 0.35), hinge=hinge)
            p.tube(pts, 0.17, mat=Gd, segs=8)
        # 胸の縁の太い骨
        pts = []
        for i in range(13):
            t = i / 12
            a = -0.2 + t * (PI + 0.25)
            pts.append((s * (0.5 + 3.2 * math.sin(a) * (1 - 0.25 * t)) - hinge[0], 0.4 + 2.9 * math.cos(a) - hinge[1], 1.6 + 0.5 * math.sin(a) - hinge[2]))
        p.tube(pts, 0.3, mat=Gd, segs=10)
        p.tube([(s * 0.8 - hinge[0], 3.0, 2.0 - hinge[2]), (s * 0.4 - hinge[0], 2.0, 2.05 - hinge[2])], 0.2, mat=Pk, segs=8)
        p.finish()

    # ---- 頭（細長い兜、縦に並ぶマゼンタの目、頭上の光輪） ----
    p = Piece('mae_head')
    p.loft([(0.0, 0.75, 0.9, 0, 0.0), (1.0, 0.95, 1.15, 0, 0.15), (2.2, 0.9, 1.2, 0, 0.2), (3.1, 0.6, 0.95, 0, 0.05), (3.5, 0.2, 0.4, 0, -0.1)], mat=K, segs=16, power=2.4)
    # 顔の金の面（下へ尖る）
    p.prism([(-0.75, 2.9), (0.75, 2.9), (0.7, 1.2), (0.3, -0.2), (-0.3, -0.2), (-0.7, 1.2)], 0.3, axis='z', pos=(0, 0, 1.15), rot=(-0.12, 0, 0), mat=Gd, bevel=0.05)
    p.box((0.4, 1.8, 0.4), (0, 2.6, 1.0), rot=(-0.3, 0, 0), mat=Gd, bevel=0.06)
    p.sphere(0.3, (0, 2.0, 1.42), Pk, segs=12, rings=8)
    p.sphere(0.22, (0, 0.9, 1.4), Pk, segs=10, rings=6)
    for s in (-1, 1):
        p.prism([(0.9, 0.3), (-0.7, 0.3), (-0.8, 2.8), (0.5, 3.0)], 0.2, axis='x', pos=(s * 0.92, 0, 0.1), mat=Gd, bevel=0.04)
        for k in range(3):
            p.box((0.12, 0.12, 0.9), (s * 0.95, 0.8 + k * 0.55, -0.6), mat=K, bevel=0.02)
    # 光輪: 金の輪と、その上に並ぶ角（前後が高い）
    hy, hz = 3.1, -0.2
    p.cyl(2.9, 2.9, 0.35, (0, hy, hz), mat=Gd, segs=40)
    p.cyl(2.55, 2.55, 0.4, (0, hy, hz), mat=K, segs=40)
    p.torus(2.95, 0.12, (0, hy - 0.2, hz), mat=Gd, segs=40, rsegs=6)
    for i in range(28):
        a = 2 * PI * i / 28
        h = 0.5 + 1.4 * math.cos(a) ** 2 + rnd.uniform(0, 0.35)
        if i == 0:
            h = 2.6
        p.cyl(0.0, 0.1, h, (math.sin(a) * 2.75, hy + 0.15 + h / 2, hz + math.cos(a) * 2.75), mat=Gd, segs=6, bevel=0.0)
    # 額から光輪へつながる飾り
    p.prism([(-0.45, 0), (0.45, 0), (0.25, 0.9), (0, 1.2), (-0.25, 0.9)], 0.3, axis='z', pos=(0, hy - 0.6, hz + 2.75), mat=Gd, bevel=0.04)
    p.sphere(0.24, (0, hy - 0.05, hz + 2.95), Pk, segs=10, rings=6)
    p.box((0.3, 1.2, 0.3), (0, hy - 1.0, 1.2), rot=(0.5, 0, 0), mat=Gd, bevel=0.04)
    p.finish()

    # ---- 上腕（角ばった大きな肩当てと、骨のような腕） ----
    for name, s in (('mae_uarm_L', 1), ('mae_uarm_R', -1)):
        p = Piece(name)
        p.sphere(0.85, (0, 0, 0), F, segs=14, rings=8)
        p.box((3.4, 2.6, 3.4), (s * 0.7, 0.55, 0), rot=(0, 0, s * -0.12), mat=K, bevel=0.15, taper=(0.75, 0.85))
        p.box((3.6, 0.45, 3.6), (s * 0.75, -0.75, 0), rot=(0, 0, s * -0.12), mat=Gd, bevel=0.1)
        p.prism([(-1.6, 0), (1.6, 0), (1.3, 0.8), (0.6, 1.6), (-1.0, 0.8)], 0.5, axis='z', pos=(s * 0.9, 1.4, 0), rot=(0, 0, s * -0.45), mat=Gd, bevel=0.05)
        p.prism([(-1.6, 0), (1.6, 0), (1.3, 0.8), (0.6, 1.6), (-1.0, 0.8)], 0.5, axis='x', pos=(s * 0.9, 1.4, 0), rot=(0, 0, s * -0.45), mat=K, bevel=0.05)
        p.prism([(0.9, 1.0), (-0.9, 1.0), (-0.7, -0.6), (0.7, -0.8)], 0.3, axis='x', pos=(s * 2.45, 0.6, 0), rot=(0, 0, s * -0.12), mat=Gd, bevel=0.05)
        for z in (-0.3, 0.3):
            p.cyl(0.18, 0.2, UARM - 1.0, (s * 0.05, -UARM / 2, z), mat=Gd, segs=8)
        p.cyl(0.3, 0.38, 1.6, (0, -2.4, 0), mat=K, segs=10)
        p.box((0.9, 2.6, 0.8), (s * 0.1, -2.9, 0.05), mat=Gd, bevel=0.08, taper=(0.75, 0.8))
        p.torus(0.45, 0.08, (0, -UARM + 0.1, 0), (0, 0, PI / 2), Pk, segs=16, rsegs=6)
        p.sphere(0.5, (0, -UARM, 0), F, segs=12, rings=6)
        p.finish()

    # ---- 前腕（左右共通） ----
    p = Piece('mae_farm')
    for x in (-0.22, 0.22):
        p.cyl(0.14, 0.17, FARM - 0.5, (x, -FARM / 2, 0), mat=Gd, segs=8)
    p.box((0.9, 2.0, 0.7), (0, -1.3, 0.15), mat=Gd, bevel=0.08, taper=(0.7, 0.9))
    p.box((0.5, 1.0, 0.4), (0, -2.6, -0.1), mat=K, bevel=0.06)
    p.sphere(0.32, (0, -FARM, 0), F, segs=10, rings=6)
    p.finish()

    # ---- 手（骨のような長い指）。右は指揮棒を握る ----
    for name, grip in (('mae_hand_L', False), ('mae_hand_R', True)):
        p = Piece(name)
        p.box((0.8, 0.8, 0.4), (0, -0.45, 0), mat=Gd, bevel=0.06)
        for k in range(4):
            x = -0.3 + k * 0.2
            if grip:
                p.box((0.13, 0.6, 0.13), (x, -1.0, 0.25), rot=(0.9, 0, 0), mat=Gd, bevel=0.03)
                p.box((0.12, 0.5, 0.12), (x, -1.05, 0.7), rot=(2.2, 0, 0), mat=Gd, bevel=0.03)
            else:
                p.box((0.12, 0.9, 0.12), (x, -1.25, 0.1), rot=(0.25, 0, 0), mat=Gd, bevel=0.03)
                p.box((0.1, 0.8, 0.1), (x, -2.05, 0.45), rot=(0.7, 0, 0), mat=Gd, bevel=0.03)
                p.cyl(0.0, 0.07, 0.4, (x, -2.55, 0.85), (PI - 0.9, 0, 0), K, segs=6, bevel=0.0)
        p.box((0.14, 0.7, 0.14), (0.45, -0.7, 0.35), rot=(0.6, 0, -0.4), mat=Gd, bevel=0.03)
        p.finish()

    # ---- 指揮棒 ----
    p = Piece('mae_baton')
    p.cyl(0.22, 0.22, 1.2, (0, 0, 0), mat=K, segs=10)
    p.sphere(0.3, (0, -0.7, 0), Gd, segs=10, rings=6)
    p.cyl(0.35, 0.35, 0.18, (0, 0.65, 0), mat=Gd, segs=12)
    p.cyl(0.02, 0.12, BATON_LEN - 0.8, (0, 0.7 + (BATON_LEN - 0.8) / 2, 0), mat=Gd, segs=8, bevel=0.0)
    p.finish()

    # ---- 輪（3つの正円。上の輪にビーム砲台が付く） ----
    for i, (y, r) in enumerate(RINGS):
        p = Piece('mae_ring%d' % (i + 1))
        h = 0.8 - i * 0.15
        p.cyl(r, r, h, (0, 0, 0), mat=K, segs=64, cap=False, bevel=0.0)
        p.torus(r, h * 0.28, (0, h / 2, 0), mat=Gd, segs=64, rsegs=6)
        p.torus(r, h * 0.28, (0, -h / 2, 0), mat=Gd, segs=64, rsegs=6)
        p.torus(r - 0.45, 0.12, (0, 0, 0), mat=Gd, segs=48, rsegs=6)
        n = 12 if i == 0 else 8
        for k in range(n):
            a = 2 * PI * (k + 0.5) / n
            p.box((0.5, h * 0.5, 0.12), (math.sin(a) * (r + 0.02), 0, math.cos(a) * (r + 0.02)), rot=(0, a, 0), mat=Pk if k % 3 == 0 else Gd, bevel=0.0)
        p.finish()

    # ---- ビーム砲台（上の輪の下面、共通） ----
    p = Piece('mae_turret')
    p.box((1.2, 0.6, 1.2), (0, -0.2, 0), mat=Gd, bevel=0.08)
    p.cyl(0.35, 0.5, 1.2, (0, -0.9, 0), mat=K, segs=12)
    p.cyl(0.3, 0.3, 0.12, (0, -1.5, 0), mat=Pk, segs=12, bevel=0.0)
    p.finish()

    # ---- 腰の格納ポッド（円盤型の二枚貝。すき間からマゼンタの光。左右共通） ----
    p = Piece('mae_clam')
    shell = [(0.0, 2.85, 2.85), (0.45, 2.65, 2.65), (0.85, 2.05, 2.05), (1.12, 1.05, 1.05), (1.22, 0.1, 0.1)]
    for sx in (-1, 1):
        p.loft(shell, pos=(sx * 0.2, 0, 0), rot=(0, 0, -sx * PI / 2), mat=K, segs=28, power=2.0)
        p.torus(2.85, 0.17, (sx * 0.22, 0, 0), (0, 0, PI / 2), Gd, segs=32, rsegs=6)
        # 殻の上の金の十字と中央の飾り
        p.box((0.12, 5.0, 0.5), (sx * 0.75, 0, 0), rot=(0, 0, sx * 0.0), mat=Gd, bevel=0.03)
        p.box((0.12, 0.5, 5.0), (sx * 0.75, 0, 0), mat=Gd, bevel=0.03)
        p.cyl(0.55, 0.55, 0.25, (sx * 1.25, 0, 0), (0, 0, PI / 2), Gd, segs=14)
        p.cyl(0.3, 0.3, 0.3, (sx * 1.3, 0, 0), (0, 0, PI / 2), Pk, segs=12, bevel=0.0)
    p.cyl(2.65, 2.65, 0.3, (0, 0, 0), (0, 0, PI / 2), Pk, segs=32, bevel=0.0)
    p.finish()

    # 防壁ビット（周りを回る小さな浮遊機。共通）
    p = Piece('mae_pod')
    p.sphere(1.5, (0, 0, 0), K, segs=20, rings=10)
    p.torus(1.75, 0.16, (0, 0, 0), mat=Gd, segs=28, rsegs=6)
    for k in range(10):
        a = 2 * PI * k / 10
        p.cyl(0.0, 0.12, 1.1, (math.sin(a) * 1.7, 0.6, math.cos(a) * 1.7), mat=Gd, segs=6, bevel=0.0)
    p.sphere(0.7, (0, 0, 1.2), Pk, segs=12, rings=6)
    p.sphere(0.5, (0, -1.5, 0), Gd, segs=12, rings=6)
    p.finish()
    build_drone()


def build_drone():
    m = mats()
    p = Piece('drone')
    p.cyl(1.4, 0.7, 0.7, (0, 0, 0), mat=m['black'], segs=20, bevel=0.08)
    p.cyl(0.9, 1.3, 0.35, (0, 0.5, 0), mat=m['gold'], segs=20, bevel=0.06)
    p.torus(1.45, 0.1, (0, 0.05, 0), mat=m['gold'], segs=24, rsegs=6)
    p.box((0.7, 0.45, 0.6), (0, -0.15, 1.0), mat=m['black'], bevel=0.08)
    p.cyl(0.25, 0.25, 0.1, (0, -0.15, 1.32), (PI / 2, 0, 0), m['pink'], segs=12, bevel=0)
    for s in (-1, 1):
        p.box((0.9, 0.12, 0.4), (s * 1.6, 0.0, -0.2), (0, 0, s * 0.2), m['gold'], bevel=0.03)
    p.finish()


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
