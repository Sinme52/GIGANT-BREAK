"""ヴェスパー（剣士型の人型）。三面図 /mnt/project-files/concept-art/bosses/vesper-{front,side-right,back}-draft.png の画素で組む。
点は p(x, sx, py) で書く: x=体の中心から外への距離（正面図・背面図から）, sx=右側面図の横の画素（右が前）, py=三面図の縦の画素。
左右の部品は機体の左側として書き、右は K.flip で写す。全部を立ち姿の位置で書き、最後に関節の位置（ORIGIN）を引いて部品にする。
白い装甲＋紫の装甲と布＋黒い骨格＋シアンの光。割れた陶器のような装甲は shards()、花びらのような草摺は leaf() で作る。"""
import math
import random
import bmesh
from mathutils import Matrix as M, Vector as V
from kit import Kit
from kitx import RS, plate, onface, finalize, mats as kmats
from lib import xform

PI = math.pi
KPX = 0.0138
AO_DIST = 2.0
EDGE_R = 0.07
NOISE = 2.5
WEAR = 0.55
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)
SX0, GY = 330, 1380   # 側面図で体の軸になる横の画素、三面図で地面の縦の画素


def p(x, sx, py):
    return V((x, SX0 - sx, GY - py))


# ---- 関節（src/bosses/vesper.js の J と同じ値。単位はゲームの長さ）----
HIPS_Y = 10.2
HIP = (1.38, 0.43, 0.2)
KNEE = (0.66, -4.42, 0.07)
TORSO = (0, 0.9, 0)
CHEST = (0, 1.8, 0)
SHOULDER = (3.1, 2.2, -0.35)
ELBOW = (0.2, -2.28, -0.2)
HAND = (1.08, -2.69, -0.07)
GRIP = (0.05, -0.62, 0.07)
BLADE = (0, 0, 1.05)
BLADE_LEN = 8.4
HEAD = (0, 2.9, 0.75)
CAPE = (0, 2.2, -1.2)
WING = (1.8, 2.1, -1.7)
PLATE = (1.6, 1.5, 0.95)

COL = dict(yellow=0xd9d5cd, yellow2=0x4c3d60, dark=0x1d1c22, steel=0x56575e, grey=0x45345a, rust=0x35283f, rubber=0x18171b,
           black=0x0b0a0d, glow=0x5fe2ff, chrome=0x9a9ca6, tread=0x2b2932, drill=0x6b6d76, lamp=0x4a8cff)


# ---------- 形の道具 ----------
def cr(P, t):
    """点（または数）の並びをなめらかに通る線。t は 0〜1。"""
    n = len(P) - 1; x = min(max(t, 0), 1) * n; i = min(int(x), n - 1); u = x - i
    a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n)]
    return ((b * 2) + (c - a) * u + (a * 2 - b * 5 + c * 4 - d) * (u * u) + (b * 3 - a - c * 3 + d) * (u ** 3)) * .5


def lin(P, t):
    n = len(P) - 1; x = min(max(t, 0), 1) * n; i = min(int(x), n - 1)
    return P[i] + (P[i + 1] - P[i]) * (x - i)


def grid(rows, smooth_u=True):
    """制御点の格子 rows[v][u] を通る面 f(u, v)。"""
    return lambda u, v: cr([(cr if smooth_u else lin)(r, u) for r in rows], v)


class Jag:
    """割れ目の線（折れ線のゆらぎ、-1〜1）。"""
    def __init__(s, rng, n=7):
        s.k = [rng.uniform(-1, 1) for _ in range(n + 1)]
    def __call__(s, t):
        return lin(s.k, t)


def shards(K, f, out, mat='yellow', nu=1, nv=1, th=6, ju=.06, jv=.05, eu=0, ev=(0, 0), gap=2.2, seed=1, drop=(), lift=1.6,
           ku=4, kv=4, back='black', inner='dark', mats=None, tilt=0):
    """面 f(u, v) を、ぎざぎざの割れ目で nu×nv 枚に割った厚い板にする。out: 外向き（向き、または中心から外なら関数）。
    eu/ev: 端のぎざぎざの深さ（ev は始まりと終わり）、drop: 抜け落ちた板 (i, j)、back: 奥に敷く黒い板の材質。"""
    R = random.Random(seed)
    def frame(u, v):
        e = .012; q = f(u, v)
        a = f(min(u + e, 1), v) - f(max(u - e, 0), v); b = f(u, min(v + e, 1)) - f(u, max(v - e, 0))
        n = a.cross(b); o = V(out(q) if callable(out) else out)
        n = n.normalized() if n.length > 1e-4 else o.normalized()
        return q, (n if n.dot(o) >= 0 else -n)
    cu = [Jag(R, 5 * nv + 2) for _ in range(nu + 1)]; cv = [Jag(R, 5 * nu + 2) for _ in range(nv + 1)]
    def U(i, v):
        k = cu[i](v)
        if i == 0: return eu * abs(k)
        if i == nu: return 1 - eu * abs(k)
        return i / nu + k * ju
    def W(j, u):
        k = cv[j](u)
        if j == 0: return ev[0] * abs(k)
        if j == nv: return 1 - ev[1] * abs(k)
        return j / nv + k * jv
    for i in range(nu):
        for j in range(nv):
            if (i, j) in drop:
                continue
            up = R.uniform(0, lift); tx, ty = R.uniform(-tilt, tilt), R.uniform(-tilt, tilt)
            m = (mats or {}).get((i, j), mat); G = []
            for b in range(kv + 1):
                row = []
                for a in range(ku + 1):
                    s, t = a / ku, b / kv; u = (i + s) / nu; v = (j + t) / nv
                    for _ in range(2):
                        u = U(i, v) * (1 - s) + U(i + 1, v) * s; v = W(j, u) * (1 - t) + W(j + 1, u) * t
                    q, n = frame(u, v); row.append((q + n * (up + (s - .5) * tx + (t - .5) * ty), n))
                G.append(row)
            c = sum((q for r in G for q, _ in r), V()) / ((ku + 1) * (kv + 1))
            t_ = bmesh.new(); ms = []
            def pull(q):
                d = c - q; return q + d * min(.4, gap * .5 / max(d.length, 1))
            A = [[t_.verts.new(pull(q)) for q, n in r] for r in G]; B = [[t_.verts.new(pull(q) - n * th) for q, n in r] for r in G]
            for b in range(kv):
                for a in range(ku):
                    t_.faces.new((A[b][a], A[b][a + 1], A[b + 1][a + 1], A[b + 1][a])); ms.append(m)
                    if not back:
                        t_.faces.new((B[b][a], B[b + 1][a], B[b + 1][a + 1], B[b][a + 1])); ms.append(inner)
            for b in range(kv):
                for a in (0, ku): t_.faces.new((A[b][a], A[b + 1][a], B[b + 1][a], B[b][a])); ms.append(m)
            for a in range(ku):
                for b in (0, kv): t_.faces.new((A[b][a], B[b][a], B[b][a + 1], A[b][a + 1])); ms.append(m)
            K.add(t_, m, 0, mats=ms)
    if back:
        t_ = bmesh.new(); nu_, nv_ = max(6, nu * 3), max(6, nv * 3); A = []; B = []
        for b in range(nv_ + 1):
            ra, rb = [], []
            for a in range(nu_ + 1):
                u = .03 + eu + (.94 - 2 * eu) * a / nu_; v = .02 + ev[0] + (.95 - ev[0] - ev[1]) * b / nv_
                q, n = frame(u, v); ra.append(t_.verts.new(q - n * (th * .7))); rb.append(t_.verts.new(q - n * (th * .7 + 3)))
            A.append(ra); B.append(rb)
        for X in (A, B):
            for b in range(nv_):
                for a in range(nu_): t_.faces.new((X[b][a], X[b][a + 1], X[b + 1][a + 1], X[b + 1][a]))
        for b in range(nv_):
            for a in (0, nu_): t_.faces.new((A[b][a], A[b + 1][a], B[b + 1][a], B[b][a]))
        for a in range(nu_):
            for b in (0, nv_): t_.faces.new((A[b][a], B[b][a], B[b][a + 1], A[b][a + 1]))
        K.add(t_, back, 0)


