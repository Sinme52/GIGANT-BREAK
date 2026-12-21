"""マエストロ（空飛ぶ指揮官機）とドローン。部品の原点は src/bosses/maestro.js の関節に合わせてある。
演奏会場をそのまま浮かべたような円盤で、ドームのまわりにパイプオルガンの管が並ぶ。"""
import math
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 3.0
EDGE_R = 0.08
NOISE = 2.0
WEAR = 0.4


def mats():
    return dict(
        black=material('ms_black', 0x1d1724, metal=0.75, rough=0.35, coat=0.3),
        plum=material('ms_plum', 0x6c2160, metal=0.5, rough=0.35, coat=0.4),
        gold=material('ms_gold', 0xdcb352, metal=0.95, rough=0.25),
        frame=material('ms_frame', 0x4b4552, metal=0.85, rough=0.35),
        pink=material('ms_pink', 0xff60d0, metal=0, rough=0.3, emit=0xff50c8, strength=8),
        core=material('ms_core', 0xffd060, metal=0, rough=0.3, emit=0xffb020, strength=8),
        blue=material('ms_blue', 0x90b0ff, metal=0, rough=0.3, emit=0x7090ff, strength=8),
    )


def build():
    m = mats()
    K, P, Gd, F, Pk, C, B = m['black'], m['plum'], m['gold'], m['frame'], m['pink'], m['core'], m['blue']

    # ---- 円盤 ----
    p = Piece('mae_disc')
    p.cyl(12, 10, 2.6, (0, 0, 0), mat=K, segs=48, bevel=0.15)
    p.cyl(9.2, 11.8, 1.2, (0, 1.9, 0), mat=P, segs=48, bevel=0.12)
    p.cyl(6.4, 7.2, 1.0, (0, 2.9, 0), mat=K, segs=40, bevel=0.1)
    p.cyl(7.0, 5.0, 1.8, (0, -2.1, 0), mat=P, segs=40, bevel=0.12)
    p.cyl(4.2, 3.0, 1.0, (0, -3.3, 0), mat=K, segs=32, bevel=0.1)
    p.torus(12.0, 0.45, (0, 0, 0), mat=Gd, segs=64, rsegs=10)
    p.torus(9.4, 0.18, (0, 2.5, 0), mat=Gd, segs=56, rsegs=6)
    p.torus(6.6, 0.15, (0, 3.4, 0), mat=Gd, segs=48, rsegs=6)
    # 縁の装飾（放射状の金の筋）
    for i in range(24):
        a = i / 24 * 2 * PI
        p.box((0.25, 0.3, 2.8), (math.sin(a) * 10.4, 2.35, math.cos(a) * 10.4), (0, a, 0), Gd, bevel=0.05)
    # パイプオルガンの管（ドームを囲む）
    for i in range(28):
        a = i / 28 * 2 * PI
        h = 2.0 + 2.6 * (0.5 + 0.5 * math.cos(a * 2)) + (i % 2) * 0.6
        r = 7.6
        p.cyl(0.34, 0.34, h, (math.sin(a) * r, 3.0 + h / 2, math.cos(a) * r), mat=Gd, segs=10, bevel=0.03)
        p.box((0.3, 0.2, 0.12), (math.sin(a) * (r + 0.33), 3.6, math.cos(a) * (r + 0.33)), (0, a, 0), K, bevel=0.0)
    # 下面のスピーカー
    for i in range(6):
        a = i / 6 * 2 * PI + PI / 6
        c = (math.sin(a) * 8.6, -1.32, math.cos(a) * 8.6)
        p.cyl(1.2, 1.2, 0.2, c, mat=F, segs=24, bevel=0.04)
        p.torus(1.2, 0.12, (c[0], c[1] - 0.12, c[2]), mat=Gd, segs=24, rsegs=6)
        p.cyl(0.4, 0.6, 0.3, (c[0], c[1] - 0.2, c[2]), mat=K, segs=16, bevel=0.03)
    p.cyl(1.4, 1.4, 0.3, (0, -3.85, 0), mat=Pk, segs=24, bevel=0)
    p.finish()

    p = Piece('mae_core')
    p.sphere(3.0, (0, 1.2, 0), C, segs=32, rings=16)
    p.torus(3.2, 0.3, (0, -0.2, 0), mat=Gd, segs=40, rsegs=8)
    p.cyl(3.6, 3.9, 0.8, (0, -0.4, 0), mat=K, segs=40, bevel=0.1)
    p.finish()

    # ドームの肋骨（1 本。原点は肋骨の中心）
    p = Piece('mae_rib')
    arc = [(math.sin(t) * 3.0, math.cos(t) * 2.8) for t in [i / 8 * PI * 0.55 for i in range(9)]]
    inner = [(x * 0.82, y * 0.82) for x, y in reversed(arc)]
    prof = [(y - 1.6, x - 1.4) for x, y in arc + inner]
    p.prism([(a, b) for a, b in prof], 0.6, axis='x', mat=Gd, pos=(0, 0, -0.6), bevel=0.05)
    p.finish()

    # 指揮棒
    p = Piece('mae_baton')
    p.cyl(0.12, 0.3, 9.0, (0, 4.5, 0), mat=Gd, segs=10, bevel=0.03)
    p.cyl(0.5, 0.5, 1.4, (0, 0.6, 0), mat=K, segs=12, bevel=0.08)
    p.torus(0.5, 0.12, (0, 1.4, 0), mat=Gd, segs=16, rsegs=6)
    p.finish()

    # 下面のビーム砲台（共通）
    p = Piece('mae_turret')
    p.box((2.2, 1.4, 2.2), (0, 0.1, 0), mat=K, bevel=0.15)
    p.cyl(0.9, 1.1, 0.4, (0, -0.7, 0), mat=Gd, segs=16)
    p.cyl(0.45, 0.65, 1.5, (0, -1.4, 0), mat=F, segs=14)
    p.cyl(0.32, 0.32, 0.05, (0, -2.16, 0), mat=Pk, segs=14, bevel=0)
    p.finish()

    # エンジン（共通）。前が +z
    p = Piece('mae_engine')
    p.cyl(1.6, 1.8, 6.6, (0, 0, 0), (PI / 2, 0, 0), P, segs=24, bevel=0.1)
    p.cyl(1.95, 1.95, 0.9, (0, 0, 3.1), (PI / 2, 0, 0), Gd, segs=24, bevel=0.08)
    p.cyl(1.4, 1.4, 0.2, (0, 0, 3.6), (PI / 2, 0, 0), K, segs=24, bevel=0)
    p.cyl(1.7, 1.3, 1.2, (0, 0, -3.6), (PI / 2, 0, 0), F, segs=24, bevel=0.06)
    p.cyl(1.15, 1.15, 0.05, (0, 0, -4.22), (PI / 2, 0, 0), B, segs=24, bevel=0)
    p.box((0.6, 1.6, 4.2), (0, 1.6, 0), mat=K, bevel=0.1)
    for z in (-1.5, 0, 1.5):
        p.torus(1.75, 0.08, (0, 0, z), (PI / 2, 0, 0), Gd, segs=24, rsegs=6)
    p.finish()

    # 防壁ポッド（共通）
    p = Piece('mae_pod')
    p.sphere(1.9, (0, 0, 0), P, segs=24, rings=12)
    p.torus(2.0, 0.18, (0, 0, 0), mat=Gd, segs=32, rsegs=6)
    p.torus(2.0, 0.12, (0, 0, 0), (PI / 2, 0, 0), Gd, segs=32, rsegs=6)
    for k in range(4):
        a = k / 4 * 2 * PI + PI / 4
        p.cyl(0.0, 0.35, 1.6, (math.sin(a) * 2.2, 0, math.cos(a) * 2.2), (PI / 2, a, 0), Gd, segs=8, bevel=0)
    p.sphere(0.7, (0, 1.6, 0), Pk, segs=12, rings=6)
    p.sphere(0.5, (0, -1.7, 0), K, segs=12, rings=6)
    p.finish()
    build_drone()


