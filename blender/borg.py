"""ボルグ（四脚の移動要塞）。三面図 /mnt/project-files/concept-art/bosses/borg-{front,side-left,back}-draft.png の画素を
単位に、07号機 手作り版と同じ道具（kit.py）で組む。座標は画素（X: 正面図 x-384 で機体の左が+、Y: 側面図 x-797 で後ろが+、
Z: 1040-縦）。1 画素 = KPX 単位。側面図をいちばんの手本にして、輪郭と板の割り付けを写す:
前後の端は斜めに絞った肩の箱、間に灰色の板の区画、真ん中は台形に張り出した区画（赤い枠・網・警告縞）。区画のすき間は配管。
脚は橙に光る円盤の関節、前へ曲がる赤いすね当て、灰色の膝の塊、足首の機械、前後 2 つに割れた裾広がりの足。
前脚と後脚は前後が逆向きなので、脚は 4 本とも別の部品（FL, FR, BL, BR）。
部品の原点は src/bosses/borg.js の関節（Group）に合わせてある。"""
import math
import random
import bmesh
from mathutils import Matrix as M, Vector as V
from mathutils.bvhtree import BVHTree
from kit import Kit
from kitx import piston, hose, rail, boxd, onface, finalize, mats as kmats, _clip  # noqa: F401（_clip は dredge.py も使う）
from lib import xform

PI = math.pi
KPX = 0.0196
AO_DIST = 2.5
EDGE_R = 0.12
NOISE = 1.4
WEAR = 1.0
FWD, BK, LT, RT, UP, DN = (0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)
FLIP_Y = M.Diagonal((1, -1, 1, 1))

BODY_Y = 13.0
HIP = (4.4, -4.1, 8.75)    # 胴から股関節（x, z は左右・前後の符号を掛ける）
KNEE = (0.0, -3.2, 0.0)    # 股関節から膝（膝から地面まで 5.7）
TURRET = (0.0, 2.3, 8.45)
BARREL = (0.0, 0.3, 2.4)
POD = (3.75, 2.6, 3.85)
GUN = (0.0, 2.0, -9.85)    # 後部砲塔（ゲームでは後ろ向きに回して置く）
GUN_BARREL = (0.0, 0.6, 1.3)
CORE = (0.0, -5.0, -0.8)
LEGS = {'FL': (1, 1), 'FR': (-1, 1), 'BL': (1, -1), 'BR': (-1, -1)}   # 名前 → 左右（左が+）, 前後（前が+）

# 役割 → 色（yellow=錆びた赤の塗装、yellow2=灰色の塗装、tread=警告縞の黄、glow=炉心と灯りの橙、drill=炉心を包む琥珀色の殻）
COL = dict(yellow=0x7e3a2c, yellow2=0x6c6a64, dark=0x2e2b28, steel=0x77736b, grey=0x55524d, rust=0x6a4630, rubber=0x231f1c,
           black=0x100e0d, glow=0xffa040, chrome=0xa09a90, tread=0xc8a02a, drill=0xa04c10, lamp=0xffc070)


def px(g):
    return V((g[0] / KPX, -g[2] / KPX, g[1] / KPX))


BODY = px((0, BODY_Y, 0))


