#!/bin/bash
# Imperial Phase 1 knight line on the Spark: the CAVALIER (KEY=cavalier) and the GENDARME (KEY=gendarme). Same build as
# run_knight_v1.sh (a separately generated horse and rider fused by rig_knight.py, same clips, camera, light and scale), but BOTH
# bodies are new, because barding and plate cannot be a texture swap:
#   horse  Codex views on flat magenta (art/source/$KEY/gen/horse_blue_{right,left,front,back}.png: cavalier = steel chamfron + crinet
#          over a short team caparison; gendarme = full steel bard: chamfron, crinet, peytral, flanchards, croupiere, team trapper cloth),
#          keyed by prep_magenta.py, one TRELLIS.2 shape from the right profile, texture passes per team, merged
#          (red views = red_views.py recolour of the blue ones); rig_quadruped.py --knight (same gallop / rear / fall clips).
#   rider  Codex A-pose views (gen/rider_blue_apose_*.png: cavalier = plate over mail + sallet with a small team crest; gendarme = full
#          polished harness, closed armet, tall team plume), TRELLIS.2 as trellis_units_v1.sh does it; rig_body.py with the knight's seated
#          clips and a lance (team pennon); NO shield (the harness's arms show).
#   rig_knight.py seats the rider; bake_sprites.py bakes blue + red (red only feeds make_team_masks.py).
#   M=~/wt/gendarme KEY=gendarme ~/bin/spark-claim -n 'medieval gendarme' -d 'gendarme bake' -m 16 -g -- bash art/pipeline/run_knightline_v1.sh
#   STAGES=riderrig,combine,bake,previews KEY=cavalier bash art/pipeline/run_knightline_v1.sh     # iterate on the rig
set -e
KEY=${KEY:?KEY=cavalier|gendarme}
M=${M:-$HOME/wt/gendarme}; cd $M
T=$HOME/trellis2; HY=$HOME/hunyuan3d/.venv/bin/python
VTAG=${VTAG:-}   # VTAG=_v2 / _nc: a re-do of one body in its own models / out / TRELLIS work dirs (the baked key stays $KEY)
HW=/trellis2/work/${KEY}${VTAG}_horse; HP=$HW/prep; RW=/trellis2/work/${KEY}${VTAG}_rider; RP=$RW/prep
SRC=${SRC:-art/source/$KEY/gen}
LOCK="flock $HOME/fasth3_promo.lock"
B="$LOCK docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-prep,hshape,htexture,hmerge,rshape,rtexture,horse,riderrig,combine,anchor,bake,previews}
DRY=${DRY:-}
FA=${FA:--y}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
declare -A ANG=([front]=0 [back]=180 [left]=90 [right]=270)
V=art/models/${KEY}${VTAG}_v1; OUT=art/out/${KEY}${VTAG}_v1; MAA=art/out/man_at_arms_v4/motion
mkdir -p $V/_cache $OUT/previews $OUT/motion $T/work/${KEY}${VTAG}_horse/prep $T/work/${KEY}${VTAG}_rider/prep

if has prep; then
echo "== prep: red views, horse key (magenta), rider cut-outs (BiRefNet)"; T0=$(date +%s)
[ -z "$VTAG" ] && $HY art/source/cavalier/red_views.py || $HY art/source/cavalier/red_views.py $SRC
nice -n 10 $HY art/pipeline/prep_magenta.py --in $SRC --out $T/work/${KEY}${VTAG}_horse/prep $(for t in blue red; do for v in right left front back; do echo horse_${t}_$v; done; done)
nice -n 10 $HY $T/prep_views.py --in $SRC --out $T/work/${KEY}${VTAG}_rider/prep $(for t in blue red; do for v in front back left right; do echo rider_${t}_apose_$v; done; done)
echo "   prep: $(( $(date +%s) - T0 ))s"
fi
if has hshape; then
echo "== horse: shape from the right profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $HP/horse_blue_right.png --out $HW/shape --faces ${FACES:-40000})
echo "   horse shape: $(( $(date +%s) - T0 ))s"
fi
if has htexture; then
for team in ${TEAMS:-blue red}; do
echo "== horse: texture $team"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $HW/shape/uvmesh.pt --gen-slat $HW/shape/shape_slat.pt \
    --raw $HW/shape/raw.pt --out $HW/tex_$team --view right=$HP/horse_${team}_right.png --view left=$HP/horse_${team}_left.png \
    --view front=$HP/horse_${team}_front.png --view back=$HP/horse_${team}_back.png)
