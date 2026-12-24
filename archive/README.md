# これまでの機体モデル

作り直してきた自機とボスの過去の版です。ゲームはこのフォルダを読みません（いま使っているのは `models/`、`?models=meshy` で読むのは `models-meshy/`）。

- `?models=meshy` は、いまの関節の位置に Meshy 版の部品を付けるため、自機は頭や翼がずれて見えます。Meshy 版の正しい姿はコミット `e00bb15` で見られます。
- `glb` は部品が原点に重なった状態で入っています。組み上がった姿は、下の写真か「コミット」の版で見られます。
- 「コミット」は、その版がゲームに入っていた時点です（「―」はゲームに入れなかった途中版など）。`git checkout <コミット>` して `python3 -m http.server 8000` で開くと、その版で遊べます。
- `_ao.png` は、くぼみの陰を焼いた絵です。最初の2〜3版だけが使います。
- 「圧縮前」は `models/` と同じ形で、Blender で開けるもの。`models/` のほうは meshopt で圧縮してあり、Blender で読めないことがあります。
- 写真はどれもゲームの描画で同じ向きから撮ったものです。

## 自機

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/player-01.jpg" width="160"> | [01-blender.glb](player/01-blender.glb)（1.0MB） | 最初の Blender 版 | `57b8aa0` |
| <img src="snapshots/player-02.jpg" width="160"> | [02-turnaround.glb](player/02-turnaround.glb)（1.0MB） | 三面図に合わせて作り直し | `7f6428b` |
| <img src="snapshots/player-03.jpg" width="160"> | [03-turnaround-side.glb](player/03-turnaround-side.glb)（1.0MB） | 横からの姿を三面図に寄せた版 | `511d9d7` |
| <img src="snapshots/player-04.jpg" width="160"> | [04-meshy-a.glb](player/04-meshy-a.glb)（3.0MB） | Meshy 版 1回目 | `91bb93e` |
| <img src="snapshots/player-05.jpg" width="160"> | [05-meshy-b.glb](player/05-meshy-b.glb)（3.4MB） | Meshy 版 2回目（左右で別の形にして、欠けた手を直した） | `42a5afa` |
| <img src="snapshots/player-06.jpg" width="160"> | [06-meshy-c.glb](player/06-meshy-c.glb)（3.3MB） | Meshy 版 3回目（部品の境目をならし、明るくした） | `e00bb15` |
| <img src="snapshots/player-07.jpg" width="160"> | [07-handpaint-trial.glb](player/07-handpaint-trial.glb)（1.5MB） | 03 の形に手描き風の塗りを試した版（ゲームには採用せず） | ― |
| <img src="snapshots/player-07b.jpg" width="160"> | [07b-handmade-wip1.glb](player/07b-handmade-wip1.glb)（5.2MB） | 手作り版の途中 1 | ― |
| <img src="snapshots/player-07c.jpg" width="160"> | [07c-handmade-wip2.glb](player/07c-handmade-wip2.glb)（5.2MB） | 手作り版の途中 2（08 の一つ前） | ― |
| <img src="snapshots/player-08.jpg" width="160"> | [08-handmade.glb](player/08-handmade.glb)（6.2MB） | 手作り版 | `98e3aad` |
| <img src="snapshots/player-09.jpg" width="160"> | [09-handmade-side.glb](player/09-handmade-side.glb)（3.5MB） | 手作り版の横の形を直した版 | `b4a2e1a` |
| <img src="snapshots/player-09b.jpg" width="160"> | [09b-handmade-side-uncompressed.glb](player/09b-handmade-side-uncompressed.glb)（5.4MB） | 09 と同じ形の圧縮前（Blender で開ける） | ― |
| <img src="snapshots/player-10.jpg" width="160"> | [10-rebuild.glb](player/10-rebuild.glb)（3.9MB） | 三面図の画素から全身を組み直した版 | `24a5d65` |

## ボルグ

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/borg-01.jpg" width="160"> | [01-blender.glb](borg/01-blender.glb)（1.7MB） | 最初の Blender 版 | `57b8aa0` |
| <img src="snapshots/borg-02.jpg" width="160"> | [02-turnaround.glb](borg/02-turnaround.glb)（2.3MB） | 三面図に合わせて作り直し | `cbe1143` |
| <img src="snapshots/borg-03.jpg" width="160"> | [03-meshy-a.glb](borg/03-meshy-a.glb)（4.7MB） | Meshy 版 1回目 | `91bb93e` |
| <img src="snapshots/borg-04.jpg" width="160"> | [04-meshy-b.glb](borg/04-meshy-b.glb)（5.3MB） | Meshy 版 2回目（欠けた脚を直した） | `42a5afa` |
| <img src="snapshots/borg-05.jpg" width="160"> | [05-meshy-c.glb](borg/05-meshy-c.glb)（5.2MB） | Meshy 版 3回目 | `e00bb15` |
| <img src="snapshots/borg-06.jpg" width="160"> | [06-handmade.glb](borg/06-handmade.glb)（12.5MB） | 手作り版 | `98e3aad` |
| <img src="snapshots/borg-07.jpg" width="160"> | [07-handmade-side-uncompressed.glb](borg/07-handmade-side-uncompressed.glb)（21.9MB） | 手作り版の横を直した版（圧縮前） | `47cfada` |

