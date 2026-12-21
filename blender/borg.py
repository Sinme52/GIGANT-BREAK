"""ボルグ（四脚の移動要塞）。部品の原点は src/bosses/borg.js の関節に合わせてある。"""
import math
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 4.0
EDGE_R = 0.12
NOISE = 1.6
WEAR = 0.9


def build():
    sand = material('bg_sand', 0xa8925e, metal=0.35, rough=0.55)
    olive = material('bg_olive', 0x6e6440, metal=0.35, rough=0.6)
    dark = material('bg_dark', 0x3a3a36, metal=0.6, rough=0.55)
    frame = material('bg_frame', 0x5a5850, metal=0.8, rough=0.4)
    orange = material('bg_orange', 0xd0702a, metal=0.2, rough=0.55)
    black = material('bg_black', 0x1c1c1a, metal=0.7, rough=0.5)
    eye = material('bg_eye', 0xffd040, metal=0, rough=0.3, emit=0xffc020, strength=10)
    core = material('bg_core', 0xff6020, metal=0, rough=0.3, emit=0xff4010, strength=8)

    # ---- 胴体 ----
    p = Piece('borg_hull')
    # 上部: 前が傾斜した装甲
    p.prism([(-11, -0.6), (8.3, -0.6), (11.3, 1.0), (10.0, 3.0), (-10.6, 3.0)], 13.6, axis='x', mat=sand, bevel=0.18)
    # 下部（腹）
    p.prism([(-10.2, -3.3), (8.8, -3.3), (10.8, -0.8), (-10.8, -0.8)], 11.4, axis='x', mat=olive, bevel=0.15)
    # 側面のスカート装甲
    for s in (-1, 1):
        for i in range(4):
            z = -7.5 + i * 5.0
            p.box((0.7, 3.4, 4.6), (s * 7.05, -0.4, z), (0, 0, s * -0.08), sand, bevel=0.12, panel=0.08, taper=(1, 0.95))
            p.bolts([(s * 7.42, 1.0, z - 1.8), (s * 7.42, 1.0, z + 1.8), (s * 7.42, -1.8, z - 1.8), (s * 7.42, -1.8, z + 1.8)], (s, 0, 0), 0.12, frame)
        p.box((0.5, 0.35, 19.5), (s * 7.1, 1.55, 0), mat=orange, bevel=0.05)
        # 脚の付け根の覆い
        for zz in (-8, 8):
            p.box((2.4, 3.6, 4.2), (s * 6.2, -1.2, zz), mat=dark, bevel=0.15)
    # 前面のセンサー
    p.box((7.5, 1.8, 1.2), (0, 0.9, 10.9), (0.55, 0, 0), black, bevel=0.1)
    p.box((5.0, 0.35, 0.2), (0, 1.0, 11.45), (0.55, 0, 0), eye, bevel=0)
    for x in (-2.8, 2.8):
        p.cyl(0.42, 0.5, 0.5, (x, 0.3, 11.5), (PI / 2 - 0.4, 0, 0), dark, segs=14)
        p.cyl(0.28, 0.28, 0.1, (x, 0.38, 11.75), (PI / 2 - 0.4, 0, 0), eye, segs=14, bevel=0)
    # 前の警告色
    for i in range(6):
        p.box((0.9, 0.12, 1.8), (-4.5 + i * 1.8, 2.92, 9.4), (0.0, 0.5, 0), orange, bevel=0.03)
    # 甲板（前半）と砲塔リング
    p.box((12.2, 1.5, 13.6), (0, 3.7, 2.4), mat=olive, bevel=0.15, panel=0.1)
    p.cyl(4.0, 4.2, 0.9, (0, 4.6, 2), mat=dark, segs=32, bevel=0.08)
    # 炉心の井戸の壁
    for s in (-1, 1):
        p.box((2.8, 1.7, 6.4), (s * 4.7, 3.8, -8.1), mat=olive, bevel=0.12, panel=0.08)
        p.vents((s * 4.7, 4.66, -8.1), (2.0, 4.8), 6, axis='x', normal=(0, 1, 0), mat=black, frame=dark)
    p.box((12.2, 1.7, 0.9), (0, 3.8, -10.75), mat=olive, bevel=0.12)
    p.cyl(3.3, 3.3, 0.3, (0, 3.1, -8), mat=dark, segs=28, bevel=0.05)
    # 後ろの放熱と排気
    p.vents((0, 0.6, -11.05), (8.0, 3.2), 8, axis='x', normal=(0, 0, -1), mat=black, frame=dark)
    for s in (-1, 1):
        p.cyl(0.65, 0.75, 3.2, (s * 5.3, 1.5, -11.3), (0.5, 0, 0), frame, segs=14)
        p.cyl(0.8, 0.7, 0.5, (s * 5.3, 2.9, -12.1), (0.5, 0, 0), black, segs=14)
    # 手すりと配管
    for s in (-1, 1):
        p.tube([(s * 5.9, 4.4, -4.0), (s * 5.9, 5.1, -3.6), (s * 5.9, 5.1, 7.6), (s * 5.9, 4.4, 8.0)], 0.1, frame)
        p.tube([(s * 3.0, 4.5, -4.8), (s * 2.0, 4.7, -3.5), (s * 2.2, 4.6, -1.4)], 0.22, dark)
    # 腹の機銃架
    p.box((4.4, 2.2, 3.2), (0, -3.2, 10.2), mat=dark, bevel=0.12)
    # アンテナ
    p.cyl(0.07, 0.12, 4.0, (-5.2, 6.4, -2.6), (-0.15, 0, 0), frame, segs=6, bevel=0)
    p.cyl(0.07, 0.12, 2.6, (5.4, 5.8, -3.2), (-0.1, 0, 0.1), frame, segs=6, bevel=0)
    p.finish()

    # ---- 炉心（光る球と枠） ----
    p = Piece('borg_core')
    p.sphere(1.9, (0, -0.9, 0), core, segs=24, rings=12)
    p.torus(2.15, 0.22, (0, -0.4, 0), mat=frame, segs=28, rsegs=8)
    for i in range(6):
        a = i / 6 * 2 * PI
        p.box((0.35, 1.4, 0.35), (math.sin(a) * 2.0, -0.6, math.cos(a) * 2.0), mat=dark, bevel=0.05)
    p.finish()

    # ---- ハッチ（左右） ----
    for s, name in ((1, 'borg_hatch_L'), (-1, 'borg_hatch_R')):
        p = Piece(name)
        p.box((3.2, 0.7, 6.2), (-s * 1.55, 0, 0), mat=sand, bevel=0.12, panel=0.08)
        for k in range(3):
            p.box((0.3, 0.35, 5.6), (-s * (0.6 + k * 0.9), 0.45, 0), mat=olive, bevel=0.06)
        p.cyl(0.4, 0.4, 6.4, (0, -0.1, 0), (PI / 2, 0, 0), frame, segs=12)
        p.box((0.25, 0.2, 5.4), (-s * 3.05, 0.25, 0), mat=orange, bevel=0.04)
        p.finish()

    # ---- 脚の上部（左右） ----
    for s, name in ((1, 'borg_upper_L'), (-1, 'borg_upper_R')):
        p = Piece(name)
        p.cyl(1.7, 1.9, 3.2, (0, 0, 0), mat=dark, segs=24, bevel=0.12)
        p.cyl(2.0, 2.0, 0.6, (0, 1.5, 0), mat=frame, segs=24, bevel=0.08)
        # 梁（膝へ向かって上がる）
        ang = math.atan2(2.2, 8.0)
        p.box((8.8, 2.3, 2.6), (s * 4.2, 1.1, 0), (0, 0, s * ang), sand, bevel=0.15, panel=0.08, taper=(1, 0.85))
        p.box((7.0, 0.6, 2.9), (s * 4.0, 2.35, 0), (0, 0, s * ang), olive, bevel=0.1)
        p.box((0.35, 0.65, 2.95), (s * 2.5, 2.0, 0), (0, 0, s * ang), orange, bevel=0.04)
        # 油圧の筒
        p.tube([(s * 1.6, -1.0, 0.95), (s * 6.6, 0.6, 0.95)], 0.42, frame, segs=12)
        p.tube([(s * 1.6, -1.0, -0.95), (s * 6.6, 0.6, -0.95)], 0.42, frame, segs=12)
        p.tube([(s * 3.6, -0.37, 0.95), (s * 6.6, 0.6, 0.95)], 0.6, dark, segs=12)
        p.tube([(s * 3.6, -0.37, -0.95), (s * 6.6, 0.6, -0.95)], 0.6, dark, segs=12)
        p.finish()

    # ---- 脚の下部（共通）。原点は膝 ----
    p = Piece('borg_lower')
    p.cyl(1.35, 1.35, 3.6, (0, 0, 0), (PI / 2, 0, 0), frame, segs=24, bevel=0.12)
    for z in (1.9, -1.9):
        p.cyl(1.5, 1.5, 0.4, (0, 0, z), (PI / 2, 0, 0), dark, segs=24, bevel=0.06)
        p.cyl(0.6, 0.6, 0.5, (0, 0, z * 1.08), (PI / 2, 0, 0), frame, segs=12, bevel=0.05)
    p.box((3.4, 2.8, 3.8), (0, 1.0, 0), (0, 0, 0), sand, bevel=0.2, taper=(0.7, 0.8))
    # 柱
    p.box((2.4, 12.0, 2.6), (0, -7.2, 0), mat=frame, bevel=0.1)
    p.box((3.2, 7.0, 3.4), (0, -4.6, 0), mat=sand, bevel=0.15, panel=0.08, taper=(1.15, 1.1))
    p.box((3.4, 0.7, 3.6), (0, -3.0, 0), mat=orange, bevel=0.06)
    p.box((2.9, 3.0, 3.0), (0, -9.8, 0), mat=olive, bevel=0.12, panel=0.06)
    for s in (-1, 1):
        p.tube([(s * 1.4, -1.5, 1.2), (s * 1.6, -6.0, 1.5), (s * 1.3, -11.5, 1.0)], 0.18, black, segs=8)
    # 足首と足
    p.cyl(1.1, 1.1, 3.0, (0, -12.4, 0.2), (0, 0, PI / 2), dark, segs=18, bevel=0.08)
    p.prism([(-2.6, -0.8), (2.4, -0.8), (3.2, -0.2), (2.4, 0.7), (-2.2, 0.7)], 4.6, axis='x', pos=(0, -13.6, 0.4), mat=olive, bevel=0.15)
    for x in (-1.6, 0, 1.6):
        p.prism([(0, 0), (1.6, -0.3), (0, 0.6)], 0.8, axis='x', pos=(x, -14.0, 3.4), mat=dark, bevel=0.08)
    p.finish()

    # ---- 砲塔 ----
    p = Piece('borg_turret')
    p.prism([(-4.2, -1.7), (3.6, -1.7), (4.4, 0.0), (3.4, 1.7), (-3.8, 1.7)], 7.6, axis='x', mat=sand, bevel=0.15)
    for s in (-1, 1):
        p.box((0.8, 2.6, 6.8), (s * 4.0, -0.1, -0.2), (0, 0, s * -0.12), olive, bevel=0.1, panel=0.06)
        for k in range(3):
            p.cyl(0.28, 0.28, 0.9, (s * 4.3, 1.1, 1.8 - k * 0.7), (PI / 2 - 0.5, 0, s * 0.3), dark, segs=10)
    p.box((7.8, 0.5, 1.2), (0, 1.1, 3.2), mat=orange, bevel=0.05)
    p.cyl(1.2, 1.4, 1.0, (-1.8, 2.2, -1.2), mat=olive, segs=16, bevel=0.08)
    p.box((1.4, 0.5, 0.6), (-1.8, 2.5, -0.55), mat=black, bevel=0.06)
    p.box((1.2, 0.18, 0.1), (-1.8, 2.5, -0.24), mat=eye, bevel=0)
    p.box((2.2, 1.2, 2.6), (2.0, 2.0, -2.2), mat=dark, bevel=0.1)
    p.vents((0, 1.75, -3.0), (5.0, 1.6), 5, axis='x', normal=(0, 1, 0), mat=black)
    p.box((3.4, 3.0, 1.4), (0, 0.6, 3.7), mat=dark, bevel=0.15)
    p.finish()

    # ---- 主砲の砲身。原点は砲身の付け根 ----
    p = Piece('borg_barrel')
    p.box((2.8, 2.6, 2.4), (0, 0, 0.9), mat=olive, bevel=0.15, taper=(0.9, 0.9))
    p.cyl(0.95, 1.15, 6.0, (0, 0, 4.8), (PI / 2, 0, 0), sand, segs=20, bevel=0.06)
    p.cyl(0.85, 0.95, 7.0, (0, 0, 11.2), (PI / 2, 0, 0), frame, segs=20, bevel=0.05)
    p.cyl(1.2, 1.2, 1.4, (0, 0, 8.0), (PI / 2, 0, 0), dark, segs=20, bevel=0.06)
    p.cyl(1.4, 1.4, 2.4, (0, 0, 15.3), (PI / 2, 0, 0), dark, segs=20, bevel=0.08)
    p.vents((1.42, 0, 15.3), (1.8, 0.8), 4, axis='z', normal=(1, 0, 0), mat=black)
    p.vents((-1.42, 0, 15.3), (1.8, 0.8), 4, axis='z', normal=(-1, 0, 0), mat=black)
    p.cyl(0.7, 0.7, 0.2, (0, 0, 16.55), (PI / 2, 0, 0), black, segs=20, bevel=0)
    p.finish()

    # ---- 迫撃砲ポッド（左右共通） ----
    p = Piece('borg_pod')
    p.box((4.0, 3.4, 7.6), (0, -0.3, 0), mat=olive, bevel=0.15, panel=0.08, taper=(0.95, 0.95))
    p.box((4.2, 0.6, 7.8), (0, 1.1, 0), mat=orange, bevel=0.08)
    p.box((3.6, 0.8, 7.0), (0, 1.75, 0), mat=sand, bevel=0.1)
    for k in range(3):
        for j in (-1, 1):
            p.cyl(0.62, 0.68, 1.6, (j * 0.95, 2.6, -2.2 + k * 2.2), mat=dark, segs=16, bevel=0.06)
            p.cyl(0.42, 0.42, 0.1, (j * 0.95, 3.42, -2.2 + k * 2.2), mat=black, segs=16, bevel=0)
    p.vents((2.02, -0.6, 0), (5.0, 1.6), 6, axis='z', normal=(1, 0, 0), mat=black)
    p.vents((-2.02, -0.6, 0), (5.0, 1.6), 6, axis='z', normal=(-1, 0, 0), mat=black)
    p.finish()

    # ---- 機銃 ----
    p = Piece('borg_gun_base')
    p.sphere(1.7, (0, 0, 0.3), dark, segs=20, rings=10)
    p.box((3.2, 2.2, 2.0), (0, 0, 1.0), mat=olive, bevel=0.15)
    p.cyl(0.9, 0.9, 0.6, (0, 0, 1.4), (PI / 2, 0, 0), frame, segs=16)
    p.finish()
    p = Piece('borg_gun_barrels')
    for k in range(5):
        a = k / 5 * 2 * PI
        p.cyl(0.2, 0.2, 4.2, (math.cos(a) * 0.55, math.sin(a) * 0.55, 2.1), (PI / 2, 0, 0), frame, segs=8, bevel=0.02)
    for z in (0.4, 2.2, 3.9):
        p.cyl(0.85, 0.85, 0.35, (0, 0, z), (PI / 2, 0, 0), dark, segs=16, bevel=0.04)
    p.finish()


