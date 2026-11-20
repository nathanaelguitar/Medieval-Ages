#!/bin/bash
# The Mounted Hand Cannoneer on foot (`mhcf`): drawn while he stands to fire (u.dism), beside the riderless pony. Same TRELLIS Spanish body
# as the rider (run_hand_cannoneer_v1.sh, art/models/hcrider_v1) standing, the same footage-tracked shot (mhc_tracked.json, legs as tracked)
# and the same straight-tiller hand cannon (rig_body.py `handcannon`). idle / walk / death are the crossbowman's, carried to the cannon.
#   cd ~/medieval && bash art/pipeline/run_hand_cannoneer_foot_v1.sh      # needs run_hand_cannoneer_v1.sh's `track` stage done once
set -e
M=$HOME/medieval; cd $M
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-clip,rig,bake,previews}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/hcrider_v1; OUT=art/out/mounted_v1; XB=art/out/crossbow_v1/motion; O=art/out/mhcf_v1
mkdir -p $O $OUT/previews
D="python3 art/pipeline/derive_clip.py"
if has clip; then
$D --base $OUT/motion/mhc_tracked.json --out $O/attack_clip.json \
    --set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute" --set retarget.torso_mode="absolute" --set retarget.torso_ref=0 --set retarget.head_counter=0 \
    --scale torso=${SC_T:-0.4} --scale upperarm_L=${SC_A:-0.7} --scale elbow_L=${SC_A:-0.7} --scale upperarm_R=${SC_A:-0.7} --scale elbow_R=${SC_A:-0.7} \
    --curve "pelvis_yaw=0:0,1:0" --curve "head_yaw=0:0,1:0" \
    --hand-pitch "R=0:90,0.125:90,0.16:${KICK:-94},0.25:88,0.4:80,0.6:72,0.8:78,0.9:86,1:90"
fi
HC=${HC:-size=1.7}
if has rig; then
echo "== hand cannoneer on foot: rig"
$B --python art/pipeline/rig_body.py -- \
    --body $V/hcrider_blue.glb --alt red=$V/hcrider_red.glb --sword none --height ${H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$XB/idle_clip.json \
    --clip walk=$XB/walk_clip.json --clip attack=$O/attack_clip.json --clip death=$XB/death_clip.json \
    --prop "name=handcannon;as=hc_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$HC" \
    --prop "name=handcannon;as=hc_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;along=0.5;pos=${APOS:-0,0,0.06};dir=0,-1,0;edge=1,0,0;$HC" \
    --prop "name=handcannon;as=hc_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};drop=0.06;fall=0.25;rest=-1.0,0.3,0.1;restdir=0.25,-1,0;restedge=1,0.25,0;$HC" \
    --out $V/mhcf_rig.blend --diag $OUT/previews/mhcf_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
fi
if has bake; then
echo "== bake mhcf"
rm -rf $O/sprites $O/sprites@2x $O/_tiles
$B $V/mhcf_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name mhcf --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} --clip attack=16:${CELL_ATTACK:-104} --clip death=12:${CELL_DEATH:-104} \
    --size 72 --supersample 2 --out $O --px-per-unit 14.34 $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
fi
if has previews; then
for clip in attack death; do python3 art/pipeline/clip_contact.py --name mhcf --sprites $O/sprites --clip $clip --out $OUT/previews/mhcf_${clip}_contact.png; done
fi
echo "DONE run_hand_cannoneer_foot_v1 ($STAGES)"
