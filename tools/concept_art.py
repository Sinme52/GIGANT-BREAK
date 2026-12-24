"""図鑑に出すコンセプト画と三面図を、元の絵（1枚 2〜5MB）から軽い webp にして art/ に書き出す。

使い方: python3 tools/concept_art.py [元の絵のフォルダ]
"""
import sys
from pathlib import Path
from PIL import Image

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else '/mnt/project-files/concept-art/')
OUT = Path(__file__).resolve().parent.parent / 'art'
MAX_W = {'concept': 1536, 'sheet': 2400}   # 三面図は拡大して細部を見るので大きめに残す

OUT.mkdir(exist_ok=True)
jobs = [('player', 'sheet', SRC / 'player/player-turnaround-draft.png')]
for name in ('borg', 'vesper', 'maestro', 'dredge', 'raptor'):
    jobs.append((name, 'concept', SRC / f'bosses/{name}-draft.png'))
    jobs.append((name, 'sheet', SRC / f'bosses/{name}-turnaround-draft.png'))
for name, kind, path in jobs:
    im = Image.open(path).convert('RGB')
    im.thumbnail((MAX_W[kind], MAX_W[kind]), Image.LANCZOS)
    out = OUT / f'{name}-{kind}.webp'
    im.save(out, quality=80, method=6)
    print(out.name, im.size, f'{out.stat().st_size // 1024}KB')
