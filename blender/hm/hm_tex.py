"""下塗りを計算で塗る（07号機 手作り版の tex.py と同じ考え方）。
位置・向き・材質・遮蔽・角の地図から、色むら・雨だれ・奥の汚れ・足元の砂・角の剥げ・塗装の欠け・錆を塗る。
python3 hm_tex.py <作業フォルダ> <name> → maps/base.png（hm_views の下塗りと、描き込みの届かない所の色になる）"""
import sys, os, json
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import map_coordinates, distance_transform_edt

WORK, NAME = sys.argv[1], sys.argv[2]
MP = os.path.join(WORK, 'maps')
PXU = float(os.environ.get('PXU', '0.02312'))       # 三面図の 1 画素の大きさ（ゲームの単位）
GROUND = float(os.environ.get('GROUND', '1066'))    # 三面図で地面の縦の位置
STYLE = {
    'dredge': dict(
        pal={'yellow': (.80, .60, .13), 'yellow2': (.70, .52, .11), 'dark': (.235, .225, .205), 'steel': (.44, .42, .38),
             'grey': (.33, .33, .32), 'rust': (.40, .25, .14), 'rubber': (.16, .14, .125), 'black': (.05, .047, .043),
             'chrome': (.64, .62, .58), 'tread': (.29, .26, .23), 'drill': (.50, .47, .42), 'lamp': (.4, 1, .95), 'core': (.4, 1, .9)},
        paint=('yellow', 'yellow2'), metal=('dark', 'steel', 'grey', 'chrome', 'tread', 'drill', 'rust', 'rubber'),
        chip=.74, rust=.52),
    'player': dict(
        pal={'yellow': (.745, .725, .695), 'yellow2': (.56, .545, .525), 'dark': (.17, .17, .18), 'steel': (.36, .37, .38),
             'grey': (.46, .46, .47), 'rust': (.38, .30, .24), 'rubber': (.13, .13, .14), 'black': (.05, .05, .055),
             'chrome': (.6, .6, .62), 'tread': (.25, .25, .26), 'drill': (.42, .42, .43), 'lamp': (.25, .5, 1), 'glow': (.3, .9, 1)},
        paint=('yellow', 'yellow2'), metal=('dark', 'steel', 'grey', 'chrome', 'tread', 'drill', 'rubber'),
        chip=.87, rust=.90, dust=.06, warm=.15, chiprust=.06),
    'borg': dict(
        pal={'yellow': (.47, .22, .17), 'yellow2': (.46, .45, .425), 'dark': (.19, .18, .17), 'steel': (.40, .39, .37),
             'grey': (.33, .32, .31), 'rust': (.40, .24, .14), 'rubber': (.13, .12, .11), 'black': (.05, .045, .04),
             'chrome': (.58, .56, .52), 'tread': (.78, .60, .14), 'drill': (.45, .44, .41), 'lamp': (1, .7, .3), 'glow': (1, .6, .2)},
        paint=('yellow', 'yellow2', 'tread'), metal=('dark', 'steel', 'grey', 'chrome', 'drill', 'rust', 'rubber'),
        chip=.77, rust=.60),
    'vesper': dict(
        pal={'yellow': (.78, .76, .72), 'yellow2': (.27, .21, .34), 'dark': (.12, .115, .13), 'steel': (.34, .34, .36),
             'grey': (.25, .19, .32), 'rust': (.19, .14, .23), 'rubber': (.09, .085, .1), 'black': (.04, .035, .045),
             'chrome': (.58, .58, .62), 'tread': (.16, .15, .18), 'drill': (.4, .4, .43), 'lamp': (.3, .55, 1), 'glow': (.35, .9, 1)},
        paint=('yellow', 'yellow2', 'grey', 'rust'), metal=('dark', 'steel', 'chrome', 'tread', 'drill', 'rubber'),
        chip=.80, rust=.95, dust=.12, warm=.45, chiprust=.12),
    'maestro': dict(
        pal={'yellow': (.76, .565, .31), 'yellow2': (.215, .198, .185), 'dark': (.14, .127, .12), 'steel': (.40, .37, .33),
             'grey': (.255, .235, .22), 'rust': (.3, .1, .24), 'rubber': (.08, .07, .07), 'black': (.035, .03, .03),
             'chrome': (.82, .63, .36), 'tread': (.76, .565, .31), 'drill': (.45, .39, .3), 'lamp': (1, .55, .9), 'glow': (1, .35, .85)},
        paint=('yellow2', 'grey'), metal=('yellow', 'chrome', 'dark', 'steel', 'tread', 'drill', 'rubber', 'rust'),
        chip=.8, rust=.75, mottle=dict(mix='tread', gold=('yellow',), black=('yellow2', 'grey'))),
    'raptor': dict(
        pal={'yellow': (.60, .595, .585), 'yellow2': (.125, .19, .345), 'dark': (.135, .132, .135), 'steel': (.36, .355, .35),
             'grey': (.30, .295, .295), 'rust': (.10, .145, .25), 'rubber': (.09, .088, .092), 'black': (.04, .038, .042),
             'chrome': (.66, .655, .65), 'tread': (.19, .185, .185), 'drill': (.45, .44, .43), 'lamp': (1, .5, .38), 'glow': (1, .1, .05)},
        paint=('yellow2', 'rust', 'yellow', 'grey'), metal=('dark', 'steel', 'chrome', 'tread', 'drill', 'rubber'),
        chip=.80, rust=.92, dust=.10, warm=.25, chiprust=.12),
}[NAME]
names = [n.split('_', 1)[1] if '_' in n else n for n in json.load(open(os.path.join(MP, 'mats.json')))]

