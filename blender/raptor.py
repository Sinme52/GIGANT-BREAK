"""ラプター（猛禽型の空中ボス）。三面図 /mnt/project-files/concept-art/bosses/raptor-{front,side-left,back}-draft.png の画素で組む。
点は p(x, sx, py) で書く: x=体の中心から外への距離（正面図から）, sx=左側面図の横の画素（左が前）, py=三面図の縦の画素。
左右の部品は機体の左側として書き、右は K.flip で写す。全部を立ち姿の位置で書き、最後に関節の位置（J）を引いて部品にする。
役割: yellow=銀の板, yellow2=紺の装甲, grey=黒ずんだ銀, rust=暗い紺, glow=赤い光, lamp=明るい赤。"""
import math
import random
import bmesh
from mathutils import Matrix as M, Vector as V
from kit import Kit
from kitx import RS, onface, piston, hose, finalize, mats as kmats
from skin import sweep
from vesper import cr, lin, grid, shards, leaf, mech, ball, strip, both
from lib import xform

PI = math.pi
KPX = 0.02
AO_DIST = 2.0
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)
SX0, GY = 340, 1195   # 側面図で体の軸になる横の画素、三面図で地面の縦の画素
HD = 40               # 頭の高さ: 側面図と正面図で食い違う。正面から炉心が見えるように、正面図に寄せて側面図より下げる量


def p(x, sx, py):
    return V((x, sx - SX0, GY - py))


P = p


# ---- 関節の位置（画素。左の部品。右は x を反転）。src/bosses/raptor.js へは js_consts() の値を写す ----
J = {
    'body': (0, 340, 560), 'head': (0, 205, 470 + HD), 'cradle': (0, 455, 410), 'core': (0, 462, 347), 'tail': (0, 430, 690),
    'arm': (120, 345, 470), 'fore': (268, 345, 372), 'thruster': (353, 345, 383),
    'fan1': (353, 345, 383), 'fan2': (353, 345, 383), 'fan3': (353, 345, 383),
    'thigh': (140, 345, 690), 'shin': (169, 406, 928), 'foot': (198, 357, 1066),
    'toeF': (229, 318, 1120), 'toeO': (250, 338, 1120), 'toeI': (206, 338, 1120), 'toeB': (226, 380, 1120),
}
PAIRS = ('arm', 'fore', 'thruster', 'fan1', 'fan2', 'fan3', 'thigh', 'shin', 'foot', 'toeF', 'toeO', 'toeI', 'toeB')

COL = dict(yellow=0x9b9a98, yellow2=0x24375f, dark=0x232326, steel=0x5c5b5b, grey=0x55555a, rust=0x1b2742, rubber=0x18181a,
           black=0x0b0b0d, glow=0xff2a18, chrome=0xa9a9ab, tread=0x343336, drill=0x747373, lamp=0xff8a70)


# ---------- 形の道具 ----------
def blade(K, spine, widths, out, mat='yellow', ridge=6, th=5, n=6, ridge_in=None, side=0.0, cuts=0, seed=1):
    """先のとがる軽い板。中央に稜線。ridge_in があれば裏にも稜線を付ける（羽根・刃）。cuts: 斜めの割れ目の数。"""
    o0 = V(out).normalized(); R = random.Random(seed)
    keys = widths if isinstance(widths[0], tuple) else [(i / (len(widths) - 1), w) for i, w in enumerate(widths)]
    def prof(v, x):
        for (a, wa, *da), (b, wb, *db) in zip(keys, keys[1:]):
            a += (da[0] if da else 0) * x; b += (db[0] if db else 0) * x
            if v <= b: return wa + (wb - wa) * max(0, v - a) / max(b - a, 1e-6)
        return keys[-1][1]
    def sec(t, sk=0.0):
        q = []
        for x in (-1, side, 1):
            v = min(max(t + sk * x, 0), 1)
            c = cr(spine, v); d = (cr(spine, min(v + .02, 1)) - cr(spine, max(v - .02, 0))).normalized()
            a = d.cross(o0).normalized(); o = a.cross(d).normalized(); o = o if o.dot(o0) > 0 else -o
            w = max(prof(v, x), .5); k = min(1, w / 9); q.append((c + a * (w * x), o, k))
        (l, o, k), (m, om, km), (r, _, _) = q
        top = m + om * (ridge * km); back = m - om * ((ridge_in if ridge_in is not None else th) * km)
        e = th * .32 * k
        return [l + o * e, top, r + o * e, r - o * e, back, l - o * e]
    ts = [0] + sorted(min(max((i + 1) / (cuts + 1) + R.uniform(-.09, .09), .1), .92) for i in range(cuts)) + [1]
    sk = [0] + [R.choice((-1, 1)) * R.uniform(.02, .045) for _ in range(cuts)] + [0]
    for i in range(cuts + 1):
        t0, t1 = ts[i], ts[i + 1]; g = .004 if cuts else 0; m = max(2, round(n * (t1 - t0)))
        lift = o0 * (R.uniform(-1.2, 1.2) if cuts else 0)
        t = bmesh.new(); rings = []
        us = sorted({j / m for j in range(m + 1)} | {(k[0] + e - t0) / (t1 - t0) for k in keys for e in ((-k[2], 0, k[2]) if len(k) > 2 else (0,)) if t0 + .012 < k[0] + e < t1 - .012})
        for u in us:
            tt = t0 + (g if i else 0) + (t1 - t0 - (g if i else 0) - (g if i < cuts else 0)) * u
            rings.append([t.verts.new(q + lift) for q in sec(tt, sk[i] * (1 - u) + sk[i + 1] * u)])
        for A, B in zip(rings, rings[1:]):
            for a in range(6):
                b = (a + 1) % 6; t.faces.new((A[a], A[b], B[b], B[a]))
        t.faces.new(list(reversed(rings[0]))); t.faces.new(rings[-1])
        K.add(t, mat, 0)


