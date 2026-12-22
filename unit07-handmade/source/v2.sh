B=/home/user/blender/blender
(for n in d45,d315 d135,d225; do $B -b -P views.py -- $n 5 full 2>&1 | grep -E "Error|line " & done; wait); $B -b -P exr.py 2>&1 | grep Error
G=$(ls /root/.claude/skills/synced/*/gpt-image/scripts/gpt_image.py)
pt(){ python3 $G edit --image v/$1_flat.png --image $2 --prompt "$(cat pp.txt) Parts of IMAGE 1 already have this rich paint: leave those exactly as they are and bring the plainer surfaces up to the same level." --size 1440x1920 --out-dir v/p_$1 > v/p_$1.log 2>&1; cp $(ls -t v/p_$1/*.png | head -1) v/$1-paint.png; }
(pt d45 front1.png & pt d315 front1.png & pt d135 back1.png & pt d225 back1.png & wait); grep -h error v/p_d*.log
L="d45=v/d45-paint.png d315=v/d315-paint.png d135=v/d135-paint.png d225=v/d225-paint.png"
R2=1 python3 proj.py A $L; R2=1 python3 proj.py B $L; echo done2