def leaf(K, spine, widths, out, mat='yellow', ridge=8, cuts=1, th=7, seed=1, bend=0, back='black', jag=.05, eu=.03, side=0, nu=1):
    """先のとがる板。spine: 根元から先までの点、widths: 半分の幅、ridge: 中央の稜線の高さ、side: 稜線の片寄り（-1〜1）。"""
    o0 = V(out).normalized()
    def f(u, v):
        c = cr(spine, v); d = (cr(spine, min(v + .02, 1)) - cr(spine, max(v - .02, 0))).normalized()
        a = d.cross(o0).normalized(); o = a.cross(d).normalized(); o = o if o.dot(o0) > 0 else -o
        w = max(cr(widths, v), .6); x = 2 * u - 1; r = ridge * min(1, w / 18)
        h = (x + 1) / (1 + side) if x < side else (1 - x) / (1 - side)
        return c + a * (x * w) + o * (r * h - bend * x * x)
    shards(K, f, out, mat, nu, cuts, th, jv=jag, eu=eu, seed=seed, ku=6 if nu == 1 else 4, kv=max(4, 10 // cuts + 1), back=back)


def spike(K, a, b, c, w, d, mat='yellow2', bevel=.4):
    """角（つの）。a 根元 → b 途中 → c 先。w, d は根元の太さ。"""
    pts = [V(a), V(b), V(c)]; n = 9; t = bmesh.new(); R = []; ax = V((1, 0, 0))
    for i in range(n):
        v = i / (n - 1); q = cr(pts, v); g = (cr(pts, min(v + .03, 1)) - cr(pts, max(v - .03, 0))).normalized()
        x = (ax - g * ax.dot(g)).normalized(); y = g.cross(x); k = (1 - v) ** .85 + .03
        R.append([t.verts.new(q + x * math.cos(h) * w * k + y * math.sin(h) * d * k) for h in (0, PI / 3, PI * 2 / 3, PI, PI * 4 / 3, PI * 5 / 3)])
    for A, B in zip(R, R[1:]):
        for i in range(6): j = (i + 1) % 6; t.faces.new((A[i], A[j], B[j], B[i]))
    t.faces.new(R[0]); t.faces.new(R[-1]); K.add(t, mat, 0)


def fin(K, secs, e, d, mat, seed=1, cuts=5):
    """長い六角断面の羽。secs: (中心, e 方向の半幅, d 方向の半幅)。面を割れ板で覆う。"""
    e, d = V(e).normalized(), V(d).normalized()
    C = [s[0] for s in secs]; E = [s[1] for s in secs]; D = [s[2] for s in secs]
    hexa = ((1, 0), (.45, 1), (-.45, 1), (-1, 0), (-.45, -1), (.45, -1))
    K.loft([[c + e * (x * max(a - 3, .3)) + d * (y * max(b - 3, .3)) for x, y in hexa] for c, a, b in secs], 'black', th=0, bevel=0)
    for k in range(6):
        (x0, y0), (x1, y1) = hexa[k], hexa[(k + 1) % 6]; o = e * (x0 + x1) + d * (y0 + y1)
        def f(u, v):
            c, a, b = cr(C, v), max(lin(E, v), .5), max(lin(D, v), .5)
            return c + e * ((x0 + (x1 - x0) * u) * a) + d * ((y0 + (y1 - y0) * u) * b)
        shards(K, f, o, mat, 1, cuts, 4, jv=.035, seed=seed * 10 + k, ku=3, kv=3, back=None, gap=1.6, lift=1.2, inner='black')


def mech(K, a, b, r0, r1, n=5, seed=1, cables=4, flat=1.0, mat='dark'):
    """黒い骨格: 節の重なった芯に、金具と配線を巻く。"""
    R = random.Random(seed); a, b = V(a), V(b); g = (b - a).normalized()
    x = V((1, 0, 0)); x = (x - g * x.dot(g)).normalized(); y = g.cross(x)
    at = lambda t, h, r: a.lerp(b, t) + x * math.cos(h) * r + y * math.sin(h) * r * flat
    for i in range(n):
        t0, t1 = i / n, (i + .86) / n; rr = r0 + (r1 - r0) * (t0 + t1) / 2; m = rr * R.uniform(.9, 1.08)
        ring = lambda t, k: [at(t, 2 * PI * q / 10 + .3, k) for q in range(10)]
        K.loft([ring(t0, m * .86), ring(t0 * .7 + t1 * .3, m), ring(t0 * .25 + t1 * .75, m * .97), ring(t1, m * .8)], R.choice([mat, mat, 'tread', 'rubber']), th=0, bevel=1)
        for q in range(4):
            h = R.uniform(0, 2 * PI); c = at((t0 + t1) / 2, h, m * .98); o = (at(.5, h, 1) - at(.5, h, 0)).normalized()
            k = onface(K, c, o, g); w = R.uniform(.35, .7) * rr; l = (b - a).length / n * R.uniform(.35, .7)
            k.box((0, 0, 0), (w, l, 5), R.choice([mat, 'steel', 'tread', mat]), bevel=1.3, seg=1)
            if R.random() < .6: k.bolt((R.uniform(-.2, .2) * w, R.uniform(-.25, .25) * l, 2), UP, 2.4, 'steel')
    for i in range(cables):
        h = 2 * PI * i / cables + R.uniform(-.3, .3)
        K.tube([at(t, h + .35 * math.sin(t * 5 + i), (r0 + (r1 - r0) * t) * (1.0 if t in (0, 1) else 1.1)) for t in (0, .25, .5, .75, 1)], max(2.2, r0 * .1),
               R.choice(['rubber', 'steel', 'tread']), 6, 2)


def ball(K, c, r, axis=LT, mat='steel'):
    """丸い関節（輪の金具つき）。"""
    c = V(c); a = V(axis).normalized()
    K.lathe([(-r * .8, 0), (-r * .75, r * .55), (-r * .3, r * .95), (r * .3, r * .95), (r * .75, r * .55), (r * .8, 0)], c, axis, 'dark', 18, 0)
    K.lathe([(-r * .22, r * 1.02), (r * .22, r * 1.02)], c, axis, mat, 18, 1)
    for s in (-1, 1):
        K.lathe([(0, r * .5), (r * .12, r * .5), (r * .16, r * .34), (r * .06, r * .3), (r * .05, 0)], c + a * s * r * .72, a * s, 'steel', 14, .5)


def strip(K, a, b, w=4, mat='glow', out=FWD, d=3):
    a, b = V(a), V(b); dv = b - a; o = V(out)
    x = dv.normalized(); z = o - x * o.dot(x); z.normalize(); y = z.cross(x)
    B = M(((x.x, y.x, z.x, (a.x + b.x) / 2), (x.y, y.y, z.y, (a.y + b.y) / 2), (x.z, y.z, z.z, (a.z + b.z) / 2), (0, 0, 0, 1)))
    K.at(B).box((0, 0, 0), (dv.length, w, d), mat, bevel=.6, seg=1)


def lamptube(K, a, b, r0, r1):
    """光る管（両端に黒い口金）。"""
    a, b = V(a), V(b); L = (b - a).length
    K.lathe([(0, r0 * .5), (r0 * .5, r0), (L * .5, (r0 + r1) / 2 * 1.04), (L - r1 * .5, r1), (L, r1 * .5)], a, b - a, 'glow', 14, 0)
    K.lathe([(-8, r0 * .8), (-3, r0 * 1.25), (4, r0 * 1.25), (7, r0 * 1.05)], a, b - a, 'steel', 14, .6)
    K.lathe([(-8, r1 * .8), (-3, r1 * 1.25), (4, r1 * 1.25), (7, r1 * 1.05)], b, a - b, 'dark', 14, .6)


def cloth(K, f, nu, nv, th, mat, tear, seed=1):
    """厚みのある布。tear(u, v) > 0 の所は破れて抜ける。"""
    t = bmesh.new(); e = 1e-3; keep = {(i, j) for i in range(nu) for j in range(nv) if tear((i + .5) / nu, (j + .5) / nv) <= 0}
    # 離れ小島を落とす（上端につながっている所だけ残す）
    st = [(i, 0) for i in range(nu) if (i, 0) in keep]; ok = set(st)
    while st:
        i, j = st.pop()
        for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if q in keep and q not in ok: ok.add(q); st.append(q)
    A, B = {}, {}
    def vert(i, j):
        if (i, j) not in A:
            u, v = i / nu, j / nv
            n = (f(min(u + e, 1), v) - f(max(u - e, 0), v)).cross(f(u, min(v + e, 1)) - f(u, max(v - e, 0))); n.normalize()
            q = f(u, v); A[i, j] = t.verts.new(q); B[i, j] = t.verts.new(q - n * th)
        return A[i, j], B[i, j]
    for i, j in ok:
        c = [vert(*q) for q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
        t.faces.new([x[0] for x in c]); t.faces.new([x[1] for x in reversed(c)])
        for k, (di, dj) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            if (i + di, j + dj) not in ok:
                a, b = c[k], c[(k + 1) % 4]; t.faces.new((a[0], a[1], b[1], b[0]))
    K.add(t, mat, 0)


def both(K, fn):
    for s in (1, -1):
        K.flip = s < 0; fn(s)
    K.flip = False


# ---------- 腰と草摺 ----------
def build_pelvis(K):
    K.bone = 'ves_pelvis'
    Y = lambda sx: SX0 - sx
    K.loft([RS(0, w, Y(f), Y(b), GY - py, 2.3) for py, w, f, b in ((690, 40, 375, 315), (640, 70, 395, 300), (580, 82, 400, 295), (525, 66, 392, 300), (500, 50, 385, 305))], 'dark', th=0, bevel=2)
    # 帯（紫）
    f = lambda sd: grid([[p(4, 393, 512), p(34, 388, 494), p(58, 365, 480), p(60, 320, 480), p(40, 292, 488), p(4, 286, 494)],
                         [p(4, 404, 535), p(42, 399, 520), p(74, 368, 508), p(76, 318, 508), p(50, 284, 514), p(4, 278, 520)]])
    both(K, lambda s: shards(K, f(s), lambda q: V((q.x, q.y + 15, 0)), 'yellow2', 4, 1, 7, seed=3 + s, ku=4, kv=3))
    # 前: 紫のくさび、白い V、中央の長い板
    leaf(K, [p(0, 408, 506), p(0, 434, 548), p(0, 462, 626)], [27, 25, 1], (0, -1, .3), 'yellow2', 9, 2, 8, seed=5)
    leaf(K, [p(0, 402, 500), p(0, 426, 560), p(0, 452, 650), p(0, 480, 750), p(0, 506, 862)], [50, 45, 41, 30, 1], (0, -1, .25), 'yellow', 13, 4, 9, seed=6, jag=.03)

    def side(s):
        q = s * 7
        # 白い肩ひも状の板（ボルト 2 本）と中央の板の脇
        shards(K, grid([[p(30, 416, 500), p(62, 398, 488)], [p(24, 424, 540), p(60, 412, 530)], [p(14, 438, 590), p(46, 430, 580)], [p(26, 452, 650), p(44, 448, 640)]], False),
               (0.3, -1, 0), 'yellow', 1, 2, 8, seed=11 + q, back='dark')
        for x, sx, py in ((47, 411, 512), (43, 418, 532)):
            K.lathe([(-2, 7), (3, 7), (4, 4.5), (1, 4)], p(x, sx, py), (.35, -1, .1), 'dark', 12, .5)
        # 中央の板の両脇の紫
        leaf(K, [p(50, 404, 512), p(56, 428, 600), p(54, 458, 710), p(34, 484, 832)], [6, 17, 18, 1], (.35, -1, .2), 'yellow2', 7, 3, 7, seed=12 + q)
        leaf(K, [p(82, 398, 530), p(92, 428, 620), p(102, 450, 710), p(106, 460, 806)], [5, 17, 19, 1], (.35, -1, .2), 'yellow2', 7, 3, 7, seed=13 + q)
        # 前横の白い大きな板（正面の主役、先は側面図の (452,877)）
        leaf(K, [p(98, 392, 520), p(118, 424, 630), p(140, 446, 760), p(152, 453, 880)], [6, 29, 33, 1], (.55, -1, .22), 'yellow', 15, 4, 9, seed=14 + q, jag=.04)
        # その外の紫（側面図の 380〜437）
        leaf(K, [p(134, 380, 552), p(168, 404, 650), p(182, 414, 722)], [6, 30, 2], (1, -.65, .2), 'yellow2', 9, 2, 8, seed=15 + q)
        leaf(K, [p(162, 388, 640), p(190, 410, 740), p(196, 426, 822)], [8, 30, 1], (1, -.6, .2), 'yellow2', 9, 2, 8, seed=16 + q)
        leaf(K, [p(130, 420, 640), p(158, 436, 730), p(168, 446, 800)], [14, 20, 1], (.8, -.8, .2), 'rust', 6, 2, 7, seed=17 + q)
        # 腰骨: 黒い関節、白いアーチ、紫の三角
        ball(K, p(96, 340, 552), 27)
        arch = [p(98, 306, 590), p(106, 308, 548), p(102, 322, 518), p(98, 342, 508), p(98, 364, 516), p(100, 380, 540)]
        shards(K, lambda u, v: cr(arch, v) + V((-14 + 24 * u, 0, 0)) + (cr(arch, v) - p(100, 342, 560)).normalized() * (6 - 12 * abs(u - .5)), lambda q_: q_ - p(60, 342, 560),
               'yellow', 1, 5, 9, seed=18 + q, back='dark')
        leaf(K, [p(118, 340, 532), p(130, 340, 560), p(146, 335, 606)], [20, 21, 1], (1, 0, .35), 'yellow2', 7, 2, 7, seed=19 + q)
        leaf(K, [p(84, 384, 512), p(100, 388, 540), p(110, 394, 578)], [17, 18, 3], (.7, -1, .2), 'yellow', 6, 1, 8, seed=20 + q)
        K.lathe([(-2, 6), (3, 6), (4, 4), (1, 3.5)], p(103, 396, 530), (.7, -1, .1), 'dark', 12, .5)
        # 真横の大きな白い板（先は側面図の (350,812)、正面図では外へ流れる長い刃）
        leaf(K, [p(92, 348, 500), p(152, 346, 572), p(204, 348, 684), p(247, 352, 812)], [14, 40, 40, 1], (1, -.12, .4), 'yellow', 14, 4, 9, seed=21 + q, jag=.04)
        leaf(K, [p(98, 384, 540), p(140, 380, 600), p(182, 378, 690), p(212, 374, 770)], [10, 18, 16, 1], (1, -.5, .35), 'yellow', 7, 3, 8, seed=22 + q)
        leaf(K, [p(112, 356, 590), p(165, 366, 690), p(206, 374, 780), p(216, 378, 835)], [7, 26, 20, 1], (1, -.3, .3), 'rust', 7, 3, 7, seed=23 + q)
        # 後ろ横・後ろの板
        leaf(K, [p(96, 300, 530), p(148, 288, 610), p(190, 270, 720), p(214, 252, 800)], [22, 32, 28, 1], (1, .5, .3), 'yellow2', 9, 3, 8, seed=24 + q)
        leaf(K, [p(78, 282, 530), p(116, 262, 610), p(146, 236, 740), p(156, 206, 866)], [22, 34, 30, 1], (.6, 1, .3), 'yellow', 13, 4, 9, seed=25 + q, jag=.04)
        leaf(K, [p(44, 280, 530), p(62, 268, 620), p(74, 252, 740), p(78, 244, 840)], [18, 28, 24, 1], (.25, 1, .25), 'yellow2', 8, 3, 8, seed=26 + q)
        leaf(K, [p(24, 300, 640), p(26, 296, 740), p(27, 290, 850), p(26, 284, 936)], [14, 24, 19, 1], (0, 1, .1), 'yellow' if s < 0 else 'yellow2', 7, 2, 7, seed=27 + q)
        # 板の間の黒い金具と配線
        for a, b, r in ((p(70, 380, 560), p(120, 392, 700), 15), (p(86, 345, 580), p(150, 372, 720), 16), (p(80, 310, 570), p(140, 290, 700), 15)):
            mech(K, a, b, r, r * .6, 4, seed=30 + int(a.y) + q, cables=3)
    both(K, side)
    # 後ろの中央の長い白い板と紫のくさび
    leaf(K, [p(0, 278, 500), p(0, 262, 600), p(0, 240, 740), p(0, 222, 862)], [30, 27, 26, 1], (0, 1, .2), 'yellow', 12, 4, 9, seed=8, jag=.03)
    leaf(K, [p(0, 270, 512), p(0, 254, 555), p(0, 250, 618)], [25, 23, 1], (0, 1, .2), 'yellow2', 8, 2, 8, seed=9)


# ---------- 脚 ----------
def build_thigh(K, s):
    K.bone = 'ves_thigh_L' if s > 0 else 'ves_thigh_R'; K.flip = s < 0; q = s * 5
    leaf(K, [p(134, 380, 720), p(146, 404, 800), p(150, 408, 872)], [12, 27, 2], (.3, -1, .1), 'yellow', 9, 2, 8, seed=46 + q)
    leaf(K, [p(168, 366, 710), p(180, 386, 790), p(176, 396, 862)], [12, 26, 2], (1, -.7, .1), 'yellow2', 8, 2, 8, seed=47 + q)
    hip, knee = p(100, 345, 610), p(148, 350, 930)
    ball(K, hip, 34)
    mech(K, hip.lerp(knee, .06), hip.lerp(knee, .94), 40, 33, 7, seed=40 + q, cables=6)
    c = lambda t: hip.lerp(knee, t)
    # 前・外・内・後ろの板（草摺の下から見える所）
    leaf(K, [c(.12) + V((-4, -36, 0)), c(.45) + V((0, -46, 0)), c(.72) + V((2, -44, 0)), c(.92) + V((2, -36, 0))], [20, 32, 28, 6], (0, -1, 0), 'yellow2', 10, 3, 8, seed=41 + q)
    leaf(K, [c(.35) + V((36, -22, 0)), c(.6) + V((44, -24, 0)), c(.86) + V((40, -30, 0))], [14, 24, 3], (1, -.4, 0), 'yellow', 8, 2, 8, seed=42 + q)
    leaf(K, [c(.12) + V((36, 14, 0)), c(.45) + V((44, 18, 0)), c(.8) + V((38, 12, 0))], [22, 26, 3], (1, .4, 0), 'yellow2', 8, 2, 8, seed=43 + q)
    leaf(K, [c(.2) + V((-36, 0, 0)), c(.5) + V((-42, 0, 0)), c(.8) + V((-34, 0, 0))], [20, 26, 3], (-1, 0, 0), 'yellow2', 8, 2, 8, seed=44 + q)
    leaf(K, [c(.1) + V((0, 38, 0)), c(.35) + V((0, 48, 0)), c(.62) + V((4, 40, 0))], [24, 30, 3], (0, 1, 0), 'yellow', 9, 2, 8, seed=45 + q)
    for i in range(4):   # 膝裏の節
        K.box(c(.7 + i * .075) + V((3, 34, 0)), (36 - i * 2, 16, 18), 'tread' if i % 2 else 'dark', bevel=3)
    K.flip = False


def build_shin(K, s):
    K.bone = 'ves_shin_L' if s > 0 else 'ves_shin_R'; K.flip = s < 0; q = s * 5
    knee, ank = p(148, 350, 930), p(222, 302, 1248)
    ball(K, knee, 33)
    # 芯: すねの黒い骨格（側面図では上が前、足首が後ろ）
    mid = [p(148, 348, 940), p(168, 340, 1010), p(188, 330, 1080), p(204, 318, 1150), p(218, 306, 1225)]
    for a, b, r in zip(mid, mid[1:], (32, 29, 25, 21)):
        mech(K, a, b, r, r * .88, 2, seed=int(a.z) + q, cables=4)
    # すねの前の白い板: 中央が稜線。左右の上端が角のように立つ
    fr = [[p(182, 372, 872), p(180, 380, 880), p(152, 414, 965), p(116, 384, 896), p(112, 366, 884)],
          [p(200, 360, 950), p(190, 386, 960), p(158, 414, 985), p(120, 388, 965), p(116, 362, 950)],
          [p(217, 338, 1010), p(204, 378, 1020), p(172, 409, 1025), p(134, 378, 1020), p(126, 340, 1010)],
          [p(222, 320, 1080), p(210, 362, 1085), p(186, 393, 1085), p(156, 362, 1085), p(146, 324, 1080)],
          [p(228, 308, 1150), p(222, 344, 1150), p(204, 372, 1150), p(180, 344, 1150), p(172, 310, 1150)],
          [p(250, 298, 1212), p(236, 336, 1200), p(214, 358, 1190), p(190, 336, 1202), p(180, 300, 1212)],
          [p(262, 292, 1252), p(246, 332, 1226), p(218, 350, 1204), p(188, 330, 1228), p(178, 292, 1240)]]
    shards(K, grid(fr, False), lambda a: a - V((180, 0, a.z)), 'yellow', 2, 6, 9, ju=.02, jv=.03, eu=.03, ev=(.0, .03), seed=50 + q, ku=4, kv=4, back='dark')
    # 紫の膝当て（下がとがる）
    leaf(K, [p(154, 420, 848), p(157, 423, 905), p(158, 413, 955), p(158, 398, 1006)], [6, 31, 25, 1], (0, -1, .05), 'yellow2', 15, 3, 10, seed=52 + q)
    # 膝の横の白い板（側面図の 350〜400, 875〜1000）
    leaf(K, [p(192, 372, 876), p(200, 370, 930), p(212, 366, 1000)], [6, 24, 8], (1, -.2, 0), 'yellow', 9, 2, 8, seed=53 + q)
    leaf(K, [p(112, 368, 884), p(108, 366, 935), p(116, 360, 1000)], [6, 24, 8], (-1, -.2, 0), 'yellow', 9, 2, 8, seed=54 + q)

    # ふくらはぎの羽（光る管を挟む）: 外と内
    def pod(ox, tip_x, tip_py, dirx, k):
        a, b = p(ox, 296, 912), p(tip_x, 224, tip_py)
        cov = lambda t: a.lerp(b, t)
        leaf(K, [p(ox - dirx * 6, 318, 906), p(ox + dirx * 12, 276, 950), p(ox + dirx * 18, 246, 1010)], [12, 32, 8], (dirx, .5, .4), 'yellow', 9, 2, 8, seed=55 + q + k)
        leaf(K, [p(ox + dirx * 4, 330, 940), p(ox + dirx * 10, 318, 1010), p(ox + dirx * 8, 308, 1085)], [16, 24, 3], (dirx, .1, .1), 'yellow', 9, 2, 8, seed=56 + q + k)
        # 後ろの紫の刃（先が下へ）と前の黒い刃
        leaf(K, [p(ox + dirx * 16, 246, 985), p(ox + dirx * 24, 238, 1050), p((ox + tip_x) / 2 + dirx * 14, 233, 1105), p(tip_x, 224, tip_py)], [9, 14, 12, 1], (dirx, .5, 0), 'yellow2', 6, 3, 8, seed=57 + q + k)
        leaf(K, [p(ox + dirx * 8, 292, 985), p(ox + dirx * 14, 284, 1050), p((ox + tip_x) / 2 + dirx * 6, 262, 1105), p(tip_x - dirx * 2, 228, tip_py - 4)], [8, 14, 12, 1], (dirx, -.1, 0), 'rust', 6, 3, 8, seed=58 + q + k)
        K.hull([p(ox + x, sx, py) for x in (-dirx * 14, dirx * 8) for sx, py in ((286, 975), (244, 985), (240, 1080), (278, 1080))] + [p(tip_x - dirx * 4, 232, tip_py - 18)], 'black', 2)
        leaf(K, [p(ox - dirx * 2, 242, 975), p(ox + dirx * 2, 236, 1040), p((ox + tip_x) / 2, 234, 1100), p(tip_x - dirx * 3, 228, tip_py - 14)], [9, 16, 11, 1], (-dirx * .5, 1, 0), 'yellow2', 5, 2, 6, seed=48 + q + k)
        lamptube(K, p(ox + dirx * 16, 268, 1024), p((ox + tip_x) / 2 + dirx * 14, 247, 1122), 8, 5)
        ball(K, p(ox + dirx * 10, 270, 1008), 10)
        leaf(K, [p(ox + dirx * 20, 252, 965), p(ox + dirx * 26, 266, 990), p(ox + dirx * 22, 290, 1014)], [6, 12, 3], (dirx, .2, .3), 'yellow2', 4, 1, 6, seed=59 + q + k)
    pod(206, 252, 1130, 1, 0); pod(126, 143, 1163, -1, 20)
    # ふくらはぎの真後ろの大きな光る管と、それを囲む板
    K.hull([p(x, sx, py) for x, sx, py in ((140, 300, 985), (190, 300, 985), (150, 276, 1000), (182, 276, 1000), (160, 282, 1140), (198, 282, 1140), (180, 300, 1165))], 'dark', 3)
    lamptube(K, p(165, 268, 1022), p(182, 276, 1135), 11, 9)
    leaf(K, [p(196, 292, 960), p(204, 278, 1020), p(200, 280, 1090), p(192, 290, 1150)], [8, 15, 12, 1], (.7, 1, 0), 'yellow2', 6, 3, 7, seed=61 + q)
    leaf(K, [p(140, 292, 960), p(140, 278, 1020), p(152, 282, 1090), p(168, 292, 1150)], [8, 15, 12, 1], (-.7, 1, 0), 'yellow', 6, 3, 7, seed=62 + q)
    # すねの下の横と後ろ: 白い細板、紫の刃（先は側面図の (262,1228)）
    leaf(K, [p(224, 322, 1112), p(234, 312, 1150), p(238, 308, 1203)], [8, 17, 3], (1, .1, 0), 'yellow', 8, 2, 8, seed=63 + q)
    leaf(K, [p(172, 322, 1112), p(174, 312, 1150), p(182, 308, 1210)], [8, 17, 3], (-1, .1, 0), 'yellow', 8, 2, 8, seed=64 + q)
    leaf(K, [p(196, 304, 1090), p(206, 292, 1150), p(214, 276, 1200), p(216, 261, 1230)], [20, 24, 15, 1], (0, 1, .15), 'yellow2', 9, 3, 8, seed=65 + q)
    # ---- 足（かかとの高い、先のとがった靴）----
    ball(K, ank, 21)
    for sd in (1, -1):
        leaf(K, [ank + V((sd * 20, -4, 34)), ank + V((sd * 25, -8, 8)), ank + V((sd * 24, -26, -14))], [16, 19, 3], (sd, 0, 0), 'yellow2', 6, 1, 7, seed=66 + q + sd)
    K.hull([p(224 + x, sx, py) for x in (-19, 19) for sx, py in ((286, 1258), (344, 1252), (352, 1300), (328, 1316), (290, 1306))], 'dark', 5)
    mech(K, p(222, 304, 1262), p(228, 344, 1300), 25, 24, 3, seed=68 + q, cables=4)
    for sd in (1, -1): leaf(K, [p(225 + sd * 23, 292, 1268), p(226 + sd * 26, 318, 1282), p(228 + sd * 24, 334, 1312)], [8, 19, 6], (sd, 0, 0), 'yellow2', 5, 1, 7, seed=69 + q + sd)
    K.hull([p(224 + x, sx, py) for x in (-16, 16) for sx, py in ((288, 1306), (320, 1306), (314, 1324), (292, 1324))], 'tread', 3)
    # 甲の白い板: 上は (360,1237)、先は (485,1380)
    toe = [[p(206, 352, 1262), p(212, 356, 1250), p(227, 366, 1237), p(242, 356, 1250), p(250, 350, 1262)],
           [p(196, 346, 1300), p(210, 368, 1284), p(234, 390, 1268), p(256, 368, 1284), p(268, 346, 1300)],
           [p(202, 372, 1336), p(218, 392, 1316), p(243, 416, 1302), p(268, 392, 1316), p(282, 372, 1336)],
           [p(214, 412, 1362), p(228, 426, 1346), p(250, 446, 1334), p(272, 426, 1346), p(286, 412, 1362)],
           [p(250, 480, 1378), p(251, 482, 1377), p(253, 486, 1376), p(256, 482, 1377), p(258, 480, 1378)]]
    shards(K, grid(toe, False), lambda a: V((a.x - 240, -.4 * 60, 40)), 'yellow', 2, 4, 8, ju=.02, jv=.04, eu=.02, seed=70 + q, ku=4, kv=4, back='dark')
    # 底の紫（側面図の 315〜440）
    for sd in (1, -1):
        cx = 226 + sd * 30
        g = grid([[p(cx, 312, 1312), p(cx - sd * 6, 322, 1350)], [p(cx + sd * 4, 350, 1318), p(cx, 366, 1378)], [p(cx + sd * 10 + 8, 392, 1340), p(cx + sd * 4 + 8, 400, 1380)],
                  [p(cx + 26 - sd * 14, 452, 1368), p(cx + 24 - sd * 14, 452, 1380)]], False)
        shards(K, lambda u, v: g(v, u), (sd, 0, 0), 'yellow2', 3, 1, 9, seed=72 + q + sd, back='dark')
    K.hull([p(x, sx, py) for x, sx, py in ((204, 318, 1316), (248, 318, 1316), (206, 362, 1376), (258, 362, 1376), (232, 442, 1376), (270, 442, 1376), (216, 400, 1336), (274, 400, 1336), (236, 440, 1362), (268, 440, 1362))], 'dark', 3)
    # かかと: 後ろへとがる白い刃と黒い支柱
    heel = [[p(213, 217, 1231), p(214, 218, 1232), p(215, 219, 1233)], [p(194, 262, 1262), p(214, 232, 1268), p(234, 262, 1262)], [p(192, 286, 1296), p(213, 250, 1308), p(234, 286, 1296)],
            [p(200, 286, 1340), p(213, 260, 1346), p(226, 286, 1340)], [p(203, 286, 1380), p(213, 270, 1380), p(223, 286, 1380)]]
    shards(K, grid(heel, False), (0, 1, 0), 'yellow', 1, 3, 8, jv=.03, seed=75 + q, ku=6, kv=5, back='dark')
    K.hull([p(213 + x, sx, py) for x in (-12, 12) for sx, py in ((258, 1262), (292, 1262), (294, 1310), (276, 1310))], 'dark', 3)
    K.hull([p(213 + x, sx, py) for x in (-8, 8) for sx, py in ((276, 1300), (300, 1304), (297, 1380), (280, 1380))], 'rubber', 2)
    K.flip = False


# ---------- 胴 ----------
def build_waist(K):
    K.bone = 'ves_waist'
    a, b = p(0, 345, 520), p(0, 346, 400)
    for i in range(6):   # 蛇腹の腹
        t = i / 5; py = 508 - 108 * t; w = 40 + 12 * t; f, bk = 379 + 10 * t, 310 - 4 * t
        K.loft([RS(0, w * k, SX0 - f + g, SX0 - bk - g, GY - py + d, 2.3) for d, k, g in ((-10, .9, 4), (-3, 1, 0), (6, 1, 0), (11, .88, 4))], 'tread' if i % 2 else 'dark', th=0, bevel=1.5)
        for s in (-1, 1):
            K.box(p(s * w * .55, f + 1, py), (16, 7, 13), 'dark' if i % 2 else 'steel', rot=(0, 0, s * 25), bevel=2)
            K.box(p(s * w * .98, 346, py), (7, 28, 14), 'dark' if i % 2 else 'tread', bevel=2)
        K.box(p(0, f + 3, py), (18, 8, 16), 'steel' if i % 2 else 'dark', bevel=2.4)
        K.box(p(0, bk - 4, py), (22, 12, 16), 'steel' if i % 2 else 'dark', bevel=3)
        for s in (-1, 1): K.box(p(s * 24, bk - 1, py), (16, 9, 13), 'dark', rot=(0, 0, -s * 20), bevel=2)
    both(K, lambda s: [K.tube([p(x + 0, sx, py) for x, sx, py in Q], r, m, 8, 4) for Q, r, m in (
        (((46, 372, 512), (54, 378, 470), (60, 384, 430), (74, 392, 398)), 5, 'rubber'), (((52, 356, 512), (58, 362, 470), (66, 366, 430), (82, 372, 398)), 4, 'steel'),
        (((48, 330, 512), (56, 326, 470), (64, 320, 430), (80, 314, 398)), 5, 'rubber'))])


def build_chest(K):
    K.bone = 'ves_chest'
    CH = [RS(0, w, SX0 - f, SX0 - b, GY - py, 2.4) for py, w, f, b in ((432, 56, 392, 306), (400, 84, 408, 298), (350, 108, 424, 284), (300, 112, 420, 276), (262, 96, 402, 276), (235, 60, 380, 290))]
    K.loft(CH, 'dark', th=0, bevel=2)
    # 首
    mech(K, p(0, 352, 262), p(0, 380, 212), 34, 27, 4, seed=80, cables=6)
    K.hull([p(x, sx, py) for x, sx, py in ((-15, 404, 250), (15, 404, 250), (0, 414, 262), (-10, 412, 284), (10, 412, 284), (0, 424, 290))], 'steel', 2)
    # 腹の上の黒い竜骨と白い小さな牙（正面図の (452,460)）
    leaf(K, [p(0, 420, 392), p(0, 414, 425), p(0, 402, 466)], [16, 13, 1], (0, -1, .1), 'yellow', 8, 1, 7, seed=81, back='dark')
    for i in range(3): K.box(p(0, 428 - i * 5, 384 + i * 13), (34 - i * 5, 14, 10), 'dark', bevel=2.5)

    def side(s):
        q = s * 9
        # 胸のえり: 中央へ落ちる白い V
        shards(K, grid([[p(2, 424, 280), p(2, 430, 300)], [p(26, 420, 266), p(30, 436, 294)], [p(62, 408, 252), p(66, 428, 284)], [p(96, 388, 250), p(104, 402, 282)]], False), (0, -1, .5), 'yellow', 1, 3, 8, seed=82 + q, back='dark')
        # 肩の付け根の紫の板（側面図の (290,190)〜(420,250) の山）
        hump = [[p(44, 404, 262), p(82, 412, 262), p(126, 400, 272)], [p(46, 378, 236), p(90, 384, 226), p(132, 376, 246)], [p(48, 340, 214), p(96, 344, 194), p(134, 342, 222)], [p(50, 306, 212), p(92, 304, 190), p(130, 306, 220)], [p(50, 278, 226), p(86, 272, 214), p(126, 276, 236)]]
        shards(K, grid(hump), lambda a: a - p(80, 335, 300), 'yellow2', 2, 4, 9, seed=83 + q, eu=.03, back='dark')
        leaf(K, [p(86, 372, 238), p(96, 352, 208), p(108, 330, 186)], [18, 17, 1], (.4, -.8, 1), 'yellow2', 7, 1, 7, seed=84 + q)
        leaf(K, [p(68, 398, 256), p(72, 380, 226), p(78, 366, 206)], [18, 15, 1], (-.2, -1, .6), 'yellow2', 7, 1, 7, seed=85 + q)
        # 肩の関節へつづく黒い蛇腹
        for i in range(5):
            K.lathe([(-5, 40 - i * 1.5), (5, 40 - i * 1.5)], p(110 + i * 12, 330 - i * 4, 306 - i * 3), LT, 'dark' if i % 2 else 'tread', 18, 2)
        mech(K, p(104, 332, 306), p(176, 312, 294), 34, 32, 3, seed=86 + q, cables=6)
        # 脇腹: 紫の板、白い小板、シアンの筋
        leaf(K, [p(108, 372, 346), p(87, 382, 392), p(64, 386, 438)], [18, 26, 4], (1, -.35, -.2), 'yellow2', 9, 2, 8, seed=87 + q)
        leaf(K, [p(118, 340, 350), p(102, 342, 392), p(76, 346, 428)], [18, 26, 6], (1, .1, -.2), 'yellow2', 9, 2, 8, seed=88 + q)
        leaf(K, [p(118, 398, 340), p(108, 402, 366), p(98, 402, 392)], [14, 14, 2], (1, -.5, 0), 'yellow', 6, 1, 7, seed=89 + q)
        strip(K, p(74, 412, 402), p(56, 404, 432), 4.5, 'glow', (.6, -1, 0), 4)
        strip(K, p(82, 408, 408), p(64, 400, 436), 3, 'glow', (.6, -1, 0), 4)
        # 背中: 紫の長い板と、黒い肋
        leaf(K, [p(46, 282, 214), p(50, 266, 270), p(48, 270, 330), p(38, 288, 388)], [11, 17, 14, 2], (.4, 1, .1), 'yellow2', 7, 3, 8, seed=90 + q)
        for i in range(6):
            K.tube([p(18, 284 + i * 3.2, 300 + i * 22), p(50, 280 + i * 3, 292 + i * 22), p(84 - i * 5, 292 + i * 2, 284 + i * 22), p(104 - i * 8, 318, 284 + i * 22)], 7.5, 'dark' if i % 2 else 'tread', 8, 4)
        # 翼とマントの付け根
        K.box(p(98, 262, 262), (56, 40, 74), 'dark', rot=(0, 0, 20), bevel=6)
        ball(K, p(118, 236, 278), 22, (0.4, 1, 0))
        leaf(K, [p(70, 268, 212), p(84, 252, 240), p(88, 252, 286)], [16, 24, 5], (.2, 1, .3), 'yellow2', 8, 2, 8, seed=91 + q)
    both(K, side)
    # 背骨の白い板（どくろのような形、背面図の中央）
    sp = [[p(-2, 290, 226), p(-1, 288, 226), p(0, 286, 226), p(1, 288, 226), p(2, 290, 226)], [p(-32, 276, 262), p(-17, 264, 262), p(0, 254, 262), p(17, 264, 262), p(32, 276, 262)],
          [p(-34, 274, 300), p(-18, 258, 300), p(0, 248, 304), p(18, 258, 300), p(34, 274, 300)], [p(-24, 280, 345), p(-13, 264, 348), p(0, 256, 352), p(13, 264, 348), p(24, 280, 345)], [p(-12, 292, 396), p(-6, 280, 398), p(0, 274, 400), p(6, 280, 398), p(12, 292, 396)]]
    shards(K, grid(sp), (0, 1, 0), 'yellow', 2, 4, 9, ju=.015, jv=.03, seed=92, ku=4, kv=4, back='dark')
    K.hull([p(x, sx, py) for x, sx, py in ((-8, 244, 330), (8, 244, 330), (0, 246, 312), (-8, 262, 332), (8, 262, 332))], 'black', 1)
    for i in range(3): K.box(p(0, 262 + i * 5, 366 + i * 9), (17 - i * 2, 8, 6), 'dark', bevel=1.5)


def build_core(K):
    """胸の光る核（むき出しの配線の奥で光る）。塗らずに残す部品。"""
    K.bone = 'ves_core'
    c = p(0, 436, 338)
    K.lathe([(-12, 0), (-10, 9), (-3, 14), (8, 14), (18, 9), (24, 0)], c, FWD, 'glow', 20, 0)
    R = random.Random(4)
    K.hull([p(x, sx, py) for x, sx, py in ((-54, 418, 300), (54, 418, 300), (-56, 418, 350), (56, 418, 350), (-24, 420, 398), (24, 420, 398), (0, 430, 300), (-30, 432, 340), (30, 432, 340), (0, 430, 392))], 'black', 3)
    for i in range(30):   # 核へ巻きこむ管（黒の間に細い光の筋）
        lit = i % 5 in (0, 2); a = 2 * PI * i / 30 + R.uniform(-.2, .2); r = R.uniform(50, 66); w = R.uniform(-1.3, 1.3); z0 = R.uniform(432, 438) if lit else R.uniform(424, 438)
        k0, k1 = (R.uniform(.55, 1), R.uniform(.24, .5)) if lit else (1, .28)
        def at(t, sx):
            k = k0 + (k1 - k0) * t; h = a + w * t + .22 * math.sin(t * 9 + i)
            return V((math.cos(h) * r * k, SX0 - sx, c.z + math.sin(h) * r * .9 * k))
        K.tube([at(t, z0 + 10 * t) for t in (0, .3, .65, 1)], R.uniform(1.2, 2.4) if lit else R.uniform(4, 7.5), 'glow' if lit else R.choice(['dark', 'rust', 'tread', 'steel']), 7, 4)


def build_plate(K, s):
    """核の両脇の白い胸板（外の端が蝶番で、ダウン中に開く）。側面図では前へとがる。"""
    K.bone = 'ves_plate_L' if s > 0 else 'ves_plate_R'; K.flip = s < 0; q = s * 3
    g = [[p(26, 430, 284), p(66, 428, 276), p(110, 398, 282)], [p(50, 448, 300), p(80, 440, 300), p(118, 398, 308)], [p(64, 456, 326), p(88, 446, 330), p(117, 400, 338)],
         [p(58, 458, 354), p(80, 446, 360), p(111, 402, 366)], [p(28, 454, 382), p(52, 444, 388), p(80, 406, 392)], [p(20, 432, 422), p(38, 428, 426), p(58, 408, 420)], [p(20, 418, 470), p(24, 418, 466), p(30, 410, 452)]]
    shards(K, grid(g), (.35, -1, 0), 'yellow', 2, 5, 9, ju=.05, jv=.035, eu=.05, ev=(.02, .02), seed=95 + q, ku=5, kv=4, back='dark', lift=3)
    for x, sx, py in ((112, 408, 300), (108, 412, 350), (50, 440, 408)): K.bolt(p(x, sx, py), (.6, -1, 0), 3, 'dark')
    K.flip = False


def build_head(K):
    K.bone = 'ves_head'
    K.loft([RS(0, w, SX0 - f, SX0 - b, GY - py, 2.2) for py, w, f, b in ((232, 12, 412, 372), (212, 22, 418, 360), (185, 28, 430, 352), (160, 26, 436, 356), (142, 16, 424, 372))], 'dark', th=0, bevel=1)

    def side(s):
        q = s * 9
        # 面: 中央の稜線から頬へ（紫）
        mask = [[p(1, 455, 166), p(20, 440, 160), p(30, 414, 154)], [p(1, 447, 185), p(22, 432, 182), p(35, 402, 178)], [p(1, 437, 205), p(18, 424, 204), p(31, 400, 200)], [p(1, 427, 224), p(11, 418, 223), p(20, 402, 216)], [p(1, 417, 243), p(3, 415, 241), p(6, 410, 234)]]
        shards(K, grid(mask), (.8, -1, 0), 'yellow2', 1, 3, 5, seed=100 + q, ku=6, kv=4, gap=1.2, back='black', lift=.6, eu=.0)
        # 目
        strip(K, p(25, 424, 184), p(32, 411, 190), 4.5, 'glow', (1, -.8, 0), 4)
        # 額から頭頂の白い兜
        crown = [[p(1, 458, 164), p(8, 452, 164), p(18, 440, 160)], [p(1, 442, 142), p(14, 436, 146), p(26, 422, 152)], [p(1, 426, 124), p(16, 420, 134), p(29, 402, 148)], [p(1, 400, 128), p(16, 396, 136), p(30, 384, 150)], [p(1, 370, 138), p(12, 368, 143), p(24, 362, 154)]]
        shards(K, grid(crown), (.5, 0, 1), 'yellow', 1, 3, 6, seed=101 + q, ku=6, kv=4, gap=1.4, back='black', lift=.6)
        # こめかみの紫の帯と後ろへとがる刃、白い頬当て
        leaf(K, [p(31, 420, 162), p(35, 392, 158), p(30, 360, 154), p(12, 330, 145)], [9, 13, 10, 1], (1, 0, .2), 'yellow2', 5, 3, 6, seed=102 + q)
        leaf(K, [p(33, 390, 170), p(33, 370, 176), p(28, 344, 166)], [12, 14, 5], (1, .3, 0), 'yellow', 4, 1, 6, seed=103 + q)
        leaf(K, [p(30, 384, 176), p(29, 390, 200), p(22, 398, 226)], [12, 12, 3], (1, .1, 0), 'yellow', 4, 1, 6, seed=104 + q)
        # 角 4 本（側面図の先: (402,50) (335,52) (376,82) (314,90)）
        spike(K, p(27, 418, 158), p(28, 411, 110), p(30, 402, 49), 6.5, 6.5, 'yellow2')
        spike(K, p(30, 392, 150), p(46, 365, 112), p(78, 336, 53), 7, 9, 'yellow2')
        spike(K, p(24, 396, 138), p(27, 385, 114), p(31, 376, 81), 4.5, 4.5, 'yellow')
        spike(K, p(31, 388, 158), p(42, 350, 124), p(60, 314, 90), 5.5, 6.5, 'yellow2')
        K.lathe([(-2, 9), (3, 9), (5, 5)], p(35, 402, 166), LT, 'dark', 12, .6)
    both(K, side)
    # 後頭部
    leaf(K, [p(0, 352, 148), p(0, 344, 172), p(0, 352, 206)], [20, 30, 24], (0, 1, 0), 'yellow2', 6, 2, 6, seed=105)
    leaf(K, [p(0, 372, 137), p(0, 356, 133), p(0, 330, 128)], [10, 9, 1], (0, .3, 1), 'yellow', 5, 1, 5, seed=106)
    # 中央の光の筋（額からあごまで）
    for a, b, w in ((p(0, 459, 163), p(0, 439, 205), 4), (p(0, 439, 203), p(0, 419, 244), 3.4)): strip(K, a, b, w, 'glow', (0, -1, .1), 5)


def build_cape(K):
    """翼の下から流れる左右 2 枚ずつの裂けた布。長い布（後ろ）と、体の横へ回る短い布。"""
    K.bone = 'ves_cape'
    R = random.Random(12); G = [[R.random() for _ in range(64)] for _ in range(64)]
    def ns(x, y):
        i, j = int(math.floor(x)), int(math.floor(y)); a, b = x - i, y - j; g = lambda m, n: G[m % 64][n % 64]
        return (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b

    def side(s):
        o = 20 * s
        A = [[p(48, 262, 292), p(76, 250, 290), p(112, 238, 296)], [p(34, 226, 440), p(92, 142, 440), p(158, 190, 440)], [p(28, 206, 620), p(110, 84, 620), p(214, 142, 620)],
             [p(26, 182, 790), p(130, 34, 790), p(272, 98, 790)], [p(26, 166, 940), p(150, 4, 1000), p(346, 30, 1010)]]
        g = grid(A)
        # 裾: 三角の裂け目が深さをまちまちに並ぶ（節は布の格子に合わせる）
        def hem(n, deep, seed):
            R_ = random.Random(seed); k = []
            while len(k) < n + 1:
                w = R_.choice((3, 4, 5, 6)); c = 1 - deep * R_.random() ** 1.5; m = R_.randint(1, w - 1); b = c - R_.uniform(.04, .15)
                k += [b + (c - b) * (i / m if i < m else (w - i) / (w - m)) ** 1.0 for i in range(w)]
            return k[:n + 1]
        ha, hb = hem(64, .15, 5 + s), hem(40, .2, 9 + s)
        for i in range(5): ha[64 - i] = 1 - .035 * i
        for i in range(18): ha[i] *= .90 + .005 * i
        def fa(u, v):
            w = v * lin(ha, u); q = g(u, w)
            k = w * (1 - .3 * w); q.y += 15 * math.sin(u * PI * 6 + .6) * k + 6 * math.sin(u * PI * 13 + 2) * k; q.x += 8 * math.cos(u * PI * 6) * k; return q
        def ta(u, v):
            hole = ns(u * 16 + o, v * 11) * .55 + ns(u * 38 + o, v * 20 + 9) * .45
            return hole - (1.17 - .60 * v) if .45 < v < .99 else -1
        cloth(K, fa, 64, 56, 5, 'grey', ta)
        B = [[p(84, 250, 288), p(112, 238, 292), p(134, 250, 300)], [p(108, 212, 400), p(158, 194, 400), p(172, 236, 400)], [p(130, 178, 520), p(196, 172, 520), p(196, 246, 520)], [p(150, 140, 640), p(226, 170, 640), p(208, 244, 640)], [p(158, 116, 740), p(246, 168, 730), p(214, 240, 712)]]
        gb = grid(B)
        def fb(u, v):
            w = v * lin(hb, u); q = gb(u, w); d = 9 * math.sin(u * PI * 5 + 1) * w * .8; q.x += d; q.y += d * .6; return q
        def tb(u, v):
            hole = ns(u * 13 + o, v * 9 + 30) * .55 + ns(u * 29 + o, v * 14 + 40) * .45
            return hole - (1.15 - .56 * v) if .45 < v < .99 else -1
        cloth(K, fb, 40, 36, 5, 'grey', tb)
        # 肩の留め具
        shards(K, grid([[p(44, 274, 270), p(84, 250, 262), p(126, 246, 276)], [p(46, 262, 300), p(86, 236, 298), p(130, 236, 310)]]), (0, 1, .3), 'yellow2', 3, 1, 8, seed=110 + s, back='dark')
    both(K, side)


def build_thruster(K, s):
    """背中から斜め上へ伸びる推進翼。内側前の大きな羽と外側後ろの羽の間に、光る管が通る。"""
    K.bone = 'ves_thruster_L' if s > 0 else 'ves_thruster_R'; K.flip = s < 0; q = s * 4
    e, d = (.76, .65, 0), (.65, -.76, 0)
    fin(K, [(p(116, 226, 312), 14, 14), (p(134, 224, 252), 30, 22), (p(147, 220, 205), 38, 24), (p(176, 184, 145), 32, 20), (p(208, 146, 88), 23, 15), (p(235, 116, 42), 13, 9), (p(252, 96, 9), 3, 4)], e, d, 'yellow2', 120 + q, 5)
    fin(K, [(p(136, 170, 336), 9, 9), (p(168, 152, 290), 17, 15), (p(200, 136, 235), 20, 17), (p(222, 118, 170), 17, 15), (p(241, 98, 105), 13, 11), (p(262, 73, 35), 3, 4)], e, d, 'yellow2', 122 + q, 5)
    # 光る管と、上下の黒い口金・支柱。羽の間は黒い枠でふさぐ
    K.hull([p(x, sx, py) + V(d) * h for x, sx, py in ((160, 208, 236), (196, 156, 236), (194, 164, 120), (232, 112, 110), (222, 126, 62), (246, 92, 60)) for h in (-7, 5)], 'black', 1.5)
    lamptube(K, p(182, 188, 224), p(220, 122, 92), 15, 9)
    K.cyl(p(222, 120, 90), p(234, 102, 50), 9, 'dark', 10, 6)
    spike(K, p(230, 106, 62), p(240, 95, 42), p(251, 80, 20), 8, 9, 'dark')
    mech(K, p(180, 192, 232), p(120, 164, 352), 20, 13, 5, seed=124 + q, cables=4, mat='steel')
    # 翼の下の白い割れ板（側面図の (113,225)〜(158,345)）
    leaf(K, [p(212, 118, 222), p(196, 120, 268), p(164, 138, 310), p(126, 158, 346)], [10, 17, 13, 2], (.55, .75, -.2), 'yellow', 7, 3, 7, seed=125 + q)
    leaf(K, [p(200, 142, 232), p(180, 150, 276), p(146, 166, 330)], [14, 16, 3], (1, -.1, -.2), 'yellow2', 6, 2, 7, seed=126 + q)
    leaf(K, [p(182, 214, 190), p(172, 222, 226), p(152, 214, 268)], [12, 17, 4], (.8, -.6, .2), 'yellow2', 6, 2, 7, seed=127 + q)
    leaf(K, [p(164, 214, 140), p(154, 226, 170), p(146, 236, 196)], [4, 12, 5], (.2, -1, .4), 'drill', 5, 1, 6, seed=128 + q)
    K.lathe([(0, 10), (10, 13), (13, 9), (6, 7)], p(121, 165, 348), p(108, 160, 380) - p(121, 165, 348), 'dark', 12, .6)
    K.flip = False


# ---------- 腕 ----------
def build_upperarm(K, s):
    K.bone = 'ves_upperarm_L' if s > 0 else 'ves_upperarm_R'; K.flip = s < 0; q = s * 6
    sh, el = p(225, 305, 285), p(239, 291, 450)
    # 肩当て: 横に穴のあいた丸い殻。下は裂けた花びらになって垂れる
    C = p(186, 298, 300); RX, RY, RZ = 110, 105, 107
    def dome(u, v):
        th = math.radians(-26 + 232 * u)   # 前下 → 上 → 後ろ下
        ph = math.radians(33 + 63 * v); c, z = math.cos(th), math.sin(th)
        k = math.sin(ph); y = -c * k * RY; zz = z * k * RZ; x = math.cos(ph) * RX
        if z < 0: x = x * (1 - .25 * -z) + 18 * -z; y *= 1 + .32 * -z
        t = math.radians(-13); x, y = x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)   # 穴を少し前へ向ける
        return C + V((x, y, zz))
    shards(K, dome, lambda a: a - C, 'yellow', 7, 3, 9, ju=.022, jv=.09, eu=.02, ev=(.16, .10), gap=2.4, seed=132 + q, ku=5, kv=5, lift=4, tilt=2, back='black', inner='black')
    # 殻の内側と穴の奥の機械
    K.lathe([(-40, 0), (-38, 60), (-10, 78), (14, 70), (22, 40), (24, 0)], p(196, 300, 300), LT, 'black', 24, 0)
    k = K
    for r0, r1, x, m in ((52, 40, 224, 'dark'), (38, 27, 232, 'tread'), (25, 13, 238, 'steel')):
        k.lathe([(-10, r0), (4, r0), (7, r1 + 3), (3, r1), (-10, r1)], p(x, 312, 286), (1, -.2, 0), m, 22, 1)
    ball(K, p(240, 314, 286), 15); R = random.Random(9)
    for i in range(9):
        a = 2 * PI * i / 9; K.box(p(230, 304 + math.cos(a) * 42, 286 + math.sin(a) * 42), (14, 11, 9), R.choice(['dark', 'steel', 'tread']), rot=(math.degrees(a), 0, 0), bevel=2)
        K.tube([p(226, 304 + math.cos(a) * 50, 286 + math.sin(a) * 50), p(242, 304 + math.cos(a + .4) * 32, 286 + math.sin(a + .4) * 32), p(240, 304 + math.cos(a + .8) * 12, 286 + math.sin(a + .8) * 12)], 3, 'rubber' if i % 2 else 'steel', 7, 3)
    # 垂れる花びら: 前・外・後ろ
    leaf(K, [p(238, 380, 296), p(254, 372, 336), p(262, 352, 398)], [28, 30, 1], (.8, -.6, 0), 'yellow', 6, 1, 8, seed=133 + q)
    leaf(K, [p(184, 398, 300), p(194, 392, 340), p(206, 374, 384)], [32, 33, 1], (.3, -1, 0), 'yellow', 8, 2, 8, seed=134 + q)
    leaf(K, [p(270, 324, 318), p(276, 326, 352), p(270, 316, 394)], [20, 20, 1], (1, -.1, 0), 'yellow', 8, 2, 8, seed=135 + q)
    leaf(K, [p(276, 250, 308), p(290, 246, 350), p(297, 238, 392)], [20, 19, 1], (1, .3, 0), 'yellow', 8, 2, 8, seed=136 + q)
    leaf(K, [p(252, 218, 296), p(262, 206, 322), p(266, 198, 350)], [22, 18, 1], (.7, .8, 0), 'yellow', 7, 1, 8, seed=137 + q)
    leaf(K, [p(214, 198, 290), p(224, 202, 340), p(236, 214, 394)], [32, 31, 1], (.2, 1, 0), 'yellow', 9, 2, 8, seed=138 + q)
    leaf(K, [p(166, 200, 290), p(168, 206, 328), p(172, 222, 366)], [30, 26, 1], (-.1, 1, 0), 'yellow', 8, 1, 8, seed=139 + q)
    leaf(K, [p(142, 384, 288), p(150, 384, 316), p(158, 372, 348)], [16, 18, 1], (-.3, -1, 0), 'yellow', 6, 1, 8, seed=140 + q)
    # 二の腕: 黒い芯、白と紫の筒板
    mech(K, sh + V((0, 0, -20)), el, 33, 25, 6, seed=141 + q, cables=6)
    leaf(K, [p(258, 306, 322), p(264, 310, 380), p(256, 304, 430)], [32, 34, 4], (1, -.1, 0), 'yellow', 11, 2, 9, seed=142 + q)
    leaf(K, [p(222, 344, 330), p(226, 342, 385), p(236, 326, 424)], [26, 30, 8], (.1, -1, 0), 'yellow2', 9, 2, 9, seed=143 + q)
    leaf(K, [p(192, 316, 335), p(200, 314, 390), p(212, 300, 428)], [24, 26, 6], (-1, -.2, 0), 'yellow2', 9, 2, 8, seed=144 + q)
    leaf(K, [p(230, 258, 330), p(238, 256, 385), p(244, 262, 424)], [22, 24, 6], (.2, 1, 0), 'dark', 7, 2, 8, seed=145 + q)
    ball(K, el, 25, LT)
    K.flip = False


def build_forearm(K, s):
    K.bone = 'ves_forearm_L' if s > 0 else 'ves_forearm_R'; K.flip = s < 0; q = s * 6
    el, wr = p(239, 291, 450), p(318, 286, 645)
    mech(K, el.lerp(wr, .05), wr, 24, 19, 6, seed=150 + q, cables=5)
    # 白い筒板: 中心と半径を正面図・側面図から
    secs = [(478, 252, 38, 274, 33), (510, 266, 46, 272, 40), (560, 284, 42, 277, 35), (610, 305, 35, 284, 26), (646, 313, 25, 287, 20)]
    def f(u, v):
        x, w, sx, d = (cr([c[i] for c in secs], v) for i in (1, 2, 3, 4)); py = cr([c[0] for c in secs], v)
        a = 2 * PI * u + PI / 2; k = 1 / max(abs(math.cos(a)), abs(math.sin(a)), .78) * .82   # 角ばった断面
        return p(x + math.cos(a) * w * k, sx + math.sin(a) * d * k, py)
    ctr = lambda a: a - p(cr([c[1] for c in secs], min(max((GY - a.z - 478) / 168, 0), 1)), 278, GY - a.z)
    shards(K, f, ctr, 'yellow', 5, 3, 8, ju=.03, jv=.06, ev=(.12, .1), seed=151 + q, ku=4, kv=5, back='dark', lift=3)
    # ひじへ立ち上がる刃（側面図の先: (228,445) (255,415) (295,465)）
    leaf(K, [p(300, 262, 560), p(296, 256, 500), p(280, 252, 450), p(268, 254, 413)], [10, 21, 16, 1], (1, .1, .1), 'yellow', 9, 2, 8, seed=152 + q)
    leaf(K, [p(282, 246, 560), p(272, 236, 512), p(262, 229, 478), p(254, 227, 444)], [9, 18, 14, 1], (.4, 1, 0), 'yellow', 8, 2, 8, seed=153 + q)
    leaf(K, [p(300, 304, 580), p(296, 306, 530), p(284, 302, 494), p(278, 296, 464)], [9, 17, 15, 1], (1, -.5, 0), 'yellow', 8, 2, 8, seed=154 + q)
    leaf(K, [p(246, 292, 580), p(226, 288, 530), p(212, 282, 496), p(208, 276, 470)], [9, 22, 17, 1], (-1, -.2, .1), 'yellow', 8, 2, 8, seed=155 + q)
    leaf(K, [p(250, 318, 478), p(262, 322, 505), p(270, 316, 550)], [17, 17, 1], (0, -1, .1), 'yellow2', 6, 1, 8, seed=156 + q)
    # 手首へとがる板
    leaf(K, [p(330, 302, 600), p(336, 304, 628), p(338, 300, 652)], [12, 11, 1], (1, -.4, 0), 'yellow', 5, 1, 7, seed=157 + q)
    leaf(K, [p(330, 268, 600), p(334, 266, 622), p(334, 268, 644)], [12, 11, 1], (1, .5, 0), 'yellow', 5, 1, 7, seed=158 + q)
    K.flip = False


def build_hand(K, s):
    """右は柄を握るこぶし、左は力を抜いて開いた手。"""
    K.bone = 'ves_hand_L' if s > 0 else 'ves_hand_R'; K.flip = s < 0; q = s * 6
    w = p(318, 286, 645); ball(K, w, 15)
    mech(K, w, p(320, 288, 662), 18, 21, 2, seed=160 + q, cables=4)
    def finger(pts, r):
        for a, b, k in zip(pts, pts[1:], (1, .9, .78, .66)):
            K.cyl(a, b, r * k, 'dark', 9, r * k * .9); K.lathe([(-r * .5, r * k * 1.12), (r * .5, r * k * 1.12)], a, b - a, 'steel', 9, .5)
    if s < 0:
        K.hull([p(x, sx, py) for x, sx, py in ((304, 270, 654), (334, 270, 654), (304, 304, 654), (334, 304, 654), (300, 268, 690), (338, 268, 690), (302, 296, 694), (336, 296, 694))], 'dark', 4)
        for i in range(4):
            py = 664 + i * 11
            finger([p(340, 272 + i, py), p(344, 296 + i, py + 2), p(328, 312 + i, py + 3), p(308, 308 + i, py + 4)], 6.6)
        finger([p(302, 286, 660), p(296, 304, 672), p(310, 316, 684)], 7)
        leaf(K, [p(342, 262, 660), p(347, 276, 676), p(344, 290, 700)], [10, 13, 3], (1, .1, 0), 'yellow2', 4, 1, 5, seed=161)
        leaf(K, [p(338, 300, 652), p(344, 304, 668), p(346, 306, 690)], [6, 8, 1], (1, -.5, 0), 'yellow', 3, 1, 5, seed=162)
    else:
        K.hull([p(x, sx, py) for x, sx, py in ((306, 270, 656), (330, 270, 656), (306, 304, 656), (330, 304, 656), (314, 266, 698), (336, 266, 698), (314, 308, 696), (336, 308, 696))], 'dark', 4)
        for i, sx in enumerate((306, 294, 281, 269)):
            l = (1, 1.08, 1, .85)[i]
            finger([p(326, sx, 694), p(334, sx + 3, 694 + 24 * l), p(330, sx + 7, 694 + 42 * l), p(320, sx + 10, 694 + 56 * l)], 6.4)
        finger([p(312, 308, 668), p(304, 320, 690), p(306, 326, 712)], 6.8)
        leaf(K, [p(336, 288, 652), p(343, 288, 672), p(342, 288, 698)], [12, 16, 6], (1, 0, .1), 'yellow2', 5, 1, 5, seed=163)
    K.flip = False


# ---------- 剣（柄と刃は、それぞれの原点から -Y へ伸びる向きで書く。刃は +Z の側＝三面図では前）----------
def build_hilt(K):
    K.bone = 'ves_hilt'
    K.lathe([(-34, 0), (-32, 6), (-24, 9), (-20, 7), (28, 7.5), (36, 11)], (0, 0, 0), FWD, 'dark', 12, .8)
    for y in range(-14, 24, 8): K.lathe([(-2, 8.8), (2, 8.8)], (0, -y, 0), FWD, 'rust', 12, .5)
    K.hull([V((x, y, z)) for x, y, z in ((-8, -30, -18), (8, -30, -18), (-8, -30, 18), (8, -30, 18), (-13, -52, -34), (13, -52, -34), (-13, -52, 34), (13, -52, 34), (-10, -84, -34), (10, -84, -34), (-10, -84, 30), (10, -84, 30))], 'dark', 3)
    for s in (-1, 1):       # 鍔: 前後へ張り出す白い爪（上向きと下向き）
        leaf(K, [V((0, -34, s * 14)), V((0, -40, s * 36)), V((0, -56, s * 56)), V((0, -88, s * 70))], [13, 15, 13, 1], (0, .75, s * .6), 'yellow', 7, 2, 9, seed=170 + s)
        leaf(K, [V((0, -38, s * 12)), V((0, -26, s * 34)), V((0, -2, s * 48))], [11, 10, 1], (0, .5, -s * .5), 'yellow', 5, 1, 8, seed=172 + s)
        for x in (-1, 1):
            leaf(K, [V((x * 12, -32, 0)), V((x * 17, -46, s * 14)), V((x * 15, -72, s * 34))], [12, 13, 1], (x, .1, 0), 'yellow', 5, 1, 6, seed=174 + s + 3 * x)
            strip(K, (x * 14, -58, s * 5), (x * 14, -88, s * 9), 4.5, 'glow', (x, 0, 0), 4)
            K.lathe([(0, 5), (3, 4), (4, 0)], (x * 13, -66, s * 26), (x, 0, 0), 'glow', 6, 0)
            K.lathe([(-1, 8), (2, 8), (3, 5.5)], (x * 12, -66, s * 26), (x, 0, 0), 'dark', 12, .5)


def build_blade(K):
    """片刃の大剣。黒い鋼の背に、光る刃（+Z の側）。塗らずに残す部品。"""
    K.bone = 'ves_blade'
    L = BLADE_LEN / KPX
    # (長さの割合, 背 z, 黒と光の境 z, 刃先 z, 厚み)
    S = [(0, -34, 14, 30, 8), (.05, -35, 13, 32, 8.5), (.4, -31, 14, 36, 8), (.72, -20, 18, 41, 7), (.86, -6, 25, 45, 6), (.93, 14, 28, 48, 4)]
    dark = [[V((x * t, -k * L, z)) for x, z in ((0, a), (.9, a + 7), (1, a + 20), (1, m - 8), (.55, m), (-.55, m), (-1, m - 8), (-1, a + 20), (-.9, a + 7))] for k, a, m, e, t in S]
    for i in range(5):      # 背は割れ目の入った鋼の節
        j0, j1 = i / 5, (i + .985) / 5; r = lambda u: [cr([d[n] for d in dark], u) for n in range(9)]
        K.loft([r(j0 + (j1 - j0) * n / 4) for n in range(5)], ('steel', 'tread', 'steel', 'tread', 'steel')[i], th=0, bevel=1.2)
    for x in (-1, 1):       # 樋（ひ）の溝と金具
        for a, b in ((.06, .3), (.33, .52), (.56, .74)):
            f = lambda u: -34 + 26 + 14 * max(0, u - .4) * 2
            strip(K, (x * 8.2, -a * L, f(a)), (x * (8.4 - 2.4 * b), -b * L, f(b)), 3, 'black', (x, 0, 0), 2)
        for u in (.08, .22, .45, .63): K.bolt((x * 7.8, -u * L, -8 + u * 20), (x, 0, 0), 3, 'dark')
    G = S + [(.97, 34, 34, 50, 2.6), (1, 51, 51, 52, .6)]
    K.loft([[V((x * t * .62, -k * L, z)) for x, z in ((1, m - 4), (.8, (m + e) / 2), (0, e), (-.8, (m + e) / 2), (-1, m - 4))] for k, a, m, e, t in G], 'glow', th=0, bevel=0)
    for x in (-1, 1): K.box((x * 4, -6, 0), (12, 26, 58), 'dark', bevel=3)


def build():
    MT = kmats('vs_', COL, {'glow': (0x5fe2ff, 4.5), 'lamp': (0x4a8cff, 3)})
    K = Kit()
    build_pelvis(K); build_waist(K); build_chest(K); build_core(K); build_head(K); build_cape(K); build_hilt(K); build_blade(K)
    for s in (1, -1):
        for fn in (build_thigh, build_shin, build_plate, build_thruster, build_upperarm, build_forearm, build_hand): fn(K, s)
    finalize(K, MT, KPX, origins(), 'vs_', sharp=30, flat=3)


def layout():
    """立ち姿（三面図の姿）。関節はどれも回さず、剣だけ手の先で下へ向ける。"""
    T = lambda m, o, s=1: m @ xform((s * o[0], o[1], o[2]))
    hips = xform((0, HIPS_Y, 0)); torso = T(hips, TORSO); chest = T(torso, CHEST)
    out = [('ves_pelvis', [hips]), ('ves_waist', [torso]), ('ves_chest', [chest]), ('ves_core', [chest]), ('ves_head', [T(chest, HEAD)]), ('ves_cape', [T(chest, CAPE)])]
    for s, n in ((1, 'L'), (-1, 'R')):
        hip = T(hips, HIP, s); sh = T(chest, SHOULDER, s); el = T(sh, ELBOW, s); hand = T(el, HAND, s)
        out += [('ves_thigh_' + n, [hip]), ('ves_shin_' + n, [T(hip, KNEE, s)]), ('ves_plate_' + n, [T(chest, PLATE, s)]), ('ves_thruster_' + n, [T(chest, WING, s)]),
                ('ves_upperarm_' + n, [sh]), ('ves_forearm_' + n, [el]), ('ves_hand_' + n, [hand])]
        if s < 0:
            grip = T(hand, GRIP, s) @ xform((0, 0, 0), (PI / 2 - .155, -.20, 0)) @ xform((0, 0, 0), (0, 0, -.75))
            out += [('ves_hilt', [grip]), ('ves_blade', [T(grip, BLADE)])]
    return out


def origins():
    """部品ごとの関節の位置（組み立ての画素）。剣は自分の原点で書いてあるので引かない。"""
    o = {}
    for name, ms in layout():
        t = ms[0].to_translation()
        if name not in ('ves_hilt', 'ves_blade'): o[name] = (t.x / KPX, -t.z / KPX, t.y / KPX)
    return o


PREVIEW = dict(cam_pos=(-20, 12, 36), target=(0, 9.5, 0), world_color=(0.75, 0.55, 0.45), sun_dir=(-0.5, -0.4, -0.6))
