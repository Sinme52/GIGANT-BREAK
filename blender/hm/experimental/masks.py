"""三面図の輪郭（背景以外）を npy にする。 python3 masks.py <作業> <name>"""
import sys, os, numpy as np
from PIL import Image
from scipy import ndimage as nd
WORK, NAME = sys.argv[1:3]
CA = '/mnt/project-files/concept-art'
D = f'{CA}/player/player' if NAME == 'player' else f'{CA}/bosses/{NAME}'
SIDE = 'side-right' if NAME == 'vesper' else 'side-left'
os.makedirs(f'{WORK}/hull', exist_ok=True)
for k, p in (('front', f'{D}-front-draft.png'), ('side', f'{D}-{SIDE}-draft.png'), ('back', f'{D}-back-draft.png')):
    a = np.asarray(Image.open(p).convert('RGB')).astype(np.int16)
    bg = np.median(np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)]), 0)
    m = np.abs(a - bg).sum(2) > 30
    m = nd.binary_opening(m, iterations=2); m = nd.binary_closing(m, iterations=2); m = nd.binary_fill_holes(m)
    lab, nl = nd.label(m); sz = nd.sum(m, lab, range(1, nl + 1)); keep = np.isin(lab, 1 + np.flatnonzero(sz > 200)); m = keep
    np.save(f'{WORK}/hull/{k}_mask.npy', m); Image.fromarray((m * 255).astype(np.uint8)).save(f'{WORK}/hull/{k}_mask.png')
    print(k, m.shape, m.mean())
