#!/bin/bash
# Portuguese Arcabuzeiro v2 (owner feedback 2026-11-21: reference sheets art/source/concepts/arcabuzeiro/animation_sheet_*.jpeg).
# Same body as v1 (the hand cannoneer's TRELLIS body hcrider_v1, no new generation) with: its cloth recoloured to grey wool
# (recolor_wool.py, same texture for both teams), a procedural MORION, a bandolier with 12 charges, belt + pouch + sword, a
# team-colour sash (only team cloth), a long walnut matchlock arquebus held in TWO hands (IK, rig_arquebusier.py), and a new
# 16-frame attack: raise 0-2, aim 3-6, FIRE 7 (impact frame 7; flash / smoke are engine effects), recoil 8-9, lower 10,
# reload 11-14, ready 15; idle 12 (gun across the body, muzzle up), walk 12 (gun carried at the chest, muzzle up-forward).
# On the Spark in its own copy (~/wt/arquebusier), queued with spark-claim:
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/arquebusier/art/pipeline/
#   rsync -a art/source/arquebusier/ spark:wt/arquebusier/art/source/arquebusier/
#   ssh spark '~/bin/spark-claim -n "medieval arquebusier v2" -d "rig+bake" -m 16 -g -- bash ~/wt/arquebusier/art/source/arquebusier/run_arquebusier_v2.sh'
#   STAGES=tex,clips,rig ...   # no bake
set -e
M=${M:-$HOME/wt/arquebusier}; cd $M
S=$HOME/medieval
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e ARM_S -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-tex,clips,rig,bake,previews}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/arquebusier_v2; OUT=art/out/arquebusier_v2; XB=$OUT/motion
mkdir -p $V $OUT/previews $XB
if has tex; then
  ~/mp/bin/python art/source/arquebusier/recolor_wool.py $S/art/models/hcrider_v1/hcrider_blue.glb $V/hcrider_wool.glb $OUT/previews/wool_texture.png
  mkdir -p art/source/zeroad_clips; rsync -a $S/art/source/zeroad_clips/ art/source/zeroad_clips/
  cp $S/art/out/crossbow_v1/motion/{idle,walk,death}_clip.json $XB/
fi
if has clips; then
  # braced stance, left foot forward; the arms / torso twist / head come from the IK hook, the legs from these curves
  python3 art/pipeline/derive_clip.py --base $S/art/out/mhcf_v1/attack_clip.json --out $XB/attack_clip.json --cycle 3.3333333 --impact-phase 0.4375 \
    --curve "thigh_L=0:16,1:16" --curve "thigh_R=0:-16,1:-16" --curve "knee_L=0:8,1:8" --curve "knee_R=0:10,1:10" \
    --curve "foot_L=0:0,1:0" --curve "foot_R=0:-4,1:-4" --curve "pelvis_yaw=0:-8,1:-8" \
    --curve "torso=0:-1,0.19:3,0.40:2,0.4375:-5,0.5:-3,0.6:1,0.75:4,0.9:1,1:-1" \
    --curve "chest_yaw=0:0,1:0" --curve "head_yaw=0:0,1:0" --curve "arm_yaw_R=0:0,1:0" --curve "arm_yaw_L=0:0,1:0"
fi
if has rig; then
echo "== arquebusier v2: rig"; T0=$(date +%s)
$B --python art/source/arquebusier/rig_arquebusier.py -- \
    --body $V/hcrider_wool.glb --alt red=$V/hcrider_wool.glb --sword none --height ${H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$XB/idle_clip.json \
    --clip walk=$XB/walk_clip.json --clip attack=$XB/attack_clip.json --clip death=$XB/death_clip.json \
    --prop "name=morion;as=aq_morion;bone=Biped_head;dir=0,1,0;edge=1,0,0" \
    --prop "name=bandolier;as=aq_bandolier;bone=Biped_spine1;dir=0,1,0;edge=1,0,0" \
    --prop "name=beltgear;as=aq_belt;bone=Biped_spine;dir=0,1,0;edge=1,0,0" \
    --prop "name=sash;as=aq_sash;bone=Biped_spine;dir=0,1,0;edge=1,0,0" \
    --prop "name=arquebus2;as=aq_gun;bone=Biped_hand_R;clips=idle|walk|attack;at=idle:0;gunat=idle:0;along=0.5;size=3.1" \
    --prop "name=arquebus2;as=aq_down;bone=Biped_hand_R;clips=death;at=death:0;gunat=death:0;along=0.5;drop=0.06;fall=0.25;rest=-1.0,0.3,0.1;restdir=0.25,-1,0;restedge=1,0.25,0;size=3.1" \
    --out $V/arquebusier_rig.blend --diag $OUT/previews/rig_diag --strip-frames 16 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|arq|wool|sword)|Traceback|Error|error|line "
echo "   rig: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake arquebusier v2"; T0=$(date +%s)
rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/arquebusier_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name arquebusier --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} --clip attack=16:${CELL_ATTACK:-104} --clip death=12:${CELL_DEATH:-104} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
for clip in attack death; do python3 art/pipeline/clip_contact.py --name arquebusier --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png; done
fi
echo "DONE run_arquebusier_v2 ($STAGES)"
