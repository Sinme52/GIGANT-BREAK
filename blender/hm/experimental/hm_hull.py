"""三面図の輪郭で形を削り直す（試し）。 blender -b -P hm_hull.py -- <作業> <name> <ボクセル> <ふくらませる幅>
手組みの形（geo.blend）をふくらませ、三面図の正面・横の輪郭の内側だけを残す。各ボクセルは一番近い部品に属する。
→ hull/vox.npz（label, inside 距離, 格子の原点と幅）"""
import bpy, sys, os, json, numpy as np, time
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]
WORK = os.path.abspath(a[0]); NAME = a[1]; VX = float(a[2]); R3 = float(a[3])
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, 'geo.blend'))
obs = [o for o in bpy.data.objects if o.type == 'MESH']
F = np.load(os.path.join(WORK, 'hull/front_mask.npy')); S = np.load(os.path.join(WORK, 'hull/side_mask.npy'))   # masks.py で作る（上が上の向き）
# 機体の大きさ
vs = np.array([v.co[:] for o in obs for v in o.data.vertices])
lo, hi = vs.min(0), vs.max(0)
def fit(m, axis):
    ys, xs = np.nonzero(m); top, bot = ys.min(), ys.max(); s = (hi[2] - lo[2]) / (bot - top)
    cx = (xs.min() + xs.max()) / 2; mc = (lo[axis] + hi[axis]) / 2
    return dict(s=s, bot=bot, cx=cx, mc=mc)
FF = fit(F, 0); SS = fit(S, 1)
flipS = NAME == 'vesper'   # 右側面の絵は前後が逆向き
def to_px(fp, val, z, m, sign=1):
    x = (sign * (val - fp['mc'])) / fp['s'] + fp['cx']; y = fp['bot'] - (z - lo[2]) / fp['s']
    xi = np.clip(np.round(x).astype(int), 0, m.shape[1] - 1); yi = np.clip(np.round(y).astype(int), 0, m.shape[0] - 1)
    inb = (x >= 0) & (x < m.shape[1]) & (y >= 0) & (y < m.shape[0])
    return m[yi, xi] & inb
pad = R3 + 2 * VX
g0 = lo - pad; n = np.ceil((hi - lo + 2 * pad) / VX).astype(int) + 1
xs = g0[0] + np.arange(n[0]) * VX; ys = g0[1] + np.arange(n[1]) * VX; zs = g0[2] + np.arange(n[2]) * VX
Z2, X2 = np.meshgrid(zs, xs, indexing='ij'); fxz = to_px(FF, X2, Z2, F)            # [z, x]
Z3, Y3 = np.meshgrid(zs, ys, indexing='ij'); syz = to_px(SS, Y3, Z3, S, -1 if flipS else 1)  # [z, y]
cand = fxz[:, :, None] & syz[:, None, :]     # [z, x, y]
print('grid', n, 'candidates', int(cand.sum()), flush=True)
# 部品の BVH
verts = []; polys = []; owner = []
for k, o in enumerate(obs):
    b = len(verts); verts += [v.co.copy() for v in o.data.vertices]; polys += [[i + b for i in p.vertices] for p in o.data.polygons]; owner += [k] * len(o.data.polygons)
bvh = BVHTree.FromPolygons(verts, polys); owner = np.array(owner)
label = -np.ones(cand.shape, np.int16); sd = np.zeros(cand.shape, np.float16)
t0 = time.time(); idx = np.argwhere(cand)
for zi, xi, yi in idx:
    p = V((xs[xi], ys[yi], zs[zi]))
    hit = bvh.find_nearest(p, R3 + VX)
    if hit[0] is None: continue
    loc, nrm, fi, d = hit
    inside = (p - loc).dot(nrm) < 0
    label[zi, xi, yi] = owner[fi]; sd[zi, xi, yi] = -d if inside else d
print('queried', len(idx), 'in', round(time.time() - t0, 1), 's', flush=True)
os.makedirs(os.path.join(WORK, 'hull'), exist_ok=True)
np.savez_compressed(os.path.join(WORK, 'hull/vox.npz'), label=label, sd=sd, g0=g0, vx=VX, names=np.array([o.name for o in obs]), cand=cand, F=F, S=S)
json.dump(dict(FF={k: float(v) for k, v in FF.items()}, SS={k: float(v) for k, v in SS.items()}, lo=lo.tolist(), hi=hi.tolist()), open(os.path.join(WORK, 'hull/fit.json'), 'w'))
