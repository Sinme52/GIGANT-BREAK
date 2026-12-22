"""三面図と refview2 の絵を重ねる。赤=三面図だけ（足りない）、青=モデルだけ（はみ出し）。輪郭の重なり（IoU）も出す。
python3 tools/overlay.py <三面図の前置き .../player/player> <refview2 の出力> <出力.jpg> [front:front,side:side-left,back:back]"""
import sys
import numpy as np
from PIL import Image, ImageDraw
ref, d, out = sys.argv[1:4]
pairs = [p.split(':') for p in (sys.argv[4] if len(sys.argv) > 4 else 'front:front,side:side-left,back:back').split(',')]
tiles = []
for v, f in pairs:
    D = np.asarray(Image.open(f'{ref}-{f}-draft.png').convert('RGB')).astype(int)
    bg = np.median(np.concatenate([D[:20].reshape(-1, 3), D[-20:].reshape(-1, 3)]), 0)
    dm = np.abs(D - bg).sum(2) > 40
    try:
        from scipy import ndimage
        dm = ndimage.binary_fill_holes(ndimage.binary_closing(dm, iterations=3))
    except ImportError:
        pass
    m = Image.open(f'{d}/{v}.png').convert('RGBA'); A = np.asarray(m)
    mm = A[..., 3] > 128
    iou = (dm & mm).sum() / max((dm | mm).sum(), 1)
    o = (D * .45 + 120).astype(np.uint8)
    o[dm & ~mm] = (230, 40, 40); o[mm & ~dm] = (40, 90, 240)
    side = Image.alpha_composite(Image.new('RGBA', m.size, (150, 150, 150, 255)), m).convert('RGB')
    t = Image.new('RGB', (D.shape[1] * 3, D.shape[0]), (150, 150, 150))
    t.paste(Image.fromarray(D.astype(np.uint8)), (0, 0)); t.paste(side, (D.shape[1], 0)); t.paste(Image.fromarray(o), (D.shape[1] * 2, 0))
    ImageDraw.Draw(t).text((D.shape[1] * 2 + 10, 10), f'{v} IoU {iou:.2f}', fill=(255, 255, 0))
    print(v, 'IoU %.3f' % iou); tiles.append(t)
H = sum(t.height for t in tiles); W = max(t.width for t in tiles)
im = Image.new('RGB', (W, H), (150, 150, 150)); y = 0
for t in tiles: im.paste(t, (0, y)); y += t.height
im.save(out, quality=85)
