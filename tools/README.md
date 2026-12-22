# GIGANT BREAK の作業用ツール

機体モデル（`blender/*.py`）を作り直すときに使うスクリプト。コマンドはリポジトリの一番上で実行する。
Blender 4.5 LTS を `/home/user/blender` に置いた前提。

```bash
# Blender を入れる（約30秒）
mkdir -p /home/user/blender && curl -sL https://download.blender.org/release/Blender4.5/blender-4.5.18-linux-x64.tar.xz | tar xJ -C /home/user/blender --strip-components=1
```

## 形を組んで三面図と見比べる（数十秒）
```bash
/home/user/blender/blender -b -P blender/build.py -- borg --nobake          # models/borg.glb（塗りなし）
tools/cmp.sh borg /mnt/project-files/concept-art/bosses/borg side-left /tmp/borg-cmp.jpg
VIEWS_SIDE=right tools/cmp.sh vesper /mnt/project-files/concept-art/bosses/vesper side-right /tmp/ves-cmp.jpg
/home/user/blender/blender -b -P tools/hero.py -- borg /tmp/hero 35 1000 1.9   # 斜め上からの1枚
```
`turn.py -- <model> <outdir> front,side,right,back,fl,bl <高さ>` で正射影の各方向を撮れる（side は機体の左側面）。

マエストロは三面図と同じ画素の枠で撮れる（そのまま重ねて見比べられる。約30秒）:
```bash
/home/user/blender/blender -b -P tools/refview.py -- /tmp/r side,front,back,q1,q2        # その場で組む（塗りなし）
/home/user/blender/blender -b -P tools/refview.py -- /tmp/r side,front,back glb          # models/maestro.glb を読む
```

## 塗りまで通す（約25分、焼き込みが半分）
1画素の長さ PXU（各 `blender/<name>.py` の KPX）と、三面図で地面の行 GROUND を渡す。
```bash
PXU=0.0196 GROUND=1040 tools/model_all.sh borg /home/user/hm/borg     # ボルグ
PXU=0.0138 GROUND=1380 tools/model_all.sh vesper /home/user/hm/vesper  # ヴェスパー
PXU=0.0205 GROUND=1100 tools/model_all.sh maestro /home/user/hm/maestro # マエストロ
AO_LOCAL=1 PXU=0.0059 GROUND=1095 tools/model_all.sh player /home/user/hm/player  # 自機（AO_LOCAL=1: 陰を部品ごとに焼き、腕の影が腰に残らないようにする）
```
形を変えずに色や画風（`blender/hm/hm_tex.py` の STYLE、`blender/hm/style_<name>.txt`）だけ直すときは
`tools/repaint.sh <name> <同じ作業フォルダ>`（約8分）。描き込みは gpt-image スキルを使う。手順の中身は `blender/hm/README.md`。

## ゲームで確かめる
```bash
python3 -m http.server 8765 &
node tools/test/bot.js borg 60          # 自動操縦（phone を足すとスマホの画面）。最後に ERRORS: が空ならよい
node tools/test/flow.js                 # タイトル・選択・一時停止
node tools/test/look_maestro.js /tmp/g  # マエストロの横・前・指揮・ダウンの姿を撮る
```
遊べるページ（Artifact）用には `python3 tools/glb2json.py models/borg.glb <出力>.json` で埋め込み glTF にする。

## 関節を変えたら
部品の原点は `src/bosses/<name>.js` の関節（group）に合わせてある。`blender/<name>.py` の定数と layout() と、JS の両方を直す。

`tools/test/art.js <boss>` は遊べるページと同じ形（モデルを .json で読む）の写しを 8766 番で出しているときの読み込み確認。
写しは `index.html` の `<html data-model-ext=".json">` と、`glb2json.py` で変換した `models/*.json` を置いたフォルダ。スクショは /tmp/gbtest/。

## 軽くしてから入れる（必須）
`models/*.glb` は形のデータを meshopt で圧縮して置く（約半分になる。src/models.js が MeshoptDecoder で読む）。
塗りまで通した直後の glb を `cd /tmp/gt && node pack.mjs <repo>/models/<name>.glb <同じ場所>` で圧縮してからコミットする（準備は pack.mjs の先頭）。
圧縮した glb は Blender で読めないことがあるので、turn.py や cmp.sh で見比べるのは圧縮する前に。

## 三面図と重ねて見る（どの機体でも。いまは自機の枠だけ）
`blender -b -P tools/refview2.py -- player /tmp/v front,side,back build`（build はその場で組む。圧縮前の .glb も渡せる）
`python3 tools/overlay.py /mnt/project-files/concept-art/player/player /tmp/v /tmp/v.jpg` 赤=三面図だけ、青=モデルだけ、輪郭の重なり（IoU）も出す。
自機の関節を変えたら、blender/player.py の js_consts() が出す値を src/player.js に写す。

## 弾・爆発の絵を作り直す
下絵（画像生成、プロンプトは同名の .json）を差し替えてから詰め直す。白黒の絵は明るさだけを使い、色はゲーム側で付ける。
```bash
python3 tools/fx_atlas.py <下絵のフォルダ> fx
python3 -m http.server 8765 &
node tools/test/fx.js borg mortar:66-74-82,cannon:46      # /tmp/gbfx に攻撃ごとのコマを撮る
```

## 図鑑のコンセプト画を入れ替える
`python3 tools/concept_art.py <元の絵のフォルダ>`（軽い webp にして art/ に書き出す。機体を足すときは中の一覧と src/gallery.js の NO_CONCEPT・RIGHT_SIDE も見る）