def scales(K, f, us, vs, w, l, mat, out, seed=1, lift=5, th=5, jit=.18, ridge=5, skip=None, stag=.5, tilt=5, drop=.1):
    """曲面 f(u, v)（v が増えるほど毛先の向き）の上に、とがった板を瓦のように重ねる。mat は材質か (u, v, 乱数)→材質。"""
    R = random.Random(seed)
    for j, v in enumerate(vs):
        for i, u in enumerate(us):
            uu = u + (stag * (us[1] - us[0]) if j % 2 and len(us) > 1 else 0) + R.uniform(-.1, .1) * (us[1] - us[0] if len(us) > 1 else 0)
            if skip and skip(uu, v):
                continue
            c = f(uu, v); e = 1e-2
            g = (f(uu, v + e) - f(uu, v - e)); g = g.normalized() if g.length > 1e-6 else V(DN)
            o = V(out(c)); a = f(uu + e, v) - f(uu - e, v); nn = a.cross(g)
            nn = nn.normalized() if nn.length > 1e-6 else o.normalized(); nn = nn if nn.dot(o) > 0 else -nn
            L = l * R.uniform(1 - jit, 1 + jit); W = w * R.uniform(1 - jit, 1 + jit) / 2
            c = c + nn * lift; q = c + g * (L * .45) + nn * (tilt * .7); z = c + g * L + nn * tilt * .4 + a.normalized() * R.uniform(-.1, .1) * L
            m = mat(uu, v, R) if callable(mat) else mat
            if R.random() < drop:                      # 板の抜けた所: 奥の金具が見える
                k = onface(K, c - nn * 3, nn, g); k.box((0, 0, 0), (W * 1.3, L * .5, 8), 'dark', bevel=2, seg=1)
                for y in (-.14, 0, .14): k.box((0, y * L, 4), (W * 1.0, 4, 4), 'steel', bevel=1, seg=1)
                k.bolt((W * .5, L * .2, 3), UP, 2.6, 'steel'); continue
            blade(K, [c - g * (L * .2) - nn * 3, c + g * (L * .12) + nn * (tilt * .5), q, z], [(0, W * .62), (.3, W), (.62, W * .94), (1, .5)], nn, m, ridge * R.uniform(.7, 1.5), th, 7)


def tube_surface(tab, sq=2.4):
    """tab = [(py, 中心 x, 半幅, 前の sx, 後ろの sx)]。f(角度の割合 u, 高さの割合 v): u 0=前, .25=外(+x), .5=後ろ, .75=内"""
    def f(u, v):
        a = 2 * PI * u; py, cx, w, fr, bk = (cr([t[i] for t in tab], v) for i in range(5))
        s, c = math.sin(a), math.cos(a); r = lambda k: math.copysign(abs(k) ** (2 / sq), k)
        return p(cx + w * r(s), (fr + bk) / 2 - (bk - fr) / 2 * r(c), py)
    return f


def core_loft(K, tab, mat='dark', k=.9, bevel=2):
    K.loft([RS(cx, w * k, (fr + bk) / 2 - (bk - fr) / 2 * k - SX0, (fr + bk) / 2 + (bk - fr) / 2 * k - SX0, GY - py) for py, cx, w, fr, bk in sorted(tab, reverse=True)], mat, th=0, bevel=bevel)


def web(K, c, r, rr, mat, nlon=8, nlat=5):
    """球の表面を走る光のひび。"""
    R = random.Random(5)
    for i in range(nlon):
        a = PI * i / nlon + R.uniform(-.1, .1)
        K.tube([c + V((math.cos(a) * math.sin(b), math.cos(b), math.sin(a) * math.sin(b))) * r for b in [2 * PI * k / 16 for k in range(17)]], rr, mat, 4, 1)
    for j in range(1, nlat + 1):
        b = PI * j / (nlat + 1)
        K.tube([c + V((math.cos(a) * math.sin(b), math.cos(b), math.sin(a) * math.sin(b))) * r for a in [2 * PI * k / 20 for k in range(21)]], rr, mat, 4, 1)


# ---------- 胴 ----------
BODY = [(414, 0, 90, 256, 418), (446, 0, 112, 214, 448), (492, 0, 114, 184, 466), (548, 0, 104, 180, 470), (604, 0, 88, 216, 466), (655, 0, 66, 264, 444), (706, 0, 46, 286, 428), (758, 0, 28, 312, 415)]


def taper(py):
    """胸から腰へ V 字に細くなる割合（正面図）。胴の板の横の位置に掛ける。"""
    return lin([1, 1, .93, .83, .72, .64, .58], min(max((py - 440) / 318, 0), 1))