# ---------- 面に貼る道具。q は (左下, 右下, 右上, 左上) ----------
def _qf(q):
    a, b, c, d = map(V, q)
    return lambda u, v: (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v


def _qn(q, out):
    a, b, c, d = map(V, q); n = (c - a).cross(d - b).normalized()
    return n if n.dot(V(out)) > 0 else -n


def rv(K, p, n, r=2, mat='dark'):
    """軽いボルト（六角の頭だけ。底は作らない）。"""
    K.lathe([(-.3, r * 1.05), (r * .65, r * .75)], p, n, mat, 6, 0)


def tile(K, P, n, t, back, m, bev):
    """板 1 枚。面取りは表の縁だけ（枚数が多いので軽くする）。P は一周する点。"""
    b = bmesh.new(); f_ = [b.verts.new(p + n * t) for p in P]; k_ = [b.verts.new(p - n * back) for p in P]
    F = b.faces.new(f_); b.faces.new(list(reversed(k_)))
    for i in range(len(P)):
        j = (i + 1) % len(P); b.faces.new((f_[i], k_[i], k_[j], f_[j]))
    bmesh.ops.bevel(b, geom=list(F.edges), offset=bev, offset_type='OFFSET', segments=1, profile=.6, affect='EDGES', clamp_overlap=True)
    K.add(b, m)


def tri(K, P, out, th=4, mat='yellow', gap=1.2):
    """三角の板（ねじれた面を折れ目で分けて貼る）。"""
    P = [V(p) for p in P]; c = sum(P, V()) / 3; n = (P[1] - P[0]).cross(P[2] - P[0]).normalized(); n = n if n.dot(V(out)) > 0 else -n
    Q = [p + (c - p).normalized() * gap * 1.6 for p in P]; tile(K, Q, n, th, 2, mat, 1)
    for p in Q:
        rv(K, p.lerp(c, .2) + n * th, n, 2.2, 'dark')
    for a, b in zip(Q, Q[1:] + Q[:1]):
        rv(K, a.lerp(b, .5).lerp(c, .16) + n * th, n, 2, 'steel')


def panels(K, q, out, rows, cols, th=4, mat='yellow2', seed=0, alt=None, pa=.2, gap=1.1, var=2.4, riv=.6, drop=0, jit=.16, patch=.14):
    """面を不ぞろいの装甲板で覆う（段ごとに割りをずらす）。alt: 混ぜる材質、pa: その割合"""
    R = random.Random(seed * 31 + 5); f = _qf(q); n = _qn(q, out); a, b, c, d = map(V, q)
    L, H = ((b - a).length + (c - d).length) / 2, ((d - a).length + (c - b).length) / 2
    ve = rows if isinstance(rows, (list, tuple)) else [i / rows for i in range(rows + 1)]
    for r in range(len(ve) - 1):
        k = max(1, cols + R.choice([0, 0, -1, 1]) if cols > 2 else cols)
        ue = [0] + [(i + R.uniform(-jit, jit)) / k for i in range(1, k)] + [1]
        for i in range(k):
            if R.random() < drop:
                continue
            u0, u1, v0, v1 = ue[i] + gap / L, ue[i + 1] - gap / L, ve[r] + gap / H, ve[r + 1] - gap / H
            t = th + R.uniform(-var, var) / 2; m = R.choice(alt) if alt and R.random() < pa else mat
            P = [f(u0, v0), f(u1, v0), f(u1, v1), f(u0, v1)]
            tile(K, P, n, t, 2, m, 1)
            w, h = (u1 - u0) * L, (v1 - v0) * H
            if min(w, h) > 14:
                for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    if R.random() < riv:
                        du, dv = 5 / w, 5 / h
                        p = f(u0 + (u1 - u0) * (du if x == 0 else 1 - du), v0 + (v1 - v0) * (dv if y == 0 else 1 - dv))
                        rv(K, p + n * t, n, R.uniform(1.6, 2.4), R.choice(['dark', 'steel', 'grey']))
                if R.random() < patch and min(w, h) > 24:   # つぎ当ての板
                    x0, y0 = R.uniform(.1, .4), R.uniform(.1, .4); x1, y1 = x0 + R.uniform(.35, .5), y0 + R.uniform(.35, .5)
                    g = lambda x, y: f(u0 + (u1 - u0) * x, v0 + (v1 - v0) * y)
                    Q = [g(x0, y0), g(x1, y0), g(x1, y1), g(x0, y1)]
                    tile(K, Q, n, t + 1.8, 0, m, .7)
                    for p in Q:
                        rv(K, p.lerp(sum(Q, V()) / 4, .16) + n * (t + 1.8), n, 1.5, 'steel')


def greeb(K, q, out, n=20, seed=0, dep=12, lamps=0, big=1.0):
    """面を細かい機械（箱・管・弁・取っ手）で埋める。区画のすき間や腹の下に使う。"""
    R = random.Random(seed * 17 + 3); a, b, c, d = map(V, q)
    k = K.at(K.basis(q, out)); L, H = ((b - a).length + (c - d).length) / 2, ((d - a).length + (c - b).length) / 2
    nx = max(1, round(math.sqrt(n * L / H))); ny = max(1, round(n / nx))
    for i in range(nx):
        for j in range(ny):
            x = L * ((i + R.uniform(.25, .75)) / nx - .5); y = H * ((j + R.uniform(.25, .75)) / ny - .5)
            cw, ch = L / nx, H / ny; t = R.random(); m = R.choice(['dark', 'dark', 'grey', 'grey', 'steel', 'yellow2'])
            if t < .36:
                w, h, z = cw * R.uniform(.5, .95) * big, ch * R.uniform(.5, .95) * big, R.uniform(.4, 1) * dep
                k.box((x, y, z / 2), (w, h, z), m, bevel=1.2, seg=1)
                if min(w, h) > 9:
                    rv(k, V((x - w * .3, y + h * .3, z)), (0, 0, 1), 1.5, 'steel'); rv(k, V((x + w * .3, y - h * .3, z)), (0, 0, 1), 1.5, 'steel')
                if R.random() < .4:
                    k.box((x, y, z + 1), (w * .5, h * .35, 2.5), 'dark', bevel=.5, seg=1)
            elif t < .72:
                r = min(cw, ch) * R.uniform(.12, .24) + 1; l = cw * R.uniform(.8, 1.5); hz = R.random() < .5
                if not hz:
                    l = ch * R.uniform(.8, 1.5)
                l = min(l, (L if hz else H) * .95); e = V((l / 2, 0, 0)) if hz else V((0, l / 2, 0)); lim = (L if hz else H) / 2 - l / 2
                cc = V((max(-lim, min(lim, x)), y, dep * .5)) if hz else V((x, max(-lim, min(lim, y)), dep * .5))
                k.cyl(cc - e, cc + e, r, R.choice(['dark', 'steel', 'rubber', 'grey', 'dark']), 9, bevel=0)
                for s in R.sample((-.35, 0, .38), R.choice([1, 2])):
                    o = cc + e * 2 * s; k.lathe([(-1.6, r * 1.3), (1.6, r * 1.3)], o, e, R.choice(['steel', 'grey']), 9, 0)
            elif t < .88:
                r = min(cw, ch) * R.uniform(.25, .42)
                k.lathe([(0, r), (dep * .6, r), (dep * .75, r * .75), (dep * .75, r * .45), (dep, r * .4), (dep, 0)], (x, y, 0), (0, 0, 1), m, 12, 0)
            else:
                k.box((x, y, dep * .25), (cw * .8, ch * .8, dep * .5), 'dark', bevel=1, seg=1); K_ = k.at(M.Translation((0, 0, dep * .5))); w = min(cw * .6, 20); K_.box((x - w / 2, y, 2.5), (3, 3, 5), 'steel', bevel=0); K_.box((x + w / 2, y, 2.5), (3, 3, 5), 'steel', bevel=0); K_.box((x, y, 5), (w + 4, 3, 3), 'steel', bevel=0)
    for i in range(lamps):
        x = L * ((i + .5) / lamps - .5) + R.uniform(-4, 4)
        k.box((x, R.uniform(-.2, .2) * H, dep * .8), (9, 4, 4), 'lamp', bevel=.6, seg=1)


def haz(K, q, out, step=44, frac=.52, slant=.62, th=3, rev=False):
    """警告縞（三面図の側面と同じ、左上から右下への縞）。"""
    a, b, c, d = map(V, q); k = K.at(K.basis(q, out)); w, h = (b - a).length, (d - a).length
    k.box((0, 0, th / 2), (w, h, th), 'grey', bevel=.6, seg=1)
    x = -w / 2 - h * slant * 0 + 4; sl = h * slant
    while x < w / 2 + sl:
        band = [(x + sl, -h / 2 + 1), (x + sl + step * frac, -h / 2 + 1), (x + step * frac, h / 2 - 1), (x, h / 2 - 1)]
        poly = _clip(band, -w / 2 + 1, w / 2 - 1, -h / 2 + 1, h / 2 - 1)
        if len(poly) >= 3:
            k.hull([V((-p if rev else p, r, z)) for p, r in poly for z in (th - .5, th + 1)], 'tread', bevel=0)
        x += step


def prism(K, lo, hi, z0, z1, mat='yellow2', bevel=3):
    K.hull([V((*p, z0)) for p in lo] + [V((*p, z1)) for p in hi], mat, bevel)


def lampbox(K, c, n, w=10, h=5):
    k = onface(K, c, n); k.box((0, 0, 1), (w + 4, h + 4, 4), 'dark', bevel=.8, seg=1); k.box((0, 0, 3), (w, h, 3), 'lamp', bevel=.6, seg=1)


# ---------- 胴 ----------
def shoulder(K, yi, xo, front):
    """前後の端の肩の箱（+X 側を作る。前が -Y）。yi: 胴の中心側の端。"""
    red = 'yellow'; sd = 11 if front else 47
    # 芯（暗い機械）
    prism(K, [(140, -582), (xo - 112, -582), (xo - 70, -540), (xo - 70, -yi), (140, -yi)], [(140, -582), (xo - 112, -582), (xo - 70, -540), (xo - 70, -yi), (140, -yi)], 585, 697, 'dark', 1)
    # 装甲の胴: 一番張り出すのは Z 550。角は斜めに落とす
    lo = [(135, -638), (xo - 62, -638), (xo, -556), (xo, -545), (135, -545)]
    mid = [(135, -630), (xo - 72, -630), (xo - 14, -556), (xo - 14, -545), (135, -545)]
    prism(K, lo, mid, 548, 655, 'yellow2', 3)
    bot = [(150, -606), (xo - 85, -606), (xo - 40, -556), (xo - 40, -548), (150, -548)]
    prism(K, bot, lo, 519, 548, 'yellow2', 3)
    # 上へ絞る面（窓の帯の外側の枠）
    top = [(135, -596), (xo - 105, -596), (xo - 55, -545), (135, -545)]
    P = lambda x, y, z: V((x, y, z))
    # 正面の板（下段）と、斜めの角の赤い板
    f0 = (P(138, -638, 550), P(xo - 62, -638, 550), P(xo - 72, -630, 653), P(138, -630, 653))
    if front:
        haz(K, (P(160, -637.5, 578), P(xo - 66, -637.5, 578), P(xo - 66, -632, 648), P(160, -632, 648)), FWD, 34, .5, rev=True)
    else:
        panels(K, (P(138, -637, 578), P(xo - 66, -637, 578), P(xo - 72, -630, 653), P(138, -630, 653)), FWD, [0, .5, 1], 3, 4, 'yellow2', sd + 21, ['grey'], .2, riv=1)
    panels(K, (f0[0], f0[1], P(xo - 66, -637, 577), P(138, -637, 577)), FWD, 1, 3, 4, 'yellow2', sd + 1, [red], .3 if front else 0)
    c0 = (P(xo - 62, -638, 550), P(xo, -556, 550), P(xo - 14, -556, 653), P(xo - 72, -630, 653))
    panels(K, c0, (1, -1, 0), [0, .36, .72, 1], 2, 4, red if front else 'yellow2', sd + 2, ['yellow2'] if front else [red], .45)
    panels(K, (P(xo - 85, -606, 520), P(xo - 40, -556, 520), P(xo, -556, 547), P(xo - 62, -638, 547)), (1, -1, -1), 1, 2, 2, 'yellow2', sd + 3)
    # 側面の後ろへ延びる警告縞の箱（脚の上。下は脚のために空ける）
    ye = -yi
    K.box((xo - 45, (-552 + ye) / 2, 617), (90, 552 + ye, 84), 'yellow2', bevel=3)
    K.hull([P(xo - 1, -549, 658), P(xo - 1, ye - 2, 658), P(xo - 16, -546, 672), P(xo - 16, ye - 4, 672), P(xo - 70, -546, 672), P(xo - 70, ye - 4, 672), P(xo - 70, -549, 655), P(xo - 70, ye - 2, 655)], 'yellow2', 2)
    L = 552 + ye
    haz(K, (P(xo, -552 + L * .17, 604), P(xo, ye - 3, 604), P(xo, ye - 3, 650), P(xo, -552 + L * .17, 650)), LT, 45 if front else 52, .5 if front else .36, .75, rev=not front)
    panels(K, (P(xo, -550, 600), P(xo, -552 + L * .16, 600), P(xo, -552 + L * .16, 657), P(xo, -550, 657)), LT, 1, 1, 4, 'yellow2', sd + 4)
    panels(K, (P(xo, -515, 575), P(xo, ye - 2, 575), P(xo, ye - 2, 602), P(xo, -515, 602)), LT, 1, 3, 4, 'yellow2', sd + 5, patch=.5)
    k = onface(K, (xo + 4, -552 + L * .45, 588), LT); k.handle(0, 0, 30, 'steel', 7); k.latch(46, 0, 12, 10); k.latch(-40, 0, 10, 10)
    # 下へ垂れる前寄りの板（側面図 x 235〜275）
    K.hull([P(xo - 6, -549, 530), P(xo - 6, -520, 540), P(xo - 6, -512, 578), P(xo - 6, -549, 578), P(xo - 50, -549, 530), P(xo - 50, -520, 540), P(xo - 50, -512, 578), P(xo - 50, -549, 578)], 'yellow2', 2.5)
    # 窓の帯: 柱と配管と灯り。外へ少し引っ込む
    xi = xo - 42
    K.box((xi - 40, (-545 + ye) / 2, 678), (80, 545 + ye, 34), 'dark', bevel=1)
    greeb(K, (P(xi, -540, 662), P(xi, ye, 662), P(xi, ye, 694), P(xi, -540, 694)), LT, 16, sd + 6, 16, 3)
    greeb(K, (P(150, -596, 660), P(xo - 90, -596, 660), P(xo - 90, -596, 694), P(150, -596, 694)), FWD, 10, sd + 7, 18, 2)
    for y in (-543, -470, ye - 12):
        if y < ye:
            K.hull([P(xo - 14, y, 655), P(xo - 14, y + 12, 655), P(xo - 34, y, 696), P(xo - 34, y + 12, 696), P(xo - 50, y, 655), P(xo - 50, y + 12, 655), P(xo - 50, y, 696), P(xo - 50, y + 12, 696)], 'steel', 1.5)
    # 角の太い柱（斜めの面の上段。赤と灰）
    u0 = (P(xo - 72, -629, 656), P(xo - 14, -556, 656), P(xo - 50, -548, 697), P(xo - 100, -596, 697))
    K.hull([*u0, P(xo - 120, -590, 656), P(xo - 60, -545, 656), P(xo - 120, -580, 697), P(xo - 70, -545, 697)], 'yellow2', 2)
    panels(K, u0, (1, -1, .5), 1, 3, 3, 'yellow2', sd + 8, [red], .5)
    lampbox(K, (xo - 42, -578, 676), (1, -1, .5), 9, 6)
    # 赤い縁の屋根板
    roof = [(130, -604), (xo - 92, -604), (xo - 40, -552), (xo - 40, ye + 4), (130, ye + 4)]
    prism(K, roof, roof, 696, 708, red, 2)
    panels(K, (P(xo - 40, -548, 696), P(xo - 40, ye + 2, 696), P(xo - 40, ye + 2, 709), P(xo - 40, -548, 709)), LT, 1, 5, 4, red, sd + 9, ['yellow2'], .2 if front else .7)
    panels(K, (P(134, -604, 696), P(xo - 94, -604, 696), P(xo - 94, -604, 709), P(134, -604, 709)), FWD, 1, 3, 4, red, sd + 10, ['yellow2'], .3)
    rail(K, [P(xo - 60, -560, 708), P(xo - 60, -560, 724), P(xo - 60, -520, 724), P(xo - 60, -520, 708)], 1.6)
    rail(K, [P(150, -598, 708), P(150, -598, 722), P(xo - 110, -598, 722), P(xo - 110, -598, 708)], 1.6)
    # 下面と、脚の付け根の上の機械
    K.box((225, (-540 + ye) / 2, 560), (170, 540 + ye, 34), 'dark', bevel=3)
    greeb(K, (P(xo - 34, -510, 545), P(xo - 34, ye, 545), P(xo - 34, ye, 576), P(xo - 34, -510, 576)), LT, 12, sd + 12, 12)


def slab_bay(K, y0, y1, sd):
    """灰色の縦長の板 3 枚の区画（+X 側）。上は機械の帯、その上に張り出す屋根。"""
    P = lambda x, y, z: V((x, y, z)); X = 305
    K.box((230, (y0 + y1) / 2, 600), (130, y1 - y0 - 6, 170), 'dark', bevel=3)
    R = random.Random(sd); w = y1 - y0
    e = [y0, y0 + w * .37, y0 + w * .74, y1]
    for i in range(3):
        a, b = e[i] + 1.2, e[i + 1] - 1.2; x = X + [0, 5, -4][i]; zb = [531, 527, 529][i]
        pts = [(x, zb + 14), (x + 2, 652), (x - 16, 667), (x - 60, 667), (x - 60, zb), (x - 18, zb)]
        K.hull([P(p, y, z) for p, z in pts for y in (a, b)], 'yellow2', 2.5)
        panels(K, (P(x + .5, a + 1, zb + 16), P(x + .5, b - 1, zb + 16), P(x + 2, b - 1, 651), P(x + 2, a + 1, 651)), LT, [0, .22, .62, 1] if i % 2 else [0, .3, 1], 1, 3, 'yellow2', sd + i, patch=.5, riv=.9)
        lampbox(K, (x - 14, (a + b) / 2, zb + 4), (1, 0, -.6), 9, 3)
        lampbox(K, (x - 14, a + 9, zb + 4), (1, 0, -.6), 6, 3)
    k = onface(K, (X + 9, (y0 + y1) / 2, 585), LT); k.handle(0, -2, 26, 'steel', 6); k.latch(-50, 20, 9, 13); k.latch(48, -10, 10, 18)
    # 機械の帯（小さな蓋つき）
    greeb(K, (P(272, y0 + 4, 664), P(272, y1 - 4, 664), P(272, y1 - 4, 698), P(272, y0 + 4, 698)), LT, 14, sd + 5, 16, 2)
    K.hull([P(300, e[1] + 2, 662), P(300, e[1] + 46, 662), P(286, e[1] + 2, 698), P(286, e[1] + 46, 698), P(280, e[1] + 2, 662), P(280, e[1] + 46, 662), P(276, e[1] + 2, 698), P(276, e[1] + 46, 698)], 'yellow2', 2)
    onface(K, (295, e[1] + 24, 680), (1, 0, .4)).handle(0, 0, 14, 'steel', 5)


def mid_block(K, sd=70):
    """真ん中の台形に張り出した区画（+X 側）。側面図 x 670〜1030。"""
    P = lambda x, y, z: V((x, y, z)); y0, y1, a, b = -127, 233, -62, 173
    K.hull([P(345, a, 535), P(345, b, 535), P(345, a, 660), P(345, b, 660), P(318, y0, 518), P(318, y1, 518), P(318, y0, 655), P(318, y1, 655),
            P(282, y0, 723), P(282, y1, 723), P(180, y0, 723), P(180, y1, 723), P(180, y0, 500), P(180, y1, 500), P(300, y0 + 30, 503), P(300, y1 - 30, 503)], 'yellow2', 3)
    # 正面の板: 上の帯に網 2 つ、下に大きな警告縞
    for q, sd_ in (((a, -36, 620, 660), 1), ((32, 88, 620, 660), 2), ((154, b, 620, 660), 3)):
        panels(K, (P(345, q[0], q[2]), P(345, q[1], q[2]), P(345, q[1], q[3]), P(345, q[0], q[3])), LT, 1, 1, 4, 'yellow', sd + sd_, riv=.9, patch=.3)
    for yc, w in ((-2, 68), (121, 66)):
        k = onface(K, (346, yc, 637), LT); k.grille(w, 24, 5, 13, 4, 5, 'yellow', 0, 0, int(w))
        K.box((347, yc, 656), (6, w, 8), 'yellow', bevel=1)
    haz(K, (P(345, -44, 543), P(345, 156, 543), P(345, 156, 609), P(345, -44, 609)), LT, 69, .47, .95, 4)
    panels(K, (P(345, a, 610), P(345, b, 610), P(345, b, 620), P(345, a, 620)), LT, 1, 6, 5, 'yellow2', sd + 4, riv=1)
    panels(K, (P(345, a, 535), P(345, b, 535), P(345, b, 543), P(345, a, 543)), LT, 1, 6, 5, 'yellow2', sd + 5, riv=0)
    panels(K, (P(345, a, 543), P(345, -45, 543), P(345, -45, 610), P(345, a, 610)), LT, 2, 1, 5, 'yellow2', sd + 6)
    panels(K, (P(345, 157, 543), P(345, b, 543), P(345, b, 610), P(345, 157, 610)), LT, 2, 1, 5, 'yellow2', sd + 7)
    # 前後の斜めの面: 下は灰色と縦の細い網、上は赤
    for (ya, yb), o in (((y0, a), -1), ((b, y1), 1)):
        xa, xb = (318, 345) if o < 0 else (345, 318); za, zb = (518, 535) if o < 0 else (535, 518)
        q = (P(xa, ya, za), P(xb, yb, zb), P(xb, yb, 620), P(xa, ya, 620)); n = (1, .42 * o, 0)
        panels(K, q, n, [0, .16, 1], 1, 3, 'yellow2', sd + 9 + o, riv=1)
        k = K.at(K.basis(q, n)).at(M.Translation((0, 0, 5.5))); k.box((6 * -o, 4, -1), (17, 64, 3), 'black', bevel=0); k.grille(15, 62, 11, 3, 4, 6, 'grey', 6 * -o, 4, 3)
        panels(K, (P(xa, ya, 621), P(xb, yb, 621), P(xb, yb, 657), P(xa, ya, 654)), n, 1, 2, 4, 'yellow', sd + 12 + o, riv=1)
    # 上へ絞る面: 両端は赤、真ん中は機械
    s = lambda y, t: P(345 + (282 - 345) * t, y, 660 + 63 * t)
    n = (1, 0, 1)
    for ya, yb, yc, m in ((y0, a, -52, 'yellow'), (y1, b, 163, 'yellow')):   # 角は対角線で折れる（側面図の赤い枠の斜めの線）
        mid = P(318, ya, 656).lerp(P(282, ya, 723), .5)
        tri(K, (P(318, ya, 656), s(yb, 0), mid), n, 4, m); tri(K, (mid, s(yb, 0), P(282, ya, 723)), n, 4, m)
        tri(K, (s(yb, 0), s(yc, 1), P(282, ya, 723)), n, 4, m)
    panels(K, (s(a, 0), s(b, 0), s(b - 8, .22), s(a + 8, .22)), n, 1, 5, 4, 'yellow', sd + 17, ['yellow2'], .25)
    q = (s(-50, .25), s(160, .25), s(160, .98), s(-50, .98)); panels(K, q, n, [0, .5, 1], 5, 5, 'yellow2', sd + 19, ['grey'], .3, var=5, drop=.25); greeb(K, q, n, 22, sd + 18, 10)
    k = K.at(K.basis((s(20, .3), s(90, .3), s(90, .8), s(20, .8)), n)); k.grille(62, 22, 6, 2, 5, 9, 'steel', 0, 0, 5)
    # 下の縁の灯りと取っ手
    for y in (-60, 10, 70, 150):
        lampbox(K, (308, y, 511), (1, 0, -1), 10, 3)


def gap_fill(K, y0, y1, sd):
    """区画のすき間。縦の管、継ぎ手、ホース。"""
    P = lambda x, y, z: V((x, y, z)); R = random.Random(sd); w = y1 - y0
    K.box((215, (y0 + y1) / 2, 610), (130, w + 8, 180), 'black', bevel=0)
    greeb(K, (P(278, y0, 530), P(278, y1, 530), P(278, y1, 700), P(278, y0, 700)), LT, int(w * .7), sd, 16)
    n = max(2, int(w / 16))
    for i in range(n):
        y = y0 + w * (i + .5) / n; r = R.uniform(3, 5)
        K.cyl((290 + R.uniform(-4, 6), y, 535 + R.uniform(0, 30)), (290 + R.uniform(-4, 6), y, 690 - R.uniform(0, 30)), r, R.choice(['dark', 'steel', 'rust']), 10, bevel=.4)
        for j in range(3):
            K.box((292, y, 550 + 50 * j + R.uniform(-9, 9)), (16, r * 3, 9), R.choice(['steel', 'grey']), bevel=1, seg=1)
    if w > 30:
        for z in (640, 605):
            K.lathe([(-14, 12), (6, 12), (8, 9), (14, 9), (16, 13), (22, 13)], (292, (y0 + y1) / 2, z), BK, 'grey', 16, 1)
        for i in range(5):
            K.tube([P(296 + R.uniform(-6, 8), R.uniform(y0, y1), 700), P(306, R.uniform(y0, y1), 670), P(300, R.uniform(y0, y1), 645), P(285, R.uniform(y0, y1), 620)], 2.2, R.choice(['rubber', 'steel']), 7, 5)


def end_block(K, front):
    """前後の端の真ん中の高い装甲（前が -Y で作る）。"""
    P = lambda x, y, z: V((x, y, z)); W = 124; red = 'yellow'; sd = 130 if front else 160
    K.hull([P(s * w, y, z) for s in (-1, 1) for w, y, z in ((W, -659, 548), (W, -648, 655), (W - 8, -616, 700), (W - 6, -630, 520), (W, -500, 520), (W, -500, 700))], 'yellow2', 3)
    K.box((0, -455, 502), (226, 170, 46), 'dark', bevel=4)
    panels(K, (P(-110, -540, 482), P(110, -540, 482), P(110, -540, 518), P(-110, -540, 518)), FWD, 1, 5, 3, 'yellow2', sd + 1)
    for x in (-60, 0, 60):
        lampbox(K, (x, -544, 512), FWD, 12, 4)
    face = lambda x0, x1, t0, t1: tuple(P(x, -659 + 11 * t, 548 + 107 * t) for x, t in ((x0, t0), (x1, t0), (x1, t1), (x0, t1)))
    if front:
        panels(K, face(-W + 2, -56, 0, 1), FWD, [0, .3, .62, 1], 2, 3, 'yellow2', sd + 2, ['grey'], .15)
        panels(K, face(56, W - 2, 0, 1), FWD, [0, .3, .62, 1], 2, 3, 'yellow2', sd + 3, ['grey'], .15)
        K.hull([p + V((0, dy, 0)) for p in face(-54, 54, 0, 1.12) for dy in (0, -4)], red, 2)
        panels(K, tuple(p + V((0, -4, 0)) for p in face(-53, 53, .02, 1.1)), FWD, [0, .3, .65, 1], 3, 3, red, sd + 4)
        k = onface(K, (0, -616, 682), (0, -1, .5)); k.box((0, 0, -4), (90, 26, 10), 'black', bevel=1)
        for x in (-34, 0, 34):
            k.lathe([(0, 9), (8, 9), (10, 6), (10, 0)], (x, 0, 0), (0, 0, 1), 'steel', 14, .6)
        for s in (-1, 1):
            panels(K, tuple(P(x, y, z) for x, y, z in ((s * 56, -648, 657), (s * (W - 2), -648, 657), (s * (W - 8), -617, 699), (s * 56, -617, 699))), (0, -1, .7), 1, 2, 4, red, sd + 5 + s, riv=1)
    else:
        for s in (-1, 1):
            k = onface(K, (s * 39, -655, 598), FWD); k.grille(74, 78, 11, 4, 5, 10, 'steel', 0, 0, 9 + s)
            q = tuple(P(s * x, y, z) for x, y, z in ((78, -659, 550), (W - 2, -640, 550), (W - 2, -630, 655), (78, -648, 655)))
            panels(K, q, FWD, [0, .5, 1], 1, 4, 'yellow2', sd + 7 + s, [red], .5, riv=1)
            panels(K, tuple(P(s * x, y, z) for x, y, z in ((50, -648, 657), (W - 2, -640, 657), (W - 8, -617, 699), (50, -617, 699))), (0, -1, .7), 1, 1, 4, red, sd + 10 + s, riv=1)
        panels(K, face(-76, 76, -.02, .1), FWD, 1, 5, 5, 'yellow2', sd + 12)
        panels(K, face(-76, 76, .86, 1), FWD, 1, 5, 5, red, sd + 13)
        K.cyl((-60, -626, 680), (60, -626, 680), 14, 'yellow2', 16, bevel=1.5)
        for x in (-52, -18, 18, 52):
            K.lathe([(-4, 17), (4, 17)], (x, -626, 680), LT, 'steel', 16, 1)
    # 側面（肩の箱とのすき間）の機械
    for s in (-1, 1):
        greeb(K, tuple(P(s * (W + 1), y, z) for y, z in ((-645, 530), (-600, 530), (-600, 695), (-625, 695))), (s, 0, 0), 14, sd + 20 + s, 9)


def build_hull(K):
    K.bone = 'borg_hull'
    P = lambda x, y, z: V((x, y, z))
    # 芯と腹の下（黒い機械のかたまり）
    K.box((0, 0, 623), (420, 1130, 206), 'dark', bevel=4)
    K.hull([P(s * x, y, z) for s in (-1, 1) for x, y, z in ((215, -350, 528), (215, 398, 528), (195, -330, 470), (195, 385, 470))], 'dark', 4)
    for a, b in ((-318, -135), (242, 380)):
        boxd(K, (0, (a + b) / 2, 468), (372, b - a, 24), 'dark', bevel=4, step=24, sides=('x', '-x', 'y', '-y'))
    K.box((0, 0, 512), (300, 1040, 40), 'dark', bevel=4)
    for s in (1, -1):
        K.flip = s < 0; t = 0 if s > 0 else 200
        shoulder(K, 377, 343, True)
        K.T = FLIP_Y; shoulder(K, 440, 314, False); K.T = M.Identity(4)
        slab_bay(K, -317, -152, 20 + t); slab_bay(K, 253, 393, 30 + t)
        mid_block(K, 70 + t)
        for y0, y1, sd in ((-377, -318, 41), (-152, -127, 42), (233, 253, 43), (393, 440, 44)):
            gap_fill(K, y0, y1, sd + t)
        # 腹の横（側面図 y 520〜580）
        q = (P(200, -345, 472), P(200, -130, 472), P(222, -130, 526), P(222, -345, 526)); panels(K, q, (1, 0, -.4), 2, 5, 4, 'grey', 50 + t, ['dark'], .5, drop=.3); greeb(K, q, (1, 0, -.4), 26, 51 + t, 13)
        q = (P(200, 236, 472), P(200, 395, 472), P(222, 395, 526), P(222, 236, 526)); panels(K, q, (1, 0, -.4), 2, 4, 4, 'grey', 52 + t, ['dark'], .5, drop=.3); greeb(K, q, (1, 0, -.4), 20, 53 + t, 13)
        q = (P(212, -128, 474), P(212, 234, 474), P(262, 234, 505), P(262, -128, 505))
        K.hull([*q, P(150, -128, 474), P(150, 234, 474), P(150, 234, 505), P(150, -128, 505)], 'dark', 3)
        panels(K, q, (1, 0, -.6), 1, 7, 4, 'grey', 54 + t, ['dark'], .3); greeb(K, q, (1, 0, -.6), 16, 55 + t, 8)
        for y in (-300, -180, 270, 370):
            piston(K, (150, y, 470), (240, y + 20, 520), 8)
        for i, y in enumerate((-352, -340, 392, 404)):   # 脚の付け根へ下がるホース
            hose(K, (262, y, 540), (240, y - 60 if y < 0 else y + 60, 505), 22, 5)
            hose(K, (232, y, 530), (222, y - 70 if y < 0 else y + 70, 480), 30, 6)
        # 屋根: 前後へ斜めに落ちる厚い板（側面図 y 285〜345）
        for a, b, c, d, sd in ((-377, -340, -150, -150, 60), (253, 253, 385, 440, 61)):
            # a,d: 下の端（前/後ろ）、b,c: 上の端
            pts = [(292, a, 697), (292, d, 697), (292, a, 712), (292, d, 712), (262, b, 748), (262, c, 748)]
            K.hull([P(x, y, z) for x, y, z in pts] + [P(120, y, z) for _, y, z in pts], 'yellow2', 3)
            panels(K, (P(292, a + 4, 712), P(292, d - 4, 712), P(262, c - 2, 747), P(262, b + 2, 747)), (1, 0, 1), [0, .55, 1], 4, 3, 'yellow2', sd + t, ['grey'], .3)
            panels(K, (P(292, a + 2, 698), P(292, d - 2, 698), P(292, d - 2, 711), P(292, a + 2, 711)), LT, 1, 5, 3, 'yellow2', sd + 5 + t, ['grey'], .3)
            o = -1 if a < 0 else 1
            yy = (a, b) if a < 0 else (d, c)
            panels(K, tuple(P(x, y, z) for x, y, z in ((130, yy[0], 712), (285, yy[0], 712), (258, yy[1], 747), (130, yy[1], 747))), (0, o, 1), 1, 4, 4, 'yellow2', sd + 7 + t, ['grey'], .3)
            q = (P(140, max(a, b), 748), P(255, max(a, b), 748), P(255, min(c, d), 748), P(140, min(c, d), 748)); panels(K, q, UP, 3, 3, 3, 'yellow2', sd + 9 + t, ['grey', 'dark'], .3); greeb(K, q, UP, 8, sd + 10 + t, 9)
        # 真ん中の屋根の端の太い管と継ぎ手（側面図 y 285〜315）
        K.box((225, 52, 737), (90, 372, 26), 'grey', bevel=3)
        K.cyl((268, -178, 738), (268, 275, 738), 13, 'yellow2', 18, bevel=1)
        for y in (-170, -128, -70, -20, 60, 120, 205, 236, 268):
            K.lathe([(-8, 18), (8, 18)], (268, y, 738), BK, random.Random(y).choice(['steel', 'grey', 'yellow2']), 14, 1.5)
        greeb(K, (P(278, -110, 726), P(278, 225, 726), P(278, 225, 752), P(278, -110, 752)), LT, 16, 64 + t, 10)
        K.box((190, -118, 762), (40, 32, 22), 'dark', bevel=3)
        # 柵と小物（屋根の縁）
        for ya, yb, x, z in ((-330, -290, 256, 751), (-150, -130, 250, 751), (262, 285, 252, 751), (292, 340, 250, 751), (352, 380, 250, 751)):
            rail(K, [P(x, ya, z), P(x, ya + 3, z + 14), P(x, yb - 3, z + 14), P(x, yb, z)], 1.6)
        K.box((228, 372, 758), (34, 30, 16), 'dark', bevel=2)
        lampbox(K, (296, -140, 684), LT, 14, 12); K.box((280, -140, 684), (30, 26, 36), 'grey', bevel=3)
        # ミサイル箱の台
        K.lathe([(0, 34), (8, 34), (10, 26), (16, 26)], (190, -196, 748), UP, 'grey', 20, 1.2)
        # 肩の上の低い甲板と、正面図の両脇の箱
        K.box((165, -560, 712), (80, 70, 10), 'grey', bevel=2)
        K.box((112, -530, 722), (36, 50, 40), 'grey', bevel=4); K.box((112, 520, 722), (36, 50, 30), 'grey', bevel=4)
        greeb(K, (P(135, -540, 709), P(290, -540, 709), P(290, -385, 709), P(135, -385, 709)), UP, 18, 66 + t, 10)
        greeb(K, (P(135, 450, 709), P(262, 450, 709), P(262, 545, 709), P(135, 545, 709)), UP, 12, 67 + t, 10)
    K.flip = False
    end_block(K, True); K.T = FLIP_Y; end_block(K, False); K.T = M.Identity(4)
    # 真ん中の甲板
    K.box((0, 20, 738), (380, 700, 30), 'dark', bevel=3)
    greeb(K, (P(-120, -330, 753), P(120, -330, 753), P(120, -100, 753), P(-120, -100, 753)), UP, 26, 68, 10)
    greeb(K, (P(-120, 225, 753), P(120, 225, 753), P(120, 380, 753), P(-120, 380, 753)), UP, 20, 69, 10)
    for s in (-1, 1):
        greeb(K, tuple(P(s * x, y, 753) for x, y in ((55, -90), (175, -90), (175, 215), (55, 215))), UP, 26, 170 + s, 11)
    # 煙突 3 本（中心線に前後一列。八角の胴に外板、上に丸い口）
    for n, y in enumerate((-40, 68, 174)):
        oc = lambda r: [(r * math.cos(PI / 8 + i * PI / 4) / math.cos(PI / 8), y + r * math.sin(PI / 8 + i * PI / 4) / math.cos(PI / 8)) for i in range(8)]
        prism(K, oc(41), oc(38), 752, 778, 'rust', 2); prism(K, oc(39), oc(35), 774, 881, 'yellow2', 2)
        a, b = oc(39), oc(35)
        for i in range(8):
            j = (i + 1) % 8; g = lambda k, t: V((a[k][0] + (b[k][0] - a[k][0]) * t, a[k][1] + (b[k][1] - a[k][1]) * t, 776 + 104 * t))
            o = (a[i][0] + a[j][0], a[i][1] + a[j][1] - 2 * y, 0); diag = i % 2 == 0
            panels(K, (g(i, 0), g(j, 0), g(j, .62), g(i, .62)), o, [0, .2, 1], 1, 7 if diag else 3, 'yellow2', 80 + n * 9 + i, ['grey'], .3, riv=.8)
            panels(K, (g(i, .62), g(j, .62), g(j, 1), g(i, 1)), o, 1, 1, 3, 'yellow2', 280 + n * 9 + i, ['grey', 'rust'], .25, riv=.8)
        for d in (LT, RT, FWD, BK):   # 縦の溝と小さな梯子
            k = onface(K, V((0, y, 0)) + V(d) * 39 + V((0, 0, 848)), d)
            k.slot(0, 14, 13, 18); k.slot(0, -14, 12, 14); k.handle(0, -34, 12, 'steel', 5)
            lampbox(K, V((0, y, 0)) + V(d) * 41 + V((0, 0, 763)), d, 14, 5)
        K.lathe([(0, 26), (6, 26), (7, 24), (12, 24), (13, 26), (24, 26), (25, 24), (28, 24), (29, 27), (35, 27), (35, 21), (20, 20), (20, 0)], (0, y, 879), UP, 'dark', 28, .8,
                mats=['grey', 'grey', 'rust', 'grey', 'grey', 'dark', 'dark', 'rust', 'dark', 'dark', 'black', 'black'])
        for s in (-1, 1):
            for t_ in (-1, 1):
                K.cyl((s * 28, y + t_ * 30, 870), (s * 28, y + t_ * 30, 892), 1.4, 'steel', 6, bevel=0)
    for y in (14, 121):
        for s in (-1, 1):
            K.tube([(s * 14, y - 18, 778), (s * 14, y - 8, 788), (s * 14, y + 8, 788), (s * 14, y + 18, 778)], 3, 'steel', 8, 4)
    # 前の砲塔の台（段になった円）
    K.lathe([(0, 112), (14, 112), (18, 104), (22, 104), (24, 92), (32, 88), (34, 70), (44, 66)], (0, -431, 704), UP, 'grey', 32, 1.5)
    for i in range(20):
        a = 2 * PI * i / 20; K.box((math.cos(a) * 108, -431 + math.sin(a) * 108, 716), (14, 14, 10), random.Random(i).choice(['steel', 'dark', 'yellow2']), rot=(0, 0, math.degrees(a)), bevel=1.5, seg=1)
    for s in (-1, 1):
        rail(K, [P(s * 116, -470, 716), P(s * 116, -466, 736), P(s * 116, -420, 736), P(s * 116, -416, 716)], 1.8)
    K.box((0, -540, 710), (200, 100, 14), 'grey', bevel=3)
    # 後部砲塔の台（窓のある丸い塔）
    K.lathe([(0, 80), (8, 80), (10, 70), (24, 70), (26, 78), (36, 76), (40, 60), (44, 44)], (0, 503, 704), UP, 'yellow2', 32, 1.5, mats=['yellow2', 'steel', 'dark', 'dark', 'yellow2', 'yellow2', 'grey'])
    for i in range(16):
        a = 2 * PI * (i + .5) / 16; d = V((math.cos(a), math.sin(a), 0))
        K.box(V((0, 503, 721)) + d * 73, (8, 5, 16), 'steel', rot=(0, 0, math.degrees(a)), bevel=1, seg=1)
        if i % 2:
            lampbox(K, V((0, 503, 721)) + V((math.cos(a + PI / 16), math.sin(a + PI / 16), 0)) * 70, d, 11, 4)
    K.box((0, 560, 710), (200, 110, 12), 'grey', bevel=3)


# ---------- 脚 ----------
def build_upper(K, name):
    """股関節から膝の上まで。原点は股関節。前脚（前が -Y）の外側を +X として作り、ほかは裏返す。"""
    s, f = LEGS[name]
    K.bone = 'borg_upper_' + name; K.flip = s < 0; K.T = M.Identity(4) if f > 0 else FLIP_Y
    P = lambda x, y, z: V((x, y, z)); sd = 300
    # 胴への付け根と芯
    K.box((0, 4, 70), (150, 120, 60), 'dark', bevel=6); K.cyl((-52, -20, 60), (-52, -20, 110), 14, 'steel', 14); K.cyl((52, -20, 60), (52, -20, 110), 14, 'steel', 14)
    K.lathe([(-70, 60), (70, 60)], (0, 4, 6), LT, 'dark', 36, 2)
    K.box((0, -18, -60), (120, 80, 130), 'dark', bevel=5)
    # 光る円盤（左右の外と内）。手前の円盤を少し内へずらし、前側に三日月の光が見える
    for t in (1, -1):
        d = (t, 0, 0); x = 74
        K.lathe([(0, 60), (10, 60), (13, 56), (13, 50), (9, 48)], (t * x, 3, 6), d, 'rust', 36, 1)
        K.lathe([(9, 51), (11, 51), (11, 30)], (t * x, 3, 6), d, 'glow', 36, 0)
        K.lathe([(8, 41), (22, 45), (27, 45), (29, 42), (29, 33), (24, 31), (24, 22)], (t * x, 14, 4), d, 'steel', 36, .9)
        K.lathe([(22, 32), (23, 32), (23, 21)], (t * x, 14, 4), d, 'dark', 36, 0)
        K.lathe([(22, 20), (27, 19), (34, 13), (37, 6), (38, 0)], (t * x, 14, 4), d, 'grey', 28, .6)
        K.lathe([(0, 5), (3, 4), (4, 0)], (t * (x + 34), 6, 6), d, 'glow', 14, 0)
        for i in range(14):
            a = 2 * PI * i / 14
            K.bolt((t * (x + 29), 14 + math.cos(a) * 38, 4 + math.sin(a) * 38), d, 2.4, 'dark')
            K.bolt((t * (x + 13), 3 + math.cos(a + .2) * 53.5, 6 + math.sin(a + .2) * 53.5), d, 2, 'dark')
        for i in range(6):
            a = 2 * PI * i / 6 + .3
            K.box((t * (x + 25), 14 + math.cos(a) * 26, 4 + math.sin(a) * 26), (4, 9, 4), 'steel', rot=(math.degrees(a), 0, 0), bevel=.8, seg=1)
    # 円盤の上から前へ回り込む覆い（側面図 x 240〜360, y 498〜560）
    oo = [(26, 90), (-8, 95), (-40, 91), (-72, 79), (-96, 59), (-111, 36), (-118, 6)]
    ii = [(20, 69), (-8, 71), (-28, 66), (-46, 53), (-59, 35), (-66, 14), (-70, -10)]
    for x0, x1, m, d in ((44, 84, 'yellow2', 0), (-84, -44, 'yellow2', 0), (-43, 43, 'dark', 7)):
        for i in range(6):
            q = [V((0, *p)) for p in (oo[i], oo[i + 1], ii[i + 1], ii[i])]; c = sum(q, V()) / 4
            K.hull([V((x, 0, 0)) + c + (p - c) * .965 - V((0, *oo[i])).normalized() * d for p in q for x in (x0, x1)], m, 2)
            if d == 0:
                o = 1 if x0 > 0 else -1; e = x1 if o > 0 else x0
                for p in q:
                    rv(K, V((e, 0, 0)) + c + (p - c) * .72, (o, 0, 0), 2, 'steel')
    for i in range(9):
        a = math.radians(70 + i * 12); K.box((66, 3 + math.cos(a) * 67, math.sin(a) * 67), (20, 9, 7), 'steel', rot=(math.degrees(a), 0, 0), bevel=1.2, seg=1)
    # 赤いすね当て: 左右の 2 枚、側面図の折れた輪郭（前へ出て下へ垂れる）
    side = [(-126, 31), (-73, 36), (-68, -4), (-58, -14), (-66, -69), (-92, -74), (-96, -113), (-143, -111), (-137, -24)]
    up_, lo_ = [side[i] for i in (0, 1, 2, 8)], [side[i] for i in (8, 2, 3, 4, 5, 6, 7)]
    for x0, x1 in ((22, 88), (-88, -22)):
        K.hull([P(x, y, z) for x in (x0 + 4, x1 - 6) for y, z in up_], 'yellow', 3)
        K.hull([P(x, y, z) for x in (x0, x1) for y, z in ((-137, -24), (-68, -6), (-62, -66), (-92, -72), (-140, -70))], 'yellow', 3)
        K.hull([P(x, y, z) for x in (x0, x1) for y, z in ((-140, -68), (-92, -68), (-96, -113), (-143, -111))], 'yellow', 3)
        o = 1 if x0 > 0 else -1; xs = x1 if o > 0 else x0
        # 横の板
        panels(K, tuple(P(xs, y, z) for y, z in ((-139, -68), (-66, -68), (-70, -8), (-135, -24))), (o, 0, 0), [0, .5, 1], 2, 4, 'yellow', sd + 1 + x0, ['yellow2'], .12, riv=.9)
        panels(K, tuple(P(xs, y, z) for y, z in ((-142, -111), (-97, -112), (-93, -70), (-139, -70))), (o, 0, 0), 1, 2, 4, 'yellow', sd + 2 + x0, ['yellow2'], .15, riv=.9)
        panels(K, tuple(P(xs - 5 * o, y, z) for y, z in ((-134, -20), (-70, -4), (-74, 34), (-125, 30))), (o, 0, 0), 1, 2, 3, 'yellow', sd + 3 + x0, riv=.9)
        # 前の板
        panels(K, (P(x0 + 1, -143, -110), P(x1 - 1, -143, -110), P(x1 - 1, -138, -26), P(x0 + 1, -138, -26)), FWD, [0, .45, 1], 2, 5, 'yellow', sd + 4 + x0, ['yellow2'], .15, riv=.9)
        panels(K, (P(x0 + 5, -137, -22), P(x1 - 7, -137, -22), P(x1 - 7, -127, 30), P(x0 + 5, -127, 30)), FWD, 1, 2, 4, 'yellow2', sd + 5 + x0, ['yellow'], .5, riv=.9)
        # すね当ての下から出る棒と、その受けの塊
        xc = (x0 + x1) / 2
        for dx in (-18, 12):
            K.cyl((xc + dx, -118, -100), (xc + dx, -124, -170), 8, 'steel', 12); K.lathe([(-5, 11), (5, 11)], (xc + dx, -120, -128), DN, 'dark', 12, 1)
        K.hull([P(x, y, z) for x in (x0 + 6, x1 - 6) for y, z in ((-138, -150), (-104, -146), (-96, -196), (-136, -188), (-141, -172))], 'grey', 3)
        for dx in (-14, 0, 14):
            K.cyl((xc + dx, -122, -186), (xc + dx, -124, -236), 5, 'chrome' if dx else 'dark', 10, bevel=.5)
        K.bolt((xs - 6 * o, -116, -170), (o, 0, 0), 5, 'steel')
    K.box((0, -98, -8), (150, 44, 84), 'dark', bevel=3)
    # 前の真ん中の柱（光る筒）
    K.lathe([(0, 17), (26, 17), (28, 14), (64, 14), (66, 17), (90, 17)], (0, -116, -104), UP, 'grey', 18, 1)
    K.lathe([(0, 15), (12, 14), (20, 9), (22, 0)], (0, -116, -14), UP, 'lamp', 18, .5)
    K.box((0, -98, 28), (44, 40, 46), 'yellow2', bevel=4); K.box((0, -120, -112), (36, 28, 26), 'dark', bevel=3)
    for z in range(-96, -20, 12):
        K.box((0, -131, z), (30, 4, 4), 'steel', bevel=.8, seg=1)
    # 円盤と膝の間の筒、弁、内側の配管
    for x in (-58, 0, 58):
        for y, r in ((-30, 10), (-4, 14), (18, 9)):
            K.cyl((x, y, -40), (x * .95, y - 4, -100), r, 'steel' if r < 12 else 'grey', 14, bevel=1); K.lathe([(-4, r * 1.25), (4, r * 1.25)], (x, y - 2, -78), DN, 'dark', 14, .8)
    for t in (1, -1):
        K.lathe([(0, 15), (8, 15), (10, 10), (14, 10), (15, 0)], (t * 66, -54, -56), (t, 0, 0), 'grey', 18, 1)
        K.box((t * 62, -62, -84), (24, 22, 34), 'dark', bevel=2)
        for y in (34, 46):
            K.tube([(t * 60, y - 6, 20), (t * 66, y + 8, -30), (t * 62, y + 2, -62), (t * 56, y - 10, -92)], 5.5, 'rubber', 7, 3, ribs=['dark', 'steel'], every=3)
        K.box((t * 60, 46, -34), (26, 26, 30), 'dark', bevel=3)
    for x in (-60, -20, 20, 60):   # 胴へ上がるホース
        K.tube([(x, 50, 10), (x * 1.1, 78, 34), (x, 84, 66), (x * .8, 66, 90)], 7, 'rubber', 7, 3, ribs=['steel', 'dark'], every=3)
        K.tube([(x + 9, 40, 40), (x + 10, 62, 60), (x + 6, 60, 92)], 5, 'dark', 6, 3)
    greeb(K, (P(-50, 24, -100), P(50, 24, -100), P(50, 24, -30), P(-50, 24, -30)), BK, 14, sd + 9, 14)
    K.flip = False; K.T = M.Identity(4)


def build_lower(K, name):
    """膝から足まで。原点は膝。地面は Z = -291。"""
    s, f = LEGS[name]
    K.bone = 'borg_lower_' + name; K.flip = s < 0; K.T = M.Identity(4) if f > 0 else FLIP_Y
    P = lambda x, y, z: V((x, y, z)); g = -291; sd = 400
    # 膝: 左右の灰色の塊（側面図 x 258〜408, y 665〜785）
    out = [(-51, 84), (6, 80), (55, 60), (57, 18), (50, -32), (-10, -38), (-52, -30), (-78, -4), (-78, 36)]
    K.box((0, -10, 20), (110, 100, 104), 'dark', bevel=5); K.lathe([(-60, 30), (60, 30)], (0, 0, 0), LT, 'steel', 24, 2)
    for t in (1, -1):
        K.hull([P(t * x, y, z) for y, z in out for x in (48, 80)], 'yellow2', 5)
        q = lambda *a: tuple(P(t * 80, y, z) for y, z in a)
        panels(K, q((-72, -2), (-32, -24), (-24, 80), (-50, 80)), (t, 0, 0), [0, .5, 1], 1, 6, 'yellow2', sd + 1, riv=1, patch=0)
        panels(K, q((-30, -33), (3, -35), (4, 77), (-22, 79)), (t, 0, 0), [0, .25, .5, .62, 1], 1, 4, 'yellow2', sd + 2, ['grey'], .3, riv=1)
        panels(K, q((5, -35), (48, -30), (54, 58), (6, 77)), (t, 0, 0), [0, .48, 1], 2, 5, 'yellow2', sd + 3, ['grey'], .4, riv=1)
        K.lathe([(0, 10), (3, 10), (4, 7), (2, 6), (2, 0)], (t * 86, -52, 2), (t, 0, 0), 'steel', 18, .6)
    for z, m, w in ((62, 'grey', 74), (16, 'yellow2', 76), (-22, 'grey', 70)):   # 正面と背面の横の塊
        boxd(K, (0, -66, z), (w, 34, 32), m, bevel=3, step=16, sides=('-y',)); boxd(K, (0, 40, z), (w, 26, 32), 'grey', bevel=3, step=16, sides=('y',))
    for t in (1, -1):
        piston(K, (t * 26, -84, 74), (t * 28, -92, -74), 11, 'grey'); piston(K, (t * 26, 58, 70), (t * 28, 66, -76), 11, 'grey')
        K.lathe([(-14, 21), (14, 21)], (t * 52, -84, 16), LT, 'grey', 20, 2)
    # 足首: 前の細い棒、筒、二つ玉の揺り腕、後ろへ寝た太い筒
    K.box((0, -22, -72), (118, 128, 104), 'dark', bevel=5)
    for t in (1, -1):
        for x, y0, y1, r in ((72, -62, -76, 10), (62, -34, -44, 8), (74, -8, -14, 7), (64, 18, 22, 8), (74, 38, 44, 6)):
            K.cyl((t * x, y0, -26), (t * x, (y0 + y1) / 2, -58), r, 'grey', 12); K.cyl((t * x, (y0 + y1) / 2, -56), (t * x, y1, -92), r * .72, 'chrome', 12, bevel=.5)
        # 揺り腕（側面図 x 285〜355, y 805〜890）
        K.hull([P(t * x, y, z) for x in (72, 94) for y, z in ((-62, -62), (-40, -57), (-22, -57), (-6, -80), (-2, -116), (-24, -128), (-46, -140), (-62, -128), (-68, -84))], 'grey', 4)
        for y, z, r in ((-48, -80, 15), (-44, -122, 11)):
            K.lathe([(0, r), (3, r), (4, r - 3), (2, r - 4), (2, r - 7), (4, r - 8), (5, 0)], (t * 94, y, z), (t, 0, 0), 'steel', 22, .6)
        for z, r in ((-68, 9), (-92, 12)):
            K.cyl((t * 74, -10, z), (t * 74, 42, z - 4), r, 'steel', 16); K.lathe([(-4, r * 1.25), (4, r * 1.25)], (t * 74, 14, z - 2), BK, 'grey', 16, 1); K.lathe([(-6, r * 1.2), (5, r * 1.2)], (t * 74, 40, z - 4), BK, 'dark', 16, 1)
        K.hull([P(t * x, y, z) for x in (60, 90) for y, z in ((34, -60), (48, -58), (56, -108), (40, -110))], 'yellow2', 2.5)
        K.lathe([(0, 17), (6, 17), (8, 12), (8, 7), (10, 6), (10, 0)], (t * 78, -92, -92), (t, 0, 0), 'grey', 20, 1); K.box((t * 66, -98, -96), (32, 38, 36), 'dark', bevel=4)
        K.cyl((t * 82, -26, -130), (t * 82, -28, -176), 9, 'chrome', 14); K.lathe([(-5, 13), (5, 13)], (t * 82, -28, -160), DN, 'steel', 14, 1)
    boxd(K, (0, -96, -92), (112, 34, 36), 'yellow2', bevel=3, step=18, sides=('-y', 'z')); boxd(K, (0, 60, -94), (112, 30, 36), 'yellow2', bevel=3, step=18, sides=('y', 'z'))
    for t in (1, -1):
        greeb(K, tuple(P(t * 60, y, z) for y, z in ((-84, -118), (40, -118), (36, -26), (-80, -26))), (t, 0, 0), 24, sd + 70 + t, 16)
        K.box((t * 55, -124, -82), (62, 36, 52), 'grey', bevel=4); K.box((t * 55, -140, -74), (40, 10, 20), 'dark', bevel=2)
        K.cyl((t * 87, -124, -76), (t * 80, -124, -76), 10, 'steel', 14)
        K.cyl((t * 70, -100, -20), (t * 72, -112, -70), 11, 'grey', 14); K.cyl((t * 70, 40, -26), (t * 74, 58, -96), 8, 'steel', 12)
    for x in (-34, 0, 34):
        K.cyl((x, -100, -76), (x, -90, -30), 8, 'chrome' if x else 'grey', 12); K.cyl((x, 62, -76), (x, 50, -30), 8, 'chrome' if x else 'grey', 12)
    # 足: 台（一番下の段）。角を斜めに落とした八角
    oct_ = lambda x, y0, y1, c: [(-x + c, y0), (x - c, y0), (x, y0 + c), (x, y1 - c), (x - c, y1), (-x + c, y1), (-x, y1 - c), (-x, y0 + c)]
    A, B_ = oct_(152, -231, 146, 34), oct_(140, -219, 131, 32)
    prism(K, A, B_, g, g + 34, 'grey', 2.5)
    ring = lambda lo, hi, z0, z1, rows, th, mat, seed, alt, pa, pick=range(8), cols=(3, 1, 4, 1, 3, 1, 4, 1): [
        panels(K, (P(*lo[i], z0), P(*lo[(i + 1) % 8], z0), P(*hi[(i + 1) % 8], z1), P(*hi[i], z1)),
               (lo[i][0] + lo[(i + 1) % 8][0], lo[i][1] + lo[(i + 1) % 8][1] + 86, 0), rows, cols[i], th, mat, seed + i, alt, pa, riv=.8) for i in pick]
    ring(A, B_, g + 1, g + 33, 1, 3, 'yellow2', sd + 20, ['grey'], .4, cols=(4, 1, 7, 1, 4, 1, 7, 1))
    # 前半分の背の高い装甲（側面図 x 157〜298）。赤い上段、灰色の下段
    F0, F1 = oct_(131, -212, -54, 34), oct_(100, -150, -54, 28)
    for q in (F0, F1):
        q[3] = (q[3][0], -54); q[4] = (q[4][0] + 30, -54); q[5] = (q[5][0] - 30, -54); q[6] = (q[6][0], -54)
    prism(K, F0, F1, g + 32, g + 180, 'yellow2', 3)
    ip = lambda t: [tuple(a + (b - a) * t for a, b in zip(p, q)) for p, q in zip(F0, F1)]
    fr = (0, 1, 2, 6, 7)
    ring(ip(0), ip(.44), g + 34, g + 97, [0, .42, 1], 6, 'yellow2', sd + 30, ['grey', 'yellow'], .18, fr, (2, 1, 2, 1, 3, 1, 2, 1))
    ring(ip(.45), ip(.99), g + 99, g + 178, [0, .62, 1], 5, 'yellow', sd + 40, ['yellow2'], .16, fr, (2, 1, 2, 1, 3, 1, 2, 1))
    # 真ん中の溝の柱（側面図 x 298〜335）
    K.box((0, -35, g + 92), (190, 50, 154), 'dark', bevel=3)
    for t in (1, -1):
        K.box((t * 108, -35, g + 62), (30, 32, 76), 'dark', bevel=5); K.lathe([(0, 15), (6, 15), (8, 10), (8, 0)], (t * 122, -35, g + 92), (t, 0, 0), 'grey', 20, 1)
        kk = onface(K, (t * 124, -35, g + 58), (t, 0, 0)); kk.slot(0, 6, 18, 20); kk.slot(0, -14, 20, 12); kk.handle(0, 24, 14, 'steel', 5)
    # 後ろ半分: 低い塊と、その上に浮いた板（側面図 x 335〜462）
    R0, R1 = oct_(131, -17, 126, 34), oct_(118, -13, 113, 30)
    R0[7] = (R0[7][0], -17); R0[2] = (R0[2][0], -17); R1[7] = (R1[7][0], -13); R1[2] = (R1[2][0], -13)
    R0[0], R0[1], R1[0], R1[1] = (-100, -17), (100, -17), (-90, -13), (90, -13)
    prism(K, R0, R1, g + 32, g + 104, 'yellow2', 3)
    ring(R0, R1, g + 34, g + 102, [0, .34, 1], 6, 'yellow2', sd + 50, ['grey'], .25, (2, 3, 4, 5, 6), (3, 1, 3, 1, 3, 1, 3, 1))
    K.box((0, 34, g + 132), (164, 104, 92), 'dark', bevel=4)
    for i in range(6):   # 板の間の筒
        K.cyl((100, 20 + i * 13, g + 98), (92, 14 + i * 11, g + 126), 6, 'steel', 12); K.cyl((-100, 20 + i * 13, g + 98), (-92, 14 + i * 11, g + 126), 6, 'steel', 12)
    for i in range(7):
        K.cyl((-66 + i * 22, 104, g + 98), (-62 + i * 21, 90, g + 128), 6, 'steel', 12)
    for t in (1, -1):
        K.hull([P(t * x, y, z) for x, ys in ((106, ((-4, 118), (14, 108), (78, 126), (72, 166), (20, 172), (4, 160))), (70, ((-4, 118), (14, 108), (78, 126), (72, 166), (20, 172), (4, 160)))) for y, z in [(a, g + b) for a, b in ys]], 'yellow2', 3)
        panels(K, tuple(P(t * 106, y, g + z) for y, z in ((16, 124), (76, 128), (71, 164), (18, 168))), (t, 0, 0), 1, 2, 4, 'yellow2', sd + 60, ['grey'], .3, riv=1)
    K.hull([P(s_ * x, y, g + z) for s_ in (-1, 1) for x, y, z in ((84, 96, 122), (80, 80, 172), (84, 78, 122), (80, 66, 172))], 'yellow2', 3)
    panels(K, (P(-82, 96, g + 124), P(82, 96, g + 124), P(78, 81, g + 170), P(-78, 81, g + 170)), BK, 1, 4, 4, 'yellow', sd + 61, ['yellow2'], .4, riv=1)
    K.box((0, 74, g + 176), (110, 26, 14), 'dark', bevel=3)
    K.flip = False; K.T = M.Identity(4)


# ---------- 砲塔・箱・炉心 ----------
def build_turret(K):
    K.bone = 'borg_turret'   # 原点は砲塔の回転の中心（Z 780）。前が -Y
    P = lambda x, y, z: V((x, y, z))
    K.lathe([(-34, 60), (-22, 62), (-20, 74), (-14, 74)], (0, 0, 0), UP, 'dark', 32, 1)
    # 赤い箱（側面図 x 295〜420）。正面図では六角
    sec = [(62, 55), (92, 26), (92, -14), (78, -28), (-78, -28), (-92, -14), (-92, 26), (-62, 55)]
    K.hull([P(x, y, z) for x, z in sec for y in (-70, 56)], 'yellow', 3)
    for t in (1, -1):
        panels(K, tuple(P(t * 92, y, z) for y, z in ((-69, -14), (55, -14), (55, 26), (-69, 26))), (t, 0, 0), 1, 3, 4, 'yellow', 500 + t, ['yellow2'], .15, riv=1, patch=.4)
        panels(K, tuple(P(t * x, y, z) for x, y, z in ((92, -69, 27), (92, 55, 27), (63, 55, 55), (63, -69, 55))), (t, 0, 1), 1, 3, 4, 'yellow', 503 + t, ['yellow2'], .3, riv=1)
        panels(K, tuple(P(t * x, y, z) for x, y, z in ((79, -69, -28), (79, 55, -28), (92, 55, -15), (92, -69, -15))), (t, 0, -1), 1, 4, 2, 'yellow', 506 + t)
        k = onface(K, (t * 96, 6, 6), (t, 0, 0)); k.handle(-6, 8, 20, 'steel', 6); k.latch(36, 10, 8, 12); k.latch(-44, -8, 8, 12)
    # 前の防盾（暗い塊が砲身へすぼまる）
    K.hull([P(t * x, y, z) for t in (-1, 1) for x, y, z in ((82, -68, 46), (86, -68, -26), (66, -112, 38), (74, -112, -30), (60, -124, 26), (66, -124, -22))], 'grey', 4)
    for t in (1, -1):
        panels(K, tuple(P(t * x, y, z) for x, y, z in ((78, -111, -26), (86, -70, -22), (82, -70, 42), (68, -111, 36))), (t, -.3, 0), 2, 2, 5, 'grey', 510 + t, ['yellow2', 'dark'], .4, riv=1)
        K.box((t * 52, -118, 0), (26, 20, 50), 'yellow2', bevel=4)
        K.hull([P(t * x, y, z) for x, y, z in ((84, -86, 16), (84, -108, 12), (84, -108, -14), (84, -80, -20), (94, -90, 8), (94, -102, 6), (92, -102, -8), (92, -86, -12))], 'dark', 2)
    panels(K, (P(-62, -112, 42), P(62, -112, 42), P(58, -70, 54), P(-58, -70, 54)), (0, -.3, 1), 1, 4, 3, 'grey', 512, ['yellow2'], .3)
    K.box((0, -40, -26), (150, 150, 10), 'dark', bevel=3)
    # 後ろの張り出し（灰色の箱、側面図 x 420〜455）
    K.hull([P(t * x, y, z) for t in (-1, 1) for x, y, z in ((74, 54, 36), (74, 54, -18), (66, 88, 30), (68, 90, -14))], 'yellow2', 3)
    for t in (1, -1):
        panels(K, tuple(P(t * x, y, z) for x, y, z in ((74, 57, -14), (68, 88, -11), (66, 87, 28), (74, 57, 33))), (t, .1, 0), 2, 1, 3, 'yellow2', 515 + t, riv=1)
        lampbox(K, (t * 74, 76, 14), (t, .1, 0), 5, 9)
    greeb(K, (P(-64, 89, -12), P(64, 89, -12), P(64, 88, 28), P(-64, 88, 28)), BK, 12, 517, 10, 1); K.box((0, 74, 40), (110, 26, 14), 'rust', bevel=3)
    # 天板: ハッチ、取っ手、潜望鏡
    panels(K, (P(-60, -68, 55), P(60, -68, 55), P(60, 54, 55), P(-60, 54, 55)), UP, 3, 2, 3, 'yellow', 518, ['yellow2', 'grey'], .4)
    K.lathe([(0, 24), (8, 24), (10, 20), (10, 0)], (26, 18, 57), UP, 'grey', 22, 1); K.box((-30, -36, 62), (22, 20, 12), 'dark', bevel=2)
    rail(K, [P(-40, 6, 56), P(-40, 10, 66), P(-40, 38, 66), P(-40, 42, 56)], 1.7); K.cyl((-50, 44, 56), (-50, 44, 84), 1.3, 'steel', 6, bevel=0)


def build_barrel(K):
    K.bone = 'borg_barrel'   # 原点は砲身の付け根。前が -Y。砲口まで 220 画素
    K.hull([V((t * x, y, z)) for t in (-1, 1) for x, y, z in ((54, 14, 26), (54, 14, -26), (48, -14, 20), (48, -14, -22))], 'dark', 4)
    for x in (-28, 28):
        K.lathe([(0, 25), (22, 24), (26, 21), (46, 19), (48, 21), (56, 21), (58, 17), (84, 16), (86, 18.5), (92, 18.5), (94, 14.5), (112, 14), (113, 17), (119, 17), (120, 12.5), (196, 12), (197, 14.5), (219, 14.5), (220, 12), (219, 8.5), (190, 8)],
                (x, 0, 0), FWD, 'steel', 26, .6, mats=['grey'] * 6 + ['dark'] * 14)
        for i in range(8):
            a = 2 * PI * i / 8; K.bolt((x + math.cos(a) * 20, -56, math.sin(a) * 20), FWD, 2, 'steel')
    K.box((0, -30, 0), (26, 40, 18), 'dark', bevel=3); K.cyl((0, -10, -20), (0, -74, -16), 5, 'chrome', 12)


def build_pod(K):
    K.T = M.Diagonal((1, .92, 1, 1)); K.bone = 'borg_pod'      # 原点は箱の中心。9 本の筒が前を向く
    K.box((0, 0, 0), (100, 100, 86), 'yellow2', bevel=9, seg=3)
    K.box((0, -50, 0), (92, 8, 78), 'black', bevel=2)
    for sx, sz, w, h in ((0, 1, 104, 9), (0, -1, 104, 9), (1, 0, 9, 90), (-1, 0, 9, 90)):
        K.box((sx * 48, -53, sz * 41), (w, 16, h), 'grey', bevel=2.5)
    for ix in (-1, 0, 1):
        for iz in (-1, 0, 1):
            c = V((ix * 27, -50, iz * 24))
            K.lathe([(0, 12.5), (12, 12.5), (14, 11), (14, 8.5), (5, 8)], c, FWD, 'steel', 18, .5, mats=['steel', 'steel', 'steel', 'black'])
            K.lathe([(4, 8), (5, 8)], c, FWD, 'black', 14, 0); K.lathe([(4, 5), (8, 4), (9, 0)], c, FWD, 'glow', 12, 0)
    for t in (1, -1):   # 横の蓋: 十字の桟と縁の留め金（側面図 x 549〜653）
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            panels(K, tuple(V((t * 50, a * 20 + u * 18, b * 19 + v * 17)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))), (t, 0, 0), 1, 1, 4, 'yellow2', 600 + a + 3 * b, riv=1, patch=0)
        K.box((t * 53, 0, 0), (8, 86, 4), 'steel', bevel=1, seg=1); K.box((t * 53, 0, 0), (8, 4, 76), 'steel', bevel=1, seg=1); K.lathe([(0, 7), (8, 7), (10, 4), (10, 0)], (t * 50, 0, 0), (t, 0, 0), 'dark', 14, .8)
        K.box((t * 53, 0, 38), (8, 14, 8), 'steel', bevel=1)
    for y in (-48, 50):
        for z in (-22, 20):
            for t in (1, -1):
                K.box((t * 44, y, z), (16, 12, 26), 'dark', bevel=3)
    panels(K, tuple(V((x, 50, z)) for x, z in ((-42, -34), (42, -34), (42, 34), (-42, 34))), BK, 2, 2, 4, 'yellow2', 610, riv=1)
    panels(K, tuple(V((x, y, 43)) for x, y in ((-42, -40), (42, -40), (42, 40), (-42, 40))), UP, 2, 2, 3, 'yellow2', 611, ['grey'], .3, riv=1)
    K.cyl((30, 20, 44), (30, 20, 66), 1.3, 'steel', 6, bevel=0)
    K.box((0, 6, -46), (60, 60, 14), 'dark', bevel=3); K.lathe([(0, 24), (16, 24)], (0, 0, -60), UP, 'steel', 22, 1); K.box((34, 26, -50), (8, 12, 20), 'dark', bevel=2); K.box((-34, 26, -50), (8, 12, 20), 'dark', bevel=2)
    K.T = M.Identity(4)


