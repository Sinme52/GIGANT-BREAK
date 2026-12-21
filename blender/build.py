"""モデルを作って書き出す。

  blender -b -P blender/build.py -- player borg vesper maestro [--preview DIR] [--nobake]

games/gigant-break/models/<名前>.glb と <名前>_ao.png（環境遮蔽の焼き込み）を書き出す。
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

OUT = os.path.join(HERE, '..', 'models')
BAKE = os.path.join(HERE, 'baked')  # 色の焼き込み（glb に埋め込まれる中間ファイル）
AO_SIZE = {'player': 1024, 'drone': 512}

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
preview_dir = None
if '--preview' in args:
    i = args.index('--preview')
    preview_dir = args[i + 1]
    del args[i:i + 2]
nobake = '--nobake' in args
names = [a for a in args if not a.startswith('--')]

os.makedirs(OUT, exist_ok=True)
os.makedirs(BAKE, exist_ok=True)
for name in names:
    lib.reset()
    lib._mats.clear()
    mod = importlib.import_module(name)
    mod.build()
    if not nobake:
        lib.bake_surface(os.path.join(BAKE, f'{name}_color.jpg'), os.path.join(OUT, f'{name}_ao.png'), size=AO_SIZE.get(name, 2048),
                         ao_dist=getattr(mod, 'AO_DIST', 3.0), wear=getattr(mod, 'WEAR', 0.8),
                         edge_r=getattr(mod, 'EDGE_R', 0.05), noise_scale=getattr(mod, 'NOISE', 6.0))
    lib.export(os.path.join(OUT, f'{name}.glb'))
    if preview_dir:
        lib.preview(os.path.join(preview_dir, f'{name}.jpg'), mod.layout(), **mod.PREVIEW)
    print('BUILT', name)
