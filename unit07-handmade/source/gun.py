"""UNIT-07 の長砲身ライフル。x: 左右, y: 上, z: 前（銃口）。原点は握り。1 単位 = 元絵の 100px。"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import Piece, material, xform
G = 11.3
OUT = sys.argv[sys.argv.index('--') + 1]
lib.reset()
steel = material('steel', 0x57524C, .75, .5)
dark = material('dark', 0x34302D, .8, .45)
mid = material('mid', 0x6E675F, .7, .55)
orange = material('orange', 0xD9701E, .3, .6)
rubber = material('rubber', 0x241F1C, .2, .75)
glow = material('glow', 0xFFB040, 0, .4, emit=0xFFA030, strength=3)
p = Piece('gun')
Z = lambda d: G - d
def box(d0, d1, y0, y1, w, m, bevel=.04, x=0, rot=(0, 0, 0), **k):
    p.box((w, y1 - y0, d1 - d0), (x, (y0 + y1) / 2, Z((d0 + d1) / 2)), rot, m, bevel=bevel, **k)
def rod(d0, d1, r, m, x=0, y=0, r2=None, segs=24, bevel=.03):
    p.cyl(r, r2 or r, d1 - d0, (x, y, Z((d0 + d1) / 2)), (math.pi / 2, 0, 0), m, segs=segs, bevel=bevel)
def side(poly, w, m, x=0, bevel=.03):  # poly: (d, y)
    p.prism([(Z(d), y) for d, y in poly], w, 'x', (x, 0, 0), mat=m, bevel=bevel)
def octo(d0, d1, h, w, c, m, bevel=.04):  # 角を落とした筒（中身あり）
    pr = [(w/2, -h/2+c), (w/2, h/2-c), (w/2-c, h/2), (-w/2+c, h/2), (-w/2, h/2-c), (-w/2, -h/2+c), (-w/2+c, -h/2), (w/2-c, -h/2)]
    p.prism(pr, d1 - d0, 'z', (0, 0, Z((d0 + d1) / 2)), mat=m, bevel=bevel)
def ring(d0, d1, R, r, m, segs=32):  # 穴の開いた輪
    z0, z1 = Z(d1), Z(d0); V = []; F = []
    for i in range(segs):
        a = 2*math.pi*i/segs; c, s = math.cos(a), math.sin(a)
        V += [(R*c, R*s, z0), (R*c, R*s, z1), (r*c, r*s, z1), (r*c, r*s, z0)]
    for i in range(segs):
        a, b = 4*i, 4*((i+1) % segs)
        for k in range(4): F.append([a+k, b+k, b+(k+1) % 4, a+(k+1) % 4])
    p.poly(V, F, m, bevel=.02)
def shroud(d0, d1, h, w, t, slots, lean, m, open_lo=-.22, open_hi=.75):
    """横腹に斜めの抜き穴が並ぶ四角い筒。中の砲身が見える。"""
    for s in (1, -1):
        x = s * (w - t) / 2
        lo, hi = open_lo * h / 2, open_hi * h / 2
        side([(d0, -h/2+.12), (d1, -h/2+.12), (d1, lo), (d0, lo)], t, m, x)
        side([(d0, hi), (d1, hi), (d1, h/2-.1), (d0, h/2-.1)], t, m, x)
        n = slots; L = (d1 - d0 - .3) / n; rib = L * .42
        side([(d0, lo-.02), (d0+.24, lo-.02), (d0+.24+lean*0, hi+.02), (d0, hi+.02)], t, m, x, .015)
        for i in range(n):
            e = d0 + .2 + L * (i + 1)
            side([(e-rib, lo-.02), (e, lo-.02), (min(e+lean, d1), hi+.02), (min(e-rib+lean, d1-.05), hi+.02)], t, m, x, .015)
        for i in range(int((d1-d0)/.45)):
            p.bolts([(s*w/2, -h/2+.24, Z(d0+.22+i*.45))], (s, 0, 0), .035, dark)
    box(d0, d1, -h/2, -h/2+.16, w-.1, m); 
    for s in (1, -1): box(d0, d1, h/2-.14, h/2, .14, m, x=s*(w/2-.13), bevel=.02)
    k = int((d1-d0)/.42)
    for i in range(k): box(d0+.05+i*(d1-d0)/k, d0+.22+i*(d1-d0)/k, h/2-.13, h/2-.01, w-.25, m, bevel=.015)

# 銃口の制退器: 輪 + 太い桟
ring(0, .3, .5, .3, steel); ring(1.15, 1.5, .5, .3, steel); ring(.62, .8, .485, .31, steel)
for i in range(6):
    a = math.pi/6 + i*math.pi/3
    p.box((.24, .15, 1.2), (.41*math.cos(a), .41*math.sin(a), Z(.75)), (0, 0, a+math.pi/2), steel, bevel=.03)
ring(1.45, 1.6, .42, .28, dark)
rod(.32, 8, .27, dark)                        # 砲身
for d in (1.68, 1.8, 1.92): rod(d, d+.06, .31, mid, bevel=.01)
shroud(1.95, 3.65, .95, .8, .12, 3, .16, steel)
box(3.5, 3.72, -.56, .56, .98, mid)
shroud(3.6, 8.0, 1.36, 1.05, .15, 7, .3, steel, open_lo=.0, open_hi=.78)
# 横腹の一段高い長い板と下の歯形レール
for s in (1, -1):
    box(4.2, 7.9, -.42, -.06, .1, mid, x=s*.55, bevel=.03)
    p.bolts([(s*.61, -.24, Z(4.4+i*.55)) for i in range(7)], (s, 0, 0), .045, dark)
box(4.5, 7.2, -.88, -.62, .6, dark)
for i in range(9): box(4.55+i*.29, 4.72+i*.29, -.97, -.86, .66, steel, bevel=.02)
box(4.35, 4.6, -.92, -.6, .7, steel)
# 上の細い棒と太い筒（副照準）
box(6.1, 6.25, .6, 1.0, .16, steel); p.sphere(.09, (0, 1.0, Z(6.17)), dark, 12, 8)
rod(6.1, 7.0, .055, mid, y=.98, segs=10, bevel=0)
rod(6.95, 8.4, .25, steel, y=1.02); ring(6.85, 7.1, .001+.3, .2, dark)
for v in p.bm.verts: pass
for d in (7.35, 7.75, 8.1): rod(d, d+.1, .285, dark, y=1.02)
rod(6.9, 6.97, .17, glow, y=1.02, bevel=0)
for d in (7.3, 8.0): box(d, d+.25, .6, .85, .3, dark)
# 機関部
side([(7.7, -.8), (7.7, .62), (8.05, .95), (8.5, 1.12), (11.0, 1.12), (11.4, .8), (11.6, -.3), (11.2, -.75), (10.2, -.95), (8.4, -.95)], 1.2, steel, bevel=.07)
side([(8.1, .1), (8.35, .78), (10.8, .78), (11.0, .5), (10.9, .1)], 1.36, mid, bevel=.05)
side([(8.25, -.0), (10.6, -.0), (10.4, -.12), (8.35, -.12)], 1.3, dark, bevel=.02)
box(8.9, 10.2, .28, .6, 1.42, dark, bevel=.03)
for i in range(7): box(9.0+i*.17, 9.08+i*.17, .3, .58, 1.47, steel, bevel=.012)
for s in (1, -1):
    # 橙の板（中央に白っぽい斜め帯）
    side([(7.35, -.72), (7.35, -.2), (9.75, -.2), (9.75, -.6), (9.6, -.78)], .1, mid, x=s*.66, bevel=.03)
    side([(7.95, -.68), (8.3, -.24), (9.7, -.24), (9.7, -.6), (9.58, -.72)], .06, orange, x=s*.71, bevel=.02)
    side([(8.38, -.7), (8.62, -.24), (8.8, -.24), (8.56, -.7)], .07, mid, x=s*.712, bevel=.01)
    p.bolts([(s*.72, y, Z(d)) for d, y in ((7.5, -.32), (7.5, -.6), (9.85, .05), (10.7, -.2), (10.7, -.55), (8.4, .65), (10.6, .65), (8.4, .2), (10.6, .2))], (s, 0, 0), .06, dark)
    p.cyl(.2, .2, .1, (s*.66, -.38, Z(10.35)), (0, 0, math.pi/2), dark, 20); p.cyl(.1, .1, .14, (s*.67, -.38, Z(10.35)), (0, 0, math.pi/2), mid, 6)
# 弾倉
side([(8.45, -.85), (8.35, -1.72), (8.5, -1.85), (9.55, -1.85), (9.7, -1.7), (9.75, -.85)], .8, steel, bevel=.05)
for s in (1, -1):
    side([(8.6, -1.0), (8.55, -1.65), (9.5, -1.65), (9.55, -1.0)], .07, dark, x=s*.41, bevel=.02)
    for i in range(4): box(8.72+i*.21, 8.82+i*.21, -1.58, -1.08, .05, mid, x=s*.45, bevel=.015)
side([(7.6, -.85), (7.9, -1.1), (8.4, -1.1), (8.4, -.8), (7.6, -.75)], .5, dark)
# 握りの前のかたまり、引き金、握り
side([(9.95, -.85), (10.0, -1.55), (10.2, -1.7), (10.6, -1.6), (10.75, -.8)], .7, steel, bevel=.05)
side([(11.05, -.6), (11.25, -2.15), (11.75, -2.15), (11.7, -.3)], .5, rubber, bevel=.1)
for i in range(6): box(11.12+i*.012, 11.78, -.98-i*.2, -.9-i*.2, .54, dark, bevel=.02)
p.tube([(0, -1.55, Z(10.55)), (0, -1.68, Z(10.8)), (0, -1.62, Z(11.05)), (0, -1.4, Z(11.18))], .055, dark, 10)
p.tube([(0, -.7, Z(10.9)), (0, -1.0, Z(10.98)), (0, -1.2, Z(10.86))], .05, mid, 8)
# 照準器（上）
for d in (8.75, 10.0): box(d, d+.35, 1.05, 1.4, .5, dark)
box(8.35, 10.7, 1.06, 1.2, .55, mid, bevel=.03)
for i in range(12): box(8.42+i*.19, 8.52+i*.19, 1.18, 1.27, .5, dark, bevel=.015)
p.prism([(.34, -.18), (.34, .18), (.18, .34), (-.18, .34), (-.34, .18), (-.34, -.18), (-.18, -.34), (.18, -.34)], 1.9, 'z', (0, 1.72, Z(9.5)), mat=steel, bevel=.04)
for d in (8.45, 9.2, 10.2):
    p.prism([(.4, -.2), (.4, .2), (.2, .4), (-.2, .4), (-.4, .2), (-.4, -.2), (-.2, -.4), (.2, -.4)], .24, 'z', (0, 1.72, Z(d+.12)), mat=dark, bevel=.03)
rod(8.4, 8.5, .24, glow, y=1.72, bevel=0)
p.cyl(.14, .14, .22, (0, 2.14, Z(9.75)), mat=mid, segs=16)
for s in (1, -1): p.cyl(.13, .13, .2, (s*.44, 1.72, Z(9.75)), (0, 0, math.pi/2), mid, 16)
# 銃床
side([(11.3, .85), (11.3, -.25), (12.1, -.35), (12.1, .75)], .8, dark, bevel=.05)
side([(12.0, .95), (12.0, -.55), (12.3, -.8), (14.1, -.8), (14.3, -.6), (14.3, .7), (14.0, .95)], 1.1, steel, bevel=.08)
side([(12.3, .6), (12.3, -.35), (13.9, -.35), (13.9, .6)], 1.2, mid, bevel=.05)
for s in (1, -1):
    for i in range(5): box(12.5+i*.22, 12.6+i*.22, -.2, .45, .06, dark, x=s*.61, bevel=.015)
    p.bolts([(s*.61, y, Z(d)) for d in (12.38, 13.8) for y in (.5, -.25)], (s, 0, 0), .06, dark)
box(14.25, 14.55, -.9, .9, .9, rubber, bevel=.08)
rod(14.5, 15.0, .16, dark, y=.35); box(12.6, 13.6, .9, 1.08, .5, dark)
# たるんだ太いケーブル 2 本（節つき）
for (a, b, sag, x, r) in (((10.35, -1.5), (13.6, -.75), 1.5, .16, .13), ((10.3, -1.35), (13.1, -.75), 1.05, -.18, .1)):
    pts = []
    for i in range(29):
        t = i/28; pts.append((x, a[1]+(b[1]-a[1])*t - sag*4*t*(1-t)*(.85+.3*t), Z(a[0]+(b[0]-a[0])*t)))
    p.tube(pts, r, rubber, 12)
    for i in range(2, 27, 3):
        u = [pts[i][k]*.7+pts[i+1][k]*.3 for k in range(3)]; v = [pts[i][k]*.3+pts[i+1][k]*.7 for k in range(3)]
        p.tube([u, v], r*1.25, dark if i % 2 else orange, 12)
    for e in (pts[0], pts[-1]): p.sphere(r*1.6, e, steel, 14, 8)
o = p.finish()
import bpy
print('TRIS', sum(len(f.vertices)-2 for f in o.data.polygons))
if '--bake' in sys.argv:
    lib.bake_surface(OUT+'/gun_albedo.jpg', OUT+'/gun_ao.png', size=2048, ao_dist=1.0, wear=.8, samples=6, edge_r=.035, noise_scale=3.0)
lib.export(OUT + '/gun_raw.glb')