def build_gun_base(K):
    K.bone = 'borg_gun_base'   # 原点は後部砲塔の回転の中心（Z 765）。この部品の前（-Y）がゲームでは機体の後ろを向く
    P = lambda x, y, z: V((x, y, z))
    K.lathe([(-20, 46), (-8, 46), (-6, 40), (8, 40)], (0, 0, 0), UP, 'dark', 26, 1)
    # 灰色の楔形の砲塔（側面図 x 1227〜1370, y 226〜290 → 前後 -67〜+76、高さ -15〜49）
    out = [(-60, 46), (-26, 49), (30, 46), (68, 32), (76, -6), (40, -12), (-24, -14), (-58, -4)]
    K.hull([P(t * w, y, z) for t in (-1, 1) for y, z in out for w in ((52,) if -10 < z < 40 else (44,))], 'yellow2', 4)
    for t in (1, -1):
        q = lambda *a: tuple(P(t * x, y, z) for x, y, z in a)
        panels(K, q((48, 38, -8), (50, 72, -2), (50, 66, 30), (48, 34, 42)), (t, 0, 0), 1, 1, 4, 'yellow2', 700, riv=1, patch=1)
        panels(K, q((48, -20, -10), (48, 36, -8), (48, 32, 43), (48, -22, 45)), (t, 0, 0), [0, .3, 1], 2, 4, 'yellow2', 701, ['grey'], .3, riv=1)
        panels(K, q((49, -56, -3), (48, -22, -10), (48, -24, 45), (49, -58, 42)), (t, 0, 0), 1, 1, 5, 'yellow2', 702, riv=1)
        K.lathe([(0, 13), (3, 13), (4, 10), (2, 9), (2, 5), (4, 4), (5, 0)], (t * 53, -38, 20), (t, 0, 0), 'tread', 22, .5, mats=['tread', 'tread', 'dark', 'dark', 'tread', 'tread'])
        K.box((t * 54, 8, 20), (9, 9, 26), 'steel', bevel=2); lampbox(K, (t * 58, 8, 24), (t, 0, 0), 3, 9)
        K.box((t * 38, -62, 2), (22, 26, 34), 'grey', bevel=4)
    panels(K, (P(-42, -58, 47), P(42, -58, 47), P(42, 28, 47), P(-42, 28, 47)), UP, 3, 2, 3, 'yellow2', 703, ['grey'], .4)
    K.box((20, 50, 44), (26, 24, 12), 'dark', bevel=2); K.lathe([(0, 16), (6, 16), (8, 12), (8, 0)], (-14, -6, 48), UP, 'grey', 18, 1)
    panels(K, (P(-44, 74, -4), P(44, 74, -4), P(42, 68, 30), P(-42, 68, 30)), BK, 1, 3, 4, 'yellow2', 704, ['yellow'], .4, riv=1)
    K.hull([P(t * x, y, z) for t in (-1, 1) for x, y, z in ((34, -58, 44), (36, -58, -10), (24, -76, 38), (28, -80, -4))], 'grey', 3)


