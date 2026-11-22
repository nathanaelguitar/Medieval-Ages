#!/bin/bash
# Test bake of the Halberdier with the TRELLIS (Gemini Neon reference) halberd head, at game scale. Own dir, never ~/wt/halberdier.
#   sync: bash art/source/halberdier/sync_halberd_neon.sh
#   ssh spark '~/bin/spark-claim -n "medieval halberd neon" -d "halberd head test bake" -m 16 -- env GLB=... bash ~/wt/halberd_neon/art/source/halberdier/headtest_neon.sh'
# The head is OPT-IN: HALBERD_TRELLIS_GLB (polearm_heads.py); without it the procedural head is used. Outputs art/out/halberdier_headtest/headtest.png
set -e
M=${M:-$HOME/wt/halberd_neon}; cd $M
GLB=${GLB:-art/models/halberdier_v1/halberd_head_swiss.glb}
V=art/models/halberdier_v1; OUT=art/out/halberdier_headtest; OUTR=${OUTR:-$OUT}
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e HALBERD_TRELLIS_GLB=/work/$GLB -e HALBERD_METAL=${METAL:-0.88} -e HALBERD_ROUGH=${ROUGH:-0.28} -e HALBERD_TEX_GAIN=${GAIN:-1.0} -e HALBERD_BLADE_W=${BLADEW:-1.15} -e HALBERD_HLEN_FRAC=${HLEN:-0.34} -e OE_BAKE_CPU=${OE_BAKE_CPU:-0} -v $M:/work medieval-blender nice -n 10 blender --background"
[ -n "$PROCEDURAL" ] && B=${B/-e HALBERD_TRELLIS_GLB=\/work\/$GLB /}
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 16 --shadow-opacity 0.4"
HEIGHT=4.2; BODY=$V/halberdier
HAL="size=5.5;head=${HEAD:-1.0};radius=0.085"; EDGE=${EDGE:-0.78,-0.62,0}; AEDGE=${AEDGE:-0.15,-0.99,0}
echo "== rig"; T0=$(date +%s)
$B --python art/source/halberdier/rig_halberdier.py -- \
    --body ${BODY}_blue.glb --alt red=${BODY}_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=art/out/halberdier_v1/motion/idle_clip.json \
    --clip walk=art/out/halberdier_v1/motion/walk_clip.json --clip attack=art/out/halberdier_v1/motion/attack_clip.json \
    --prop "name=halberd;as=hal_idle;bone=Biped_hand_R;clips=idle;at=idle:0;pos=0.12,0,0;dir=0,0,1;edge=$EDGE;butt=2.34;$HAL" \
    --prop "name=halberd;as=hal_walk;bone=Biped_hand_R;clips=walk;at=walk:0;pos=0.12,0,0;dir=0,-0.08,1;edge=$EDGE;butt=2.05;$HAL" \
    --prop "name=halberd;as=hal_chop;bone=Biped_hand_R;clips=attack;at=attack:0;pos=0.12,0,0;dir=0,0,1;edge=$AEDGE;butt=1.9;$HAL" \
    --out $V/halberdier_neon_rig.blend 2>&1 | grep -E "^==|Traceback|Error|HEAD" || true
echo "   rig: $(( $(date +%s) - T0 ))s"
rm -rf $OUTR; T0=$(date +%s)
$B $V/halberdier_neon_rig.blend --python art/pipeline/bake_sprites.py -- --name halberdier --teams blue --clip idle=3:104 --clip walk=2:104 --clip attack=6:124 \
    --size 72 --supersample 2 --samples ${SAMPLES:-24} --out $OUTR --px-per-unit 14.34 $LIGHT --contrast 0.35 --no-resume 2>&1 | grep -E "tiles|Traceback|Error" || true
echo "   bake: $(( $(date +%s) - T0 ))s"
KEY=halberdier
~/mp/bin/python - <<PY
from PIL import Image
import os
d="$OUTR/sprites@2x"
def get(clip,dr,f):
    p=f"{d}/halberdier_blue_{clip}_d{dr}_{f}.png"; return Image.open(p).convert("RGBA") if os.path.exists(p) else None
sheet=[[get("idle",dr,0), get("walk",dr,1)] for dr in range(8)]
att=[[get("attack",dr,f) for f in range(0,6)] for dr in (0,2,4,6)]
im0=next(i for r in sheet for i in r if i); W,H=im0.size
canvas=Image.new("RGBA",(W*8,H*6),(95,122,75,255))
for dr in range(8):
    for k,im in enumerate(sheet[dr]):
        if im: canvas.alpha_composite(im,(dr*W,k*H))
for r,row in enumerate(att):
    for f,im in enumerate(row):
        if im: canvas.alpha_composite(im,(f*W,(2+r)*H))
canvas.convert("RGB").save("$OUTR/headtest.png"); print(canvas.size)
# zoom strip: row 1-2 the weapon head of idle d0..d7 (top of the sprite's alpha box, 4x), row 3 the full attack d4 frames 0-5 at 2.5x
def top_crop(im,h=70,w=60):
    a=im.getchannel("A").point(lambda v:255 if v>20 else 0); bb=a.getbbox()
    if not bb: return im.crop((0,0,w,h))
    cx=(bb[0]+bb[2])//2; return im.crop((cx-w//2,bb[1],cx+w//2,bb[1]+h))
S=4; tw,th=60*S,70*S
strip=Image.new("RGBA",(tw*8,th+th+int(H*2.5)),(95,122,75,255))
for dr in range(8):
    im=sheet[dr][0]
    if im: strip.alpha_composite(top_crop(im).resize((tw,th),Image.LANCZOS),(dr*tw,0))
    im=sheet[dr][1]
    if im: strip.alpha_composite(top_crop(im).resize((tw,th),Image.LANCZOS),(dr*tw,th))
for f in range(6):
    im=att[2][f]
    if im:
        bb=im.getchannel("A").getbbox() or (0,0,W,H); c=im.crop(bb); k=min(2.5,(tw*8/6)/c.width)
        strip.alpha_composite(c.resize((int(c.width*k),int(c.height*k)),Image.LANCZOS),(f*tw*8//6,2*th))
strip.convert("RGB").save("$OUTR/headzoom.png")
PY