## ヴェスパー

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/vesper-01.jpg" width="160"> | [01-blender.glb](vesper/01-blender.glb)（1.1MB） | 最初の Blender 版（盾あり） | `57b8aa0` |
| <img src="snapshots/vesper-02.jpg" width="160"> | [02-turnaround.glb](vesper/02-turnaround.glb)（1.4MB） | 三面図に合わせて作り直し（盾なし） | `11e6e61` |
| <img src="snapshots/vesper-03.jpg" width="160"> | [03-meshy-a.glb](vesper/03-meshy-a.glb)（4.7MB） | Meshy 版 1回目 | `91bb93e` |
| <img src="snapshots/vesper-04.jpg" width="160"> | [04-meshy-b.glb](vesper/04-meshy-b.glb)（4.9MB） | Meshy 版 2回目 | `42a5afa` |
| <img src="snapshots/vesper-05.jpg" width="160"> | [05-meshy-c.glb](vesper/05-meshy-c.glb)（4.8MB） | Meshy 版 3回目 | `e00bb15` |
| <img src="snapshots/vesper-06.jpg" width="160"> | [06-handmade.glb](vesper/06-handmade.glb)（5.7MB） | 手作り版 | `98e3aad` |
| <img src="snapshots/vesper-07.jpg" width="160"> | [07-handmade-side-uncompressed.glb](vesper/07-handmade-side-uncompressed.glb)（19.8MB） | 手作り版の横を直した版（圧縮前） | `04a6755` |

## マエストロ

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/maestro-01.jpg" width="160"> | [01-blender.glb](maestro/01-blender.glb)（1.6MB） | 最初の Blender 版（円盤型） | `57b8aa0` |
| <img src="snapshots/maestro-02.jpg" width="160"> | [02-turnaround.glb](maestro/02-turnaround.glb)（2.7MB） | 三面図に合わせて人型に作り直し | `660bea7` |
| <img src="snapshots/maestro-03.jpg" width="160"> | [03-meshy-a.glb](maestro/03-meshy-a.glb)（5.5MB） | Meshy 版 1回目 | `91bb93e` |
| <img src="snapshots/maestro-04.jpg" width="160"> | [04-meshy-b.glb](maestro/04-meshy-b.glb)（5.8MB） | Meshy 版 2回目（欠けた手を直した） | `42a5afa` |
| <img src="snapshots/maestro-05.jpg" width="160"> | [05-meshy-c.glb](maestro/05-meshy-c.glb)（5.8MB） | Meshy 版 3回目（輪は手組み） | `e00bb15` |
| <img src="snapshots/maestro-06.jpg" width="160"> | [06-handmade.glb](maestro/06-handmade.glb)（8.5MB） | 手作り版 | `98e3aad` |
| <img src="snapshots/maestro-07.jpg" width="160"> | [07-handmade-side-uncompressed.glb](maestro/07-handmade-side-uncompressed.glb)（17.1MB） | 手作り版の横を直した版（圧縮前） | `8ef7bb1` |

## ドレッジ

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/dredge-01.jpg" width="160"> | [01-blender.glb](dredge/01-blender.glb)（5.7MB） | 最初の版 | `6786757` |
| <img src="snapshots/dredge-01b.jpg" width="160"> | [01b-blender-hires.glb](dredge/01b-blender-hires.glb)（6.9MB） | 01 と同じ形で、絵がより細かいもの | ― |
| <img src="snapshots/dredge-01c.jpg" width="160"> | [01c-handmade-wip.glb](dredge/01c-handmade-wip.glb)（19.6MB） | 作り直した版（02）の途中 | ― |
| <img src="snapshots/dredge-02.jpg" width="160"> | [02-handmade-uncompressed.glb](dredge/02-handmade-uncompressed.glb)（19.5MB） | 手作り07と同じ作り方で作り直した版（圧縮前） | `9728a42` |

## ラプター

| 写真 | ファイル | 内容 | コミット |
|---|---|---|---|
| <img src="snapshots/raptor-01.jpg" width="160"> | [01-handmade.glb](raptor/01-handmade.glb)（10.0MB） | 最初の版（頭が高く、正面から炉心が隠れていた。写真は図鑑の描画） | `2370707` |

## そのほか

| 場所 | 内容 |
|---|---|
| `meshy-original/` | Meshy が三面図から作った元のモデル（部品に切り分ける前、4K の絵入り）と、頼んだときの設定。1つ 42〜48MB |
| `paint/borg/` | ボルグ（横を直した版）の描き込みの絵。`tools/model_all.sh` の途中で作られるもの |
| `images/` | 作り直しのたびに撮った、三面図との比較とゲーム画面 |

07号機は [`unit07/`](../unit07/source/README.md)（Meshy 版）と [`unit07-handmade/`](../unit07-handmade/source/README.md)（手作り版）にあります。
