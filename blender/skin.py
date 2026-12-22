"""曲がった装甲と、太さの変わる骨を作る道具（kit.py の上で使う）。座標は三面図の画素。
skin(): 曲面の式 fn(u, v)（u, v は 0〜1）を、厚みのある板にする。
sweep(): 点の列に沿って、太さ（縦横べつ）の変わる棒を通す。肋骨・指・角・腱に使う。
keyed(): 表（位置, 値...）をなめらかにつなぐ。"""
import math
import bmesh
from mathutils import Vector as V


def _cr(a, b, c, d, u):
    return .5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u ** 3)


def curve(pts, t):
    """点の列を通るなめらかな線の、割合 t（0〜1）の点。点は数でも座標でもよい。"""
    n = len(pts) - 1; x = min(max(t, 0), 1) * n; i = min(int(x), n - 1); u = x - i
    return _cr(pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n)], u)


def keyed(tab):
    """tab = [(z, a, b, ...), ...]（z は大きい順でも小さい順でもよい）→ f(z) = [a, b, ...]"""
    tab = sorted(tab)

    def f(z):
        if z <= tab[0][0]:
            return list(tab[0][1:])
        for p, q in zip(tab, tab[1:]):
            if z <= q[0]:
                u = (z - p[0]) / (q[0] - p[0]); u = u * u * (3 - 2 * u) * .5 + u * .5
                return [a + (b - a) * u for a, b in zip(p[1:], q[1:])]
        return list(tab[-1][1:])
    return f


def skin(K, fn, th=8, mat='yellow', nu=8, nv=8, inner=None, bevel=1.6, edge=None, cellmat=None, out=None):
    """fn(u, v) → 点。外向きは out（向きのめやすの点→向き。省くと形の中心から遠い側）。裏へ th の厚みを付ける。"""
    G = [[V(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    c = sum((p for r in G for p in r), V()) / ((nu + 1) * (nv + 1))
    N = []
    for j in range(nv + 1):
        r = []
        for i in range(nu + 1):
            a = G[j][min(i + 1, nu)] - G[j][max(i - 1, 0)]; b = G[min(j + 1, nv)][i] - G[max(j - 1, 0)][i]
            n = a.cross(b); r.append(n.normalized() if n.length > 1e-6 else V((0, 0, 0)))
        N.append(r)
    m = N[nv // 2][nu // 2]; w = V(out(G[nv // 2][nu // 2])) if callable(out) else (V(out) if out else G[nv // 2][nu // 2])
    s = 1 if m.dot(w) >= 0 else -1
    t = bmesh.new()
    A = [[t.verts.new(p) for p in r] for r in G]
    B = [[t.verts.new(G[j][i] - N[j][i] * s * th) for i in range(nu + 1)] for j in range(nv + 1)]
    ms = []
    for j in range(nv):
        for i in range(nu):
            t.faces.new((A[j][i], A[j][i + 1], A[j + 1][i + 1], A[j + 1][i])); ms.append((cellmat and cellmat(i, j)) or mat)
            t.faces.new((B[j][i], B[j + 1][i], B[j + 1][i + 1], B[j][i + 1])); ms.append(inner or mat)
    e = edge or mat
    for i in range(nu):
        t.faces.new((A[0][i + 1], A[0][i], B[0][i], B[0][i + 1])); ms.append(e)
        t.faces.new((A[nv][i], A[nv][i + 1], B[nv][i + 1], B[nv][i])); ms.append(e)
    for j in range(nv):
        t.faces.new((A[j][0], A[j + 1][0], B[j + 1][0], B[j][0])); ms.append(e)
        t.faces.new((A[j + 1][nu], A[j][nu], B[j][nu], B[j + 1][nu])); ms.append(e)
    K.add(t, mat, bevel, 1, 40, mats=ms)


def ruled(A, B, bulge=0, out=None):
    """2本の線（点の列）の間に張った面。bulge だけ外へふくらむ。"""
    A = [V(p) for p in A]; B = [V(p) for p in B]

    def f(u, v):
        a, b = curve(A, u), curve(B, u); p = a.lerp(b, v)
        if bulge and out:
            p = p + V(out(p)).normalized() * bulge * 4 * v * (1 - v)
        return p
    return f


def sweep(K, pts, ra, rb=None, mat='yellow', up=(0, 0, 1), n=8, sub=4, sq=2.0, mats=None, tip=True):
    """pts に沿う棒。ra: 横の半径, rb: up 方向の半径（数か列）。sq: 断面の角ばり（2=楕円）。"""
    P = [V(p) for p in pts]; m = (len(P) - 1) * sub
    ra = ra if isinstance(ra, (list, tuple)) else [ra, ra]; rb = rb if rb is not None else ra
    rb = rb if isinstance(rb, (list, tuple)) else [rb, rb]
    Q = [curve(P, i / m) for i in range(m + 1)]; R = []; t = bmesh.new(); upv = V(up); last = None
    for i, q in enumerate(Q):
        d = (Q[min(i + 1, m)] - Q[max(i - 1, 0)]).normalized(); x = d.cross(upv)
        x = x.normalized() if x.length > .08 else (last or d.orthogonal().normalized())
        if last and x.dot(last) < 0:
            x = -x
        last = x; y = x.cross(d).normalized()
        a, b = max(curve(ra, i / m), .15), max(curve(rb, i / m), .15); r = []
        for k in range(n):
            w = 2 * math.pi * (k + .5) / n; c, s_ = math.cos(w), math.sin(w)
            r.append(t.verts.new(q + x * a * math.copysign(abs(c) ** (2 / sq), c) + y * b * math.copysign(abs(s_) ** (2 / sq), s_)))
        R.append(r)
    ms = []
    for a, b in zip(R, R[1:]):
        for k in range(n):
            j = (k + 1) % n; t.faces.new((a[k], a[j], b[j], b[k])); ms.append(mats[k % len(mats)] if mats else mat)
    t.faces.new(list(reversed(R[0]))); t.faces.new(R[-1]); ms += [mat, mat]
    K.add(t, mat, 0, mats=ms)
