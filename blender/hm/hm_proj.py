"""描き込んだ絵を立体へ写す（07号機 手作り版の proj.py をもとに）。
python3 hm_proj.py <作業フォルダ> <1|2> 向き...
1回目（正面・背面・横・上）: maps/base.npy の上に写して tex/full.png と maps/conf.npy を作る。
2回目（斜め）: 1回目で届かなかった所だけ tex/full.png の上に写して tex/full2.png を作る。"""
import os; os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
import sys, json, numpy as np, cv2
WORK = sys.argv[1]; R2 = sys.argv[2] == '2'; VIEWSN = sys.argv[3:]
os.chdir(WORK); os.makedirs('tex', exist_ok=True)
P0 = np.load('maps/pos.npy', mmap_mode='r'); S = P0.shape[0]
glow = np.load('maps/glow.npy')
ok = (np.asarray(P0[..., 3]) > 0) & ~glow
if os.path.exists('maps/id.npy'): ok[:int(S * .012) + 2] = False   # 色見本の帯（hm_uv.py）は多くの面が共用するので、絵を写さず下塗りの色のまま残す
v = np.flatnonzero(ok)
P = np.asarray(P0).reshape(-1, 4)[v, :3].copy()
N = np.load('maps/nrm.npy').reshape(-1, 3)[v].astype(np.float32); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
if R2:
    full = cv2.imread('tex/full.png')[::-1]
else:
    full = np.load('maps/base.npy')[::-1][..., ::-1]   # 下から上の並び、BGR
base = full.reshape(-1, 3)[v].astype(np.float32) / 255
acc = np.zeros_like(base); W = np.zeros(len(v), np.float32)
def align(n, fl, pt, fg):
    """絵が全体に縮んだりずれたりして描かれることがあるので、輪郭（背景との差）で大きさと位置をそろえる。"""
    h, w = fg.shape; bg = np.median(np.concatenate([pt[:8].reshape(-1, 3), pt[:, :8].reshape(-1, 3), pt[:, -8:].reshape(-1, 3)]), 0)
    m = (np.abs(pt.astype(np.float32) - bg).sum(2) > 45).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    A = cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 3); B = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3)
    ys, xs = np.nonzero(fg); yp, xp = np.nonzero(m); q = lambda v: np.percentile(v, (.5, 99.5))
    (x0, x1), (y0, y1), (u0, u1), (v0, v1) = q(xs), q(ys), q(xp), q(yp)
    sx, sy = (u1 - u0) / (x1 - x0), (v1 - v0) / (y1 - y0); best = np.array([[1, 0, 0], [0, 1, 0]], np.float32); score = lambda T: float(np.abs(cv2.warpAffine(B, T, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) - A).mean())
    e0 = e = score(best)
    for T in (np.array([[1, 0, 0], [0, 1, 0]], np.float32), np.array([[sx, 0, u0 - sx * x0], [0, sy, v0 - sy * y0]], np.float32)):
        try: _, T = cv2.findTransformECC(A, B, T, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-6), None, 5)
        except cv2.error: pass
        if abs(T[0, 0] - 1) < .25 and abs(T[1, 1] - 1) < .25 and score(T) < e: best, e = T, score(T)
    print(n, '輪郭のずれ', round(e0, 4), '->', round(e, 4), best.round(3).tolist(), flush=True)
    return cv2.warpAffine(pt, best, (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
def prep(n):
    f = f'v/{n}-paint.png'
    fl = cv2.imread(f'v/{n}_flat.png'); al = cv2.imread(f'v/{n}_alb.png'); h, w = fl.shape[:2]
    pt = cv2.resize(cv2.imread(f), (w, h), interpolation=cv2.INTER_AREA)
    pt = align(n, fl, pt, np.load(f'v/{n}_pos.npy')[..., 3] > .5)
    # 絵のわずかなずれを戻す
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); d.setFinestScale(2)
    g = lambda i: cv2.GaussianBlur(cv2.createCLAHE(2, (8, 8)).apply(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY)), (0, 0), 1.5)
    F = d.calc(g(fl), g(pt), None); fg = np.load(f'v/{n}_pos.npy')[..., 3] > .5
    gw = fg * (np.linalg.norm(F, axis=2) < 12).astype(np.float32)
    F = cv2.GaussianBlur(F * gw[..., None], (0, 0), 12) / np.maximum(cv2.GaussianBlur(gw, (0, 0), 12), .05)[..., None]
    mag = np.linalg.norm(F, axis=2); print(n, 'ずれ px 中央', round(float(np.median(mag[fg])), 2), '95%', round(float(np.percentile(mag[fg], 95)), 2), flush=True)
    F *= np.minimum(1, 8 / np.maximum(mag, 1e-3))[..., None]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    pt = cv2.remap(pt, xx + F[..., 0], yy + F[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    a, b, c3 = [x.astype(np.float32) / 255 for x in (pt, fl, al)]
    k = lambda x: cv2.GaussianBlur(x * fg, (0, 0), 3) / np.maximum(cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 3), .05)
    # 撮ったときの陰を外して、色だけにする
    sh = np.clip(k(b.mean(2)) / np.maximum(k(c3.mean(2)), .02), .35, 1.8); e = a / sh[..., None]
    # 全体の明るさ・色を下塗りにそろえる（広い範囲で）
    B = lambda x: np.dstack([cv2.GaussianBlur(x[..., i] * fg, (0, 0), 60) / np.maximum(cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 60), .02) for i in range(3)])
    e = np.clip(e * np.clip(B(c3) / np.maximum(B(e), .02), .6, 1.6) ** .7, 0, 1).astype(np.float32)
    cv2.imwrite(f'v/{n}_est.jpg', (e * 255).astype(np.uint8)); return e