def layout():
    body = xform((0, 13, 0))
    legs = []
    uppers = {'borg_upper_L': [], 'borg_upper_R': []}
    for s in (-1, 1):
        for z in (-1, 1):
            hip = body @ xform((s * 6.5, -1, z * 8))
            uppers['borg_upper_L' if s > 0 else 'borg_upper_R'].append(hip)
            legs.append(hip @ xform((s * 8, 2.2, 0)))
    coreG = body @ xform((0, 3.3, -8))
    turret = body @ xform((0, 4.6, 2))
    gun = body @ xform((0, -3.4, 11.5))
    return [
        ('borg_hull', [body]),
        ('borg_core', [coreG]),
        ('borg_hatch_L', [coreG @ xform((3, 1.2, 0))]),
        ('borg_hatch_R', [coreG @ xform((-3, 1.2, 0))]),
        ('borg_upper_L', uppers['borg_upper_L']),
        ('borg_upper_R', uppers['borg_upper_R']),
        ('borg_lower', legs),
        ('borg_turret', [turret]),
        ('borg_barrel', [turret @ xform((0, 0.6, 3.5))]),
        ('borg_pod', [body @ xform((8.6, 2.2, -4)), body @ xform((-8.6, 2.2, -4))]),
        ('borg_gun_base', [gun]),
        ('borg_gun_barrels', [gun @ xform((0, 0, 1.5))]),
    ]


PREVIEW = dict(cam_pos=(-34, 16, 38), target=(0, 10, 0), world_color=(0.6, 0.65, 0.75))
