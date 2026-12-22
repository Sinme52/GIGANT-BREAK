"""ボルグ（四脚の移動要塞）。三面図 /mnt/project-files/concept-art/bosses/borg-*-draft.png に合わせてある。
錆びた赤と灰色の装甲、黄色と黒の警告縞。脚は胴の真下へ柱のように伸び、足はピラミッド形。
腹の下に檻に入った炉心、前に連装主砲、その後ろの左右にミサイル箱、中心線に煙突 3 本、後ろに後部砲塔。
部品の原点は src/bosses/borg.js の関節（Group）に合わせてある。座標はゲームと同じ（x 左, y 上, z 前）。"""
import math
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 2.5
EDGE_R = 0.12
NOISE = 1.4
WEAR = 1.0

BODY_Y = 13.0
HIP = (4.4, -4.1, 8.8)     # 胴から股関節（x, z は左右・前後の符号を掛ける）
KNEE = (0.0, -3.2, 0.0)    # 股関節から膝（膝から地面まで 5.7）
TURRET = (0.0, 2.3, 8.8)
BARREL = (0.0, 0.3, 2.1)
POD = (3.9, 2.5, 4.0)
GUN = (0.0, 2.0, -9.8)     # 後部砲塔（ゲームでは後ろ向きに回して置く）
CORE = (0.0, -3.6, 0.0)


def _clip(poly, x0, x1, y0, y1):
    """多角形を長方形で切り抜く（Sutherland–Hodgman）。"""
    def cut(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            ia, ib = inside(a), inside(b)
            if ib:
                if not ia:
                    out.append(inter(a, b))
                out.append(b)
            elif ia:
                out.append(inter(a, b))
        return out

    def ix(v):
        return lambda a, b: (v, a[1] + (b[1] - a[1]) * (v - a[0]) / (b[0] - a[0]))

    def iy(v):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]), v)
    pts = poly
    for inside, inter in ((lambda p: p[0] >= x0, ix(x0)), (lambda p: p[0] <= x1, ix(x1)),
                          (lambda p: p[1] >= y0, iy(y0)), (lambda p: p[1] <= y1, iy(y1))):
        pts = cut(pts, inside, inter)
        if not pts:
            return []
    return pts


def hazard(p, side, x, zc, yc, w, h, n, yellow, black):
    """側面（x = side * x の面）に黄黒の斜め縞の板を貼る。"""
    p.box((0.12, h + 0.16, w + 0.16), (side * (x + 0.04), yc, zc), mat=black, bevel=0.03, segs=1)
    step = w / n
    for i in range(-2, n + 2):
        z0 = -w / 2 + i * step
        band = [(z0, -h / 2), (z0 + step * 0.5, -h / 2), (z0 + step * 0.5 + h * 0.8, h / 2), (z0 + h * 0.8, h / 2)]
        poly = _clip(band, -w / 2, w / 2, -h / 2, h / 2)
        if len(poly) < 3:
            continue
        prof = [(zc + a, yc + b) for a, b in poly]
        if side < 0:
            prof = list(reversed(prof))
        p.prism(prof, 0.05, axis='x', pos=(side * (x + 0.12), 0, 0), mat=yellow, bevel=0.0)


