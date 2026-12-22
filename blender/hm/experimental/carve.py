"""ボクセルから部品ごとの形を作る。 python3 carve.py <作業> [角の丸さ=2.6]
各部品の領域を、高さごとの断面で「正面の幅 × 横の奥行き」の四角に内接する丸めた四角（超楕円）に削り、
なめらかにしてから等値面を取り、hull/<部品>.npz（頂点・面）に書く。"""
import sys, os, numpy as np
from scipy import ndimage as nd
from skimage import measure
WORK = sys.argv[1]; NE = float(sys.argv[2]) if len(sys.argv) > 2 else 2.6
d = np.load(f'{WORK}/hull/vox.npz'); L = d['label']; g0 = d['g0']; vx = float(d['vx']); names = list(d['names'])
nz, nx, ny = L.shape
out = {}
for k, nm in enumerate(names):
    M = L == k
    if M.sum() < 20: continue
    C = np.zeros_like(M)
    for z in np.flatnonzero(M.any((1, 2))):
        sl = M[z]; lab, n = nd.label(sl)
        for i, ob in enumerate(nd.find_objects(lab)):
            comp = lab[ob] == i + 1; (x0, x1), (y0, y1) = (ob[0].start, ob[0].stop), (ob[1].start, ob[1].stop)
            cx, cy = (x0 + x1 - 1) / 2, (y0 + y1 - 1) / 2; rx, ry = max((x1 - x0) / 2, .5), max((y1 - y0) / 2, .5)
            xx, yy = np.mgrid[x0:x1, y0:y1]
            e = (np.abs(xx - cx) / rx) ** NE + (np.abs(yy - cy) / ry) ** NE <= 1.0
            C[z][ob] |= comp & e
    # 縦にもつなげて、なめらかに
    C = nd.binary_closing(C, iterations=1)
    lab3, n3 = nd.label(C)
    if n3 > 1:
        sz = nd.sum(C, lab3, range(1, n3 + 1)); C = np.isin(lab3, 1 + np.flatnonzero(sz >= max(30, sz.max() * 0.02)))
    f = nd.gaussian_filter(C.astype(np.float32), 0.9)
    if f.max() < 0.5: continue
    v, faces, _, _ = measure.marching_cubes(np.pad(f, 1), 0.5)
    v = (v - 1) * vx
    xyz = np.stack([g0[0] + v[:, 1], g0[1] + v[:, 2], g0[2] + v[:, 0]], 1)   # 格子は [z, x, y]
    out[nm] = (xyz.astype(np.float32), faces[:, ::-1].astype(np.int32))
    print(nm, len(faces), flush=True)
np.savez_compressed(f'{WORK}/hull/meshes.npz', **{f'v_{k}': v for k, (v, f) in out.items()}, **{f'f_{k}': f for k, (v, f) in out.items()})