def build_body(K):
    K.bone = 'rap_body'
    p = lambda x, sx, py: P(x * taper(py), sx, py)
    core_loft(K, BODY, 'dark', .86)
    f = tube_surface(BODY); ctr = lambda q: V((q.x, q.y - 0, 0)) + V((0, 0, .15)) * 0
    out = lambda q: V((q.x * 1.0, q.y + 15, 0))
    rows = [.03 + .068 * i for i in range(13)]

    def side(s):
        def col(u, v, R):
            if u > .33:                                  # 背: 紺のうろこ、下の方に銀
                return 'yellow2' if R.random() < (.86 if v < .6 else .5) else R.choice(['yellow', 'grey'])
            if u > .19:                                  # 脇: 銀と黒ずんだ銀
                return R.choice(['yellow', 'yellow', 'grey', 'drill', 'yellow2'])
            return R.choice(['yellow2', 'yellow2', 'grey', 'yellow2']) if v < .36 else R.choice(['yellow', 'grey', 'grey', 'drill', 'yellow2'])
        scales(K, f, [.04 + .052 * i for i in range(9)], rows, 46, 58, col, out, seed=20 + s, lift=5, th=6, ridge=6, tilt=9, drop=.12)
        # 胸の左右を下る赤い光の筋
        for i, (x, sx, py) in enumerate(((40, 190, 638), (32, 210, 670))):
            strip(K, p(x, sx + 25, py), p(x - 12, sx + 41, py + 30), 3, 'glow', (.4, -1, 0), 5)
        # 胸の両わきの大きな紺の板（首のつけ根から）
        leaf(K, [p(66, 232, 420), p(88, 204, 462), p(90, 178, 526), p(68, 182, 592)], [16, 27, 24, 3], (.55, -1, .1), 'yellow2', 12, 3, 9, seed=31 + s)
        leaf(K, [p(96, 256, 414), p(112, 226, 458), p(116, 204, 526), p(106, 206, 586)], [15, 25, 22, 3], (1, -.5, .1), 'yellow2', 11, 3, 9, seed=32 + s)
        leaf(K, [p(108, 230, 500), p(116, 218, 560), p(104, 226, 630)], [20, 27, 3], (1, -.7, 0), 'yellow', 9, 2, 8, seed=33 + s)
        leaf(K, [p(78, 194, 560), p(76, 210, 620), p(56, 246, 690)], [18, 25, 3], (.6, -1, 0), 'yellow', 9, 2, 8, seed=34 + s)
        leaf(K, [p(100, 236, 600), p(94, 252, 660), p(66, 282, 740)], [22, 27, 3], (1, -.5, 0), 'grey', 9, 2, 8, seed=35 + s)
        leaf(K, [p(62, 252, 660), p(52, 278, 716), p(30, 302, 786)], [16, 22, 2], (.5, -1, 0), 'yellow', 8, 2, 7, seed=36 + s)
        # 肩を受ける板（首の後ろから炉心の台へ）
        leaf(K, [p(86, 290, 410), p(112, 330, 410), p(116, 392, 424), p(108, 440, 452)], [20, 30, 28, 6], (.5, 0, 1), 'yellow2', 9, 3, 8, seed=37 + s)
        # 腰: 尾の両わきへ下がる板
        leaf(K, [p(78, 420, 620), p(82, 430, 680), p(60, 438, 750)], [22, 26, 4], (1, .5, 0), 'yellow', 9, 2, 8, seed=38 + s)
        leaf(K, [p(86, 370, 640), p(82, 380, 700), p(62, 392, 780)], [24, 27, 4], (1, 0, 0), 'grey', 9, 2, 8, seed=39 + s)
        # 脇の配管
        K.tube([p(108, 262, 560), p(112, 290, 590), p(104, 320, 640), p(90, 340, 690)], 7, 'rubber', 8, 4, ribs=['steel'], every=3)
        K.tube([p(110, 286, 540), p(116, 310, 580), p(106, 345, 630), p(92, 366, 690)], 5, 'steel', 8, 4)
        ball(K, P(96, 345, 690), 32)                     # 股関節の受け
        mech(K, P(40, 345, 672), P(118, 345, 690), 26, 26, 3, seed=40 + s, cables=5)
    both(K, side)
    # 胸の中央: 銀の山形の重なりと、紺のとがった先
    for i, (py, sx, w) in enumerate(((566, 170, 40), (606, 198, 42), (650, 236, 36), (690, 268, 28))):
        leaf(K, [p(0, sx + 4, py - 26), p(0, sx, py + 6), p(0, sx + 16, py + 46)], [w, w * .92, 2], (0, -1, .1), 'yellow', 12, 1, 9, seed=41 + i)
    for s in (1, -1):
        strip(K, p(s * 26, 280, 706), p(0, 294, 742), 5, 'glow', (0, -1, 0), 6)
    leaf(K, [p(0, 278, 722), p(0, 292, 766), p(0, 310, 826)], [26, 25, 1], (0, -1, .1), 'yellow2', 12, 2, 9, seed=46)
    strip(K, p(0, 300, 800), p(0, 308, 822), 3, 'glow', (0, -1, 0), 3)
    # 背骨: 紺の節と、腰の銀の板
    for i in range(6):
        py = 432 + i * 31; b = lin([446, 466, 474, 477, 476, 470, 462], i / 6)
        leaf(K, [p(0, b - 2, py - 20), p(0, b + 6, py + 6), p(0, b + 6, py + 40)], [30, 33 - i * 1.5, 3], (0, 1, .1), 'yellow2', 9, 1, 9, seed=50 + i)
    leaf(K, [p(0, 470, 588), p(0, 473, 618), p(0, 460, 652)], [42, 36, 14], (0, 1, 0), 'yellow', 8, 2, 9, seed=57)
    leaf(K, [p(0, 460, 640), p(0, 460, 664), p(0, 452, 694)], [58, 48, 8], (0, 1, .1), 'yellow2', 9, 1, 9, seed=58)
    # 首の後ろから炉心の台までの上面: なだらかに盛り上がる紺の板
    top = grid([[p(-94, 262, 430), p(-58, 240, 420), p(0, 232, 416), p(58, 240, 420), p(94, 262, 430)],
                [p(-106, 320, 422), p(-60, 312, 408), p(0, 308, 403), p(60, 312, 408), p(106, 320, 422)],
                [p(-108, 380, 426), p(-60, 380, 412), p(0, 380, 406), p(60, 380, 412), p(108, 380, 426)],
                [p(-100, 440, 442), p(-58, 446, 428), p(0, 448, 422), p(58, 446, 428), p(100, 440, 442)]])
    shards(K, top, UP, 'yellow2', 4, 3, 9, seed=70, ju=.04, jv=.05, lift=3, back='dark')
    scales(K, top, [.2, .4, .6, .8], [.08, .30, .52], 46, 60, lambda u, v, R: 'yellow2' if R.random() < .7 else R.choice(['yellow', 'grey']), lambda c: V(UP), seed=71, lift=6, ridge=5, tilt=6, drop=0)
    # 骨盤（尾と脚のつけ根）
    K.hull([p(x, sx, py) for x in (-62, 62) for sx, py in ((330, 640), (440, 640), (450, 720), (420, 775), (330, 770))], 'dark', 6)


# ---------- 頭 ----------
SK = [(70, 22, 416, 492), (96, 41, 388, 502), (130, 54, 367, 504), (166, 56, 355, 502), (200, 48, 352, 492), (228, 34, 362, 482)]   # sx, 半幅, 上, 下