echo "   horse texture $team: $(( $(date +%s) - T0 ))s"
done
fi
if has hmerge; then
for team in blue red; do
echo "== horse: merge $team"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $HW/shape/uvmesh.pt --tex $HW/tex_$team --raw $HW/shape/raw.pt \
    --out $HW/horse_$team.glb --front-axis=$FA --view front=0 --view right=90 --view back=180 --view left=270 \
    --saturation ${SAT:-1.0} --value ${VAL:-1.0})
cp $T/work/${KEY}${VTAG}_horse/horse_$team.glb $V/
echo "   horse merge $team: $(( $(date +%s) - T0 ))s"
done
fi
if has rshape; then
echo "== rider: shape from the blue front"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $RP/rider_blue_apose_front.png --out $RW/shape --faces 40000)
echo "   rider shape: $(( $(date +%s) - T0 ))s"
fi
if has rtexture; then
for team in blue red; do
echo "== rider: texture + merge $team"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $RW/shape/uvmesh.pt --gen-slat $RW/shape/shape_slat.pt \
    --raw $RW/shape/raw.pt --out $RW/tex_$team $(for v in front back left right; do echo --view $v=$RP/rider_${team}_apose_$v.png; done))
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $RW/shape/uvmesh.pt --tex $RW/tex_$team --raw $RW/shape/raw.pt \
    --out $RW/rider_$team.glb $(for v in front back left right; do echo --view $v=${ANG[$v]}; done) --front-axis=-y \
    --saturation ${RSAT:-1.15} --value ${RVAL:-1.05})
cp $T/work/${KEY}${VTAG}_rider/rider_$team.glb $V/
echo "   rider $team: $(( $(date +%s) - T0 ))s"
done
fi
if has horse; then
echo "== horse: rig (rig_quadruped.py --knight)"; T0=$(date +%s)
$B --python art/pipeline/rig_quadruped.py -- --body $V/horse_blue.glb --alt red=$V/horse_red.glb --height ${HORSE_H:-4.95} --yaw ${YAW:-0} \
    --knight --leg-z ${LEGZ:-0.08} --poll ${POLL:-0.5} --saddle-y ${SADDLE_Y:-0.42} \
    --out $V/horse_rig.blend --diag $OUT/previews/horse 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   horse: $(( $(date +%s) - T0 ))s"
fi
if has riderrig; then
echo "== rider: seated clips + rig"; T0=$(date +%s)
D="python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --hold-phase 0"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0 --set retarget.foot_lock=false --set retarget.ground_clamp=false --set retarget.pelvis_yaw_deg=0 --set retarget.chest_yaw_deg=0"
SPREAD=${SPREAD:-24}; TH=${TH:-50}; KN=${KN:-46}
SEAT="--curve thigh_L=0:$TH,1:$TH --curve thigh_R=0:$TH,1:$TH --curve knee_L=0:$KN,1:$KN --curve knee_R=0:$KN,1:$KN --curve foot_L=0:12,1:12 --curve foot_R=0:12,1:12 --curve thigh_spread_L=0:$SPREAD,1:$SPREAD --curve thigh_spread_R=0:$SPREAD,1:$SPREAD"
ARMS="--curve upperarm_R=0:22,1:22 --curve elbow_R=0:70,1:70 --curve arm_yaw_R=0:-10,1:-10 --curve upperarm_L=0:14,1:14 --curve elbow_L=0:76,1:76 --curve arm_yaw_L=0:-14,1:-14"
$D --out $OUT/motion/rider_idle.json --cycle 3.0 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
$D --out $OUT/motion/rider_walk.json --cycle 0.5 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
$D --out $OUT/motion/rider_attack.json --cycle 1.2083 --loop --impact-phase 0.5 $ABS $SEAT \
    --curve "upperarm_R=0:5,0.15:-2,0.33:-14,0.42:18,0.5:48,0.62:48,1:5" --curve "elbow_R=0:85,0.33:90,0.42:62,0.5:28,0.62:28,1:85" \
    --curve "wrist_R=0:0,0.15:4.5,0.33:14,0.42:10,0.5:14,0.62:14,1:0" \
    --curve "arm_yaw_R=0:-10,1:-10" --curve "upperarm_L=0:14,1:14" --curve "elbow_L=0:76,1:76" --curve "arm_yaw_L=0:-14,1:-14" \
    --curve "torso=0:6,0.33:-2,0.5:18,0.62:18,1:6" --curve "chest_yaw=0:-5,0.33:-16,0.5:14,0.62:14,1:-5" --curve "head_yaw=0:0,1:0"
