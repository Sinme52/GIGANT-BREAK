"""ヴェスパー（剣士型の人型）。三面図 concept-art/bosses/vesper-* に合わせた形。
白い装甲に紫、黒い骨格とシアンの光。背中に推進翼2枚、二つに割れたぼろぼろのマント、右手に光の剣（盾はなし）。
部品の原点は src/bosses/vesper.js の関節に合わせてある（下の定数を両方で揃える）。"""
import math
import random
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 2.0
EDGE_R = 0.07
NOISE = 2.5
WEAR = 0.55

# 関節（vesper.js と同じ値）
HIPS_Y = 10.2
HIP = (1.25, -0.5, 0)
KNEE = (0, -4.4, 0)
TORSO = (0, 0.9, 0)
CHEST = (0, 1.8, 0)
SHOULDER = (2.9, 2.2, 0)
ELBOW = (0, -3.2, 0)
HAND = (0, -2.8, 0)
GRIP = (0, -0.5, 0)
BLADE = (0, 0, 1.4)
BLADE_LEN = 10.6
HEAD = (0, 3.4, 0.1)
CAPE = (0, 2.6, -1.5)
WING = (1.7, 2.0, -1.4)
WING_ROT = (-0.2, 0, -0.32)
PLATE = (2.2, 1.6, 1.05)