def build_head(K):
    K.bone = 'rap_head'
    q = lambda x, sx, py: p(x, sx, py + HD)
    def f(u, v):    # u: 0=右の下 .5=てっぺん 1=左の下, v: 前→後ろ
        sx, w, t, b = (cr([k[i] for k in SK], v) for i in range(4)); a = PI * (1 - u) * 1.16 - PI * .08
        m = (t + b) / 2 + 8
        return q(w * math.copysign(abs(math.cos(a)) ** .85, math.cos(a)), sx, m - (m - t) * math.sin(a) if math.sin(a) > 0 else m - (b - m) * math.sin(a))
    K.loft([[q(w * .84 * math.cos(2 * PI * i / 12), sx, (t + b) / 2 - (b - t) * .42 * math.sin(2 * PI * i / 12)) for i in range(12)] for sx, w, t, b in SK], 'dark', th=0, bevel=1)
    up = lambda c: V((c.x, 0, c.z - (GY - 440 - HD)))
    g = lambda u, v: f(.2 + .6 * u, .02 + .9 * v)
    shards(K, g, up, 'yellow2', 4, 4, 8, seed=61, ev=(.05, .12), lift=3, ku=4, kv=4, back='dark', tilt=2)
    both(K, lambda s: (
        # ほお: 銀の板
        leaf(K, [q(30, 80, 482), q(46, 112, 486), q(54, 158, 480), q(48, 204, 462)], [9, 16, 20, 5], (1, -.1, -.1), 'yellow', 6, 3, 7, seed=62 + s),
        leaf(K, [q(28, 96, 506), q(44, 134, 510), q(46, 176, 506), q(40, 206, 494)], [6, 12, 14, 3], (1, 0, -.4), 'grey', 5, 2, 7, seed=63 + s),
        # 眉（目の上に張り出す紺の板）と、目
        leaf(K, [q(20, 58, 438), q(40, 88, 436), q(55, 124, 426), q(58, 168, 404)], [7, 11, 13, 3], (1, -.25, .7), 'yellow2', 6, 2, 8, seed=64 + s),
        K.hull([q(x, sx, py) for x, sx, py in ((30, 74, 462), (47, 118, 438), (50, 122, 462), (36, 84, 474), (26, 80, 464), (38, 120, 450))], 'black', 1),
        K.hull([q(x, sx, py) for x, sx, py in ((37, 80, 463), (51, 113, 445), (52, 115, 457), (42, 88, 470), (32, 88, 463), (40, 112, 452))], 'glow', 0),
        # 側頭から後ろへ流れる羽冠
        blade(K, [q(50, 150, 400), q(56, 185, 386), q(50, 236, 372)], [10, 15, 1], (1, 0, .3), 'yellow2', 6, 6, 6),
        blade(K, [q(52, 160, 432), q(58, 195, 420), q(54, 244, 404)], [11, 16, 1], (1, 0, .2), 'yellow2', 6, 6, 6),
        blade(K, [q(50, 166, 462), q(56, 200, 456), q(56, 240, 442)], [10, 15, 1], (1, 0, 0), 'yellow', 6, 6, 6),
        blade(K, [q(30, 150, 374), q(36, 186, 364), q(30, 240, 360)], [10, 14, 1], (.6, 0, 1), 'yellow2', 6, 6, 6),
        blade(K, [q(44, 128, 396), q(54, 150, 378), q(56, 184, 364)], [9, 12, 1], (1, -.4, .2), 'yellow2', 6, 6, 5),
        blade(K, [q(16, 150, 368), q(18, 178, 358), q(14, 230, 358)], [9, 13, 1], (.2, 0, 1), 'yellow2', 6, 6, 5),
    ))
    blade(K, [q(0, 128, 372), q(0, 160, 358), q(0, 212, 350)], [8, 13, 1], (0, -.4, 1), 'yellow2', 9, 6, 6)
    # くちばし（上は大きなかぎ形、下は短いあご）
    sweep(K, [q(0, 104, 470), q(0, 70, 470), q(0, 40, 486), q(0, 35, 514), q(0, 47, 546)], [27, 27, 19, 11, .6], [34, 27, 15, 8, .6], 'yellow', up=(1, 0, 0), n=12, sub=5, sq=2.3)
    leaf(K, [q(0, 104, 432), q(0, 74, 446), q(0, 42, 460), q(0, 22, 490)], [20, 15, 9, 3], (0, -.6, 1), 'chrome', 5, 2, 6, seed=66)
    for s in (1, -1): K.lathe([(0, 4), (2, 3), (1, 0)], q(s * 22, 68, 472), (s, 0, 0), 'black', 8, 0)
    sweep(K, [q(0, 164, 500), q(0, 126, 502), q(0, 94, 501), q(0, 74, 498)], [10, 10, 7, 3], [40, 32, 18, 5], 'grey', up=(1, 0, 0), n=10, sub=4)
    # 首
    mech(K, q(0, 178, 470), p(0, 268, 520), 50, 60, 6, seed=67, cables=9)
    both(K, lambda s: (
        blade(K, [p(44, 194, 460), p(56, 216, 510), p(50, 210, 570)], [16, 24, 2], (1, -.3, 0), 'yellow2', 7, 7, 6),
        blade(K, [p(58, 222, 462), p(68, 240, 508), p(64, 232, 562)], [16, 24, 2], (1, 0, 0), 'yellow2', 7, 7, 6),
        blade(K, [p(50, 208, 446), p(60, 236, 434), p(56, 268, 426)], [14, 20, 2], (1, 0, .5), 'yellow2', 7, 7, 6),
        blade(K, [p(22, 178, 506), p(26, 180, 546), p(18, 184, 588)], [14, 19, 1], (.4, -1, 0), 'grey', 6, 7, 6)))
    for i in range(4): K.box(p(0, 180 + i * 3, 522 + i * 18), (34 - i * 3, 18, 13), 'steel' if i % 2 else 'dark', bevel=3)


# ---------- 炉心とそれを抱く枠 ----------
CORE, CR = p(0, 462, 347), 56


def build_core(K):
    K.bone = 'rap_core'
    t = bmesh.new(); bmesh.ops.create_uvsphere(t, u_segments=32, v_segments=18, radius=CR - 1); bmesh.ops.translate(t, vec=CORE, verts=t.verts); K.add(t, 'glow', 0)
    web(K, CORE, CR, 1.1, 'lamp', 6, 6)


