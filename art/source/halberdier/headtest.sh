#!/bin/bash
# Low-sample test bake of a few frames to check the polearm head at game scale, then a montage:
#   KEY=halberdier|highlander M=~/wt/$KEY bash art/source/halberdier/headtest.sh     (after STAGES=rig of the unit's run script)
set -e
KEY=${KEY:-halberdier}; M=${M:-$HOME/wt/$KEY}; cd $M
V=art/models/${KEY}_v1; OUT=art/out/${KEY}_headtest
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 16 --shadow-opacity 0.4"
rm -rf $OUT
$B $V/${KEY}_rig.blend --python art/pipeline/bake_sprites.py -- --name $KEY --teams blue --clip idle=3:104 --clip walk=2:104 --clip attack=6:124 \
    --size 72 --supersample 2 --samples ${SAMPLES:-24} --out $OUT --px-per-unit 14.34 $LIGHT --contrast 0.35 --no-resume 2>&1 | grep -E "tiles|Traceback|Error" || true
~/mp/bin/python - <<PY
from PIL import Image
import glob,os
d="$OUT/sprites@2x"; rows=[("idle",0,range(8)),("walk",1,range(8)),("attack",None,None)]
tiles=[]
def get(clip,dr,f):
    p=f"{d}/${KEY}_blue_{clip}_d{dr}_{f}.png"; return Image.open(p).convert("RGBA") if os.path.exists(p) else None
sheet=[]
for dr in range(8): sheet.append([get("idle",dr,0), get("walk",dr,1)])
att=[[get("attack",dr,f) for f in range(0,6)] for dr in (0,2,4,6)]
im0=next(i for r in sheet for i in r if i); W,H=im0.size
cols=max(8,6); canvas=Image.new("RGBA",(W*8,H*(2+4)),(95,122,75,255))
for dr in range(8):
    for k,im in enumerate(sheet[dr]):
        if im: canvas.alpha_composite(im,(dr*W,k*H))
for r,row in enumerate(att):
    for f,im in enumerate(row):
        if im: canvas.alpha_composite(im,(f*W,(2+r)*H))
canvas.convert("RGB").save("$OUT/headtest.png"); print(canvas.size)
PY