def build():
    white = material('vs_white', 0xe4e0dc, metal=0.35, rough=0.38, coat=0.3)
    purple = material('vs_purple', 0x4e3f66, metal=0.45, rough=0.42, coat=0.15)
    dark = material('vs_dark', 0x1d1d23, metal=0.7, rough=0.45)
    frame = material('vs_frame', 0x4a4c55, metal=0.85, rough=0.35)
    steel = material('vs_steel', 0x2e3038, metal=0.9, rough=0.25)
    cloth = material('vs_cloth', 0x64507f, metal=0.0, rough=0.9)
    glow = material('vs_glow', 0x80f4ff, metal=0, rough=0.2, emit=0x60e8ff, strength=5)
    blade = material('vs_blade', 0xa0f8ff, metal=0, rough=0.15, emit=0x50d8ff, strength=4)
    rnd = random.Random(7)

    # ---- 腰（垂れ下がる尖った草摺） ----
    p = Piece('ves_pelvis')
    p.box((2.6, 1.4, 1.9), (0, 0, 0), mat=dark, bevel=0.1)
    p.box((3.3, 0.5, 2.3), (0, 0.55, 0), mat=purple, bevel=0.1, taper=(1.05, 1.05))
    p.box((1.0, 0.7, 0.5), (0, 0.5, 1.1), mat=frame, bevel=0.08)
    # 正面の長い白い板（先が尖る）
    p.prism([(-0.85, 0.6), (0.85, 0.6), (0.65, -2.0), (0.0, -3.6), (-0.65, -2.0)], 0.3, axis='z', pos=(0, 0, 1.3), rot=(-0.2, 0, 0), mat=white, bevel=0.05)
    p.prism([(-0.25, 0.2), (0.25, 0.2), (0.15, -1.8), (0, -2.3), (-0.15, -1.8)], 0.36, axis='z', pos=(0, 0, 1.32), rot=(-0.2, 0, 0), mat=purple, bevel=0.03)
    # 周りの草摺（白と紫を交互に、外へ少し開く）
    for k, (ang, ln, w, m) in enumerate([(30, 4.3, 0.75, purple), (52, 4.6, 0.8, white), (75, 4.0, 0.7, purple), (98, 4.4, 0.8, white),
                                          (122, 4.0, 0.75, purple), (148, 3.6, 0.75, white), (170, 3.2, 0.7, purple)]):
        for s in (-1, 1):
            a = math.radians(ang)
            x, z = s * 1.45 * math.sin(a), 1.15 * math.cos(a)
            yaw = math.atan2(x, z)
            prof = [(-w, 0.5), (w, 0.5), (w * 0.7, -ln * 0.6), (s * w * 0.2, -ln), (-w * 0.7, -ln * 0.6)]
            p.prism(prof, 0.22, axis='z', pos=(x, 0.1, z), rot=(-0.22, yaw, 0), mat=m, bevel=0.04)
    p.finish()

    # ---- 太もも ----
    p = Piece('ves_thigh')
    p.sphere(0.75, (0, 0, 0), dark, segs=14, rings=8)
    p.cyl(0.45, 0.45, 4.0, (0, -2.2, 0), mat=frame, segs=10)
    p.loft([(-0.5, 0.75, 0.85, 0, 0.05), (-1.6, 0.85, 0.95, 0, 0.1), (-3.2, 0.72, 0.8, 0, 0.05), (-4.0, 0.55, 0.62)], mat=white, segs=16, power=2.6)
    p.prism([(-0.45, -0.6), (0.45, -0.6), (0.38, -3.0), (0, -3.6), (-0.38, -3.0)], 0.2, axis='z', pos=(0, 0, 0.98), rot=(0.06, 0, 0), mat=purple, bevel=0.04)
    for s in (-1, 1):
        p.prism([(0.5, -0.8), (-0.6, -0.8), (-0.5, -3.2), (0.3, -3.6)], 0.16, axis='x', pos=(s * 0.86, 0, 0), mat=purple, bevel=0.03)
        p.prism([(0.6, -1.6), (-0.5, -1.4), (-0.3, -4.2), (0.1, -4.6)], 0.14, axis='x', pos=(s * 0.98, 0, 0), rot=(0, 0, s * 0.05), mat=white, bevel=0.03)
    p.finish()

    # ---- すね（尖った膝、ふくらはぎの推進器、尖った足） ----
    p = Piece('ves_shin')
    p.sphere(0.55, (0, 0, 0), dark, segs=12, rings=6)
    p.cyl(0.4, 0.4, 4.4, (0, -2.4, -0.1), mat=frame, segs=10)
    p.loft([(-0.3, 0.62, 0.7, 0, 0.1), (-1.4, 0.7, 0.95, 0, -0.15), (-2.8, 0.6, 0.85, 0, -0.2), (-4.0, 0.45, 0.55, 0, 0)], mat=white, segs=16, power=2.6)
    # 膝当て（上へ尖る）
    p.prism([(-0.6, -0.8), (0.6, -0.8), (0.55, 0.3), (0, 1.3), (-0.55, 0.3)], 0.35, axis='z', pos=(0, 0, 0.75), rot=(0.15, 0, 0), mat=white, bevel=0.05)
    p.prism([(-0.2, -0.5), (0.2, -0.5), (0, 0.8)], 0.38, axis='z', pos=(0, 0, 0.78), rot=(0.15, 0, 0), mat=purple, bevel=0.03)
    # 前の紫の板
    p.prism([(-0.35, -1.2), (0.35, -1.2), (0.3, -3.6), (0, -4.0), (-0.3, -3.6)], 0.18, axis='z', pos=(0, 0, 0.72), rot=(-0.05, 0, 0), mat=purple, bevel=0.03)
    # ふくらはぎの推進器（光の筋）
    for s in (-1, 1):
        p.box((0.32, 2.2, 0.6), (s * 0.62, -2.1, -0.45), mat=dark, bevel=0.06)
        p.box((0.12, 1.8, 0.3), (s * 0.79, -2.1, -0.45), mat=glow, bevel=0.0)
    p.box((0.7, 2.0, 0.4), (0, -2.0, -1.0), mat=purple, bevel=0.06)
    p.box((0.3, 1.6, 0.12), (0, -2.0, -1.2), mat=glow, bevel=0.0)
    p.cyl(0.28, 0.38, 0.5, (0, -3.2, -1.0), mat=steel, segs=10)
    # 足首と、つま先・かかとの尖った足
    p.sphere(0.45, (0, -4.55, 0), dark, segs=10, rings=6)
    p.prism([(-1.0, -0.75), (-0.8, -0.2), (-0.3, 0.35), (0.7, 0.3), (2.3, -0.55), (2.3, -0.75)], 0.9, axis='x', pos=(0, -4.55, 0), mat=white, bevel=0.06)
    p.prism([(0.2, 0.2), (1.0, 0.1), (1.9, -0.45), (0.4, -0.45)], 0.95, axis='x', pos=(0, -4.55, 0), mat=purple, bevel=0.04)
    p.prism([(-0.3, -0.3), (-1.6, -0.75), (-0.5, -0.75)], 0.3, axis='x', pos=(0, -4.55, 0), mat=steel, bevel=0.02)
    p.finish()

    # ---- 胴（腹） ----
    p = Piece('ves_waist')
    p.loft([(-0.6, 0.95, 0.85), (0.4, 0.8, 0.75), (1.4, 1.05, 0.9), (2.0, 1.25, 1.0)], mat=dark, segs=16, power=2.4)
    for k in range(3):
        y = -0.2 + k * 0.55
        p.box((1.2 - k * 0.1, 0.42, 0.3), (0, y, 0.82), mat=purple, bevel=0.05)
    for s in (-1, 1):
        p.prism([(-0.4, 1.4), (0.4, 1.4), (0.3, -0.4), (-0.2, -0.5)], 0.2, axis='x', pos=(s * 1.0, 0, 0), mat=purple, bevel=0.03)
    p.finish()

    # ---- 胸 ----
    p = Piece('ves_chest')
    p.loft([(-0.4, 1.25, 0.95), (0.8, 1.7, 1.1), (2.2, 2.2, 1.25), (3.0, 1.9, 1.15), (3.4, 1.0, 0.8)], mat=dark, segs=20, power=2.6)
    # 胸の中央の黒い枠（光る核の台）
    p.prism([(-0.75, 2.7), (0.75, 2.7), (0.95, 1.6), (0.5, 0.3), (0, -0.4), (-0.5, 0.3), (-0.95, 1.6)], 0.5, axis='z', pos=(0, 0, 1.05), mat=dark, bevel=0.06)
    for s in (-1, 1):
        p.prism([(s * 0.55, 0.9), (s * 1.75, 1.1), (s * 1.55, -0.1), (s * 0.4, -0.6)], 0.3, axis='z', pos=(0, 0, 1.05), rot=(0, s * 0.3, 0), mat=white, bevel=0.05)
    # みぞおちの白い尖り（下へ）
    p.prism([(-0.55, 0.2), (0.55, 0.2), (0, -1.6)], 0.3, axis='z', pos=(0, -0.1, 1.0), rot=(-0.15, 0, 0), mat=white, bevel=0.04)
    # 首まわりの紫の襟と、光の筋
    p.box((2.4, 0.5, 1.6), (0, 3.2, -0.1), mat=purple, bevel=0.1, taper=(0.75, 0.8))
    p.box((0.16, 1.2, 0.1), (0, 3.0, 0.82), mat=glow, bevel=0.0)
    # 脇の紫の板
    for s in (-1, 1):
        p.prism([(-0.9, 2.4), (0.8, 2.4), (0.6, 0.0), (-0.5, -0.3)], 0.25, axis='x', pos=(s * 2.0, 0, -0.1), rot=(0, 0, s * -0.12), mat=purple, bevel=0.04)
    # 背中: 白い仮面のような板と背骨
    p.prism([(-0.95, 3.0), (0.95, 3.0), (0.9, 1.6), (0.45, 0.6), (0, -0.2), (-0.45, 0.6), (-0.9, 1.6)], 0.4, axis='z', pos=(0, 0, -1.2), mat=white, bevel=0.06)
    for s in (-1, 1):
        p.sphere(0.24, (s * 0.38, 2.2, -1.42), dark, segs=10, rings=6, scale=(1, 1.3, 0.6))
    p.box((0.5, 0.5, 0.2), (0, 1.3, -1.42), mat=dark, bevel=0.04)
    for k in range(4):
        p.box((0.7 - k * 0.08, 0.32, 0.5), (0, -0.2 - k * 0.45, -0.95), mat=frame, bevel=0.05)
    p.finish()

    # ---- 光る核（胸の中央） ----
    p = Piece('ves_core')
    p.sphere(0.6, (0, 1.6, 1.3), glow, segs=16, rings=10, scale=(1, 1, 0.7))
    for k in range(6):
        a = k * PI / 3 + PI / 6
        p.box((0.12, 0.55, 0.12), (0.55 * math.sin(a), 1.6 + 0.55 * math.cos(a), 1.35), rot=(0, 0, -a), mat=glow, bevel=0.0)
    p.torus(0.68, 0.09, (0, 1.6, 1.42), (PI / 2, 0, 0), mat=frame, segs=20, rsegs=6)
    p.finish()

    # ---- 胸板（外側の端が蝶番。ダウン中に前へ開く） ----
    for name, s in (('ves_plate_L', 1), ('ves_plate_R', -1)):
        p = Piece(name)
        prof = [(0.1, 1.35), (-s * 0.0, 1.3), (-s * 1.45, 1.1), (-s * 1.55, 0.15), (-s * 1.05, -1.05), (-s * 0.2, -1.45), (s * 0.2, 0.0)]
        prof = [(x if s > 0 else x, y) for (x, y) in prof]
        p.prism(prof, 0.4, axis='z', pos=(0, 0, 0), rot=(0, s * 0.32, 0), mat=white, bevel=0.07)
        p.prism([(-s * 0.3, 1.0), (-s * 1.2, 0.85), (-s * 1.25, 0.6), (-s * 0.35, 0.72)], 0.46, axis='z', pos=(0, 0, 0), rot=(0, s * 0.32, 0), mat=purple, bevel=0.02)
        p.finish()

    # ---- 頭（細い兜、V字の目、王冠のような角） ----
    p = Piece('ves_head')
    p.cyl(0.35, 0.45, 0.8, (0, 0.1, -0.1), mat=frame, segs=10)
    p.loft([(0.3, 0.48, 0.55, 0, -0.05), (0.9, 0.62, 0.7, 0, 0.0), (1.6, 0.55, 0.68, 0, -0.05), (2.2, 0.25, 0.4, 0, -0.1), (2.5, 0.05, 0.1, 0, -0.1)], mat=dark, segs=14, power=2.2)
    # 顔の白い面（あごへ尖る）と額の白い板
    p.prism([(-0.5, 1.5), (0.5, 1.5), (0.4, 0.8), (0, 0.15), (-0.4, 0.8)], 0.25, axis='z', pos=(0, 0, 0.62), rot=(-0.1, 0, 0), mat=white, bevel=0.04)
    p.prism([(-0.5, 1.6), (0.5, 1.6), (0.2, 2.5), (0, 2.9), (-0.2, 2.5)], 0.3, axis='z', pos=(0, 0, 0.45), rot=(-0.25, 0, 0), mat=white, bevel=0.04)
    for s in (-1, 1):
        p.box((0.5, 0.09, 0.08), (s * 0.24, 1.2 + 0.08, 0.74), rot=(0, 0, s * 0.35), mat=glow, bevel=0.0)
        p.prism([(0.4, 0.3), (-0.5, 0.3), (-0.4, 1.6), (0.2, 1.4)], 0.18, axis='x', pos=(s * 0.6, 0.3, 0), mat=white, bevel=0.03)
    # 王冠の角（中央が一番高い）
    p.cyl(0.0, 0.13, 1.8, (0, 2.9, -0.15), mat=white, segs=6, bevel=0.0)
    for i, (dx, h, tilt) in enumerate([(0.22, 1.4, 0.15), (0.38, 1.2, 0.3), (0.5, 0.9, 0.45)]):
        for s in (-1, 1):
            p.cyl(0.0, 0.1, h, (s * dx, 2.2 + h * 0.45, -0.2 - i * 0.08), (-0.15, 0, -s * tilt), mat=steel if i else white, segs=6, bevel=0.0)
    p.finish()

    # ---- マント（背中の中央で左右2枚に割れ、裾はぼろぼろ） ----
    p = Piece('ves_cape')
    cols, rows = 6, 8
    for s in (-1, 1):
        verts, faces = [], []
        for r in range(rows + 1):
            for c in range(cols + 1):
                u = c / cols
                x = s * (0.45 + 2.4 * u) * (1 + r * 0.06)
                y = -9.0 * r / rows
                z = -0.15 - 0.5 * math.sin(u * PI * 0.9) * (1 - r / rows * 0.4) - r * 0.06 + 0.9 * u * u
                if r == rows:
                    y += (-1.6 if c % 2 else 0.6) + rnd.uniform(-0.6, 0.6)
                elif r == rows - 1:
                    y += rnd.uniform(-0.4, 0.4)
                verts.append((x, y, z))
        for r in range(rows):
            for c in range(cols):
                i = r * (cols + 1) + c
                faces.append([i, i + 1, i + cols + 2, i + cols + 1])
        n = len(verts)
        verts += [(x, y, z - 0.12) for (x, y, z) in verts]
        faces += [[f[3] + n, f[2] + n, f[1] + n, f[0] + n] for f in faces]
        for c in range(cols):
            for r0 in (0, rows):
                i = r0 * (cols + 1) + c
                faces.append([i, i + 1, i + 1 + n, i + n])
        for r in range(rows):
            for c0 in (0, cols):
                i = r * (cols + 1) + c0
                faces.append([i, i + cols + 1, i + cols + 1 + n, i + n])
        p.poly(verts, faces, mat=cloth)
        # 裾の破れた細い切れ端
        for k in range(3):
            u = 0.2 + 0.3 * k
            x = s * (0.25 + 2.5 * u) * 1.4
            ln = rnd.uniform(1.2, 2.2)
            p.prism([(-0.22, 0), (0.22, 0), (0.05, -ln), (-0.05, -ln * 0.8)], 0.08, axis='z', pos=(x, -9.2, -0.5 + 0.9 * u * u), mat=cloth, bevel=0.0)
        p.box((0.6, 0.6, 0.5), (s * 1.5, 0.05, 0.0), mat=frame, bevel=0.08)
    p.finish(sharp_deg=60)

    # ---- 背中の推進翼（左右共通、上へ伸びる。下端が噴射口） ----
    p = Piece('ves_thruster')
    p.loft([(-2.6, 0.25, 0.5, 0, 0.0), (-1.0, 0.6, 1.25, 0, -0.05), (1.4, 0.6, 1.15, 0, -0.3), (3.6, 0.35, 0.6, 0, -0.55), (5.0, 0.04, 0.08, 0, -0.75)], mat=purple, segs=4, power=1.0)
    p.loft([(-1.0, 0.62, 0.2, 0, 0.95), (1.4, 0.62, 0.2, 0, 0.6), (3.4, 0.35, 0.12, 0, 0.05)], mat=white, segs=8, power=3.0)
    for zz, rx in ((0.8, -0.1), (-1.3, 0.12)):
        p.box((0.24, 3.4, 0.16), (0, 0.7, zz), rot=(rx, 0, 0), mat=glow, bevel=0.0)
    p.cyl(0.35, 0.45, 0.7, (0, -2.5, 0), mat=steel, segs=10)
    p.cyl(0.24, 0.24, 0.2, (0, -2.88, 0), mat=glow, segs=10, bevel=0.0)
    p.finish()

    # ---- 上腕（大きな丸い肩当て、側面に黒い丸い排気口） ----
    for name, s in (('ves_upperarm_L', 1), ('ves_upperarm_R', -1)):
        p = Piece(name)
        p.loft([(-0.7, 1.2, 1.3, s * 0.45, 0), (0.3, 1.3, 1.4, s * 0.4, 0), (0.9, 1.05, 1.15, s * 0.3, 0), (1.2, 0.45, 0.6, s * 0.15, 0)], mat=white, segs=20, power=2.6)
        p.prism([(-0.9, 0.4), (0.9, 0.4), (0.6, 1.3), (0, 1.75), (-0.6, 1.3)], 0.3, axis='x', pos=(s * 0.2, 0.3, 0), rot=(0, 0, s * 0.35), mat=white, bevel=0.05)
        p.box((2.4, 0.35, 2.6), (s * 0.45, -0.75, 0), rot=(0, 0, s * -0.2), mat=white, bevel=0.1, taper=(1.0, 0.95))
        p.box((2.2, 0.3, 2.4), (s * 0.55, -1.15, 0), rot=(0, 0, s * -0.25), mat=purple, bevel=0.08)
        p.cyl(0.6, 0.6, 0.3, (s * 1.62, 0.2, 0), (0, 0, PI / 2), mat=dark, segs=18)
        p.torus(0.62, 0.08, (s * 1.66, 0.2, 0), (0, 0, PI / 2), mat=frame, segs=18, rsegs=6)
        p.cyl(0.25, 0.25, 0.32, (s * 1.7, 0.2, 0), (0, 0, PI / 2), mat=steel, segs=10)
        p.cyl(0.42, 0.42, 2.6, (0, -1.9, 0), mat=frame, segs=10)
        p.loft([(-1.4, 0.55, 0.6), (-2.4, 0.5, 0.55), (-3.0, 0.4, 0.45)], mat=white, segs=12, power=2.4)
        p.sphere(0.48, (0, -3.2, 0), dark, segs=12, rings=6)
        p.finish()

    # ---- 前腕（左右共通） ----
    p = Piece('ves_forearm')
    p.cyl(0.36, 0.36, 2.6, (0, -1.3, 0), mat=frame, segs=10)
    p.loft([(-0.2, 0.55, 0.62, 0, -0.05), (-1.2, 0.6, 0.66), (-2.3, 0.45, 0.5)], mat=white, segs=14, power=2.6)
    p.prism([(-0.2, 0.2), (0.2, 0.2), (0.1, -1.8), (0, -2.1), (-0.1, -1.8)], 0.15, axis='z', pos=(0, -0.2, 0.66), mat=purple, bevel=0.02)
    p.cyl(0.0, 0.22, 1.1, (0, 0.05, -0.75), (-PI / 2 - 0.5, 0, 0), mat=steel, segs=6, bevel=0.0)
    for s in (-1, 1):
        p.prism([(0.5, -2.2), (-0.5, -2.2), (-0.7, -0.6), (-0.9, 0.6), (0.2, -0.4)], 0.14, axis='x', pos=(s * 0.62, 0, 0), mat=white, bevel=0.03)
    for s in (-1, 1):
        p.box((0.1, 1.2, 0.12), (s * 0.6, -1.3, 0.0), mat=glow, bevel=0.0)
    p.finish()

    # ---- 手（黒い爪の手） ----
    p = Piece('ves_hand')
    p.box((0.75, 0.85, 0.55), (0, -0.45, 0), mat=dark, bevel=0.08)
    for k in range(4):
        x = -0.27 + k * 0.18
        p.box((0.13, 0.5, 0.14), (x, -1.0, 0.18), rot=(0.5, 0, 0), mat=steel, bevel=0.03)
        p.box((0.12, 0.42, 0.13), (x, -1.3, 0.48), rot=(1.3, 0, 0), mat=steel, bevel=0.03)
    p.box((0.15, 0.5, 0.15), (0.42, -0.55, 0.3), rot=(0.4, 0, -0.5), mat=steel, bevel=0.03)
    p.finish()

    # ---- 剣（柄と鍔は鋼、刃は黒鋼に光る縁） ----
    p = Piece('ves_hilt')
    p.cyl(0.2, 0.2, 1.9, (0, 0, 0.35), (PI / 2, 0, 0), dark, segs=10)
    p.sphere(0.32, (0, 0, -0.65), frame, segs=12, rings=6)
    # 反った鍔
    p.prism([(-1.5, 0.35), (-1.1, 0.05), (0, -0.1), (1.1, 0.05), (1.5, 0.35), (1.25, -0.15), (0, -0.35), (-1.25, -0.15)], 0.5, axis='y', pos=(0, 0, 1.35), rot=(0, 0, 0), mat=frame, bevel=0.05)
    p.sphere(0.22, (0, 0.28, 1.35), glow, segs=10, rings=6)
    p.sphere(0.22, (0, -0.28, 1.35), glow, segs=10, rings=6)
    p.finish()
    p = Piece('ves_blade')
    L = BLADE_LEN
    # 刃の芯（ひし形断面、先が尖る）
    sec = lambda w, t, z: [(0, w, z), (t, 0, z), (0, -w, z), (-t, 0, z)]
    verts = sec(0.55, 0.16, 0.0) + sec(0.5, 0.14, L - 2.0) + [(0, -0.2, L)]
    faces = [[0, 1, 2, 3]]
    for i in range(4):
        j = (i + 1) % 4
        faces.append([i, j, 4 + j, 4 + i])
        faces.append([4 + i, 4 + j, 8])
    p.poly(verts, faces, mat=steel)
    # 光る刃（両側）と、刀身の光の筋
    for s in (-1, 1):
        p.box((0.08, 0.14, L - 2.1), (0, s * 0.56, (L - 2.1) / 2 + 0.05), mat=blade, bevel=0.0)
        p.prism([(0, s * 0.62), (0, s * 0.45), (2.0, -0.2), (2.05, -0.12 + s * 0.05)], 0.08, axis='x', pos=(0, 0, L - 2.05), mat=blade, bevel=0.0)
    p.box((0.34, 0.12, L - 3.0), (0, 0, (L - 3.0) / 2 + 0.3), mat=blade, bevel=0.0)
    p.finish(sharp_deg=20)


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
        ('ves_cape', [chest @ xform(CAPE, (0.12, 0, 0))]),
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
