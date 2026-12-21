"""ヴェスパー（剣士型の人型）。部品の原点は src/bosses/vesper.js の関節に合わせてある。"""
import math
from lib import Piece, material, xform

PI = math.pi
AO_DIST = 2.0
EDGE_R = 0.07
NOISE = 2.5
WEAR = 0.35


def build():
    white = material('vs_white', 0xe8eaf2, metal=0.45, rough=0.3, coat=0.4)
    navy = material('vs_navy', 0x22386a, metal=0.5, rough=0.38, coat=0.2)
    gold = material('vs_gold', 0xd8aa48, metal=0.95, rough=0.28)
    dark = material('vs_dark', 0x1c1e26, metal=0.7, rough=0.45)
    frame = material('vs_frame', 0x50555f, metal=0.85, rough=0.35)
    cloth = material('vs_cloth', 0x8c1a2c, metal=0.0, rough=0.85)
    glow = material('vs_glow', 0x80f4ff, metal=0, rough=0.2, emit=0x60e8ff, strength=10)
    blade = material('vs_blade', 0xa0f8ff, metal=0, rough=0.15, emit=0x50d8ff, strength=6)

    # ---- 腰 ----
    p = Piece('ves_pelvis')
    p.box((3.4, 1.8, 2.4), (0, 0, 0), mat=dark, bevel=0.1)
    p.box((4.4, 0.55, 2.9), (0, 0.9, 0), mat=gold, bevel=0.1)
    p.prism([(-1.1, 0.0), (1.1, 0.0), (0.8, -2.6), (0.0, -3.1), (-0.8, -2.6)], 0.35, axis='z', pos=(0, -0.6, 1.35), rot=(0.15, 0, 0), mat=navy, bevel=0.06)
    p.prism([(-0.95, -0.2), (0.95, -0.2), (0.7, -2.3), (0, -2.7), (-0.7, -2.3)], 0.4, axis='z', pos=(0, -0.5, 1.38), rot=(0.15, 0, 0), mat=gold, bevel=0.04)
    for s in (-1, 1):
        p.prism([(-1.0, 0.0), (1.0, 0.0), (0.8, -2.0), (-0.8, -2.4)], 0.3, axis='x', pos=(s * 2.05, -0.3, 0), rot=(0, 0, s * 0.18), mat=white, bevel=0.06)
    p.prism([(-1.4, 0.0), (1.4, 0.0), (1.0, -2.2), (-1.0, -2.2)], 0.3, axis='z', pos=(0, -0.5, -1.3), rot=(-0.12, 0, 0), mat=navy, bevel=0.06)
    p.finish()

    # ---- 腿（共通）----
    p = Piece('ves_thigh')
    p.sphere(0.95, (0, 0, 0), frame, segs=18, rings=9)
    p.box((1.3, 4.6, 1.4), (0, -2.4, 0), mat=frame, bevel=0.08)
    p.prism([(-0.95, 0.2), (0.9, 0.2), (1.05, -2.0), (0.8, -4.3), (-0.8, -4.3), (-1.0, -2.0)], 1.9, axis='x', pos=(0, -0.3, 0.05), mat=white, bevel=0.1)
    p.box((2.0, 0.3, 0.5), (0, -1.0, 0.95), (0.05, 0, 0), gold, bevel=0.06)
    p.finish()

    # ---- すねと足（共通）----
    p = Piece('ves_shin')
    p.cyl(0.85, 0.85, 1.6, (0, 0, 0), (0, 0, PI / 2), frame, segs=18)
    p.prism([(0.0, 0.9), (1.25, 0.0), (0.4, -1.2), (-0.4, -0.6)], 2.0, axis='x', pos=(0, 0, 0.2), mat=gold, bevel=0.06)
    p.box((1.2, 4.4, 1.3), (0, -2.4, -0.05), mat=frame, bevel=0.08)
    p.prism([(-0.9, -0.5), (0.8, -0.4), (1.05, -2.5), (0.7, -4.3), (-0.8, -4.3)], 1.75, axis='x', pos=(0, 0, 0), mat=white, bevel=0.1)
    p.box((1.8, 0.2, 0.25), (0, -3.6, 0.9), (0.2, 0, 0), navy, bevel=0.05)
    # 足（つま先の尖った鉄靴）
    p.cyl(0.55, 0.55, 1.5, (0, -4.4, 0.0), (0, 0, PI / 2), dark, segs=14)
    p.prism([(-1.0, 0.0), (0.6, 0.15), (2.4, -0.25), (2.3, -0.45), (-1.0, -0.5)], 1.7, axis='x', pos=(0, -4.55, 0.3), mat=navy, bevel=0.08)
    p.prism([(-0.4, 0.15), (1.2, 0.2), (2.2, -0.2), (0.5, 0.45)], 1.2, axis='x', pos=(0, -4.55, 0.3), mat=gold, bevel=0.05)
    p.finish()

    # ---- 胴の下 ----
    p = Piece('ves_waist')
    p.cyl(1.0, 1.2, 2.4, (0, 1.0, 0), mat=frame, segs=18)
    for k in range(3):
        p.box((2.6 - k * 0.1, 0.5, 2.2), (0, 0.3 + k * 0.6, 0.1), (0.05, 0, 0), white if k % 2 == 0 else navy, bevel=0.1)
    p.finish()

    # ---- 胸 ----
    p = Piece('ves_chest')
    # 胸板の外側（中央は弱点のために開けてある）
    p.prism([(-1.8, -0.2), (0.6, -0.2), (1.0, 1.8), (0.6, 3.2), (-1.6, 3.4)], 5.0, axis='x', pos=(0, 0, 0), mat=navy, bevel=0.1)
    for s in (-1, 1):
        p.prism([(s * 1.0, -0.1), (s * 2.6, 0.1), (s * 2.7, 2.6), (s * 2.2, 3.3), (s * 1.0, 3.3)], 1.2, axis='z', pos=(0, 0, 0.65), rot=(0, -s * 0.25, 0), mat=white, bevel=0.1)
    p.box((5.6, 0.7, 3.4), (0, 3.4, -0.25), mat=gold, bevel=0.15)
    p.prism([(-1.6, 0.0), (1.6, 0.0), (1.0, 1.0), (-1.0, 1.0)], 2.6, axis='z', pos=(0, 3.6, 0.0), mat=white, bevel=0.1)
    p.cyl(0.8, 0.9, 1.0, (0, 3.9, 0.1), mat=frame, segs=16)
    # 弱点のまわりの枠
    p.torus(1.4, 0.2, (0, 1.6, 0.95), (PI / 2, 0, 0), gold, segs=28, rsegs=8)
    p.cyl(1.35, 1.35, 0.6, (0, 1.6, 0.55), (PI / 2, 0, 0), dark, segs=24, bevel=0.05)
    # 背中
    p.box((4.4, 3.4, 1.4), (0, 1.8, -1.9), mat=white, bevel=0.15, panel=0.08)
    p.box((1.0, 2.8, 0.8), (0, 1.8, -2.6), mat=gold, bevel=0.1)
    p.finish()

    p = Piece('ves_core')
    p.sphere(1.1, (0, 1.6, 1.0), glow, segs=20, rings=10)
    p.finish()

    for s, name in ((1, 'ves_plate_L'), (-1, 'ves_plate_R')):
        p = Piece(name)
        p.prism([(s * -1.2, -1.6), (s * 1.2, -1.4), (s * 1.3, 1.5), (s * -1.2, 1.6)], 0.5, axis='z', pos=(-s * 0.05, 0, 0), mat=white, bevel=0.1)
        p.box((0.28, 3.2, 0.6), (-s * 1.18, 0, 0.05), mat=gold, bevel=0.06)
        p.box((1.6, 0.18, 0.2), (s * 0.15, 0.9, 0.3), mat=navy, bevel=0.03)
        p.box((1.6, 0.18, 0.2), (s * 0.15, -0.9, 0.3), mat=navy, bevel=0.03)
        p.finish()

    # ---- 頭（騎士の兜） ----
    p = Piece('ves_head')
    p.prism([(-0.95, -0.2), (0.75, -0.2), (1.05, 0.5), (0.85, 1.4), (-0.85, 1.6)], 1.55, axis='x', mat=white, bevel=0.1)
    p.prism([(0.75, 0.45), (1.1, 0.55), (1.0, 0.85), (0.75, 0.9)], 1.6, axis='x', mat=dark, bevel=0.03)
    p.box((1.3, 0.16, 0.12), (0, 0.7, 1.03), mat=glow, bevel=0)
    p.prism([(0.75, -0.2), (1.1, 0.3), (0.95, 0.0), (0.6, -0.5)], 1.2, axis='x', mat=navy, bevel=0.04)
    # 羽飾り
    p.prism([(0.6, 1.3), (-0.4, 2.6), (-2.2, 2.2), (-2.8, 1.0), (-0.6, 1.5)], 0.25, axis='x', mat=gold, bevel=0.06)
    for s in (-1, 1):
        p.prism([(0.2, 0.6), (-0.6, 1.8), (-1.2, 1.5), (-0.4, 0.5)], 0.15, axis='x', pos=(s * 0.85, 0, 0), rot=(0, 0, s * 0.2), mat=navy, bevel=0.03)
    p.finish()

    # ---- マント ----
    p = Piece('ves_cape')
    verts = []
    faces = []
    cols, rows = 7, 6
    for r in range(rows + 1):
        for c in range(cols + 1):
            x = -2.4 + 4.8 * c / cols
            y = -8.4 * r / rows
            z = -0.25 * math.cos((c / cols - 0.5) * PI) * (1 + r * 0.25) - r * 0.08
            if r == rows:
                y += 0.6 * math.sin(c * 2.1)
            verts.append((x * (1 + r * 0.05), y, z))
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
    p.box((5.0, 0.5, 0.5), (0, 0, 0.05), mat=gold, bevel=0.1)
    p.finish(sharp_deg=60)

    # ---- 背中の推進器（共通） ----
    p = Piece('ves_thruster')
    p.cyl(0.7, 0.95, 3.2, (0, 0, 0), mat=navy, segs=18)
    p.cyl(1.0, 1.0, 0.45, (0, -1.4, 0), mat=gold, segs=18)
    p.cyl(0.95, 0.75, 0.6, (0, -1.9, 0), mat=dark, segs=18)
    p.cyl(0.6, 0.6, 0.05, (0, -2.2, 0), mat=glow, segs=18, bevel=0)
    p.prism([(-0.3, 1.6), (0.3, 1.6), (0.2, -1.0), (-0.2, -1.0)], 0.3, axis='z', pos=(0, 0, -0.95), mat=white, bevel=0.05)
    p.finish()

    # ---- 上腕と肩鎧（左右） ----
    for s, name in ((1, 'ves_upperarm_L'), (-1, 'ves_upperarm_R')):
        p = Piece(name)
        p.sphere(0.85, (0, 0, 0), frame, segs=16, rings=8)
        for k, (w, y) in enumerate(((2.9, 0.7), (2.6, -0.1), (2.3, -0.8))):
            p.prism([(-1.5, 0.0), (1.5, 0.0), (1.3, 0.7), (-1.3, 0.7)], w, axis='z', pos=(s * 0.4, y, 0), rot=(0, 0, s * (0.35 + k * 0.1)), mat=white if k == 0 else navy, bevel=0.1)
        p.box((0.5, 0.25, 3.0), (s * 1.75, 0.35, 0), (0, 0, s * 0.35), gold, bevel=0.06)
        p.box((1.1, 3.4, 1.1), (0, -2.0, 0), mat=frame, bevel=0.08)
        p.box((1.4, 2.0, 1.4), (0, -2.6, 0), mat=white, bevel=0.12)
        p.finish()

    # ---- 前腕（共通） ----
    p = Piece('ves_forearm')
    p.sphere(0.8, (0, 0, 0), frame, segs=16, rings=8)
    p.prism([(0.0, 0.6), (0.9, 0.0), (0.3, -0.8), (-0.6, -0.2)], 1.6, axis='x', pos=(0, 0, 0.2), mat=gold, bevel=0.06)
    p.prism([(-0.75, -0.3), (0.75, -0.3), (0.65, -3.4), (-0.65, -3.4)], 1.5, axis='x', mat=white, bevel=0.1)
    p.box((1.6, 0.3, 1.6), (0, -3.2, 0), mat=gold, bevel=0.08)
    p.box((1.55, 0.25, 0.25), (0, -1.6, 0.72), mat=navy, bevel=0.05)
    p.finish()

    p = Piece('ves_hand')
    p.box((1.0, 1.1, 1.05), (0, 0, 0), mat=dark, bevel=0.12)
    p.box((1.1, 0.4, 1.1), (0, 0.4, 0), mat=navy, bevel=0.08)
    p.finish()

    # ---- 剣 ----
    p = Piece('ves_hilt')
    p.cyl(0.25, 0.25, 1.8, (0, 0, 0.6), (PI / 2, 0, 0), dark, segs=10)
    p.sphere(0.4, (0, 0, -0.35), gold, segs=12, rings=6)
    p.prism([(-1.4, -0.15), (1.4, -0.15), (1.1, 0.2), (0, 0.35), (-1.1, 0.2)], 0.55, axis='z', pos=(0, 0, 1.6), rot=(0, 0, PI / 2), mat=gold, bevel=0.06)
    p.sphere(0.25, (0, 0, 1.62), glow, segs=10, rings=6)
    p.finish()
    p = Piece('ves_blade')
    # 断面はひし形、先が尖る
    sec = lambda w, t, z: [(0, w, z), (t, 0, z), (0, -w, z), (-t, 0, z)]
    verts = sec(0.7, 0.2, 0.0) + sec(0.65, 0.18, 11.0) + [(0, 0, 13.2)]
    faces = [[0, 1, 2, 3]]
    for i in range(4):
        j = (i + 1) % 4
        faces.append([i, j, 4 + j, 4 + i])
        faces.append([4 + i, 4 + j, 8])
    p.poly(verts, faces, mat=blade)
    p.box((0.42, 0.3, 10.5), (0, 0, 5.4), mat=glow, bevel=0.0)
    p.finish(sharp_deg=20)

    # ---- 盾（凧形） ----
    p = Piece('ves_shield')
    kite = [(-2.3, 3.2), (2.3, 3.2), (2.5, 0.8), (0.0, -4.0), (-2.5, 0.8)]
    p.prism(kite, 0.5, axis='x', mat=white, bevel=0.12)
    inner = [(x * 0.82, y * 0.82 + 0.1) for x, y in kite]
    p.prism(inner, 0.6, axis='x', mat=navy, bevel=0.08)
    p.box((0.7, 5.2, 0.5), (0.05, -0.3, 0), mat=gold, bevel=0.06)
    p.box((0.7, 0.5, 3.4), (0.05, 1.3, 0), mat=gold, bevel=0.06)
    p.sphere(0.45, (0.4, 1.3, 0), glow, segs=12, rings=6)
    p.box((0.4, 1.6, 1.4), (-0.4, 0.5, 0), mat=dark, bevel=0.08)
    p.finish()


