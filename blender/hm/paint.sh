#!/bin/bash
# 各方向の絵を gpt-image の edit で描き込む。 paint.sh <作業フォルダ> <name> 向き...
# 形は画素単位でそのまま、塗りだけを三面図の画風で豊かにする。結果は v/<向き>-paint.png
WORK=$1; NAME=$2; shift 2
G=$(ls /root/.claude/skills/synced/*/gpt-image/scripts/gpt_image.py | head -1)
HERE=$(cd "$(dirname "$0")" && pwd)
STYLE=$(cat "$HERE/style_$NAME.txt")
CA=/mnt/project-files/concept-art
case $NAME in player) D=$CA/player/player; SIDE=side-left;; vesper) D=$CA/bosses/vesper; SIDE=side-right;; *) D=$CA/bosses/$NAME; SIDE=side-left;; esac
pt(){ v=$1
  case $v in back|bl|br) ref=$D-back-draft.png;; left|right) ref=$D-$SIDE-draft.png;; *) ref=$D-front-draft.png;; esac
  P="IMAGE 1 is an orthographic render of a 3D robot model. IMAGE 2 is only a paint-style reference: the same robot drawn by a concept artist.
Repaint IMAGE 1 as a richly detailed hand-painted texture pass in the style of IMAGE 2. KEEP THE GEOMETRY OF IMAGE 1 PIXEL-EXACT: same silhouette, same position and size of every part, panel and light strip, same framing and same plain light grey background. Do not move, add, remove or reshape parts. Only the surface paint gets richer: $STYLE Flat, even, neutral lighting with no cast shadows and no strong directional light. Sharp and clean, no blur, no speckled noise, no text, no logos."
  python3 $G edit --image $WORK/v/${v}_flat.png --image $ref --prompt "$P" --out-dir $WORK/v/p_$v --name $v > $WORK/v/p_$v.log 2>&1
  f=$(ls -t $WORK/v/p_$v/*.png 2>/dev/null | head -1); [ -n "$f" ] && cp $f $WORK/v/$v-paint.png || echo "FAIL $v"
}
for v in "$@"; do pt $v & done; wait
