"""自機。三面図 /mnt/project-files/concept-art/player/player-{front,side-left,back}-draft.png の画素で組む（v7: 装甲を1枚ずつ重ねる作り方）。

座標は画素: X = 体の中心から外への距離、Y = 側面図の x-160（後ろが +）、Z = 1095-縦（地面が 0）。1 画素 = KPX。
点は p(d, s, r)（d: 正面図・背面図で中心からの距離、s: 側面図の横、r: 縦）で三面図から読んで書く。u(D, S, R) は 2.6 倍に
拡大した切り抜きで読んだ値（上半身）。どの部品も三面図の立ち姿で書き、joint() が関節の行列の逆を掛けて部品の座標に戻す。
左右の部品は機体の左として書き、右は鏡に写す。関節の値は src/player.js と同じにする（js_consts() が書き出す）。

温かい灰色の、角ばった薄い装甲板（plate / panels）を、広く見える黒い骨格の上に重ねる。シアンの光は細く短く、数を絞る。"""
import math
import bmesh
import bpy
from mathutils import Matrix as M, Vector as V
import kit
from kit import Kit
from kitx import finalize
from lib import material, xform, G2B

PI = math.pi
KPX = 0.0059
AO_DIST = 0.6
WEAR = 0.7
EDGE_R = 0.03
NOISE = 7.0
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)

COL = dict(yellow=0xbdb8b0, yellow2=0x918d87, dark=0x2b2c2f, steel=0x5c5e62, grey=0x74757a, rust=0x6a5040, rubber=0x222326,
           black=0x101113, glow=0x3fe0ff, chrome=0x9c9ea2, tread=0x3a3b3e, drill=0x6c6d70, lamp=0x3a7bff)

# ---------- 関節（三面図の画素。機体の左） ----------
PELVIS_O = V((0, 0, 625))
TORSO_O = V((0, 0, 760))
HEAD_O = V((0, -40, 945))
SHOULDER_O = V((130, 10, 905))     # 肩の装甲と翼
ARM_O = V((140, 10, 895))          # 腕の付け根
ELBOW_P = V((189, 37, 783))        # 三面図の肘
HAND_P = V((278, 8, 592))          # 三面図の拳
ELBOW_RP, HAND_RP = V((205, 37, 783)), V((264, 8, 576))   # 右腕（左に写した値。三面図の右腕は少し内寄り）
RIFLE_A, RIFLE_B = V((250, 6, 772)), V((366, -6, 214))   # ライフルの尻と銃口（左に写した値。拳の外側に並ぶ）
BLADE_R, BLADE_T = V((262, 52, 752)), V((370, -78, 286))   # ブレードの付け根と先
HIP_P = V((88, -6, 640))
KNEE_P = V((139, 36, 464))
ANKLE_P = V((178, 56, 164))
UARM = (ELBOW_P - ARM_O).length
UARM_R = (ELBOW_RP - ARM_O).length
FARM = (HAND_P - ELBOW_P).length
THIGH = (KNEE_P - HIP_P).length
SHIN = (ANKLE_P - KNEE_P).length
BLADE_LEN = (BLADE_T - BLADE_R).length


def g(v):
    """画素の座標 → ゲームの座標"""
    return V((v.x * KPX, v.z * KPX, -v.y * KPX))


def bone(o, tip, hint=(1, 0, 0)):
    """ゲームの行列: 原点 o、ローカルの -y が tip の向き、x は hint に近い向き（画素で渡す）。"""
    y = -(g(V(tip)) - g(V(o))).normalized(); h = g(V(hint)); x = (h - y * h.dot(y)).normalized(); z = x.cross(y)
    m = M.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], g(V(o))[i]
    return m


def at(o):
    return M.Translation(g(V(o)))


def px(m):
    """ゲームの行列 → 画素の座標の行列"""
    return M.Scale(1 / KPX, 4) @ G2B @ m @ G2B.inverted() @ M.Scale(KPX, 4)


def frames():
    """三面図の立ち姿の、部品ごとの行列（ゲームの座標。機体の左）"""
    f = dict(pelvis=at(PELVIS_O), torso=at(TORSO_O), head=at(HEAD_O), shoulder=at(SHOULDER_O),
             uarm=bone(ARM_O, ELBOW_P), farm=bone(ELBOW_P, HAND_P), uarmR=bone(ARM_O, ELBOW_RP), farmR=bone(ELBOW_RP, HAND_RP), blade=bone(BLADE_R, BLADE_T),
             thigh=bone(HIP_P, KNEE_P), shin=bone(KNEE_P, ANKLE_P), foot=at(ANKLE_P))
    return f


MIR = M.Diagonal((-1, 1, 1, 1))


def joint(K, name, m, mirror=False, local=False):
    """部品 name を関節 m の座標で組み始める。local=True なら骨の座標（原点が関節）で書く。"""
    K.bone = name; K.flip = mirror; K.T = M.Identity(4) if local else px(m).inverted()


def mats():
    out = {}
    for n in kit.MATS:
        metal = 0.7 if n in ('dark', 'steel', 'chrome', 'grey', 'tread', 'drill') else 0.25
        rough = 0.32 if n == 'chrome' else 0.5
        emit = {'glow': (0x2fbfe0, 1.5), 'lamp': (0x2f6cf0, 1.8)}.get(n)
        out[n] = material('pl_' + n, COL[n], metal=metal, rough=rough, emit=emit[0] if emit else None, strength=emit[1] if emit else 1)
    return out



# ---------- 形の道具 ----------
def p(d, s, r):
    return V((d, s - 160, 1095 - r))


def u(D, S, R):
    return p(D / 2.6, S / 2.6, R / 2.6)


def plate(K, pts, faces, th, c, mat='yellow', bevel=1.1, gap=.5):
    """角ばった装甲板。pts: 点、faces: 面（点の番号）。c: 体の内側の点か、面の中心から内側の点を返す関数（そこから遠い側が表）。厚み th を内側へ付け、縁を落とす。"""
    pts = [V(q) for q in pts]; N = [V() for _ in pts]; fs = []
    for f in faces:
        n = V(); m = sum((pts[i] for i in f), V()) / len(f)
        for i in range(len(f)):
            n += (pts[f[i]] - m).cross(pts[f[(i + 1) % len(f)]] - m)
        if n.dot(m - (c(m) if callable(c) else V(c))) < 0:
            f = tuple(reversed(f)); n = -n
        fs.append(tuple(f)); n.normalize()
        for i in f:
            N[i] += n
    edges = {}
    for f in fs:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            if (b, a) in edges: del edges[b, a]
            else: edges[a, b] = 1
    rim = {i for e in edges for i in e}; used = sorted({i for f in fs for i in f}); m = sum((pts[i] for i in used), V()) / len(used)
    t = bmesh.new(); A, B = {}, {}
    for i in used:
        q = pts[i]; n = N[i].normalized()
        if i in rim and gap:
            q = q + (m - q) * min(.2, gap / max((m - q).length, 1))
        A[i] = t.verts.new(q); B[i] = t.verts.new(q - n * th)
    for f in fs:
        t.faces.new([A[i] for i in f]); t.faces.new([B[i] for i in reversed(f)])
    for a, b in edges:
        t.faces.new((A[b], A[a], B[a], B[b]))
    K.add(t, mat, bevel, 2, 16)


def panels(K, rows, th, c, mat='yellow', cu=(), cv=(), mats=None, drop=(), bevel=1.1, gap=.5):
    """点の格子 rows[v][u] を、cu / cv の番号の線で何枚かの板に分ける。c は内側の点か、板の中心から内側の点を返す関数。"""
    nu, nv = len(rows[0]) - 1, len(rows) - 1; U = [0, *cu, nu]; W = [0, *cv, nv]
    for j in range(len(W) - 1):
        for i in range(len(U) - 1):
            if (i, j) in drop:
                continue
            pts, idx = [], {}
            for b in range(W[j], W[j + 1] + 1):
                for a in range(U[i], U[i + 1] + 1):
                    idx[a, b] = len(pts); pts.append(V(rows[b][a]))
            fs = [(idx[a, b], idx[a + 1, b], idx[a + 1, b + 1], idx[a, b + 1]) for b in range(W[j], W[j + 1]) for a in range(U[i], U[i + 1])]
            plate(K, pts, fs, th, c, (mats or {}).get((i, j), mat), bevel, gap)


def ring(d0, d1, s0, s1, r, n=12, e=2.5, tilt=0):
    """水平な輪。d0〜d1: 横、s0〜s1: 前後。0 番が前、n/4 が外、n/2 が後ろ。tilt: 後ろが下がる量。"""
    out = []
    for i in range(n):
        a = 2 * PI * i / n; x, y = math.sin(a), -math.cos(a)
        x = math.copysign(abs(x) ** (2 / e), x); y = math.copysign(abs(y) ** (2 / e), y)
        out.append(p((d0 + d1) / 2 + x * (d1 - d0) / 2, (s0 + s1) / 2 + y * (s1 - s0) / 2, r + tilt * y))
    return out


def core(K, rings, k=.9, mat='dark', bevel=1):
    """装甲の下の黒い芯（輪を中心へ縮めたもの）"""
    R = []
    for r in rings:
        c = sum(r, V()) / len(r); R.append([c + (q - c) * k for q in r])
    K.loft(R, mat, th=0, bevel=bevel)


def hull(K, pts, mat='dark', bevel=1.3):
    K.hull([V(q) for q in pts], mat, bevel)