P0 = np.load(os.path.join(MP, 'pos.npy')); S = P0.shape[0]; ok = P0[..., 3] > 0
ID = np.rint(np.load(os.path.join(MP, 'id.npy')).astype(np.float32) * 64).astype(np.int16) - 1
i = distance_transform_edt(ID < 0, return_distances=False, return_indices=True); ID = ID[i[0], i[1]]; del i
v = np.flatnonzero(ok); P = P0.reshape(-1, 4)[v, :3].astype(np.float32); del P0
N = np.load(os.path.join(MP, 'nrm.npy')).reshape(-1, 3)[v].astype(np.float32); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
_a = np.load(os.path.join(MP, 'ao.npy')).astype(np.float32); _k = ok.astype(np.float32)
_m = cv2.medianBlur(np.where(ok, _a, .7).astype(np.float32), 5); _g = lambda x: cv2.GaussianBlur(x, (0, 0), 2.6)
_a = np.where(ok, _g(_m * _k) / np.maximum(_g(_k), .05), 0); ao = _a.reshape(-1)[v]; del _a, _m, _k
ed = np.load(os.path.join(MP, 'edge.npy')).reshape(-1)[v].astype(np.float32)
m = ID.reshape(-1)[v]
# 色見本の帯（UV の下 1.2%）は欠けや剥げを描かない
rows = np.repeat(np.arange(S), S)[v]            # 下から数えた行
swatch = rows < int(S * .012) + 2

X = P[:, 0] / PXU; Y = P[:, 1] / PXU; py = GROUND - P[:, 2] / PXU
rng = np.random.default_rng(7); grid = rng.random((64, 64, 64)).astype(np.float32)


def noise(px, sz=1, b=0):
    return map_coordinates(grid, [X / px + b * 7.3, Y / px + b * 3.1 + 9, py / (px * sz) + b * 5.7], order=1, mode='grid-wrap')


fbm = lambda px, b=0, sz=1: (noise(px, sz, b) * .5 + noise(px / 2.1, sz, b + 1) * .3 + noise(px / 4.3, sz, b + 2) * .2)
I = lambda *ns: np.isin(m, [k for k, n in enumerate(names) if n in ns])
PAL = STYLE['pal']
out = np.zeros((len(v), 3), np.float32)
for k, n in enumerate(names):
    out[m == k] = PAL.get(n, (.5, .5, .5))
if 'mottle' in STYLE:   # 金の上に黒い塗りがはがれ残る、まだら（マエストロ）。境目は細く暗い線にする
    mo = STYLE['mottle']; t = noise(46, 1, 50) * .55 + noise(19, 1, 51) * .28 + noise(7, 1, 52) * .17
    gold = np.array(PAL['yellow'], np.float32); blk = np.array(PAL['yellow2'], np.float32)
    for sel, th, a, b in ((I(mo['mix']), .45, gold, blk), (I(*mo['gold']), .315, gold, blk), (I(*mo['black']), .66, gold, blk)):
        k = sel & ~swatch
        out[k & (t > th)] = a; out[k & (t <= th)] = b
        out[k & (np.abs(t - th) < .007)] *= .35
        # 黒い板の角には下の金が出る
        e0 = k & (ed < .93) & (noise(10, 1, 53) > .42); out[e0] = gold * 1.1
