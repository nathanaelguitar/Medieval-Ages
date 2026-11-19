#!/bin/bash
# Mounted Hand Cannoneer (`mhc`, Spain's unique unit) on the Spark: the Mounted Crossbowman's rider (xbrider, TRELLIS.2 body, no new
# 3D generation) and the hobelar garron (mounted_v1/horse_rig.blend), with the crossbow prop swapped for a procedural hand cannon
# (rig_body.py `handcannon`).  Same clips as run_mounted_v1.sh's xb_* (shoot / lower / load / raise on the saddle), same combine and bake.
#   cd ~/medieval && bash art/pipeline/run_hand_cannoneer_v1.sh                       # all stages
#   cd ~/medieval && STAGES=riderrig,combine bash art/pipeline/run_hand_cannoneer_v1.sh   # iterate on the carry / aim
set -e
M=$HOME/medieval; cd $M
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-riderrig,combine,bake,previews}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/mounted_v1; OUT=art/out/mounted_v1; O=art/out/mhc_v1
mkdir -p $OUT/previews $O
if has riderrig; then
echo "== hand cannoneer rider: rig (xbrider body, handcannon props)"; T0=$(date +%s)
HC=${HC:-size=1.7}
$B --python art/pipeline/rig_body.py -- \
    --body $V/xbrider_blue.glb --alt red=$V/xbrider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/xb_idle.json \
    --clip walk=$OUT/motion/xb_walk.json --clip attack=$OUT/motion/xb_attack.json --clip death=$OUT/motion/xb_death.json \
    --prop "name=handcannon;as=hc_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$HC" \
    --prop "name=handcannon;as=hc_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;along=0.5;pos=${APOS:-0,0,0.06};dir=0,-1,0;edge=1,0,0;$HC" \
    --prop "name=handcannon;as=hc_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$HC" \
    --out $V/mhcrider_rig.blend --diag $OUT/previews/mhcrider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   mhcrider: $(( $(date +%s) - T0 ))s"
fi
if has combine; then
echo "== mhc: rider on the pony (rig_knight.py)"; T0=$(date +%s)
$B $V/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/mhcrider_rig.blend --out $V/mhc_rig.blend \
    --seat-drop ${SEAT_DROP:-0.3} --seat-fwd ${SEAT_FWD:-0} --fall-to=${FALL_TO:--1.7,1.6} --drop hc_down --drop-at 0.1 --impact 0.125 \
    --diag $OUT/previews/mhc 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine mhc: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake mhc"; T0=$(date +%s)
rm -rf $O/sprites $O/sprites@2x $O/_tiles
$B $V/mhc_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name mhc --teams blue,red --clip idle=12:${CELL_IDLE:-140} --clip walk=12:${CELL_WALK:-146} --clip attack=16:${CELL_ATTACK:-150} --clip death=12:${CELL_DEATH:-150} \
    --size 72 --supersample 2 --out $O --px-per-unit 14.34 \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake mhc: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
echo "== previews"
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name mhc --sprites $O/sprites --clip $clip --out $OUT/previews/mhc_${clip}_contact.png
done
for clip in idle walk attack death; do
    python3 art/pipeline/walk_gif.py --sprites $O/sprites --name mhc --team blue --clip $clip --dirs 1,0,7 --zoom 3 --out $OUT/previews/mhc_${clip}_blue.gif
done
fi
echo "DONE run_hand_cannoneer_v1 ($STAGES)"