def build_gun_barrels(K):
    K.bone = 'borg_gun_barrels'   # 原点は砲身の付け根。前（-Y）へ 138 画素
    K.lathe([(-6, 24), (10, 23), (12, 20), (26, 18), (28, 20), (34, 20), (36, 16), (48, 15), (50, 18), (56, 18), (58, 12), (102, 11), (103, 14), (109, 14), (110, 12.5), (138, 12.5), (137, 8), (118, 7)], (0, 0, 0), FWD, 'dark', 26, .6,
            mats=['grey'] * 6 + ['dark'] * 11)
    K.cyl((0, 4, -20), (0, -40, -14), 4.5, 'chrome', 10)


def build_core(K):
    """炉心（腹の下）。borg_core は光る所だけ（ゲームが明るさを変える）、borg_cage は塗る檻。中心が原点（Z 408）。"""
    prof = [(66, 150), (48, 146), (36, 140), (14, 131), (-14, 107), (-36, 72), (-48, 42)]   # (高さ, 半径) 側面図の籠の輪郭
    K.bone = 'borg_core'
    K.lathe([(-34, 0), (-31, 20), (-22, 38), (-8, 50), (10, 54), (28, 48), (42, 34), (50, 0)], (0, 0, 0), UP, 'glow', 32, 0)
    for i in range(10):   # 炉心を包む琥珀色の殻。すき間から白熱した玉がのぞく
        a = 2 * PI * i / 10; w = .2
        for (z0, r0), (z1, r1) in zip(((58, 112), (30, 108), (0, 94), (-24, 66)), ((30, 108), (0, 94), (-24, 66), (-42, 30))):
            K.hull([V((math.cos(a + t * w) * (r + d), math.sin(a + t * w) * (r + d), z)) for t in (-1, 1) for r, z in ((r0, z0), (r1, z1)) for d in (0, -3)], 'drill', 0)
    K.bone = 'borg_cage'
    ring = lambda z, r, h, w, m, n=40: K.lathe([(-h / 2, r - w), (-h / 2, r), (h / 2, r), (h / 2, r - w), (-h / 2, r - w)], (0, 0, z), UP, m, n, .8, cap=False)
    K.lathe([(0, 154), (10, 156), (14, 150), (14, 0)], (0, 0, 62), UP, 'dark', 40, 1.5)
    ring(40, 143, 22, 9, 'grey'); ring(-12, 112, 6, 5, 'dark'); ring(-40, 66, 14, 10, 'grey', 32)
    pt = lambda a, z, r: V((math.cos(a) * r, math.sin(a) * r, z))
    for i in range(24):      # 縦の桟（8 本ごとに 1 本は幅の広い帯）
        a = 2 * PI * (i + .5) / 24
        if i % 3 == 0:
            w = .085
            for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
                K.hull([pt(a + t * w * 125 / max(r, 60), z, r + d) for t in (-1, 1) for z, r in ((z0, r0), (z1, r1)) for d in (5, -2)], 'grey', 1)
            for z, r in prof[1:-1]:
                K.bolt(pt(a, z, r + 5), pt(a, 0, 1), 2.6, 'steel')
            K.box(pt(a, 40, 148), (12, 30, 28), 'grey', rot=(0, 0, math.degrees(a)), bevel=2.5)
        else:
            K.tube([pt(a, z, r - 3) for z, r in prof], 2.8, 'dark', 7, 3)
    for i in range(16):      # 上の縁から胴へ広がる細い支え
        a = 2 * PI * i / 16
        K.tube([pt(a, 36, 142), pt(a, 52, 158), pt(a + .06, 66, 176)], 2.6, 'dark', 7, 3)
    K.lathe([(0, 46), (8, 44), (12, 30), (18, 26), (20, 12), (26, 10), (30, 5), (42, 6), (46, 2), (47, 0)], (0, 0, -46), DN, 'grey', 26, .8)
    for i in range(8):
        a = 2 * PI * i / 8
        K.box(pt(a, -46, 62), (18, 14, 16), 'dark', rot=(0, 0, math.degrees(a)), bevel=2.5)
        if i % 2:
            K.cyl(pt(a, -50, 74), pt(a, -74, 76), 2.5, 'dark', 7, r2=1.5, bevel=0)
        lampbox(K, pt(a + .2, -56, 38), pt(a + .2, -.6, 1), 5, 4)