def build_cradle(K):
    K.bone = 'rap_cradle'
    c = CORE; arc = lambda r, ax, a0, a1, n: [c + V(ax[0]) * (r * math.cos(a0 + (a1 - a0) * i / n)) + V(ax[1]) * (r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    # 正面と背面から見える大きな輪
    ring = arc(82, (LT, UP), -PI * .18, PI * 1.18, 20)
    K.tube([q + V((0, 6, 0)) for q in ring], 6.5, 'steel', 8, 2)
    K.tube([q * 1 + V((0, 16, 0)) for q in arc(78, (LT, UP), -PI * .15, PI * 1.15, 20)], 3.5, 'dark', 6, 2)
    for i in range(7):
        a = PI * (-.08 + 1.16 * i / 6); o = V((math.cos(a), 0, math.sin(a)))
        K.cyl(c + o * 82 + V((0, 6, 0)), c + o * 60 + V((0, 10, 0)), 4.5, 'dark', 8, bevel=.6)
        onface(K, c + o * 84 + V((0, 6, 0)), o, BK).box((0, 0, 2), (15, 20, 12), 'steel', bevel=2)
    # 後ろへ張り出すかご（縦 3 本、横 1 本）と、前の十字
    for dx, k in ((-26, .9), (0, 1), (26, .9)):
        K.tube([q + V((dx, 0, 0)) for q in arc(72 * k, (BK, UP), -PI * .40, PI * .42, 12)], 4.6, 'steel' if dx else 'dark', 8, 2)
        for a in (-.32, 0, .34): onface(K, c + V((dx, math.cos(a * PI) * 73 * k, math.sin(a * PI) * 73 * k)), (0, math.cos(a * PI), math.sin(a * PI))).box((0, 0, 0), (13, 13, 9), 'dark', bevel=1.6)
    K.tube(arc(74, (LT, BK), 0, PI, 16), 5, 'steel', 8, 2)
    K.tube(arc(70, (LT, FWD), 0, PI, 16), 4, 'steel', 8, 2)
    K.tube(arc(66, (FWD, UP), -PI * .46, -PI * .02, 8), 5, 'steel', 8, 2)
    K.lathe([(-12, 10), (0, 12), (10, 8), (18, 3)], c + V((0, -66, 0)), UP, 'dark', 10, 1)
    for x in (-30, 0, 30): K.tube([c + V((x, 66, -26)), c + V((x * .9, 58, -70)), c + V((x * .7, 30, -118))], 6, 'steel', 8, 3, ribs=['dark'], every=3)
    # 台座
    K.lathe([(-24, 66), (-6, 70), (2, 58), (12, 44)], c + V((0, 0, -72)), UP, 'dark', 20, 2)
    K.lathe([(0, 40), (5, 36), (7, 20)], c + V((0, 0, -60)), UP, 'glow', 20, 0)
    for i in range(10):
        a = 2 * PI * i / 10; o = V((math.cos(a), math.sin(a), 0)); K.box(c + V((0, 0, -72)) + o * 66, (16, 16, 22), 'steel' if i % 2 else 'dark', rot=(0, 0, math.degrees(a)), bevel=2.5)

    def post(s):   # 紺の柱（外の輪郭は正面図の (650,400) (648,345) (698,262) (712,260)）
        out = [(124, 404), (127, 346), (78, 261), (62, 260), (66, 285), (88, 340), (92, 404)]
        for a, b in (((0, 1, 2, 3, 4, 5, 6)),) and ((440, 470),):
            K.hull([p(x, sx, py) for x, py in ((124, 404), (122, 346), (90, 340), (92, 404)) for sx in (a - 8, b + 14)], 'yellow2', 4)
            K.hull([p(x, sx, py) for x, py in ((121, 348), (76, 261), (63, 260), (68, 288), (92, 344)) for sx in (a + 2, b + 6)], 'yellow2', 4)
        leaf(K, [p(122, 455, 402), p(121, 455, 354), p(98, 455, 302), p(72, 455, 264)], [21, 22, 16, 4], (1, 0, .4), 'yellow2', 6, 3, 7, seed=71 + s)
        K.hull([p(x, sx, py) for x, py in ((86, 392), (92, 340), (74, 300), (70, 300), (82, 345), (76, 392)) for sx in (446, 470)], 'dark', 1.5)
        for a, b in (((84, 384), (88, 346)), ((87, 338), (76, 312))): strip(K, p(a[0] - 7, 452, a[1]), p(b[0] - 7, 452, b[1]), 3, 'glow', (-.5, -1, 0), 4); strip(K, p(a[0] - 7, 466, a[1]), p(b[0] - 7, 466, b[1]), 3, 'glow', (-.5, 1, 0), 4)
        for py in (322, 372): K.cyl(p(96, 458, py), p(74, 466, py + 4), 6, 'dark', 10)
        K.box(p(98, 456, 408), (46, 60, 18), 'dark', bevel=4)
    both(K, post)


# ---------- 尾 ----------
TAIL = [(0, 690, 1037, 28, 0), (77, 574, 990, 26, -1), (130, 797, 1000, 26, 1), (206, 858, 905, 25, 0), (277, 793, 824, 23, 1)]


def feather(K, a, b, w, out, seed=1, mat='yellow', dk='grey', cover=.42, glow=True, ridge=8, bow=(0, 0, 0), cuts=4):
    """刀のような羽根。両面に稜線。根元は黒ずんだ割れ板が重なり、赤い光の筋が走る。"""
    a, b, o = V(a), V(b), V(out).normalized(); m = a.lerp(b, .5) + V(bow); d = (b - a); L = d.length; R = random.Random(seed)
    blade(K, [a, m, b], [(0, w * .5), (.3, w * .92), (.70, w * 1.04, .045), (1, .6)], o, mat, ridge, 5, 14, ridge_in=ridge, cuts=cuts, seed=seed)
    g = d.normalized(); x = g.cross(o).normalized()
    for sd in (1, -1):
        oo = o * sd
        for i, (t, l, k, off) in enumerate(((0, .30, .9, 0), (.12, .24, .55, -.45), (.17, .28, .5, .45), (.06, .22, .5, .55))):
            if t + l > cover + .06: l = cover + .06 - t
            c = a + d * t + x * (off * w * .85) + V(bow) * (4 * t * (1 - t)) + oo * (ridge * .75 + i * .6); e = c + d * l + x * (R.uniform(-.2, .2) * w)
            blade(K, [c, c.lerp(e, .55) + oo * 3, e], [w * k * .8, w * k, 1], oo, dk if i else ('dark' if R.random() < .3 else dk), 3, 4, 4)
        if glow:
            c = a + d * (.13 + R.uniform(0, .05)) + x * (w * .12) + oo * (ridge + 5) + V(bow) * .5
            strip(K, c - oo * 3, c + d * R.uniform(.10, .18) - oo * 3, 2.4, 'glow', oo, 4)


def build_tail(K):
    K.bone = 'rap_tail'
    base = p(0, 436, 690)
    K.hull([p(x, sx, py) for x, sx, py in ((-56, 420, 650), (56, 420, 650), (-50, 470, 660), (50, 470, 660), (-44, 500, 720), (44, 500, 720), (-40, 440, 768), (40, 440, 768), (-60, 415, 720), (60, 415, 720))], 'dark', 5)
    for i, (x, sx, py, w, k) in enumerate(TAIL):
        for s in ((1, -1) if x else (1,)):
            tip = p(s * x, sx, py); r0 = p(s * x * .16, 455 + (sx - 574) * .06, 652 + (py - 824) * .36); a = r0.lerp(tip, .06)
            n = V((s * (.85 if x else 0), .8, .8)) if sx > 620 else V((s * .7, 1, .4))
            feather(K, a, tip, w * 1.08, n, ridge=9, seed=80 + i * 2 + (s < 0), cover=.36, bow=(0, 6, 8), dk='rust' if k > 0 else 'grey')
    # つけ根をおおう紺の板
    for i, (x, sx, py) in enumerate(((0, 560, 728), (44, 560, 716), (84, 548, 700), (24, 520, 800), (64, 500, 780))):
        for s in ((1, -1) if x else (1,)):
            blade(K, [p(s * x * .55, 446, 654 + (py - 700) * .5), p(s * x * .85, 500, 680 + (py - 700) * .7), p(s * x * 1.15, sx, py)], [18, 24, 1], (s * x * .01, .5, 1) if py < 760 else (0, 1, .3), 'yellow2' if py < 760 else 'grey', 8, 7, 6)


# ---------- 翼 ----------
def build_arm(K, s):
    """上腕: 大きな紺の筒装甲、黒い骨格、下がる銀の板。"""
    K.bone = 'rap_arm_L' if s > 0 else 'rap_arm_R'; K.flip = s < 0; q = s * 7
    ball(K, p(124, 345, 470), 44)
    a, b = p(118, 345, 478), p(262, 345, 388)
    mech(K, a, b, 42, 28, 7, seed=101 + q, cables=6)
    # 筒装甲: 正面図の (900,430) (992,372) (995,440) (925,545)
    ax = [(128, 478, 68, 62), (160, 460, 70, 64), (200, 430, 58, 58), (226, 411, 44, 50)]   # x, 中心 py, 縦の半径, 前後の半径
    def f(u, v):
        x, py, h, d = (cr([k[i] for k in ax], v) for i in range(4)); t = 2 * PI * u + PI / 2; c_, s_ = math.cos(t), math.sin(t); r = lambda k: math.copysign(abs(k) ** .8, k)
        return p(x + 34 * -r(s_) * .55 * (1 - v * .4) + 6, 345 + d * r(c_), py - h * r(s_))
    def out(c): return V((0, c.y - (345 - SX0), c.z - (GY - 440)))
    shards(K, f, out, 'yellow2', 6, 2, 9, seed=102 + q, ju=.02, jv=.05, ev=(.06, .16), lift=3, ku=4, kv=4, back='dark')
    # 上へ立つ紺の刃と、段になった肩の板
    for sd in (-1, 1):
        y = lambda d: 345 + sd * d
        blade(K, [p(150, y(34), 424), p(172, y(34), 392), p(196, y(26), 350)], [22, 24, 1], (0, sd, .2), 'yellow2', 8, 7, 6)
        blade(K, [p(126, y(40), 440), p(140, y(42), 410), p(142, y(34), 378)], [20, 20, 1], (0, sd, .2), 'yellow2', 8, 7, 6)
        blade(K, [p(196, y(36), 420), p(218, y(36), 392), p(238, y(28), 356)], [18, 18, 1], (0, sd, .2), 'yellow2', 7, 7, 6)
        leaf(K, [p(132, y(66), 420), p(150, y(70), 470), p(158, y(56), 548)], [26, 34, 4], (0, sd, 0), 'yellow2', 10, 3, 9, seed=104 + q + sd)
        leaf(K, [p(180, y(62), 392), p(194, y(64), 440), p(182, y(52), 510)], [26, 31, 5], (0, sd, 0), 'yellow2', 9, 2, 9, seed=106 + q + sd)
        # わきから下がる銀の板
        for i, (x0, x1, py) in enumerate(((122, 126, 604), (146, 156, 594), (172, 184, 584), (198, 206, 566), (222, 232, 540), (246, 262, 520))):
            blade(K, [p(x0 + 6, y(26), 490 - i * 14), p((x0 + x1) / 2 + 6, y(32), 530 - i * 10), p(x1, y(20), py)], [16, 18, 1], (0, sd, 0), ('yellow', 'grey')[i % 2], 7, 6, 6)
    # ひじへ伸びるピストン 2 本
    for y0 in (318, 372):
        piston(K, p(196, y0, 468), p(284, y0 + (345 - y0) * .4, 412), 11, 'steel')
        piston(K, p(206, y0, 414), p(274, y0 + (345 - y0) * .4, 372), 9, 'dark')
    hose(K, p(180, 330, 500), p(290, 338, 450), 14, 7); mech(K, p(150, 345, 520), p(292, 345, 452), 22, 20, 5, seed=108 + q, cables=4)
    K.flip = False


ELB = (268, 345, 357)
# 羽根: 根元 (x, py), 先 (x, sx, py), 半幅
FEATHERS = [((434, 266), (717, 357, 45), 32), ((430, 330), (756, 387, 162), 29), ((421, 354), (748, 392, 290), 26), ((415, 394), (716, 392, 403), 25),
            ((404, 426), (678, 400, 503), 27), ((386, 444), (629, 405, 597), 28), ((363, 456), (560, 418, 688), 30), ((336, 464), (456, 378, 710), 30), ((280, 464), (363, 345, 688), 30)]


def build_fan(K, s, k):
    """羽根 3 枚ずつの束（k=1: 上, 2: 中, 3: 下）。ミサイルとして撃ち、たたむときは束ごとに回す。"""
    K.bone = f'rap_fan{k}_' + ('L' if s > 0 else 'R'); K.flip = s < 0
    for i in range(3 * k - 3, 3 * k):
        (x, py), (tx, sx, ty), w = FEATHERS[i]; a = p(x, 345 + (i % 2) * 5, py)
        feather(K, a, p(tx, sx, ty), w * .9, (0, -1, 0), seed=120 + i + 20 * (s < 0), ridge=10, bow=(0, 0, 0), cover=.36, dk='rust' if i < 2 else 'grey')
    K.flip = False


def build_fore(K, s):
    """前腕: ひじの関節から上へ伸びる骨と、両面をおおう紺と銀の雨おおい。"""
    K.bone = 'rap_fore_L' if s > 0 else 'rap_fore_R'; K.flip = s < 0; q = s * 9
    e = p(*ELB); ball(K, e, 25, FWD)
    for sd in (-1, 1): K.lathe([(0, 19), (8, 19), (11, 14), (8, 11), (9, 0)], e + V((0, sd * 26, 0)), (0, sd, 0), 'steel', 16, 1)
    mech(K, e, p(330, 345, 296), 26, 28, 3, seed=140 + q, cables=5)
    mech(K, p(322, 345, 306), p(476, 348, 222), 30, 14, 6, seed=141 + q, cables=5)
    mech(K, p(290, 345, 400), p(344, 345, 440), 24, 30, 3, seed=142 + q, cables=4)
    # 羽根の束を受ける黒い芯
    K.lathe([(-18, 92), (-12, 104), (12, 104), (18, 92)], p(353, 345, 383), FWD, 'dark', 24, 2)
    # (根元, 先, 半幅, 材質, 前後への張り出し)
    COV = [((246, 340), (281, 258), 17, 'yellow2', 22), ((258, 322), (300, 252), 17, 'yellow', 30), ((292, 316), (359, 201), 21, 'yellow2', 26), ((322, 296), (384, 200), 19, 'yellow', 32),
           ((344, 294), (474, 111), 27, 'yellow2', 22), ((362, 290), (446, 168), 20, 'yellow', 32), ((392, 300), (520, 146), 25, 'grey', 18), ((398, 312), (470, 196), 22, 'yellow2', 30),
           ((416, 326), (520, 222), 24, 'yellow2', 27), ((424, 344), (536, 262), 21, 'rust', 24), ((430, 366), (538, 300), 21, 'yellow2', 23), ((434, 386), (536, 342), 20, 'grey', 21),
           ((432, 408), (528, 392), 20, 'rust', 20), ((424, 430), (514, 436), 20, 'grey', 20), ((408, 446), (484, 486), 20, 'grey', 20), ((386, 458), (444, 528), 20, 'rust', 20),
           ((360, 466), (396, 548), 20, 'grey', 20), ((330, 462), (348, 542), 20, 'yellow', 20), ((304, 446), (308, 520), 17, 'grey', 20)]
    for sd in (-1, 1):
        for i, ((x0, y0), (x1, y1), w, m, d) in enumerate(COV):
            e = 24 if sd < 0 and i < 9 else 0          # 上の雨おおいは前へふくらむ（側面図）
            a, b = p(x0, 345 + sd * (d + e), y0), p(x1, 345 + sd * d * .55 + (22 if i in (5, 7) and sd > 0 else 8 if i > 5 else -18 if i in (4,) else 0), y1)
            leaf(K, [a, a.lerp(b, .45) + V((0, sd * 7, 0)), b], [w * .9, w * 1.16, 1.2], (0, sd, 0), m, 9, 2 if w > 18 else 1, 7, seed=150 + i + q + sd * 40) if i < 11 else \
                blade(K, [a, a.lerp(b, .45) + V((0, sd * 6, 0)), b], [w * .8, w, 1.2], (0, sd, 0), m, 9, 7, 6)
        for (x0, y0), (x1, y1) in (((459, 242), (487, 212)), ((481, 275), (508, 259)), ((470, 440), (494, 458))):
            strip(K, p(x0, 345 + sd * 24, y0), p(x1, 345 + sd * 21, y1), 2.6, 'glow', (0, sd, 0), 4)
    K.flip = False


def build_thruster(K, s):
    """翼の推進器: 前後に抜ける筒。両端に赤く光る口。"""
    K.bone = 'rap_thruster_L' if s > 0 else 'rap_thruster_R'; K.flip = s < 0
    c = p(353, 345, 383)
    for sd, l, r in ((1, 83, 76), (-1, 83, 68)):    # 前（側面図 262〜322）と後ろ（390〜428）
        ax = (0, -sd, 0)
        K.lathe([(12, r - 14), (24, r - 10), (27, r), (44, r + 1), (46, r - 2), (50, r - 2), (52, r + 1), (l - 10, r), (l, r - 5), (l + 1, r - 12), (l - 8, r - 15), (l - 40, r - 19)], c, ax, 'steel', 40, 0,
                mats=['dark', 'dark', 'steel', 'steel', 'black', 'steel', 'chrome', 'chrome', 'chrome', 'dark', 'dark'], cap=False)
        K.lathe([(l - 40, r - 18), (l - 48, r - 27), (l - 58, r - 40), (l - 64, r - 54), (l - 64, 0)], c, ax, 'glow', 32, 0, cap=False, mats=['dark', 'dark', 'glow', 'glow'])
        K.lathe([(l - 64, 13), (l - 52, 9), (l - 44, 0)], c, ax, 'lamp', 16, 0)
        o = V(ax)
        for i in range(30):     # 奥の羽根車
            a = 2 * PI * i / 30; u = V((math.cos(a), 0, math.sin(a))); t = V((-math.sin(a), 0, math.cos(a)))
            K.hull([c + o * h + u * rr + t * w for h, rr, w in ((l - 26, r - 17, 3.6), (l - 26, r - 17, -3.6), (l - 40, r - 17, 4.6), (l - 40, r - 17, -4.6), (l - 38, r - 42, 1), (l - 38, r - 42, -1), (l - 44, r - 42, 1), (l - 44, r - 42, -1))], 'dark', 0)
        for rr in (r - 28, r - 42): K.lathe([(l - 42, rr - 1), (l - 39, rr), (l - 42, rr + 1)], c, ax, 'lamp', 28, 0, cap=False)
        K.lathe([(l - 6, r - 15.5), (l - 9, r - 18), (l - 12, r - 16)], c, ax, 'glow', 36, 0, cap=False)
        for i in range(8):
            a = 2 * PI * (i + .5) / 8; u = V((math.cos(a), 0, math.sin(a)))
            onface(K, c + o * 34 + u * (r + 1), u, ax).box((0, 0, 0), (18, 12, 5), 'steel' if i % 2 else 'dark', bevel=1.5)
            K.bolt(c + o * 60 + u * (r + .5), u, 2.6)
    K.lathe([(-20, 58), (20, 58)], c, FWD, 'dark', 28, 1)
    K.flip = False


# ---------- 脚 ----------
def build_thigh(K, s):
    K.bone = 'rap_thigh_L' if s > 0 else 'rap_thigh_R'; K.flip = s < 0; q = s * 11
    T = [(668, 124, 20, 316, 376), (704, 132, 32, 288, 392), (745, 144, 40, 270, 398), (792, 156, 38, 272, 398), (840, 164, 28, 306, 392), (872, 168, 20, 330, 386)]
    core_loft(K, T, 'dark', .84); f = tube_surface(T); out = lambda c: V((c.x - 158, c.y + 10, 0))
    def col(u, v, R):
        u %= 1
        if .40 < u < .70: return R.choice(['yellow', 'yellow', 'grey', 'drill'])
        return 'yellow2' if R.random() < .66 else R.choice(['yellow', 'grey', 'drill'])
    scales(K, f, [i / 9 for i in range(9)], [.0, .14, .29, .44, .58, .72, .84], 44, 66, col, out, seed=200 + q, lift=4, th=6, ridge=6, tilt=8)
    # 前と外の大きな紺の板、先の銀
    leaf(K, [p(138, 298, 664), p(146, 268, 712), p(150, 257, 772), p(154, 272, 828)], [20, 30, 27, 3], (0, -1, .1), 'yellow2', 13, 3, 9, seed=201 + q)
    leaf(K, [p(148, 316, 672), p(170, 306, 714), p(194, 304, 772), p(194, 312, 832)], [22, 36, 32, 3], (1, -.35, .1), 'yellow2', 13, 4, 9, seed=202 + q)
    leaf(K, [p(170, 352, 690), p(190, 358, 736), p(194, 362, 800)], [22, 30, 3], (1, .2, .1), 'yellow', 10, 3, 9, seed=203 + q)
    leaf(K, [p(110, 310, 680), p(104, 304, 726), p(110, 310, 790)], [22, 30, 3], (-1, -.3, .1), 'yellow', 9, 2, 8, seed=204 + q)
    leaf(K, [p(162, 262, 750), p(166, 258, 790), p(166, 274, 838)], [13, 17, 2], (.2, -1, 0), 'yellow', 7, 1, 8, seed=205 + q)
    leaf(K, [p(180, 302, 790), p(186, 308, 836), p(184, 330, 888)], [18, 23, 2], (1, -.5, 0), 'yellow', 9, 2, 8, seed=206 + q)
    # 外へ張る紺の板（正面図の (1005,760)）
    blade(K, [p(166, 330, 680), p(196, 336, 716), p(230, 344, 764)], [20, 23, 1], (1, -.4, .3), 'yellow2', 8, 7, 6)
    # ひざへ
    k = p(169, 406, 928)
    mech(K, p(167, 352, 850), k, 27, 23, 4, seed=207 + q, cables=5)
    for dx in (-22, 22): piston(K, p(168 + dx, 336, 850), p(169 + dx, 392, 906), 9, 'steel')
    for dx in (-14, 14): piston(K, p(168 + dx, 392, 820), p(169 + dx, 416, 900), 10, 'steel')
    K.flip = False


def drum(K, c, r, h, ax=LT):
    """横向きの太い関節の筒。"""
    c = V(c); a = V(ax)
    K.lathe([(-h, r * .55), (-h, r * .8), (-h + 5, r), (-h * .45, r), (-h * .42, r * .86), (h * .42, r * .86), (h * .45, r), (h - 5, r), (h, r * .8), (h, r * .55)], c, ax, 'steel', 24, 0,
            mats=['steel', 'steel', 'steel', 'dark', 'dark', 'dark', 'steel', 'steel', 'steel'])
    for s in (-1, 1): K.lathe([(0, r * .62), (3, r * .6), (3, r * .45), (1, r * .42), (1, r * .25), (5, r * .2), (5, 0)], c + a * (s * h), a * s, 'steel', 18, .4, mats=['chrome', 'chrome', 'dark', 'dark', 'steel', 'steel'])


def build_shin(K, s):
    K.bone = 'rap_shin_L' if s > 0 else 'rap_shin_R'; K.flip = s < 0; q = s * 13
    k, a = p(169, 406, 928), p(198, 357, 1066)
    drum(K, k, 31, 44)
    for dx in (-20, 20):     # ひざの前後の受け
        K.box(p(169 + dx, 362, 926), (26, 38, 44), 'yellow2', bevel=7); K.box(p(169 + dx, 450, 932), (26, 34, 42), 'steel', bevel=6)
    blade(K, [p(169, 432, 906), p(169, 446, 896), p(169, 462, 890)], [24, 20, 6], (0, .4, 1), 'steel', 5, 6, 4)
    c = lambda t: k.lerp(a, t); g = (a - k).normalized()
    mech(K, c(.16), c(.94), 24, 20, 6, seed=210 + q, cables=4)
    # すねの板: 前に銀、両わきに紺
    fr = V((0, -1, -.35)).normalized()
    leaf(K, [c(.16) + fr * 28, c(.5) + fr * 33, c(.92) + fr * 25], [19, 22, 11], fr, 'yellow', 9, 3, 8, seed=211 + q)
    leaf(K, [c(.06) + V((0, -34, 0)), c(.24) + V((0, -40, 0)), c(.46) + V((0, -36, 0))], [20, 22, 3], (0, -1, 0), 'yellow2', 8, 1, 8, seed=209 + q)
    for sd in (-1, 1):
        leaf(K, [c(.12) + V((sd * 25, -16, 0)), c(.34) + V((sd * 29, -12, 0)), c(.6) + V((sd * 24, -14, 0))], [15, 20, 3], (sd, -.2, 0), 'yellow2', 7, 1, 8, seed=212 + q + sd)
        leaf(K, [c(.1) + V((sd * 24, 18, 0)), c(.28) + V((sd * 27, 20, 0)), c(.46) + V((sd * 22, 16, 0))], [11, 15, 3], (sd, .3, 0), 'yellow2', 6, 1, 8, seed=214 + q + sd)
        K.box(c(.78) + V((sd * 20, 0, 0)), (12, 26, 30), 'steel', rot=(-20, 0, 0), bevel=3)
        piston(K, c(.1) + V((sd * 13, 24, 0)), c(.9) + V((sd * 12, 18, 0)), 7, 'dark')
    K.flip = False


def build_foot(K, s):
    K.bone = 'rap_foot_L' if s > 0 else 'rap_foot_R'; K.flip = s < 0; q = s * 15
    a, h = p(198, 357, 1066), p(228, 350, 1117)
    drum(K, a, 21, 31); K.box(p(196, 326, 1052), (46, 26, 24), 'yellow2', rot=(18, 0, 0), bevel=6)
    K.box(p(198, 384, 1054), (34, 18, 22), 'steel', bevel=5)
    mech(K, a, h, 24, 27, 2, seed=220 + q, cables=4)
    drum(K, h, 23, 27)
    K.hull([h + V(v) for v in ((-26, -26, 8), (26, -26, 8), (-28, 26, 8), (28, 26, 8), (-22, -30, -14), (22, -30, -14), (-24, 28, -14), (24, 28, -14), (-18, -20, -32), (18, -20, -32), (-18, 20, -32), (18, 20, -32))], 'dark', 5)
    leaf(K, [p(214, 336, 1072), p(224, 312, 1090), p(230, 298, 1116)], [17, 20, 6], (0, -1, .7), 'yellow2', 7, 1, 8, seed=221 + q)
    K.flip = False


# つま先: 名前 -> (付け根の先の節, 爪の通り道)
TOES = {
    'F': ((231, 250, 1106), [(232, 238, 1106), (237, 202, 1112), (242, 177, 1138), (247, 172, 1194)]),
    'O': ((292, 298, 1108), [(300, 290, 1106), (330, 268, 1112), (348, 248, 1140), (356, 245, 1197)]),
    'I': ((160, 296, 1108), [(152, 288, 1106), (126, 256, 1112), (111, 214, 1138), (115, 192, 1192)]),
    'B': ((224, 408, 1108), [(223, 416, 1106), (221, 440, 1112), (218, 457, 1138), (217, 455, 1194)]),
}


def build_toe(K, s, n):
    K.bone = f'rap_toe{n}_' + ('L' if s > 0 else 'R'); K.flip = s < 0
    r, kn = p(*J['toe' + n]), p(*TOES[n][0]); C = [p(*c) for c in TOES[n][1]]
    d = (kn - r).normalized(); side = d.cross(V(UP)).normalized()
    drum(K, r.lerp(kn, .12), 16, 17, side)
    mech(K, r.lerp(kn, .05), kn, 17, 15, 3, seed=230 + ord(n), cables=3)
    drum(K, r.lerp(kn, .62), 15, 16, side)
    K.hull([r.lerp(kn, t) + side * x + V((0, 0, z)) for t in (.3, .92) for x in (-11, 11) for z in (12, 18)], 'grey', 3)
    # 爪のつけ根をくわえる角ばった板
    e = (C[1] - C[0]).normalized(); u = side.cross(e).normalized(); u = u if u.z > 0 else -u
    K.hull([C[0] + e * a + side * x + u * z for a, x, z in ((-14, 15, 12), (-14, -15, 12), (20, 17, 17), (20, -17, 17), (-14, 14, -16), (-14, -14, -16), (12, 15, -18), (12, -15, -18))], 'grey', 4)
    leaf(K, [C[0] - e * 14 + u * 15, C[0] + e * 8 + u * 20, C[0] + e * 32 + u * 17], [13, 17, 9], u, 'yellow2' if n in 'F' else 'yellow', 4, 1, 6, seed=232 + ord(n))
    sweep(K, [C[0] + e * 6, C[1], C[2], C[3]], [21, 21, 15, .6], [16, 14, 10, .6], 'yellow', up=side, n=12, sub=6, sq=1.8)
    K.flip = False


# ---------- 組み立て ----------
def build():
    MT = kmats('rp_', COL, {'glow': (0xf01408, 1.5), 'lamp': (0xff7a5c, 2.6)})
    K = Kit()
    build_body(K); build_head(K); build_core(K); build_cradle(K); build_tail(K)
    for s in (1, -1):
        for fn in (build_arm, build_fore, build_thruster, build_thigh, build_shin, build_foot): fn(K, s)
        for k in (1, 2, 3): build_fan(K, s, k)
        for n in 'FOIB': build_toe(K, s, n)
    finalize(K, MT, KPX, origins(), 'rp_', sharp=24, flat=1)


def pos(n, s=1):
    x, sx, py = J[n]; return (s * x * KPX, (GY - py) * KPX, (SX0 - sx) * KPX)


def layout():
    """立ち姿（三面図の姿）。関節はどれも回さない。"""
    out = []
    for n in J:
        if n in PAIRS: out += [(f'rap_{n}_L', [xform(pos(n))]), (f'rap_{n}_R', [xform(pos(n, -1))])]
        else: out.append(('rap_' + n, [xform(pos(n))]))
    return out


def origins():
    o = {}
    for name, ms in layout():
        t = ms[0].to_translation(); o[name] = (t.x / KPX, -t.z / KPX, t.y / KPX)
    return o


def js_consts():
    """src/bosses/raptor.js の J に写す値（組み上げた姿での関節の位置）。"""
    return '\n'.join(f"  {n}: [{', '.join('%.3f' % v for v in pos(n))}]," for n in J)


PREVIEW = dict(cam_pos=(-22, 14, 36), target=(0, 11, 0), world_color=(0.75, 0.55, 0.45), sun_dir=(-0.5, -0.4, -0.6))