painted = I(*STYLE['paint']); metal = I(*STYLE['metal']); glow = I('lamp', 'core', 'glow')
g = fbm(70); st = fbm(7, 3, 9); vert = np.clip(1 - np.abs(N[:, 2]) * 1.6, 0, 1)
# 色むら・雨だれ・日焼け
out *= (.84 + .30 * g)[:, None]
out *= (1 - .26 * np.clip((st - .52) / .2, 0, 1) * vert * painted)[:, None]
warm = np.clip((fbm(45, 5) - .50) / .18, 0, 1) * painted * STYLE.get('warm', 1); out *= 1 - warm[:, None] * np.array([.04, .12, .24], np.float32)
# 奥まった所の汚れ（油と煤）
gr = np.clip((.88 - ao) / .6, 0, 1) * (.6 + .6 * fbm(20, 8))
out *= (1 - np.clip(gr, 0, 1) * .75)[:, None] * np.array([1, .96, .90], np.float32) ** (gr[:, None])
# 足元と上を向いた面の砂
low = np.clip((py - 860) / 200, 0, 1) * (.4 + .8 * fbm(26, 4)); dust = np.array([.56, .44, .30], np.float32)
q = np.clip(low * .55 + (N[:, 2] > .6) * .16 * fbm(30, 6), 0, .65)[:, None] * STYLE.get('dust', 1) * ~glow[:, None]
out = out * (1 - q) + dust * (.6 + .4 * ao)[:, None] * q
# 角の剥げ（塗装は下の暗い鉄、金属は明るく擦れる）
e = np.clip((.985 - ed) / .10, 0, 1) * np.clip((ao - .45) / .3, 0, 1) * ~swatch; wear = e * np.clip((fbm(14, 9) - .38) / .12, 0, 1)
dk = np.array([.22, .19, .16], np.float32); br = np.array([.64, .61, .56], np.float32)
w = (wear * painted * .9)[:, None]; out = out * (1 - w) + dk * w
w = (e * np.clip((fbm(11, 2) - .36) / .2, 0, 1) * metal * .6)[:, None]; out = out * (1 - w) + br * w
# 面の欠け（ふちを明るく、中は暗い鉄と錆）
ch = noise(13, 1, 11) * .6 + noise(5.5, 1, 12) * .4
dens = STYLE['chip'] - .12 * np.clip((fbm(60, 13) - .45) / .2, 0, 1) - .06 * np.clip((py - 700) / 300, 0, 1)
hal = painted & (ch > dens - .035) & ~swatch; cc = painted & (ch > dens) & ~swatch
out[hal] *= 1.10
rc = np.clip((fbm(9, 21) - .45) / .2, 0, 1)[cc][:, None] * STYLE.get('chiprust', 1)
out[cc] = (dk * (.8 + .5 * g[cc])[:, None]) * (1 - rc) + np.array([.40, .21, .09], np.float32) * rc
# 錆（金属の奥と、塗装の下の方の筋）
rust = np.clip((fbm(18, 30) - STYLE['rust']) / .1, 0, 1) * np.clip(1.1 - ao, 0, 1) * (metal | (painted & (py > 600)))
rust *= ~swatch
out = out * (1 - .55 * rust[:, None]) + np.array([.42, .22, .10], np.float32) * .55 * rust[:, None]
rs = np.clip((fbm(5, 40, 6) - .58) / .1, 0, 1) * vert * painted * np.clip((ao - .5) / .3, 0, 1) * ~swatch
rs *= STYLE.get('chiprust', 1)
out = out * (1 - .45 * rs[:, None]) + np.array([.36, .19, .08], np.float32) * .45 * rs[:, None]
out[glow] = [PAL.get(names[k], (1, 1, 1)) for k in m[glow]] if glow.any() else out[glow]
o = np.zeros((S * S, 3), np.uint8); o[v] = np.clip(out, 0, 1) * 255
o = o.reshape(S, S, 3)
j = distance_transform_edt(~ok, return_distances=False, return_indices=True); o = o[j[0], j[1]]   # 余白を近い色で埋める
Image.fromarray(o[::-1]).save(os.path.join(MP, 'base.png'), compress_level=1)
np.save(os.path.join(MP, 'base.npy'), o[::-1])
print('base ok', S, 'valid', round(len(v) / S / S, 3))