def build_drone():
    m = mats()
    p = Piece('drone')
    p.cyl(1.4, 0.7, 0.7, (0, 0, 0), mat=m['black'], segs=20, bevel=0.08)
    p.cyl(0.9, 1.3, 0.35, (0, 0.5, 0), mat=m['plum'], segs=20, bevel=0.06)
    p.torus(1.45, 0.1, (0, 0.05, 0), mat=m['gold'], segs=24, rsegs=6)
    p.box((0.7, 0.45, 0.6), (0, -0.15, 1.0), mat=m['black'], bevel=0.08)
    p.cyl(0.25, 0.25, 0.1, (0, -0.15, 1.32), (PI / 2, 0, 0), m['pink'], segs=12, bevel=0)
    for s in (-1, 1):
        p.box((0.9, 0.12, 0.4), (s * 1.6, 0.0, -0.2), (0, 0, s * 0.2), m['gold'], bevel=0.03)
    p.finish()


def layout():
    up = xform((0, 14, 0))
    disc = up
    dome = disc @ xform((0, 2.5, 0))
    ribs = [dome @ xform((0, 0, 0), (0, i / 6 * 2 * PI, 0)) @ xform((0, 2.2, 3.2), (-0.55, 0, 0)) for i in range(6)]
    turrets = [disc @ xform((math.sin(a) * 6.5, -2.4, math.cos(a) * 6.5)) for a in [i / 4 * 2 * PI + PI / 4 for i in range(4)]]
    pods = [up @ xform((math.sin(a) * 20, 0, math.cos(a) * 20)) for a in [i / 3 * 2 * PI for i in range(3)]]
    return [
        ('mae_disc', [disc]), ('mae_core', [dome]), ('mae_rib', ribs), ('mae_baton', [dome @ xform((0, 4.4, 0))]),
        ('mae_turret', turrets), ('mae_engine', [disc @ xform((9.5, -1.2, 0)), disc @ xform((-9.5, -1.2, 0))]),
        ('mae_pod', pods), ('drone', [up @ xform((0, -8, 14))]),
    ]


PREVIEW = dict(cam_pos=(-30, 26, 40), target=(0, 12, 0), world_color=(0.25, 0.25, 0.4), sun_dir=(0.3, -0.7, -0.5))