$D --out $OUT/motion/rider_death.json --cycle 1.6667 --no-loop --set retarget.hold_s=0 $ABS \
    --curve "thigh_L=0:$TH,0.18:$TH,0.55:84,1:88" --curve "thigh_R=0:$TH,0.18:$TH,0.55:80,1:86" \
    --curve "knee_L=0:$KN,0.18:$KN,0.55:12,1:6" --curve "knee_R=0:$KN,0.18:$KN,0.55:16,1:8" \
    --curve "foot_L=0:12,1:0" --curve "foot_R=0:12,1:0" \
    --curve "thigh_spread_L=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6" --curve "thigh_spread_R=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6" \
    --curve "torso=0:2,0.14:-24,0.3:-40,0.6:-86,1:-90" \
    --curve "upperarm_R=0:22,0.14:70,0.5:110,1:150" --curve "elbow_R=0:70,0.14:30,1:10" \
    --curve "upperarm_L=0:14,0.14:50,0.5:80,1:100" --curve "elbow_L=0:76,0.3:40,1:20" \
    --curve "arm_yaw_R=0:-10,1:0" --curve "arm_yaw_L=0:-14,1:0" --curve "head_yaw=0:0,1:0"
$B --python art/pipeline/rig_body.py -- \
    --body $V/rider_blue.glb --alt red=$V/rider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/rider_idle.json \
    --clip walk=$OUT/motion/rider_walk.json --clip attack=$OUT/motion/rider_attack.json --clip death=$OUT/motion/rider_death.json \
    --prop "name=lance;as=lance_up;bone=Biped_hand_R;clips=idle|walk;at=idle:0;grip=0.22;along=0.6;dir=${UP_DIR:-0.05,-0.47,0.88};edge=0,1,0" \
    --prop "name=lance;as=lance_lvl;bone=Biped_hand_R;clips=attack;at=attack:0;grip=0.3;along=0.6;dir=${LVL_DIR:-0.2,-0.97,-0.14};edge=0,0,-1" \
    --prop "name=lance;as=lance_down;bone=Biped_hand_R;clips=death;at=death:0;grip=0.22;along=0.6;dir=${UP_DIR:-0.05,-0.47,0.88};edge=0,1,0" \
    --out $V/rider_rig.blend --diag $OUT/previews/rider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   rider rig: $(( $(date +%s) - T0 ))s"
fi
if has combine; then
echo "== $KEY: rider on the horse (rig_knight.py)"; T0=$(date +%s)
$B $V/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/rider_rig.blend --out $V/${KEY}_rig.blend \
    --seat-drop ${SEAT_DROP:-0.32} --seat-fwd ${SEAT_FWD:-0} --fall-to=${FALL_TO:--1.7,1.6} \
    --diag $OUT/previews/$KEY 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine: $(( $(date +%s) - T0 ))s"
fi
if has anchor; then
echo "== head anchor (HeadAnchor empty for knight_variants.js)"
$B $V/${KEY}_rig.blend --python art/pipeline/add_head_anchor.py -- --up ${HEAD_UP:-0.0} 2>&1 | grep -E "^==|Traceback|Error|no "
fi
if has bake; then
echo "== bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/${KEY}_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name $KEY --teams blue,red --clip idle=12:${CELL_IDLE:-168} --clip walk=12:${CELL_WALK:-174} \
    --clip attack=12:${CELL_ATTACK:-150} --clip death=12:${CELL_DEATH:-182} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
echo "== previews"; T0=$(date +%s)
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name $KEY --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for clip in idle walk attack death; do
    python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name $KEY --team blue --clip $clip --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_blue.gif
done
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_knightline_v1 $KEY ($STAGES)"