def build():
    rust = material('bg_rust', 0x7e4234, metal=0.35, rough=0.7)
    steel = material('bg_steel', 0x85827a, metal=0.55, rough=0.55)
    grey = material('bg_grey', 0x5e5c56, metal=0.55, rough=0.6)
    dark = material('bg_dark', 0x34332f, metal=0.65, rough=0.55)
    frame = material('bg_frame', 0x55534c, metal=0.85, rough=0.4)
    black = material('bg_black', 0x1c1c1a, metal=0.6, rough=0.6)
    yellow = material('bg_yellow', 0xc89a2a, metal=0.2, rough=0.6)
    lamp = material('bg_lamp', 0xffa040, metal=0, rough=0.3, emit=0xff9030, strength=5)
    core = material('bg_core', 0xff6a20, metal=0, rough=0.3, emit=0xff5a10, strength=8)

    # ================= 胴体 =================
    p = Piece('borg_hull')
    # 中心の長い箱（前後の端を面取り）
    prof = [(-12.2, -2.6), (12.2, -2.6), (13.0, -1.5), (13.0, 0.5), (12.2, 1.2), (-12.2, 1.2), (-13.0, 0.5), (-13.0, -1.5)]
    p.prism(prof, 9.2, axis='x', mat=grey, bevel=0.2)
    # 甲板
    p.box((8.4, 0.3, 23.5), (0, 1.32, 0), mat=steel, bevel=0.06, panel=0.06)
    for z in (-11.4, -6.2, 6.2, 11.4):
        p.box((8.0, 0.12, 0.2), (0, 1.5, z), mat=dark, bevel=0.02, segs=1)
    # 腹の下の機械（暗い骨組みと配管）
    p.box((7.0, 0.9, 21.0), (0, -3.0, 0), mat=dark, bevel=0.1)
    for s in (-1, 1):
        p.tube([(s * 3.0, -3.3, 10), (s * 3.2, -3.5, 4), (s * 3.2, -3.5, -4), (s * 3.0, -3.3, -10)], 0.22, frame, segs=8)
        p.tube([(s * 2.2, -3.4, 9), (s * 2.4, -3.6, 3), (s * 2.4, -3.6, -3), (s * 2.2, -3.4, -9)], 0.16, black, segs=8)
    # 前の顔: 中央の赤い装甲板と小さな灯り
    p.box((4.9, 3.6, 0.9), (0, -0.8, 13.2), mat=rust, bevel=0.15, panel=0.07)
    p.box((4.4, 0.5, 0.6), (0, 1.2, 13.0), (0.4, 0, 0), steel, bevel=0.08)
    for x in (-1.6, -0.55, 0.55, 1.6):
        p.box((0.5, 0.14, 0.1), (x, -2.4, 13.68), mat=lamp, bevel=0.0)
    p.bolts([(x, y, 13.66) for x in (-2.1, 2.1) for y in (-2.4, 0.7)], (0, 0, 1), 0.12, frame)
    p.box((4.6, 3.2, 0.8), (0, -0.9, -13.15), mat=rust, bevel=0.15, panel=0.07)
    p.vents((0, -0.6, -13.6), (3.0, 1.6), 8, axis='x', normal=(0, 0, -1), mat=black, frame=dark)

    # 両脇の装甲（前から順に）。中央の赤い塊が一番大きい
    blocks = [(12.4, 6.4, grey, True), (6.2, 3.0, steel, False), (2.0, -4.6, rust, True), (-4.8, -7.6, steel, False), (-7.8, -12.4, grey, True)]
    for s in (-1, 1):
        for z1, z0, m, stripe in blocks:
            zc, L = (z1 + z0) / 2, z1 - z0
            big = m is rust
            wx = 2.5 if big else 2.1
            yb, yt = (-2.7, 1.5) if big else (-2.6, 0.7)
            p.box((wx, yt - yb, L - 0.15), (s * (4.6 + wx / 2), (yb + yt) / 2, zc), mat=m, bevel=0.18, panel=0.07, taper=None)
            # 上の面取り（斜めの板）
            p.box((wx * 0.7, 0.5, L - 0.4), (s * (4.6 + wx * 0.4), yt + 0.15, zc), (0, 0, -s * 0.35), m, bevel=0.1)
            p.bolts([(s * (4.6 + wx + 0.02), y, z) for y in (yb + 0.4, yt - 0.4) for z in (z0 + 0.5, z1 - 0.5)], (s, 0, 0), 0.13, frame)
            if stripe:
                hazard(p, s, 4.6 + wx, zc, -0.6 if big else -0.9, min(L - 1.2, 5.0), 1.3 if big else 1.0, 6, yellow, black)
            if big:
                p.vents((s * (4.6 + wx + 0.05), 0.9, zc), (3.6, 0.5), 10, axis='x', normal=(s, 0, 0), mat=black, frame=dark)
            else:
                p.box((0.15, 1.6, L - 1.0), (s * (4.6 + wx + 0.05), -1.0, zc), mat=dark, bevel=0.04, panel=0.05)
        # 脚の付け根の覆い
        for zz in (-8.8, 8.8):
            p.box((3.8, 1.6, 4.4), (s * 4.5, -3.2, zz), mat=dark, bevel=0.15)
            p.box((4.2, 0.4, 4.8), (s * 4.5, -2.5, zz), mat=frame, bevel=0.08)
        # 手すりと配管
        p.tube([(s * 4.1, 1.5, 12.0), (s * 4.1, 2.1, 11.5), (s * 4.1, 2.1, 6.4), (s * 4.1, 1.5, 6.0)], 0.07, frame, segs=6)
        p.tube([(s * 4.1, 1.5, -6.0), (s * 4.1, 2.1, -6.4), (s * 4.1, 2.1, -11.5), (s * 4.1, 1.5, -12.0)], 0.07, frame, segs=6)

    # 煙突 3 本（中心線に前後一列）
    for z in (0.86, -1.24, -3.3):
        p.box((1.8, 2.4, 1.8), (0, 2.5, z), mat=steel, bevel=0.1, panel=0.05, taper=(0.9, 0.9))
        p.box((1.9, 0.3, 1.9), (0, 1.5, z), mat=dark, bevel=0.06)
        p.cyl(0.62, 0.66, 1.5, (0, 4.3, z), mat=grey, segs=20, bevel=0.05)
        p.cyl(0.75, 0.75, 0.3, (0, 5.0, z), mat=dark, segs=20, bevel=0.05)
        p.cyl(0.5, 0.5, 0.32, (0, 5.05, z), mat=black, segs=20, bevel=0.0)
        for y in (3.2, 3.9):
            p.cyl(0.7, 0.7, 0.1, (0, y, z), mat=dark, segs=20, bevel=0.0)
    p.tube([(0.8, 1.6, 2.0), (0.9, 2.4, 0.86), (0.9, 2.4, -3.3), (0.8, 1.6, -4.4)], 0.12, frame, segs=6)
    p.tube([(-0.8, 1.6, 2.0), (-0.9, 2.4, 0.86), (-0.9, 2.4, -3.3), (-0.8, 1.6, -4.4)], 0.12, frame, segs=6)
    # 甲板の小物
    for x, z in ((2.6, -6.5), (-2.6, -6.5), (2.8, 1.0), (-2.8, 1.0)):
        p.box((1.4, 0.7, 1.6), (x, 1.75, z), mat=steel, bevel=0.08)
    p.cyl(1.9, 2.1, 0.5, (0, 1.6, 8.8), mat=dark, segs=24)
    p.cyl(1.3, 1.4, 0.4, (0, 1.6, -9.8), mat=dark, segs=20)
    p.finish()

    # ================= 脚 =================
    # 股関節（左右で光る円盤の向きが違う）
    for name, s in (('borg_upper_L', 1), ('borg_upper_R', -1)):
        p = Piece(name)
        # 股の大きな関節（外側に光る輪）
        p.cyl(1.3, 1.3, 1.0, (s * 1.6, 0, 0), (0, 0, PI / 2), dark, segs=24, bevel=0.08)
        p.torus(0.95, 0.13, (s * 2.12, 0, 0), (0, 0, PI / 2), lamp, segs=28, rsegs=6)
        p.cyl(0.8, 0.8, 0.2, (s * 2.1, 0, 0), (0, 0, PI / 2), black, segs=24, bevel=0.0)
        p.cyl(0.5, 0.5, 0.3, (s * 2.2, 0, 0), (0, 0, PI / 2), frame, segs=16, bevel=0.03)
        p.cyl(0.18, 0.18, 0.34, (s * 2.25, 0, 0), (0, 0, PI / 2), lamp, segs=10, bevel=0.0)
        p.torus(1.2, 0.12, (s * 2.1, 0, 0), (0, 0, PI / 2), frame, segs=24, rsegs=6)
        p.cyl(0.9, 0.9, 3.0, (0, 0, 0), (0, 0, PI / 2), frame, segs=18)
        # 腿の装甲（赤と灰の板を重ねた塊）
        p.box((4.4, 3.0, 4.2), (0, -1.8, 0), mat=rust, bevel=0.16, panel=0.07)
        p.box((4.0, 1.3, 4.5), (0, -2.6, 0), mat=steel, bevel=0.12, panel=0.06)
        p.box((0.4, 2.6, 3.0), (s * 2.3, -1.7, 0.2), mat=rust, bevel=0.1, panel=0.05)
        p.box((0.9, 2.2, 0.4), (0, -1.6, 2.15), mat=steel, bevel=0.06)
        p.box((0.35, 1.6, 0.1), (0, -1.6, 2.38), mat=lamp, bevel=0.0)
        p.bolts([(x, y, 2.12) for x in (-1.8, 1.8) for y in (-0.6, -3.0)], (0, 0, 1), 0.12, frame)
        p.finish()

    # 膝から下（左右共通）。膝のかたまり、ピストンの柱、ピラミッドの足
    p = Piece('borg_lower')
    p.box((4.2, 1.5, 4.0), (0, -0.1, 0), mat=steel, bevel=0.14, panel=0.06)
    for x in (-1.3, 0.0, 1.3):
        p.cyl(0.38, 0.38, 0.5, (x, -0.1, 2.05), (PI / 2, 0, 0), frame, segs=12)
    p.box((2.8, 1.6, 2.8), (0, -1.4, 0), mat=dark, bevel=0.12)
    for x, z in ((-1.4, 1.2), (1.4, 1.2), (-1.4, -1.2), (1.4, -1.2), (0.0, 1.5), (0.0, -1.5), (-1.6, 0.0), (1.6, 0.0)):
        p.cyl(0.22, 0.22, 1.8, (x, -1.4, z), mat=frame, segs=10, bevel=0.0)
        p.cyl(0.32, 0.32, 0.5, (x, -0.95, z), mat=black, segs=10, bevel=0.03)
    for s in (-1, 1):
        p.cyl(0.6, 0.6, 0.35, (s * 1.65, -1.6, 0.0), (0, 0, PI / 2), frame, segs=16)
    # 足（ピラミッド形の台）
    p.box((6.4, 3.3, 7.4), (0, -3.75, 0), mat=rust, bevel=0.15, taper=(0.62, 0.6))
    p.box((6.6, 0.6, 7.6), (0, -5.4, 0), mat=grey, bevel=0.12, panel=0.07)
    p.box((4.2, 0.5, 4.6), (0, -2.05, 0), mat=steel, bevel=0.1)
    for s in (-1, 1):
        p.box((0.2, 2.6, 4.2), (s * 2.6, -3.7, 0), (0, 0, s * 0.3), steel, bevel=0.05, panel=0.04)
        p.box((4.2, 2.6, 0.2), (0, -3.7, s * 3.05), (-s * 0.3, 0, 0), grey, bevel=0.05, panel=0.04)
    p.finish()

    # ================= 主砲（前の連装砲） =================
    p = Piece('borg_turret')
    p.cyl(1.8, 1.9, 0.5, (0, -0.65, 0), mat=frame, segs=24)
    p.box((3.6, 1.6, 4.3), (0, 0.2, 0), mat=rust, bevel=0.18, panel=0.07, taper=(0.9, 0.92))
    p.box((3.2, 0.3, 3.6), (0, 1.1, -0.2), mat=steel, bevel=0.06)
    p.box((1.2, 0.6, 1.2), (0.9, 1.4, -0.9), mat=steel, bevel=0.08)
    p.box((0.6, 0.35, 0.6), (-1.1, 1.3, -1.2), mat=dark, bevel=0.05)
    for s in (-1, 1):
        p.box((0.2, 1.1, 3.6), (s * 1.75, 0.15, 0), mat=steel, bevel=0.04, panel=0.04)
        p.box((0.25, 0.14, 0.12), (s * 1.0, 0.75, 2.17), mat=lamp, bevel=0.0)
    p.bolts([(x, 0.95, 2.1) for x in (-1.4, -0.7, 0.7, 1.4)], (0, 0, 1), 0.1, frame)
    p.finish()

    p = Piece('borg_barrel')
    p.box((2.4, 1.3, 0.9), (0, 0, 0.2), mat=dark, bevel=0.12)
    for x in (-0.5, 0.5):
        p.cyl(0.36, 0.4, 1.6, (x, 0, 1.4), (PI / 2, 0, 0), grey, segs=16)
        p.cyl(0.26, 0.28, 2.6, (x, 0, 3.4), (PI / 2, 0, 0), steel, segs=16)
        p.cyl(0.36, 0.36, 0.6, (x, 0, 4.7), (PI / 2, 0, 0), dark, segs=16, bevel=0.05)
        p.cyl(0.17, 0.17, 0.62, (x, 0, 4.72), (PI / 2, 0, 0), black, segs=12, bevel=0.0)
    p.finish()

    # ================= ミサイル箱（主砲の後ろの左右、発射口は前） =================
    p = Piece('borg_pod')
    p.cyl(0.4, 0.5, 1.2, (0, -1.3, 0), mat=frame, segs=12)
    p.box((2.1, 0.4, 2.2), (0, -0.85, 0), mat=dark, bevel=0.08)
    p.box((2.0, 1.8, 2.1), (0, 0.2, 0), mat=steel, bevel=0.14, panel=0.06)
    p.box((2.1, 0.25, 2.2), (0, 1.15, 0), mat=rust, bevel=0.06)
    for i in range(3):
        for j in range(2):
            x, y = -0.6 + i * 0.6, -0.15 + j * 0.62
            p.cyl(0.24, 0.24, 0.2, (x, y, 1.05), (PI / 2, 0, 0), dark, segs=14, bevel=0.03)
            p.cyl(0.16, 0.16, 0.22, (x, y, 1.07), (PI / 2, 0, 0), black, segs=12, bevel=0.0)
            p.cyl(0.08, 0.08, 0.05, (x, y, 1.0), (PI / 2, 0, 0), lamp, segs=8, bevel=0.0)
    p.bolts([(x, y, 1.08) for x in (-0.92, 0.92) for y in (-0.6, 1.0)], (0, 0, 1), 0.07, frame)
    p.finish()

    # ================= 後部砲塔（1 門。+z が砲口の向き） =================
    p = Piece('borg_gun_base')
    p.cyl(1.2, 1.3, 0.4, (0, -0.5, 0), mat=frame, segs=20)
    p.box((2.4, 1.1, 2.8), (0, 0.15, 0), mat=steel, bevel=0.14, panel=0.05, taper=(0.85, 0.85))
    p.box((1.2, 0.5, 1.0), (0.5, 0.9, -0.6), mat=grey, bevel=0.08)
    p.box((0.9, 0.8, 0.8), (0, 0.15, 1.4), mat=dark, bevel=0.08)
    p.box((0.22, 0.12, 0.1), (-0.8, 0.5, 1.42), mat=lamp, bevel=0.0)
    p.finish()

    p = Piece('borg_gun_barrels')
    p.cyl(0.22, 0.24, 3.3, (0, 0, 1.6), (PI / 2, 0, 0), steel, segs=14)
    p.cyl(0.3, 0.3, 0.45, (0, 0, 3.3), (PI / 2, 0, 0), dark, segs=14, bevel=0.04)
    p.cyl(0.13, 0.13, 0.47, (0, 0, 3.32), (PI / 2, 0, 0), black, segs=10, bevel=0.0)
    p.finish()

    # ================= 腹の下の炉心（檻に入った光る球） =================
    p = Piece('borg_core')
    p.sphere(2.1, (0, -0.6, 0), core, segs=24, rings=12)
    p.cyl(3.3, 3.3, 0.5, (0, 0.35, 0), mat=dark, segs=32, bevel=0.08)
    p.cyl(3.0, 3.0, 0.4, (0, 0.0, 0), mat=frame, segs=32, bevel=0.05)
    R = 3.05
    # 横の輪（下へ行くほど小さく）
    for k, a in enumerate((0.25, 0.6, 0.95, 1.25)):
        y = -R * math.sin(a)
        r = R * math.cos(a)
        p.torus(r, 0.13 if k != 1 else 0.2, (0, y, 0), mat=frame if k != 1 else dark, segs=36, rsegs=6)
    # 縦の骨（半円の弧を 10 本）
    for i in range(10):
        ang = i * PI / 5
        pts = []
        for j in range(9):
            a = j / 8 * (PI / 2 - 0.12)
            pts.append((math.sin(ang) * R * math.cos(a), -R * math.sin(a), math.cos(ang) * R * math.cos(a)))
        p.tube(pts, 0.11 if i % 2 else 0.16, frame if i % 2 else dark, segs=6)
    # 前後の帯と、下の突起
    p.box((6.2, 0.5, 0.5), (0, -1.2, 0), mat=dark, bevel=0.08)
    p.box((0.5, 0.5, 6.2), (0, -1.2, 0), mat=dark, bevel=0.08)
    p.cyl(0.05, 0.4, 1.1, (0, -3.4, 0), mat=frame, segs=12)
    p.cyl(0.55, 0.55, 0.3, (0, -2.95, 0), mat=dark, segs=16)
    p.finish()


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
