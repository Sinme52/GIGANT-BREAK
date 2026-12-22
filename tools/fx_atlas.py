"""弾・爆発の絵（画像生成で作った下絵）を、ゲームが読む fx/*.webp に詰め直す。

使い方: python3 tools/fx_atlas.py <下絵のフォルダ> fx
下絵: fire / plasma / sprites / smoke / beam / wall / crescent の .png（同名の .json にプロンプト）

- fire.webp   2048x2048  爆発のコマ 4x4（色つき、透過）
- atlas.webp  2048x2048  左上: 光の爆発 4x4、右上: 弾や閃光 4x4、左下: 煙・岩・焦げ跡 2x2、右下の上半分: 三日月
- beam.webp / wall.webp  1024x256  横につながるビームと衝撃波の壁
白黒の絵は明るさをアルファに入れ、色はゲーム側で付ける。
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def edge_fade(im, n, margin=0.035):
    """マスの縁を薄くして、隣のマスがにじまないようにする"""
    cell = im.width // n
    x = np.minimum(np.arange(cell), np.arange(cell)[::-1]) / (cell * margin)
    f = np.clip(x, 0, 1)
    m = (np.tile(np.outer(f, f), (n, n)) * 255).astype(np.uint8)
    a = np.asarray(im.getchannel('A')).astype(np.uint16) * m // 255
    im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im


def light(name, size, black=10):
    """白黒の光の絵 → 白 + アルファ（明るさ）。暗い背景のむらは black で切る"""
    im = Image.open(src / f'{name}.png').convert('RGBA')
    flat = Image.new('RGBA', im.size, (0, 0, 0, 255))
    flat.alpha_composite(im)
    lum = flat.convert('L').resize(size, Image.LANCZOS)
    lum = lum.point([max(0, round((v - black) * 255 / (255 - black))) for v in range(256)])
    o = Image.new('RGBA', size, (255, 255, 255, 255))
    o.putalpha(lum)
    return o


def solid(name, size):
    """色つきの透過絵。透明な所の色を周りの色で埋めて、縁が黒ずまないようにする"""
    im = Image.open(src / f'{name}.png').convert('RGBA').resize(size, Image.LANCZOS)
    a = im.getchannel('A').point([0 if v < 6 else v for v in range(256)])
    base = Image.new('RGBA', size, (0, 0, 0, 0))
    im.putalpha(a)
    for r in (32, 12, 4):  # 広いぼかしから順に重ねる
        pre = im.convert('RGBa').filter(ImageFilter.GaussianBlur(r)).convert('RGBA')
        pre.putalpha(pre.getchannel('A').point([255 if v > 2 else 0 for v in range(256)]))
        base.alpha_composite(pre)
    base.alpha_composite(im)
    base.putalpha(a)
    return base


def tile_x(im, blend=0.14):
    """左右の端を重ねて、横につながる絵にする"""
    w, h = im.size
    b = int(w * blend)
    a = np.asarray(im).astype(np.float32)
    k = np.linspace(0, 1, b, dtype=np.float32)[None, :, None]
    body = a[:, :w - b].copy()
    body[:, :b] = a[:, :b] * k + a[:, w - b:] * (1 - k)
    return Image.fromarray(body.astype(np.uint8))


def save(im, name, q=82):
    p = out / name
    im.save(p, 'WEBP', quality=q, alpha_quality=q, method=6, exact=True)
    print(p, im.size, p.stat().st_size // 1024, 'KB')


save(edge_fade(solid('fire', (2048, 2048)), 4), 'fire.webp')

atlas = Image.new('RGBA', (2048, 2048), (255, 255, 255, 0))
atlas.paste(edge_fade(light('plasma', (1024, 1024)), 4), (0, 0))
atlas.paste(edge_fade(light('sprites', (1024, 1024)), 4), (1024, 0))
smoke = edge_fade(solid('smoke', (1024, 1024)), 2)
# 煙は色を掛けて使うので、明るい灰色にそろえる（岩と焦げ跡の下半分はそのまま）
top = smoke.crop((0, 0, 1024, 512))
rgb = top.convert('RGB').point([min(255, round(v * 1.45)) for v in range(256)] * 3)
rgb.putalpha(top.getchannel('A'))
smoke.paste(rgb, (0, 0))
atlas.paste(smoke, (0, 1024))
cr = light('crescent', (1024, 683)).crop((0, 60, 1024, 572))
atlas.paste(cr, (1024, 1024))
save(atlas, 'atlas.webp')

for name in ('beam', 'wall'):
    im = tile_x(light(name, (1192, 400)))
    save(im.resize((1024, 256), Image.LANCZOS), f'{name}.webp')
