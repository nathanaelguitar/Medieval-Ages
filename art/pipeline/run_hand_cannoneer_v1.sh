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
# attack: tracked from the reference footage (art/source/hand_cannoneer/video/gemini_hc_fire_side_v2.mp4: a full-body side view of a reenactor
# priming, firing (the flash is at 3.2 s), taking a steady push back, lowering to re-prime and raising it again), NOT the crossbow's span.
# Phase 0.125 is the shot (the clip's impact frame). Legs are put on the saddle (seat curves); torso, arms and head are as tracked.
VID=${HCVID:-art/source/hand_cannoneer_v2.mp4}
D="python3 art/pipeline/derive_clip.py"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0 --set retarget.foot_lock=false --set retarget.ground_clamp=false --set retarget.pelvis_yaw_deg=0 --set retarget.chest_yaw_deg=0"
SPREAD=${SPREAD:-20}; TH=${TH:-55}; KN=${KN:-58}
SEAT="--curve thigh_L=0:$TH,1:$TH --curve thigh_R=0:$TH,1:$TH --curve knee_L=0:$KN,1:$KN --curve knee_R=0:$KN,1:$KN --curve foot_L=0:12,1:12 --curve foot_R=0:12,1:12 --curve thigh_spread_L=0:$SPREAD,1:$SPREAD --curve thigh_spread_R=0:$SPREAD,1:$SPREAD"
if has track; then
echo "== hand cannoneer: track the footage"; T0=$(date +%s)
nice -n 10 $HOME/mp/bin/python art/pipeline/video_to_clip.py oneshot --video $VID \
    --start 1.5 --end 9.8 --facing right --model $HOME/mp/models/pose_landmarker_heavy.task \
    --keys 1.5=0,3.2=0.125,3.6=0.19,4.4=0.3,5.5=0.45,6.7=0.6,7.8=0.74,8.8=0.88,9.6=0.97 \
    --loop --cycle 3.4 --impact-phase 0.125 --samples 48 --smooth-s ${SMOOTH:-0.25} --far-arm track \
    --gain arm=1.0,crouch=1.0,foot=0.7,torso=1.0 \
    --phase-curve "arm_yaw_R=0:12,1:12" --phase-curve "arm_yaw_L=0:-26,1:-26" \
    --phase-curve "chest_yaw=0:-14,1:-14" --phase-curve "pelvis_yaw=0:0,1:0" --phase-curve "head_yaw=0:0,1:0" \
    --arm-mode absolute --shield-mode absolute --head-counter 0 \
    --out $OUT/motion/mhc_tracked.json --previews $OUT/previews/motion_mhc \
    2>&1 | grep -v -E "^(W0|I0|INFO|WARNING)" | tail -6
echo "   track: $(( $(date +%s) - T0 ))s"
fi
$D --base $OUT/motion/mhc_tracked.json --out $OUT/motion/mhc_attack.json $ABS $SEAT --scale torso=${SC_T:-0.4} --scale upperarm_L=${SC_A:-0.7} --scale elbow_L=${SC_A:-0.7} --scale upperarm_R=${SC_A:-0.7} --scale elbow_R=${SC_A:-0.7} \
    --curve "pelvis_yaw=0:0,1:0" --curve "head_yaw=0:0,1:0" \
    --hand-pitch "R=0:90,0.125:90,0.16:${KICK:-94},0.25:88,0.4:80,0.6:72,0.8:78,0.9:86,1:90"
if has riderrig; then
echo "== hand cannoneer rider: rig (xbrider body, handcannon props)"; T0=$(date +%s)
HC=${HC:-size=1.7}
$B --python art/pipeline/rig_body.py -- \
    --body ${HCBODY:-art/models/hcrider_v1}/hcrider_blue.glb --alt red=${HCBODY:-art/models/hcrider_v1}/hcrider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/xb_idle.json \
    --clip walk=$OUT/motion/xb_walk.json --clip attack=$OUT/motion/mhc_attack.json --clip death=$OUT/motion/xb_death.json \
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