def frame_to(a, b, out=FWD):
    """a→b を X、out を Z にした枠（原点は中点）"""
    a, b = V(a), V(b); x = (b - a).normalized(); z = V(out); z = (z - x * z.dot(x)).normalized(); y = z.cross(x); o = (a + b) / 2
    return M(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


def strip(K, a, b, w=1.8, mat='glow', out=FWD, d=1.6, bed=True):
    """細い光の線。bed: 黒い溝に入れる"""
    k = K.at(frame_to(a, b, out)); L = (V(b) - V(a)).length
    if bed:
        k.box((0, 0, -.4), (L + 3, w + 2.6, d), 'black', bevel=.5, seg=1)
    k.box((0, 0, .5), (L, w, d), mat, bevel=.3, seg=1)


def piston(K, a, b, r=4, outer='dark', rod='steel'):
    a, b = V(a), V(b); m = a.lerp(b, .55)
    K.cyl(a, m, r, outer, 12, bevel=.8); K.cyl(m - (m - a).normalized() * 2, b, r * .55, rod, 10, bevel=.4)


def disc(K, c, ax, r, w=6, mat='dark'):
    """関節の円盤（同心円の溝と中心の軸）"""
    ax = V(ax).normalized(); c = V(c)
    K.lathe([(-w, r * .86), (-w * .5, r), (w * .55, r), (w, r * .93), (w, r * .72), (w - 1.6, r * .68), (w - 1.6, r * .58), (w + .4, r * .54), (w + .4, r * .2), (w + 1.6, r * .16), (w + 1.6, 0)],
            c, ax, mat, 32, .5)
    K.lathe([(w - 1.4, r * .69), (w - .9, r * .69), (w - .9, r * .58), (w - 1.4, r * .58)], c, ax, 'steel', 32, 0)


def gear(K, a, b, w0, w1, n=5, dep=1.0, side=LT):
    """黒い骨: 節を重ねた角柱に、細い金具と溝を付ける"""
    a, b = V(a), V(b); k = K.at(frame_to(a, b, side)); L = (b - a).length; h = L / n
    for i in range(n):
        x = -L / 2 + h * (i + .5); w = w0 + (w1 - w0) * (i + .5) / n; f = 1 if i % 2 == 0 else .86
        k.box((x, 0, 0), (h * .94, w * dep * f, w * f), 'dark', bevel=min(2.2, w * .16))
        k.box((x, 0, 0), (h * .5, w * dep * f + 1.6, w * f * .5), 'steel' if i % 3 == 1 else 'tread', bevel=.6, seg=1)
        k.box((x, 0, 0), (h * .42, w * dep * f * .45, w * f + 1.6), 'tread', bevel=.6, seg=1)


def both(K, fn):
    f0 = K.flip
    for s in (1, -1):
        K.flip = s < 0; fn()
    K.flip = f0


# ---------- 頭（組み上げた姿） ----------
def build_head(K, F):
    joint(K, 'pl_head', F['head']); c = u(0, 320, 270)

    def side():
        # 兜: 前へ鋭くとがるひさし、後ろへ流れる峰
        rows = [[u(0, 142, 304), u(46, 168, 292), u(88, 236, 270), u(101, 300, 258), u(98, 372, 256), u(74, 436, 232), u(0, 466, 210)],
                [u(0, 174, 250), u(42, 188, 243), u(82, 246, 226), u(97, 305, 214), u(91, 378, 208), u(58, 430, 200), u(0, 446, 192)],
                [u(0, 212, 203), u(37, 224, 198), u(68, 262, 186), u(78, 312, 178), u(70, 368, 176), u(42, 405, 177), u(0, 418, 177)],
                [u(0, 262, 169), u(26, 268, 166), u(45, 290, 161), u(50, 322, 157), u(42, 352, 158), u(22, 376, 162), u(0, 384, 164)]]
        panels(K, rows, 4, c, cu=(3,), cv=(2,), bevel=.8)
        hull(K, [u(0, 262, 168), u(26, 268, 165), u(45, 290, 160), u(50, 322, 156), u(42, 352, 157), u(22, 376, 161), u(0, 384, 163), u(0, 320, 150)], 'yellow', .6)
        # あご: 細くとがる板
        plate(K, [u(9, 190, 336), u(46, 208, 328), u(84, 268, 318), u(76, 310, 344), u(44, 248, 392), u(9, 226, 410), u(40, 214, 362)],
              [(1, 2, 3, 4, 6)], 4, c, 'yellow', .7)
        plate(K, [u(1, 186, 336), u(44, 210, 330), u(38, 216, 362), u(42, 246, 390), u(9, 228, 408), u(1, 226, 408)], [(0, 1, 2), (0, 2, 3, 4, 5)], 4, c, 'grey', .7)
        plate(K, [u(86, 262, 305), u(98, 300, 300), u(94, 350, 312), u(78, 330, 352), u(82, 285, 338)], [(0, 1, 2, 3, 4)], 4, c, 'yellow2', .7)
        # 目（細い V）、耳の円盤、アンテナ
        k = K.at(frame_to(u(2, 176, 306), u(54, 200, 291), (0.35, -1, 0))); L = (u(54, 200, 291) - u(2, 176, 306)).length
        k.box((0, 0, 0), (L, 3.6, 3), 'glow', bevel=.5, seg=1)
        disc(K, u(110, 293, 272), LT, 13, 4)
        hull(K, [u(110, 300, 238), u(124, 300, 238), u(110, 335, 246), u(124, 335, 246), u(112, 340, 215), u(122, 345, 212)], 'dark', .6)
        K.cyl(u(116, 322, 236), u(184, 500, 74), 3, 'dark', 8, r2=.7, bevel=0)
    both(K, side)
    # 黒い中身、額の窓と峰、後ろの縦の光
    hull(K, [u(x * 82, s, v) for x in (-1, 1) for s, v in ((232, 268), (228, 318), (300, 345), (418, 325), (432, 235), (380, 215))] + [u(0, 176, 296), u(0, 184, 330)], 'black', 1)
    hull(K, [u(x * 30, s, v) for x in (-1, 1) for s, v in ((214, 330), (232, 392), (300, 400), (300, 330))], 'dark', 1)
    hull(K, [u(x * 21, s, v) for x in (-1, 1) for s, v in ((196, 246), (232, 184), (262, 156), (352, 150), (386, 162), (330, 180), (230, 246))], 'dark', 1)
    hull(K, [u(x * 15, s, v) for x in (-1, 1) for s, v in ((189, 240), (211, 200), (225, 206), (205, 246))], 'black', .6)
    hull(K, [u(x * 84, s, v) for x in (-1, 1) for s, v in ((400, 232), (438, 240), (442, 300), (420, 332), (380, 330))], 'dark', 1.6)
    for x in (-1, 1):
        K.box(u(x * 46, 444, 280), (14, 4, 20), 'tread', bevel=1)
    strip(K, u(0, 447, 226), u(0, 447, 304), 2, 'glow', BK)
    # 首
    K.cyl(u(0, 330, 330), u(0, 385, 440), 17, 'dark', 16, bevel=1)
    for t in (.25, .5, .75):
        q = u(0, 330, 330).lerp(u(0, 385, 440), t); K.lathe([(-1.5, 19), (1.5, 19)], q, u(0, 385, 440) - u(0, 330, 330), 'tread', 18, .4)


# ---------- 胴（組み上げた姿） ----------
def build_torso(K, F):
    joint(K, 'pl_torso', F['torso']); c = u(0, 380, 560)
    # 黒い芯
    K.loft([ring(-a / 2.6, a / 2.6, f / 2.6, b / 2.6, v / 2.6, 14, 2.3) for v, a, f, b in
            ((432, 120, 300, 540), (480, 176, 230, 580), (560, 196, 190, 600), (640, 176, 190, 580), (720, 124, 205, 540), (790, 92, 232, 480), (860, 74, 245, 440), (935, 62, 245, 430))], 'dark', th=0, bevel=1.5)
    hull(K, [u(x * a, s, v) for x in (-1, 1) for a, s, v in ((22, 100, 606), (96, 236, 560), (96, 240, 700), (24, 196, 760), (24, 226, 800), (24, 180, 500), (22, 128, 670))], 'dark', 1.2)
    # えり: 黒いくさびと小さな光
    hull(K, [u(x * a, s, v) for x in (-1, 1) for a, s, v in ((74, 300, 372), (24, 172, 486), (24, 200, 500), (60, 340, 440), (30, 225, 440))], 'dark', 1.2)
    strip(K, u(-13, 178, 468), u(13, 178, 468), 2.6, 'glow', (0, -1, .6))

    def front():
        # 上の板: V 字に開いて、胸の先（側面図の (35,622)）まで鋭く張り出す
        plate(K, [u(1, 142, 494), u(27, 144, 494), u(78, 206, 430), u(114, 246, 414), u(168, 222, 474), u(156, 196, 506), u(29, 44, 598), u(1, 36, 612)],
              [(0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)], 7, c, 'yellow', 1.1)
        # 2 段目・3 段目・4 段目: 下へ行くほど奥へ引く V 字の板
        plate(K, [u(28, 52, 610), u(154, 200, 516), u(134, 205, 590), u(98, 160, 622), u(29, 92, 694)], [(0, 1, 2, 3), (0, 3, 4)], 6, c, 'yellow2', 1)
        plate(K, [u(29, 104, 690), u(112, 186, 612), u(108, 214, 660), u(74, 180, 712), u(29, 152, 756)], [(0, 1, 2, 3), (0, 3, 4)], 6, c, 'yellow', 1)
        plate(K, [u(26, 160, 752), u(82, 196, 700), u(84, 226, 742), u(26, 202, 800)], [(0, 1, 2, 3)], 5, c, 'yellow2', .9)
        a, b, d = u(28, 52, 610), u(98, 160, 622), u(29, 92, 694); strip(K, a.lerp(b, .82).lerp(d, .06), a.lerp(b, .5).lerp(d, .5), 1.2, 'glow', (.8, -1, -.5))
        # 外側の胸: 黒い通気口をはさむ上の板と、下のとがった板
        plate(K, [u(258, 280, 500), u(206, 254, 484), u(160, 160, 580), u(156, 214, 664), u(206, 226, 642), u(268, 268, 610), u(214, 204, 590)],
              [(0, 1, 6, 5), (1, 2, 6), (2, 3, 4, 6), (6, 4, 5)], 7, c, 'yellow', 1.1)
        plate(K, [u(272, 272, 612), u(208, 230, 646), u(158, 220, 668), u(182, 288, 770), u(272, 352, 668), u(240, 392, 756), u(214, 270, 690)],
              [(0, 1, 6, 4), (1, 2, 3, 6), (6, 3, 5, 4)], 7, c, 'yellow', 1.1)
        k = K.at(frame_to(u(206, 200, 578), u(172, 206, 636), (.55, -1, 0)))
        k.box((0, 0, 1), (24, 13, 4), 'black', bevel=.8)
        for i in range(4):
            k.box((-9 + i * 6, 0, 2.6), (1.8, 11, 2.4), 'steel', bevel=.4, seg=1)
        k.box((0, 0, 1.8), (13, 1, 2.6), 'glow', bevel=.3, seg=1)
        # 肩口の箱（前の面は後ろへ倒れ、窓が付く。後ろは噴射口の箱まで続く）
        B = [u(D, s, v) for D in (158, 228) for s, v in ((238, 488), (338, 366), (420, 340), (620, 352), (620, 560), (330, 560))]
        hull(K, B, 'yellow', 2)
        q = K.at(frame_to(u(193, 262, 452), u(193, 310, 393), (0, -1, .75)))
        q.box((0, 0, .8), (21, 16, 3), 'dark', bevel=1.4); q.box((0, 0, 2.2), (15, 10, 2), 'black', bevel=.8)
        q.box((-2.6, 0, 3), (2, 4, 1.4), 'glow', bevel=.3, seg=1); q.box((3, 0, 3), (2, 4, 1.4), 'glow', bevel=.3, seg=1)
        hull(K, [u(D, s, v) for D in (164, 222) for s, v in ((350, 352), (430, 328), (560, 338), (560, 350), (350, 366))], 'yellow2', 1)
        # 首の横の立ったえり
        hull(K, [u(84, 296, 356), u(100, 312, 350), u(124, 330, 376), u(128, 272, 436), u(96, 232, 432), u(82, 320, 420), u(120, 350, 430)], 'yellow', 1.1)
        # 脇腹: 細い板と油圧
        plate(K, [u(178, 250, 684), u(130, 212, 704), u(84, 222, 818), u(120, 262, 806), u(140, 220, 746)], [(0, 1, 4), (1, 2, 4), (4, 2, 3), (0, 4, 3)], 5, c, 'yellow2', .9)
        plate(K, [u(150, 330, 706), u(140, 420, 706), u(100, 400, 812), u(108, 320, 818)], [(0, 1, 2, 3)], 5, c, 'dark', .9)
        K.lathe([(-17, 9), (-14, 12), (14, 12), (17, 9)], u(96, 312, 862), u(88, 320, 910) - u(104, 300, 815), 'dark', 16, 1)
        for t in (-9, 0, 9):
            K.lathe([(-1.6, 13), (1.6, 13)], u(96, 312, 862 + t * 2.6), UP, 'steel', 16, .4)
        K.tube([u(66, 238, 800), u(74, 222, 850), u(62, 238, 910)], 2.6, 'rubber', 8, 4)
    both(K, front)
    # 中央の柱: 段ごとの箱と短い光
    for s, v, w, h, g_ in ((46, 622, 22, 13, 1), (92, 672, 23, 12, 0), (112, 716, 23, 14, 1), (168, 762, 22, 16, 0), (222, 814, 26, 16, 0), (228, 862, 24, 14, 0), (236, 906, 26, 16, 0)):
        k = K.at(M.Translation(u(0, s + 14, v)) @ M.Rotation(math.radians(-24 if v < 780 else -8), 4, 'X'))
        k.box((0, 0, 0), (w, 16, h), 'dark' if g_ == 0 else 'tread', bevel=1.6)
        if g_:
            k.box((0, -8.2, 1.4), (12, 1.6, 3), 'glow', bevel=.3, seg=1)
        else:
            k.box((0, -8, 0), (w - 9, 2, 3), 'steel', bevel=.5, seg=1)

    def back():
        # 背中の板: 中央の放熱口のまわりに、面を折った装甲
        rows = [[u(1, 474, 352), u(76, 470, 352), u(112, 446, 372), u(140, 440, 404)],
                [u(1, 560, 452), u(74, 558, 452), u(124, 520, 452), u(146, 480, 470)],
                [u(1, 618, 470), u(64, 616, 470), u(116, 580, 480), u(146, 520, 520)],
                [u(1, 638, 606), u(60, 634, 606), u(110, 594, 612), u(140, 540, 612)],
                [u(1, 620, 628), u(54, 618, 628), u(98, 584, 636), u(122, 548, 640)]]
        panels(K, rows, 7, c, cu=(2,), cv=(1,), mats={(1, 1): 'yellow'}, bevel=1.1)
        # 噴射口の箱（側面図の翼の下。後ろ向きの窓と、下の青い噴射口）
        hull(K, [u(D, s, v) for D in (152, 246) for s, v in ((600, 430), (720, 440), (852, 486), (852, 544), (806, 636), (690, 566), (600, 566))], 'yellow', 1.6)
        q = K.at(frame_to(u(198, 856, 488), u(198, 856, 542), BK)); q.box((0, 0, 0), (21, 18, 3), 'dark', bevel=1.2); q.box((0, 0, 1.4), (15, 12, 2), 'black', bevel=.8)
        q.box((1, 0, 2.4), (1.6, 8, 1.4), 'glow', bevel=.3, seg=1); q.box((-3, 0, 2.4), (3, 1.6, 1.4), 'glow', bevel=.3, seg=1)
        hull(K, [u(D, s, v) for D in (132, 212) for s, v in ((640, 640), (716, 560), (786, 690), (748, 744))], 'dark', 1.6)
        hull(K, [u(D, s, v) for D in (140, 226) for s, v in ((560, 540), (700, 540), (690, 640), (640, 690), (560, 680))], 'dark', 1.6)
        strip(K, u(172, 726, 584), u(172, 772, 660), 5, 'lamp', (0, .85, .5), bed=False)
        K.box(u(172, 700, 654), (28, 20, 8), 'tread', rot=(-32, 0, 0), bevel=1)
        # 背中の下の板
        plate(K, [u(134, 604, 644), u(196, 560, 650), u(188, 548, 696), u(112, 566, 756), u(98, 590, 722)], [(0, 1, 2), (0, 2, 3, 4)], 6, c, 'yellow2', 1)
        strip(K, u(154, 588, 664), u(138, 586, 700), 1.4, 'glow', (.4, 1, 0))
        plate(K, [u(166, 600, 566), u(268, 540, 536), u(276, 480, 640), u(236, 540, 704), u(186, 570, 768), u(196, 590, 650)], [(0, 1, 5), (1, 2, 3, 5), (5, 3, 4)], 7, c, 'yellow', 1.1)
    both(K, back)
    K.at(M.Translation(u(0, 634, 536)) @ M.Rotation(PI, 4, 'Z') @ M.Rotation(PI / 2, 4, 'X')).grille(40, 48, 7, 0, 3.4, 4, 'steel')
    strip(K, u(-32, 622, 643), u(32, 622, 643), 4.6, 'lamp', BK)
    hull(K, [u(x * a, s, v) for x in (-1, 1) for a, s, v in ((52, 610, 632), (36, 596, 700), (52, 540, 640), (40, 540, 700))], 'dark', 1.2)
    k = K.at(M.Translation(u(0, 580, 732)) @ M.Rotation(PI, 4, 'Z') @ M.Rotation(PI / 2, 4, 'X')); k.grille(32, 20, 3, 0, 3.4, 5, 'steel')
    for i, v in enumerate((776, 806, 836, 866, 896)):
        K.box(u(0, 510 - i * 14, v), (22 - i, 16, 9), 'tread' if i % 2 else 'dark', bevel=1.6)
        for x in (-1, 1):
            K.box(u(x * 48, 490 - i * 12, v), (10, 12, 8), 'dark', bevel=1.6)


# ---------- 腰と推進器（組み上げた姿） ----------
# 推進器の輪: 側面図での上の点・下の点（2.6 倍）、中心の D、横の半幅
POD = [((214, 1052), (188, 1216), 350, 62), ((258, 972), (190, 1340), 354, 114), ((330, 916), (232, 1392), 360, 142), ((440, 886), (350, 1396), 366, 149),
       ((570, 892), (474, 1376), 374, 149), ((704, 984), (596, 1356), 384, 143), ((822, 1080), (676, 1388), 396, 133), ((892, 1140), (738, 1406), 405, 124)]
POD_N = V((405 / 2.6, 890 / 2.6 - 160, 1095 - 1322 / 2.6))      # 噴射口の中心
POD_DIR = V((0, .866, -.5))


def build_pelvis(K, F):
    joint(K, 'pl_pelvis', F['pelvis']); c = u(0, 340, 1080)
    # 黒い芯と、左右の太い関節
    hull(K, [u(x * a, s, v) for x in (-1, 1) for a, s, v in ((60, 240, 900), (70, 440, 890), (120, 220, 1000), (120, 480, 1000), (120, 190, 1090), (120, 510, 1160), (60, 170, 1300), (60, 480, 1330), (30, 220, 1400), (30, 460, 1420))], 'dark', 2)
    K.box(u(0, 212, 968), (28, 20, 26), 'tread', rot=(-14, 0, 0), bevel=2)
    hull(K, [u(x * a, s, v) for x in (-1, 1) for a, s, v in ((38, 156, 962), (24, 122, 1022), (34, 190, 960), (24, 180, 1026))], 'yellow', 1)

    def side():
        # 前の板 上段: 左右に角が立ち、中央の稜線が前へとがる
        plate(K, [u(126, 318, 860), u(66, 186, 930), u(40, 134, 996), u(20, 112, 1028), u(0, 110, 1028), u(0, 40, 1162), u(152, 126, 1044), u(142, 216, 950), u(70, 88, 1052)],
              [(0, 1, 7), (1, 2, 8, 6, 7), (2, 3, 8), (3, 4, 5, 8), (8, 5, 6)], 7, c, 'yellow', 1.1)
        # 下段: 長いくさび
        plate(K, [u(4, 48, 1172), u(150, 140, 1056), u(134, 128, 1170), u(112, 150, 1246), u(46, 184, 1416), u(20, 186, 1462), u(4, 178, 1462), u(4, 82, 1310), u(72, 86, 1172)],
              [(0, 1, 8), (8, 1, 2, 3), (0, 8, 7), (8, 3, 4, 7), (7, 4, 5, 6)], 7, c, 'yellow', 1.1)
        plate(K, [u(20, 176, 1412), u(19, 184, 1466), u(1, 178, 1466), u(1, 160, 1408)], [(0, 1, 2, 3)], 6, c, 'yellow2', .7)
        k = K.at(frame_to(u(100, 230, 968), u(88, 206, 990), (.6, -1, .3))); k.box((0, 0, 1), (9, 5, 3), 'black', bevel=1); k.box((0, 0, 2), (6, 2.6, 2.4), 'glow', bevel=.6, seg=1)
        # 前の板の外側をつなぐ横の板（側面図の (190,1080)〜(310,920)）
        plate(K, [u(140, 300, 890), u(154, 214, 1046), u(136, 192, 1168), u(140, 300, 1190), u(150, 350, 1000)], [(0, 1, 4), (1, 2, 3, 4)], 5, c, 'dark', 1)
        # 腰の横の関節（正面図の輪の重なり）
        for i, (D, r) in enumerate(((152, 27), (170, 31), (188, 32), (206, 29))):
            K.lathe([(-3, r * .9), (-2, r), (2, r), (3, r * .9)], u(D, 350, 1080), LT, 'tread' if i % 2 else 'dark', 26, .6)
        K.cyl(u(120, 350, 1080), u(250, 370, 1080), 20, 'dark', 18)
        # 角の横の黒い突起
        hull(K, [u(D, s, v) for D, s, v in ((126, 330, 838), (176, 340, 838), (196, 345, 880), (166, 330, 966), (196, 380, 960), (120, 320, 930), (150, 420, 860), (176, 420, 880), (150, 420, 950))], 'dark', 1.6)
        gear(K, u(176, 330, 1170), u(140, 340, 1330), 22, 15, 5)
        # 後ろの板 上段・下段
        plate(K, [u(88, 520, 884), u(54, 556, 906), u(50, 586, 986), u(1, 592, 986), u(1, 632, 1156), u(68, 622, 1160), u(138, 540, 1162), u(151, 500, 1000)],
              [(1, 0, 7, 2), (3, 2, 5, 4), (2, 7, 6, 5)], 7, c, 'yellow', 1.1)
        plate(K, [u(1, 626, 1164), u(66, 616, 1168), u(136, 534, 1172), u(104, 520, 1330), u(26, 506, 1506), u(1, 508, 1506), u(40, 566, 1330), u(1, 574, 1330)],
              [(0, 1, 6, 7), (1, 2, 3, 6), (7, 6, 4, 5), (6, 3, 4)], 7, c, 'yellow', 1.1)
        plate(K, [u(18, 520, 1452), u(20, 508, 1504), u(1, 510, 1504), u(1, 526, 1450)], [(0, 1, 2, 3)], 6, c, 'yellow2', .7)
        k = K.at(frame_to(u(100, 520, 940), u(96, 536, 990), (.6, 1, .3))); k.box((0, 0, 1), (15, 4.6, 3), 'black', bevel=1); k.box((0, 0, 1.8), (9, 1.8, 2.4), 'glow', bevel=.4, seg=1)
        # 前の板の側面（側面図で見える厚み）
        plate(K, [u(150, 142, 1056), u(156, 206, 1078), u(140, 188, 1190), u(114, 206, 1330), u(48, 196, 1440), u(46, 185, 1416), u(112, 152, 1246), u(134, 130, 1170)], [(0, 1, 2, 7), (7, 2, 3, 6), (6, 3, 4, 5)], 5, c, 'yellow2', 1)
        plate(K, [u(152, 128, 1044), u(142, 218, 950), u(152, 262, 962), u(158, 206, 1066)], [(0, 1, 2, 3)], 5, c, 'yellow2', 1)
    both(K, side)
    strip(K, u(0, 72, 1196), u(0, 88, 1280), 1.5, 'glow', FWD)
    K.box(u(0, 540, 934), (34, 14, 26), 'dark', bevel=2); K.box(u(0, 562, 924), (24, 4, 8), 'black', bevel=1); K.box(u(0, 562, 950), (22, 4, 4), 'steel', bevel=.6)
    strip(K, u(0, 612, 1058), u(0, 628, 1118), 2, 'glow', BK)
    strip(K, u(0, 612, 1210), u(0, 594, 1280), 2, 'glow', BK)

    # 推進器: 細かく折れた殻を、上・外・下・内の板に分けて黒い芯に重ねる
    N = 16

    def pod():
        R = []
        for (T, B, D, w) in POD:
            a, b = u(D, *T), u(D, *B); m = (a + b) / 2; h = (a - b) / 2; r = []
            for i in range(N):
                t = 2 * PI * (i + .5) / N; x, y = math.sin(t), math.cos(t); e = 2 / 2.25
                y = math.copysign(abs(y) ** e, y); x = math.copysign(abs(x) ** e, x)
                k = 1 - .26 * max(y, 0) - .06 * max(-y, 0)      # 正面図の卵形: 上が細く、体の方へ傾く
                r.append(m + V(((x * w * k - 12 * y * min(1, w / 130)) / 2.6, 0, 0)) + h * y)
            R.append(r)
        core(K, [[q + V((0, 7, 0)) for q in R[0]]] + R[1:], .93, 'black', 1)
        ax = lambda m: V((u(370, 0, 0).x, m.y, u(0, 0, 1140).z - max(0, m.y - 20) * .42))
        nose = sum(R[0], V()) / N + (R[0][7] - R[0][0]) * .30 + V((0, -5, 0))
        for i0, n in ((11, 11), (6, 5)):      # i0 番から n 枚
            pts = [r[(i0 + i) % N] for r in R[:3] for i in range(n + 1)] + [nose]; q = n + 1
            fs = [(i, i + 1, len(pts) - 1) for i in range(n)] + [(k * q + i, k * q + i + 1, (k + 1) * q + i + 1, (k + 1) * q + i) for k in range(2) for i in range(n)]
            plate(K, pts, fs, 5, lambda m: u(370, 420, 1150), 'yellow', 1, .7)
        for i0, i1, cv in ((14, 17, (3,)), (1, 4, (2,)), (4, 7, (3,)), (7, 9, ()), (9, 12, (3,)), (12, 14, (2,))):
            panels(K, [[r[i % N] for i in range(i0, i1 + 1)] for r in R[2:]], 5, ax, cv=cv, bevel=1, gap=.7)
        # 前の「口」（正面図の横の溝）と小さな窓
        hull(K, [u(D, s, v) for D, w in ((322, 0), (400, 0)) for s, v in ((181, 1222), (180, 1250), (190, 1274), (240, 1274), (240, 1222))], 'black', 1.4)
        # 上に載る黒い機械（前から後ろへ流れる）
        hull(K, [u(D, s, v) for D, k in ((236, 1), (312, 1)) for s, v in ((300, 1010), (350, 930), (440, 892), (560, 888), (690, 968), (600, 980), (420, 1000))], 'dark', 2)
        hull(K, [u(D, s, v) for D in (250, 298) for s, v in ((318, 972), (352, 918), (436, 880), (520, 878), (520, 900), (350, 970))], 'tread', 1.2)
        k = K.at(frame_to(u(274, 320, 974), u(274, 344, 932), (0, -1, .5))); k.box((0, 0, .6), (12, 11, 2), 'black', bevel=.8)
        # 噴射口: 縦溝の入った黒い筒と、奥の青い光
        o = POD_N - POD_DIR * 37; q = [(0, 45), (4, 47.5), (13, 48), (14, 46.6), (15.5, 46.6), (16.5, 48.4), (33, 48), (35, 46.5), (35, 43), (16, 38), (12, 34)]
        K.lathe(q, o, POD_DIR, 'dark', 32, .5, cap=False)
        K.lathe([(17, 37.5), (13, 34.5), (12.4, 32)], o, POD_DIR, 'lamp', 32, 0, cap=False)
        K.lathe([(12.2, 33), (14, 31), (17, 21), (20, 14), (20, 9), (17, 8), (17, 0)], o, POD_DIR, 'dark', 24, .5)
        K.lathe([(17, 7), (19, 5), (19.5, 0)], o, POD_DIR, 'lamp', 16, 0)
        x = V((1, 0, 0)); z = x.cross(POD_DIR)
        for i in range(20):
            a = 2 * PI * i / 20; d = x * math.cos(a) + z * math.sin(a)
            k = K.at(frame_to(o + POD_DIR * 17.5 + d * 48.2, o + POD_DIR * 33 + d * 47.8, d)); k.box((0, 0, 0), (14, 1.6, 1.6), 'black', bevel=0)
        gear(K, u(214, 380, 1010), u(262, 420, 1050), 26, 30, 2)
    both(K, pod)


# ---------- 肩と翼（組み上げた姿） ----------
def build_shoulder(K, F, s):
    joint(K, 'pl_shoulder_L' if s > 0 else 'pl_shoulder_R', F['shoulder'], mirror=s < 0)
    # 肩の関節: 胴へつながる輪の重なり、前を向く円盤、横の大きな円盤
    for i, (D, r) in enumerate(((258, 33), (274, 35), (290, 35), (306, 31))):
        K.lathe([(-3, r * .9), (-2, r), (2, r), (3, r * .9)], u(D, 478, 540), LT, 'tread' if i % 2 else 'dark', 28, .6)
    K.cyl(u(240, 478, 540), u(420, 478, 530), 24, 'dark', 20)
    disc(K, u(372, 425, 506), FWD, 19, 5)
    hull(K, [u(D, s_, v) for D in (322, 400) for s_, v in ((440, 430), (540, 420), (560, 560), (430, 560))], 'dark', 2.5)
    disc(K, u(424, 480, 532), LT, 31, 5)
    # 肩当て（側面図の兜の形）
    c = u(300, 480, 560)
    plate(K, [u(372, 412, 338), u(384, 520, 342), u(424, 604, 402), u(432, 622, 462), u(436, 602, 522), u(446, 566, 482), u(452, 528, 502), u(452, 488, 512), u(446, 382, 488), u(432, 324, 482), u(420, 346, 410), u(444, 430, 392), u(446, 540, 402)],
          [(0, 1, 12, 11), (1, 2, 12), (2, 3, 5, 12), (3, 4, 5), (12, 5, 6), (11, 12, 6, 7), (11, 7, 8), (10, 11, 8, 9), (0, 11, 10)], 6, c, 'yellow', 1.1)
    plate(K, [u(300, 420, 334), u(300, 520, 336), u(384, 520, 340), u(372, 412, 336), u(330, 340, 420), u(420, 344, 410)], [(0, 1, 2, 3), (0, 3, 5, 4)], 6, c, 'yellow2', 1)
    k = K.at(frame_to(u(450, 480, 408), u(451, 480, 444), LT)); k.box((0, 0, 0), (15, 14, 2.4), 'black', bevel=1); k.box((0, 0, 1.2), (3.4, 3.4, 1.6), 'glow', bevel=.6, seg=1)
    # 翼: 付け根から先へ細くなる、薄くて反った刃。前の縁 → 後ろの縁を 4 点で結ぶ
    LE = [u(284, 450, 290), u(430, 532, 446), u(560, 690, 474), u(650, 805, 484), u(740, 925, 496), u(932, 1115, 534)]
    TE = [u(346, 672, 230), u(440, 756, 250), u(562, 836, 302), u(650, 886, 346), u(744, 952, 406), u(934, 1117, 534)]
    RE = [u(330, 676, 318), u(436, 730, 470), u(560, 800, 484), u(650, 872, 490), u(742, 950, 500), u(931, 1114, 538)]
    crown = (8, 10, 8, 6, 3.5, 0); rows = []; back = []; low = []
    for a, b, r, h in zip(LE, TE, RE, crown):
        d = b - a; n = d.cross(V((1, .5, -.4))); n = n if n.z > 0 else -n; n.normalize(); low.append(n)
        rows.append([a, a.lerp(b, .22) + n * h * .8, a.lerp(b, .55) + n * h, b]); back.append([b, b.lerp(r, .5) + V((0, h * .5, 0)), r])
    mid = [(a + b + r) / 3 for a, b, r in zip(LE, TE, RE)]
    ci = lambda m: min(mid, key=lambda q: abs(q.x - m.x))
    panels(K, rows, 4, ci, cu=(2,), cv=(3,), bevel=1.2, gap=.5)
    panels(K, back, 4, ci, cv=(2,), bevel=1.2, gap=.5)
    for i in range(5):      # 中と裏の黒い芯
        q = [LE[i], TE[i], RE[i], LE[i + 1], TE[i + 1], RE[i + 1]]; m = [mid[i]] * 3 + [mid[i + 1]] * 3
        hull(K, [x + (y - x) * .22 for x, y in zip(q, m)], 'dark', .5)
    plate(K, [LE[0], TE[0], RE[0], LE[0].lerp(RE[0], .4) - V((0, 0, 4))], [(0, 1, 2, 3)], 4, mid[1], 'yellow2', 1)
    # 前の縁の厚い面（正面図の下の斜めの面）
    dn = [V((0, 3, -11)), V((1, 6, -23)), V((0, 4, -12)), V((0, 3, -5)), V((0, 2, -3))]
    plate(K, [LE[0], LE[1], LE[1] + dn[1], LE[0] + dn[0]], [(0, 1, 2, 3)], 4, mid[1] + V((0, 10, 0)), 'yellow', .8)
    plate(K, [LE[1], LE[2], LE[3], LE[4], LE[4] + dn[4], LE[3] + dn[3], LE[2] + dn[2], LE[1] + dn[1]], [(0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)], 3, mid[2] + V((0, 20, 0)), 'yellow', .8)
    # 下に重なる黒い羽根 3 枚
    for a, b, tip in ((.30, .95, u(846, 1010, 540)), (.24, .8, u(716, 905, 552)), (.18, .7, u(572, 800, 574))):
        i = LE[1].lerp(LE[2], a) + V((0, 8, -9)); j = RE[1].lerp(RE[2], a) + V((0, 0, -3)); m = i.lerp(j, .5) - V((0, 0, 14)); k_ = LE[1].lerp(tip, .6) + V((0, -2, 1))
        plate(K, [i, j, j.lerp(tip, .62), tip, k_, m, m.lerp(tip, .6)], [(0, 5, 6, 4), (5, 1, 2, 6), (6, 2, 3), (4, 6, 3)], 6, m + V((0, 0, 40)), 'dark', .7)
    # 光: 先の縁の細い線と、付け根側の短い線
    strip(K, LE[4].lerp(LE[5], .12) + V((0, -1, 0)), LE[4].lerp(LE[5], .72) + V((0, -1, .3)), 1.2, 'glow', (.1, -1, .4))
    a = rows[2][0].lerp(rows[2][1], .35); b = rows[1][0].lerp(rows[1][1], .9)
    strip(K, a.lerp(b, .06), a.lerp(b, .42), 1, 'glow', low[1])
    # 翼の付け根の軸と、上の黒い留め具
    hull(K, [u(D, s_, v) for D, s_, v in ((270, 440, 330), (240, 470, 310), (236, 560, 300), (290, 640, 262), (330, 660, 262), (330, 560, 330), (290, 480, 380), (240, 520, 380), (330, 600, 330))], 'dark', 2)
    K.lathe([(-10, 11), (-8, 13), (8, 13), (10, 11)], u(268, 500, 402), V((1, 0, -.35)), 'tread', 18, .8)
    hull(K, [u(D, s_, v) for D, s_, v in ((262, 520, 262), (276, 520, 292), (344, 560, 236), (344, 660, 226), (270, 660, 256), (280, 670, 290), (330, 560, 262))], 'yellow', 1.4)
    hull(K, [rows[0][3] + V(q) for q in ((-1, -6, 2), (10, -4, 2), (14, 6, -2), (-1, 6, -2), (2, 0, 5), (10, 2, 4))], 'dark', .8)


# ---------- 腕（三面図の左腕の立ち姿で書く。右腕は同じ形を写して、関節の行列だけ変える） ----------
def build_uarm(K, F, s):
    joint(K, 'pl_uarm_' + ('L' if s > 0 else 'R'), F['uarm'], mirror=s < 0)
    A = [ring(400 / 2.6, 502 / 2.6, 396 / 2.6, 564 / 2.6, 572 / 2.6), ring(364 / 2.6, 532 / 2.6, 386 / 2.6, 570 / 2.6, 648 / 2.6),
         ring(384 / 2.6, 546 / 2.6, 396 / 2.6, 560 / 2.6, 716 / 2.6), ring(436 / 2.6, 550 / 2.6, 428 / 2.6, 552 / 2.6, 772 / 2.6)]
    core(K, A, .86); ax = lambda m: V((A[1][0].lerp(A[1][6], .5).x + (u(0, 0, 648).z - m.z) * .25, 25, m.z))
    # 前後の継ぎ目で内と外に分ける。内側は短い
    panels(K, [[r[i] for i in range(0, 7)] for r in A], 5, ax, cu=(4,), bevel=1.1, gap=.7)
    panels(K, [[r[i % 12] for i in range(6, 13)] for r in A[:3]], 5, ax, cu=(3,), cv=(1,), bevel=1.1, gap=.7)
    plate(K, [u(500, 400, 570), u(440, 396, 566), u(438, 384, 616), u(470, 382, 632), u(502, 386, 612)], [(0, 1, 2, 3, 4)], 4, u(450, 480, 600), 'yellow2', .8)
    K.cyl(u(400, 480, 530), u(456, 484, 590), 22, 'dark', 18); K.lathe([(-3, 25), (3, 25)], u(436, 482, 566), u(456, 484, 590) - u(400, 480, 530), 'tread', 20, .6)
    # 肘
    e = ELBOW_P; gear(K, u(476, 490, 730), e + V((0, 0, -4)), 24, 26, 3)
    x = LT
    disc(K, e + V((24, 2, -4)), x, 20, 6); disc(K, e + V((-21, 2, -4)), RT, 18, 5)
    K.lathe([(-20, 15), (20, 15)], e + V((0, 2, -4)), x, 'tread', 20, 1)


def build_forearms(K, F):
    for s in (1, -1):
        joint(K, 'pl_forearmL' if s > 0 else 'pl_forearmR', F['farm'], mirror=s < 0); forearm(K, s)
    joint(K, 'pl_forearmR', F['farmR'], mirror=True); rifle(K)


def forearm(K, s):
    q = lambda D0, D1, s0, s1, v, t=0: ring(D0 / 2.6, D1 / 2.6, s0 / 2.6, s1 / 2.6, v / 2.6, tilt=t)
    A = [q(500, 616, 440, 590, 862), q(462, 662, 378, 596, 914), q(470, 684, 368, 578, 986), q(548, 688, 364, 540, 1060), q(590, 668, 362, 502, 1130), q(606, 662, 370, 482, 1206)]
    core(K, A, .86); ax = lambda m: V((510 / 2.6 + (u(0, 0, 900).z - m.z) * .42 + 20, u(0, 470, 0).y, m.z))
    panels(K, [[r[i] for i in range(0, 7)] for r in A], 5, ax, cu=(2, 4), cv=(3,), bevel=1.1, gap=.7)
    panels(K, [[r[i % 12] for i in range(6, 13)] for r in A], 5, ax, cu=(3,), cv=(2, 4), bevel=1.1, gap=.7)
    # 肘を囲む角（外の後ろへ立つ板と、内の縁）
    plate(K, [u(578, 552, 780), u(600, 598, 812), u(652, 606, 890), u(664, 520, 922), u(622, 548, 850)], [(0, 1, 2, 4), (4, 2, 3)], 5, u(540, 470, 880), 'yellow', 1.1)
    plate(K, [u(466, 420, 880), u(456, 540, 872), u(456, 566, 930), u(474, 392, 940)], [(0, 1, 2, 3)], 5, u(560, 480, 920), 'yellow2', .9)
    hull(K, [u(D, s_, v) for D in (520, 596) for s_, v in ((400, 860), (396, 930), (560, 930), (560, 850))], 'dark', 2)
    k = K.at(frame_to(u(610, 366, 1040), u(580, 368, 1078), FWD)); k.box((0, 0, .4), (13, 7, 2), 'black', bevel=.8)
    # 外側の黒い細長い機械と光
    hull(K, [u(658, 500, 842), u(666, 520, 850), u(700, 500, 950), u(768, 470, 1096), u(752, 440, 1130), u(736, 430, 1100), u(690, 450, 960), u(660, 480, 880), u(652, 480, 1000), u(672, 470, 1120), u(700, 420, 980), u(690, 520, 960), u(740, 490, 1100)], 'dark', 1.4)
    strip(K, u(714, 474, 990), u(744, 462, 1066), 1.7, 'glow', (1, -.1, .4))
    hull(K, [u(D, s_, v) for D, s_, v in ((690, 412, 1080), (744, 420, 1090), (690, 480, 1080), (744, 480, 1090), (706, 410, 1196), (760, 416, 1200), (706, 470, 1196), (760, 470, 1200))], 'tread', 1.6)
    # 手首と手（指を曲げた黒い手）
    h = HAND_P; K.cyl(u(640, 430, 1196), u(652, 436, 1250), 12, 'dark', 16); K.lathe([(-2, 14), (2, 14)], u(646, 433, 1226), u(652, 436, 1250) - u(640, 430, 1196), 'steel', 18, .5)
    K.box(h + V((-18, 2, 14)), (24, 36, 30), 'dark', rot=(0, 12, 0), bevel=4); K.box(h + V((-6, 2, 14)), (4, 26, 22), 'tread', rot=(0, 12, 0), bevel=1.4)
    for i in range(4):
        y = -13 + i * 9; o = h + V((-18, y, 4))
        for a, b, w in (((-9, 0, 4), (-19, 0, -16), 11), ((-19, 0, -16), (-13, 0, -36), 10.6), ((-13, 0, -36), (6, 0, -42), 10), ((6, 0, -42), (13, 0, -30), 9)):
            kk = K.at(frame_to(o + V(a), o + V(b), BK)); L = (V(b) - V(a)).length; kk.box((0, 0, 0), (L + 1, w, min(w, 8.6)), 'dark' if w != 10.6 else 'tread', bevel=1.6)
    for a, b in (((-18, -16, 6), (-6, -20, -8)), ((-6, -20, -8), (4, -16, -20))):
        kk = K.at(frame_to(h + V((-16, 0, 0)) + V(a), h + V((-16, 0, 0)) + V(b), FWD)); kk.box((0, 0, 0), ((V(b) - V(a)).length + 2, 7, 7), 'dark', bevel=1.8)


def rifle(K):
    d = (RIFLE_B - RIFLE_A).normalized(); x = V((1, 0, 0)); x = (x - d * x.dot(d)).normalized(); y = d.cross(x)
    if y.y > 0:
        y = -y        # y は前向き
    R = K.at(M(((x.x, -y.x, -d.x, RIFLE_A.x), (x.y, -y.y, -d.y, RIFLE_A.y), (x.z, -y.z, -d.z, RIFLE_A.z), (0, 0, 0, 1))))   # -Z が銃口、-Y が前、+X が外
    L = (RIFLE_B - RIFLE_A).length
    hexa = lambda t, w, h, cx=0, cy=0: [V((cx + a * w / 2, cy + b * h / 2, -t)) for a, b in ((-.5, -1), (.5, -1), (1, -.5), (1, .5), (.5, 1), (-.5, 1), (-1, .5), (-1, -.5))]
    R.loft([hexa(84, 24, 30), hexa(92, 31, 38), hexa(138, 31, 38), hexa(146, 24, 32)], 'dark', th=0, bevel=1)
    R.box((0, -18, -116), (14, 6, 34), 'tread', bevel=1); R.box((0, -20.6, -112), (1.6, 2, 9), 'glow', bevel=.3, seg=1)
    R.loft([hexa(140, 25, 36), hexa(228, 25, 40)], 'tread', th=0, bevel=1)
    R.box((3, -20, -176), (18, 8, 26), 'dark', bevel=1.6); R.box((0, 14, -170), (16, 20, 44), 'dark', rot=(-10, 0, 0), bevel=2)
    R.box((-22, 0, -196), (34, 15, 16), 'dark', bevel=2); R.box((-13, 0, -196), (6, 24, 40), 'tread', bevel=1.4)      # 拳が握る横の握り
    R.box((23, 0, -206), (18, 34, 52), 'dark', bevel=2); R.box((33, 0, -206), (3, 20, 34), 'tread', bevel=1); R.box((24, 0, -238), (12, 20, 16), 'steel', bevel=1.4)
    R.cyl((30, 0, -240), (30, 0, -296), 3.4, 'dark', 10, bevel=.4); R.cyl((32, 0, -294), (10, 0, -294), 3.6, 'dark', 10, bevel=.4)
    R.loft([hexa(222, 26, 38), hexa(230, 33, 46), hexa(296, 31, 44), hexa(304, 24, 36)], 'dark', th=0, bevel=1)
    R.box((0, -22.5, -262), (13, 3, 50), 'tread', bevel=.8); R.box((0, -24.4, -252), (1.6, 1.6, 17), 'glow', bevel=.3, seg=1)
    R.loft([hexa(300, 24, 36), hexa(334, 26, 38)], 'tread', th=0, bevel=1)
    R.box((-18, 0, -326), (8, 26, 104), 'dark', bevel=1.6); R.box((-23, 0, -326), (2, 12, 70), 'tread', bevel=.6)
    R.loft([hexa(326, 28, 40), hexa(336, 33, 44), hexa(430, 30, 40), hexa(526, 23, 30), hexa(532, 18, 24)], 'dark', th=0, bevel=1)
    R.loft([hexa(338, 13, 6, 0, -20), hexa(430, 12, 6, 0, -18.4), hexa(518, 9, 5, 0, -14)], 'tread', th=0, bevel=.7)
    R.box((0, -23.6, -374), (1.5, 1.6, 48), 'glow', rot=(1.2, 0, 0), bevel=.3, seg=1)
    for t in (440, 462, 484, 506):
        R.box((0, 0, -t), (30 - (t - 430) * .066, 12, 5), 'steel', bevel=.8, seg=1)
    R.cyl((0, 0, -528), (0, 0, -L), 7.6, 'dark', 16, bevel=.8); R.lathe([(0, 9), (10, 9)], (0, 0, -L + 14), DN, 'steel', 16, .6); R.lathe([(0, 4.6), (1, 4.6)], (0, 0, -L - .4), DN, 'black', 12, 0)


def build_blade(K, F):
    joint(K, 'pl_blade', F['blade'])
    # 側面図で幅の広い、薄い刃。(縦, 前の縁, 後ろの縁, 中心の横, 厚みの半分)
    S = [(430, 150, 184, 298, 5), (468, 118, 190, 303, 8), (540, 109, 178, 312, 9.5), (596, 102, 162, 321, 9), (700, 89, 126, 343, 6.5), (780, 83, 98, 362, 3.4), (817, 81.5, 83.5, 371.5, .6)]; TW = (12, 17, 20, 19, 13, 5, .3)
    ks = (0, .30, .44, 1)
    for sg in (1, -1):
        G = [[p(d + (2 * k - 1) * w + (sg * h if k not in (0, 1) else sg * .5), a + (b - a) * k, r + (0 if r != 430 else 14 * abs(k - .4))) for k in ks] for (r, a, b, d, h), w in zip(S, TW)]
        c = lambda m, sg=sg: m - V((sg * 40, 0, 0))
        panels(K, [r[0:2] for r in G], 3, c, bevel=.7, gap=.3)
        panels(K, [r[2:4] for r in G], 3, c, cv=(3,), bevel=.7, gap=.3)
        for i in range(len(S) - 1):       # 刃の中央の黒い溝
            hull(K, [G[i + j][k] - V((sg * e, 0, 0)) for j in (0, 1) for k in (1, 2) for e in ((1.4, 4) if i < 5 else (1, 1.6))], 'dark', .3)
        f = lambda t, i: G[i][1].lerp(G[i][2], .5).lerp(G[i + 1][1].lerp(G[i + 1][2], .5), t)
        for i, t0, t1 in ((1, .55, .68), (1, .78, .88), (2, .02, .3), (2, .42, .62), (2, .74, .96), (3, .1, .22)):
            strip(K, f(t0, i) - V((sg * 1.2, 0, 0)), f(t1, i) - V((sg * 1.2, 0, 0)), 1.4, 'glow', (sg, -.4 * sg, .25), .8, bed=False)
    # 根元の黒い台と、外に重なる白い板
    hull(K, [p(d, s_, r) for d, s_, r in ((268, 150, 424), (294, 150, 420), (268, 188, 430), (276, 150, 520), (276, 180, 520), (280, 188, 424), (296, 188, 424), (300, 130, 500), (314, 130, 500), (300, 180, 500), (314, 180, 500), (310, 150, 548), (320, 160, 548))], 'dark', 1.6)
    plate(K, [p(308, 180, 432), p(300, 154, 436), p(308, 126, 470), p(322, 136, 540), p(338, 158, 592), p(340, 180, 540), p(326, 190, 466), p(328, 156, 480)],
          [(0, 1, 7), (1, 2, 7), (2, 3, 7), (3, 4, 5, 7), (5, 6, 7), (6, 0, 7)], 5, p(290, 156, 500), 'yellow', 1)


# ---------- 脚（三面図の立ち姿） ----------
def build_thigh(K, F, s):
    joint(K, 'pl_thigh_' + ('L' if s > 0 else 'R'), F['thigh'], mirror=s < 0)
    K.lathe([(-26, 0), (-20, 20), (0, 27), (20, 20), (26, 0)], HIP_P, LT, 'dark', 20, 0)
    A = [ring(46, 146, 112, 214, 474), ring(48, 158, 112, 218, 510), ring(68, 163, 110, 220, 556), ring(98, 163, 106, 217, 594), ring(112, 160, 106, 212, 612)]
    core(K, A, .84); ax = lambda m: V((96 + (585 - m.z) * .3, -8, m.z))
    panels(K, [[r[i] for i in range(1, 6)] for r in A[:4]], 6, ax, cu=(2,), bevel=1.2, gap=.8)                 # 外
    panels(K, [[r[i % 12] for i in range(7, 12)] for r in A], 6, ax, cu=(3,), cv=(2,), bevel=1.2, gap=.8)       # 内
    panels(K, [[r[i % 12] for i in range(11, 14)] for r in A[:3]], 6, ax, bevel=1.2, gap=.8)                    # 前
    panels(K, [[r[i] for i in range(5, 8)] for r in A[:3]], 6, ax, bevel=1.2, gap=.8, mat='yellow2')             # 後ろ
    # 内ももの前に重なるとがった板（正面図）
    plate(K, [p(50, 96, 488), p(44, 130, 500), p(78, 104, 570), p(96, 104, 606), p(110, 100, 616), p(114, 92, 576), p(80, 80, 520)], [(0, 1, 2, 6), (6, 2, 3, 5), (3, 4, 5)], 5, p(110, 170, 550), 'yellow', 1.1)
    # 膝の上の黒い機械と、膝の左右の円盤
    gear(K, p(128, 150, 560), KNEE_P + V((-4, -4, 4)), 34, 34, 4)
    hull(K, [p(d, s_, r) for d in (112, 152) for s_, r in ((112, 566), (108, 590), (150, 606), (160, 560))], 'dark', 2)
    k = KNEE_P
    K.lathe([(-38, 21), (30, 21)], k, LT, 'tread', 24, 1.2)
    disc(K, k + V((27, -3, -3)), LT, 28, 6); disc(K, k + V((-39, -3, -3)), RT, 26, 6)
    for i in range(3):
        K.box(k + V((-2, 26, 14 - i * 15)), (22, 14, 12), 'dark' if i % 2 == 0 else 'tread', bevel=2)


def build_shin(K, F, s):
    joint(K, 'pl_shin_' + ('L' if s > 0 else 'R'), F['shin'], mirror=s < 0); K.T = K.T @ M.Translation((-4, 0, 0))
    ax = lambda m: V((139 + (464 - m.z) * .13, 36, m.z)); c = ax(V((0, 0, 380)))
    # 黒い骨: ふくらはぎの中の機械、すねの後ろの筒
    gear(K, p(142, 194, 660), p(162, 214, 770), 44, 40, 4)
    hull(K, [p(d, s_, r) for d, s_, r in ((112, 160, 660), (170, 160, 660), (116, 236, 680), (172, 236, 680), (124, 160, 770), (184, 160, 770), (134, 240, 750), (184, 240, 750), (160, 170, 800), (184, 220, 800))], 'dark', 2.4)
    gear(K, p(164, 220, 768), p(182, 218, 886), 36, 26, 5, .9)
    piston(K, p(160, 236, 745), p(180, 232, 892), 8, 'dark', 'steel')
    for x in (-11, 11):
        K.tube([p(164 + x, 232, 760), p(170 + x, 236, 820), p(180 + x, 226, 890)], 2.4, 'rubber', 8, 4)
    K.box(p(150, 240, 716), (34, 10, 50), 'tread', rot=(-4, 8, 0), bevel=2.4)
    # 膝当て（上）: 中央に稜線、上は平らで下へ向かって前へ出る
    plate(K, [p(154, 152, 585), p(125, 152, 589), p(118, 156, 626), p(144, 134, 661), p(166, 134, 659), p(169, 152, 632), p(139, 142, 588), p(152, 124, 640)],
          [(6, 1, 2, 7), (0, 6, 7, 5), (2, 3, 7), (7, 3, 4), (7, 4, 5)], 6, c + V((0, 0, 80)), 'yellow', 1.1)
    K.box(p(154, 128, 650), (6, 4, 7), 'black', bevel=.8)
    # 膝当て（下）: V 字にとがる長い板（側面図でいちばん前）
    plate(K, [p(172, 156, 634), p(116, 160, 630), p(112, 162, 660), p(160, 144, 748), p(174, 144, 748), p(180, 158, 712), p(180, 164, 644), p(152, 130, 652), p(162, 120, 726), p(134, 150, 700)],
          [(1, 2, 9, 7), (9, 3, 8, 7), (0, 7, 8, 5, 6), (8, 3, 4), (8, 4, 5), (1, 7, 0)], 6, c + V((0, 0, 40)), 'yellow', 1.1)
    # V 字の溝（黒）と細い光
    hull(K, [p(d, s_, r) for d, s_, r in ((108, 164, 668), (186, 164, 668), (112, 176, 668), (184, 176, 668), (152, 150, 770), (182, 150, 770), (168, 150, 786), (168, 180, 790))], 'dark', 1.4)
    strip(K, p(127, 155.5, 696), p(138, 151, 717), 1.2, 'glow', (-.6, -1, 0)); strip(K, p(183, 159, 702), p(183, 157, 713), 1.1, 'glow', (.6, -1, 0))
    K.box(p(168, 149, 758), (3, 2.4, 5), 'glow', bevel=.5, seg=1)
    # すねの前の殻: 細くくびれて、足首へまた広がる
    rows = [[p(114, 200, 686), p(112, 172, 684), p(132, 158, 736), p(168, 154, 790), p(186, 158, 760), p(196, 172, 730), p(200, 200, 730)],
            [p(128, 203, 790), p(132, 178, 790), p(146, 164, 790), p(170, 156, 796), p(188, 164, 790), p(198, 178, 790), p(202, 203, 790)],
            [p(150, 204, 846), p(150, 184, 844), p(160, 172, 842), p(178, 166, 842), p(194, 172, 842), p(203, 184, 844), p(204, 204, 846)],
            [p(158, 206, 888), p(158, 184, 888), p(168, 168, 888), p(188, 160, 884), p(206, 166, 888), p(214, 184, 888), p(214, 206, 888)]]
    panels(K, rows, 5, ax, cu=(3,), cv=(1,), bevel=1.2, gap=.5)
    for a in ([p(158, 200, 890), p(158, 182, 890), p(167, 168, 890), p(182, 163, 891), p(174, 160, 922), p(164, 176, 940), p(159, 196, 926)],
              [p(214, 200, 890), p(214, 182, 890), p(207, 166, 890), p(200, 161, 891), p(216, 152, 912), p(219, 176, 936), p(216, 196, 922)]):
        plate(K, a, [(0, 1, 5, 6), (1, 2, 3, 4, 5)], 5, p(188, 200, 910), 'yellow', 1.1)
    K.box(p(190, 160, 884), (12, 5, 9), 'dark', bevel=1.2)
    # ふくらはぎ: 外と内の大きな貝殻形の板（後ろへ回り込む）
    O = [(182, 166, 690), (190, 180, 668), (194, 236, 646), (202, 268, 706), (190, 252, 784), (204, 236, 752), (208, 216, 728), (206, 204, 748), (201, 203, 798), (199, 164, 792), (203, 164, 724), (208, 194, 706), (170, 250, 690), (178, 262, 748)]
    I = [(112, 166, 690), (102, 180, 670), (94, 236, 646), (82, 268, 706), (110, 250, 790), (88, 236, 752), (90, 216, 726), (100, 204, 748), (128, 203, 798), (130, 165, 792), (104, 165, 724), (92, 194, 704), (126, 252, 690), (120, 264, 750)]
    fs = [(0, 1, 11, 10), (1, 2, 6, 11), (2, 3, 5, 6), (3, 4, 5), (10, 11, 6, 7), (10, 7, 8, 9), (2, 12, 3), (12, 13, 3), (3, 13, 4)]
    for q in (O, I):
        plate(K, [p(*v) for v in q], fs, 5, ax(p(0, 0, 720)) + V((0, 6, 0)), 'yellow', 1.2)
    for d in (206, 98):      # 横の抜けから見える黒い機械
        K.box(p(d + (-10 if d > 150 else 12), 220, 760), (10, 26, 46), 'tread', bevel=3)
    strip(K, p(102, 207, 750), p(110, 206, 766), 1.2, 'glow', (-1, -.4, 0))
    hull(K, [p(d, s_, r) for d in (170, 206) for s_, r in ((176, 876), (232, 876), (178, 912), (232, 912), (196, 932), (222, 932))], 'dark', 2)
    # 足首の上の小さな板
    for d in (208, 156):
        plate(K, [p(d, 204, 890), p(d + (3 if d > 180 else -3), 213, 866), p(d - (4 if d > 180 else -4), 238, 877), p(d, 230, 904), p(d, 205, 909)], [(0, 1, 2, 3, 4)], 5, p(183, 210, 890), 'yellow', 1)
    hull(K, [p(d, s_, r) for d in (170, 200) for s_, r in ((240, 872), (255, 884), (242, 918), (226, 910))], 'dark', 1.6)


def build_foot(K, F, s):
    """足（水平のまま動く）。とがったつま先が外を向き、かかとが高い。地面は縦 1095。"""
    joint(K, 'pl_foot_' + ('L' if s > 0 else 'R'), F['foot'], mirror=s < 0); K.T = K.T @ M.Translation((-3, 0, 0)); a = p(188, 214, 938); c = p(208, 180, 1010)
    # 足首: 円盤 2 枚と黒い節
    K.lathe([(-20, 17), (20, 17)], a, LT, 'tread', 22, 1); disc(K, a + V((19, 0, 0)), LT, 22, 5); disc(K, a + V((-19, 0, 0)), RT, 21, 5)
    gear(K, a + V((2, -6, -4)), p(214, 158, 1040), 26, 24, 4); gear(K, a + V((2, 8, -6)), p(200, 238, 1040), 26, 28, 3)
    hull(K, [p(d, s_, r) for d, s_, r in ((196, 196, 946), (222, 196, 946), (190, 160, 1010), (240, 160, 1010), (196, 186, 1052), (240, 186, 1052), (196, 152, 1056), (246, 152, 1056), (214, 126, 1056), (240, 126, 1056), (206, 150, 976), (232, 150, 976))], 'dark', 2)
    # 甲の板 2 枚: 足首からつま先へ細く下がる
    plate(K, [p(219, 164, 929), p(189, 168, 931), p(178, 180, 964), p(187, 158, 996), p(210, 136, 1010), p(236, 134, 1010), p(240, 156, 966), p(205, 150, 944), p(221, 124, 1006)],
          [(0, 1, 7), (1, 2, 7), (2, 3, 4, 8, 7), (0, 7, 8, 5, 6)], 5, c, 'yellow', 1.1)
    plate(K, [p(188, 154, 1000), p(210, 132, 1008), p(238, 130, 1008), p(246, 138, 1004), p(247, 103, 1046), p(230, 93, 1052), p(216, 101, 1054), p(222, 120, 1010)],
          [(0, 1, 7, 6), (7, 2, 3, 4), (7, 4, 5), (7, 5, 6)], 5, c + V((10, -20, -30)), 'yellow', 1.1)
    K.box(p(220, 129, 1000), (7, 6, 11), 'black', rot=(-40, 0, -14), bevel=1)
    # つま先: 二つに割れた黒い爪
    hull(K, [p(*q) for q in ((260, 55, 1092), (253, 55, 1094), (251, 92, 1050), (240, 94, 1052), (257, 118, 1056), (240, 120, 1094), (257, 120, 1094))], 'dark', 1)
    hull(K, [p(*q) for q in ((245, 57, 1094), (238, 58, 1094), (237, 92, 1052), (222, 96, 1056), (212, 116, 1094), (212, 112, 1062), (234, 120, 1094))], 'dark', 1)
    K.box(p(236, 92, 1064), (12, 16, 10), 'black', rot=(0, 0, -14), bevel=1)
    # つま先の横の板（内側に短い光）と靴底
    I = [p(214, 98, 1057), p(194, 150, 1040), p(188, 167, 1062), p(194, 150, 1086), p(212, 100, 1088)]; O = [p(255, 98, 1057), p(248, 150, 1040), p(243, 167, 1062), p(248, 150, 1086), p(256, 100, 1088)]
    for q in (I, O):
        plate(K, q, [(0, 1, 2, 3, 4)], 5, p(226, 130, 1070), 'yellow', 1)
    strip(K, p(206, 116, 1065), p(199, 134, 1061), 1.6, 'glow', (-1, -.3, 0))
    hull(K, [p(d, s_, r) for d, s_, r in ((198, 150, 1080), (250, 150, 1080), (214, 100, 1084), (258, 100, 1084), (206, 150, 1095), (248, 150, 1095), (216, 96, 1095), (256, 96, 1095))], 'dark', 1)
    # くるぶしの左右の大きな板（下へ開く）
    for q, a_, b_ in (([p(226, 256, 920), p(240, 259, 964), p(246, 217, 1026), p(241, 198, 1033), p(234, 195, 976), p(244, 222, 982)], p(206, 222, 962), p(231, 222, 972)),
                      ([p(143, 256, 916), p(138, 259, 962), p(156, 220, 1024), p(171, 199, 1032), p(168, 195, 976), p(151, 222, 978)], p(174, 222, 962), p(164, 222, 970))):
        plate(K, q, [(0, 1, 5), (1, 2, 5), (2, 3, 4, 5), (0, 5, 4)], 5, p(191, 222, 980), 'yellow', 1.1)
        K.cyl(a_, b_, 9, 'dark', 12)
    K.T = K.T @ M.Translation((-7, 0, 0))
    # かかとの板（背面図）: 下が割れて、中の青い光が見える
    plate(K, [p(182, 256, 942), p(210, 256, 942), p(232, 258, 976), p(238, 260, 1044), p(214, 282, 1012), p(186, 282, 1012), p(168, 260, 1046), p(163, 258, 990), p(184, 272, 972), p(209, 272, 972)],
          [(0, 1, 9, 8), (8, 9, 4, 5), (1, 2, 3, 4, 9), (0, 8, 5, 6, 7)], 5, p(199, 220, 1000), 'yellow', 1.1)
    hull(K, [p(d, s_, r) for d, s_, r in ((176, 216, 1020), (224, 216, 1020), (170, 208, 1050), (228, 208, 1050), (178, 262, 1010), (220, 262, 1010), (172, 262, 1060), (228, 262, 1060), (180, 214, 1078), (220, 214, 1078), (182, 250, 1080), (220, 250, 1080))], 'dark', 2)
    hull(K, [p(d, s_, r) for d in (166, 178) for s_, r in ((216, 1052), (250, 1050), (254, 1072), (240, 1084), (218, 1082))] , 'dark', 1.4)
    hull(K, [p(d, s_, r) for d in (222, 236) for s_, r in ((216, 1052), (250, 1050), (254, 1072), (240, 1084), (218, 1082))], 'dark', 1.4)
    strip(K, p(199, 266, 1018), p(199, 266, 1042), 2.4, 'lamp', BK); strip(K, p(191, 266, 1054), p(207, 266, 1054), 2.6, 'lamp', BK)


HEEL_LOCAL = V((21, 50, -ANKLE_P.z + 40))


def build():
    MT = mats()
    K = Kit(); F = frames()
    build_head(K, F); build_torso(K, F); build_pelvis(K, F); build_forearms(K, F); build_blade(K, F)
    for s in (1, -1):
        build_shoulder(K, F, s); build_uarm(K, F, s); build_thigh(K, F, s); build_shin(K, F, s); build_foot(K, F, s)
    K.T = M.Identity(4); K.flip = False
    finalize(K, MT, KPX, {}, 'pl_', sharp=24, flat=1)


def layout():
    """三面図の立ち姿（ゲームの座標）。右は鏡写し。"""
    F = frames(); r = lambda m: MIR @ m @ MIR
    out = [('pl_pelvis', [F['pelvis']]), ('pl_torso', [F['torso']]), ('pl_head', [F['head']]),
           ('pl_shoulder_L', [F['shoulder']]), ('pl_shoulder_R', [r(F['shoulder'])]),
           ('pl_forearmL', [F['farm']]), ('pl_forearmR', [r(F['farmR'])]), ('pl_blade', [F['blade']])]
    out += [('pl_uarm_L', [F['uarm']]), ('pl_uarm_R', [r(F['uarmR'])])]
    for n in ('thigh', 'shin', 'foot'):
        out += [('pl_%s_L' % n, [F[n]]), ('pl_%s_R' % n, [r(F[n])])]
    return out


def js_consts():
    """src/player.js に書く関節の値（親の座標での位置と XYZ の角度）"""
    F = frames(); f = lambda v: '[' + ', '.join('%.3f' % c for c in v) + ']'
    rel = lambda p, c: p.inverted() @ c
    def pr(n, m):
        print('JS', n, 'pos', f(m.to_translation()), 'rot', f(m.to_euler('XYZ')))
    pr('pelvis', F['pelvis']); pr('torso', F['torso']); pr('head', rel(F['torso'], F['head'])); pr('shoulder', rel(F['torso'], F['shoulder']))
    pr('arm', rel(F['torso'], F['uarm'])); pr('elbow(len)', M.Translation((0, -UARM * KPX, 0)))
    pr('armR', rel(F['torso'], F['uarmR'])); print('JS elbowR len %.3f' % (UARM_R * KPX))
    pr('blade', rel(F['farm'], F['blade']))
    mz = px(F['farmR']).inverted() @ RIFLE_B; print('JS muzzle (right forearm, game)', f(V((-mz.x, mz.z, -mz.y)) * KPX))
    pr('hip', F['thigh']); pr('knee', rel(F['thigh'], F['shin'])); pr('ankle', rel(F['shin'], F['foot']))
    print('JS heel game', f(V((HEEL_LOCAL.x, HEEL_LOCAL.z, -HEEL_LOCAL.y)) * KPX))
    print('JS pod nozzle game', f(g(POD_N) - g(PELVIS_O)), 'pod dir', f(V((0, POD_DIR.z, -POD_DIR.y))))
    print('JS lens', 'uarm %.3f farm %.3f blade %.3f' % (UARM * KPX, FARM * KPX, BLADE_LEN * KPX))


PREVIEW = dict(cam_pos=(5.5, 5.0, 10.5), target=(0, 3.0, 0))