for n in VIEWSN:
    J = json.load(open(f'v/{n}.json')); e = prep(n); h, w = e.shape[:2]
    o, r, u, d = [np.array(J[x], np.float32) for x in 'orud']; s = J['k']
    pe = np.load(f'v/{n}_pos.npy'); fg = pe[..., 3] > .5; dep = (pe[..., :3] - o) @ d; dep[~fg] = -1e3
    tol = 0.02 * 575 / s * 0 + 3.0 / s   # 3画素ぶんの奥行き
    big = cv2.dilate(dep.astype(np.float32), np.ones((3, 3))); sm = cv2.erode(dep.astype(np.float32), np.ones((5, 5)))
    edge = ((big - sm) > 10 * tol).astype(np.uint8); fe = np.clip(cv2.distanceTransform(1 - edge, cv2.DIST_L2, 3) / 4, 0, 1).astype(np.float32)
    f_ = N @ d; kk = np.flatnonzero(f_ > .18); R = P[kk] - o
    px = (R @ r) * s + w / 2; py = h / 2 - (R @ u) * s; dp = R @ d
    mx = px.astype(np.float32) - .5; my = py.astype(np.float32) - .5
    def rm(im, it):
        L = 32000; m = len(kk); pad = (-m) % L
        X = np.pad(mx, (0, pad), constant_values=-9).reshape(-1, L); Y = np.pad(my, (0, pad), constant_values=-9).reshape(-1, L)
        t = cv2.remap(im, X, Y, it, borderMode=cv2.BORDER_CONSTANT, borderValue=-1e3); return t.reshape((-1,) + t.shape[2:])[:m]
    vis = np.clip(1 - (rm(big, cv2.INTER_NEAREST) - dp - tol) / tol, 0, 1) * rm(fe, cv2.INTER_LINEAR)
    wt = (np.clip((f_[kk] - .18) / .5, 0, 1) ** 3) * vis
    acc[kk] += rm(e, cv2.INTER_CUBIC) * wt[:, None]; W[kk] += wt
est = acc / np.maximum(W, 1e-5)[:, None]; c = np.clip(W / .05, 0, 1)[:, None]; c = c * c * (3 - 2 * c)
if R2: c0 = np.load('maps/conf.npy').astype(np.float32)[:, None]; c = c * (1 - c0)
out = base * (1 - c) + est * c; print('描き込みが届いた割合', round(float((c > .5).mean()), 3))
o_ = full.reshape(-1, 3).copy(); o_[v] = (np.clip(out, 0, 1) * 255).astype(np.uint8)
cv2.imwrite('tex/full2.png' if R2 else 'tex/full.png', o_.reshape(S, S, 3)[::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
if not R2: np.save('maps/conf.npy', c[:, 0].astype(np.float16))