def layout():
    hips = xform((0, 10.4, 0))
    torso = hips @ xform((0, 1, 0))
    chest = torso @ xform((0, 2.4, 0))
    out = [
        ('ves_pelvis', [hips]),
        ('ves_waist', [torso]),
        ('ves_chest', [chest]),
        ('ves_core', [chest]),
        ('ves_plate_L', [chest @ xform((1.3, 1.6, 1.4))]),
        ('ves_plate_R', [chest @ xform((-1.3, 1.6, 1.4))]),
        ('ves_head', [chest @ xform((0, 3.9, 0.2))]),
        ('ves_cape', [chest @ xform((0, 3, -1.8), (0.15, 0, 0))]),
        ('ves_thruster', [chest @ xform((s * 1.6, 2.2, -1.9), (-0.5, 0, s * 0.25)) for s in (-1, 1)]),
    ]
    thighs, shins = [], []
    for s in (-1, 1):
        hip = hips @ xform((s * 1.4, -0.6, 0), (-0.15 * s, 0, 0))
        thighs.append(hip)
        shins.append(hip @ xform((0, -4.8, 0), (0.2, 0, 0)))
    out += [('ves_thigh', thighs), ('ves_shin', shins)]
    forearms, hands = [], []
    for s in (-1, 1):
        sh = chest @ xform((s * 3.1, 2.6, 0), (-0.6 if s < 0 else -0.7, 0, s * 0.25))
        out.append(('ves_upperarm_L' if s > 0 else 'ves_upperarm_R', [sh]))
        el = sh @ xform((0, -3.8, 0), (-0.8 if s < 0 else -1.1, 0, 0))
        forearms.append(el)
        hand = el @ xform((0, -3.6, 0))
        hands.append(hand)
        if s < 0:
            out.append(('ves_hilt', [hand]))
            out.append(('ves_blade', [hand @ xform((0, 0, 1.8))]))
        else:
            out.append(('ves_shield', [el @ xform((1.0, -1.8, 0.4))]))
    out += [('ves_forearm', forearms), ('ves_hand', hands)]
    return out


PREVIEW = dict(cam_pos=(-20, 12, 36), target=(0, 9.5, 0), world_color=(0.75, 0.55, 0.45), sun_dir=(-0.5, -0.4, -0.6))