def trim(K):
    """部品の中に埋まって外から見えない面を消す（容量と塗りの面積の節約）。部品は動くので、部品ごとに調べる。"""
    R = random.Random(1); D = []
    while len(D) < 48:
        q = V([R.uniform(-1, 1) for _ in range(3)])
        if .1 < q.length < 1:
            D.append(q.normalized())
    for name, b in K.b.items():
        if name == 'borg_core':
            continue
        b.normal_update(); T = BVHTree.FromBMesh(b); dead = []
        for f in b.faces:
            A = f.calc_area()
            if A > 160:   # 大きい面は板の継ぎ目からのぞくので残す（数は少ない）
                continue
            n = f.normal; c = f.calc_center_median(); seen = False
            pts = [c] if A < 12 else [c] + [c.lerp(v.co, t) for v in f.verts for t in ((.9,) if A < 60 else (.5, .95))]
            for p in pts:
                o = p + n * .08
                for d in D:
                    if d.dot(n) > .06 and T.ray_cast(o, d)[0] is None:
                        seen = True; break
                if seen:
                    break
            if not seen:
                dead.append(f)
        n0 = len(b.faces); bmesh.ops.delete(b, geom=dead, context='FACES'); print('TRIM', name, n0, '->', len(b.faces))


def build():
    MT = kmats('bg_', COL, {'glow': (0xff8a28, 3), 'lamp': (0xffa848, 2.4), 'drill': (0xb8480a, 1.1)})
    K = Kit()
    build_hull(K)
    for n in LEGS:
        build_upper(K, n); build_lower(K, n)
    build_turret(K); build_barrel(K); build_pod(K); build_gun_base(K); build_gun_barrels(K); build_core(K)
    trim(K)
    finalize(K, MT, KPX, {'borg_hull': BODY}, 'bg_')


def layout():
    body = xform((0, BODY_Y, 0)); legs = []
    for n, (s, f) in LEGS.items():
        hip = body @ xform((s * HIP[0], HIP[1], f * HIP[2]))
        legs += [('borg_upper_' + n, [hip]), ('borg_lower_' + n, [hip @ xform(KNEE)])]
    turret = body @ xform(TURRET)
    gun = body @ xform(GUN, (0, PI, 0))
    return [
        ('borg_hull', [body]),
        ('borg_core', [body @ xform(CORE)]),
        ('borg_cage', [body @ xform(CORE)]),
        *legs,
        ('borg_turret', [turret]),
        ('borg_barrel', [turret @ xform(BARREL)]),
        ('borg_pod', [body @ xform((POD[0], POD[1], POD[2])), body @ xform((-POD[0], POD[1], POD[2]))]),
        ('borg_gun_base', [gun]),
        ('borg_gun_barrels', [gun @ xform(GUN_BARREL)]),
    ]


PREVIEW = dict(cam_pos=(-34, 16, 38), target=(0, 10, 0), world_color=(0.6, 0.65, 0.75))
