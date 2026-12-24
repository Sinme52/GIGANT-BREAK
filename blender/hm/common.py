"""手描き仕上げ（Meshy なし）の共通の決めごと。手順は README.md。"""
# 塗らずに手組みのまま残す部品（光る核・光の剣など、ゲームが光り方を変えるもの、Meshy にも無いもの）
KEEP = {
    'player': set(),
    'borg': {'borg_core'},
    'vesper': {'ves_core', 'ves_blade'},
    'maestro': {'mae_core', 'mae_pod', 'drone'},
    'dredge': {'dr_core', 'dr_fan'},
    'raptor': {'rap_core'},
}
# 撮る向き: 名前 -> (方位, 仰角)。方位 0 が正面（-Y から見る）、90 が機体の左側（+X から見る）
VIEWS = {
    'front': (0, 0), 'back': (180, 0), 'left': (90, 0), 'right': (270, 0),
    'fl': (40, 18), 'fr': (320, 18), 'bl': (140, 18), 'br': (220, 18), 'top': (0, 80),
}
PX = 1536  # 撮る絵の長い辺（画素）
