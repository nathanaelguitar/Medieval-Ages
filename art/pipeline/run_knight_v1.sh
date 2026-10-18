#!/bin/bash
# Mounted Knight v1 (Castle Age) on the Spark. Horse and rider are generated SEPARATELY (one TRELLIS
# pass on horse + rider fuses them):
#   horse  Codex side profile + views on flat magenta (art/source/knight, prompts/horse_*), keyed on the
#          Mac by prep_magenta.py into art/out/knight/prep and synced to ~/trellis2/work/knight_horse/prep;
#          one TRELLIS.2 shape from the side profile, texture passes per team (blue views, red = Codex
#          edits of the same views), merged by normal; rig_quadruped.py --knight (gallop, standing idle,
#          half-rear attack, falling death, saddle bone).
#   rider  Codex A-pose views on grey (prompts/rider_*: the 12th-century panel of
#          art/source/castle_age/ref/armor_by_century.png, cropped to prompts/ref_12th_century.png), the
#          back views mirrored after generation (Codex put the sword on his right hip), TRELLIS.2 through
#          trellis_units_v1.sh rider;
#          rig_body.py with seated clips (derive_clip.py: thighs forward and spread astride, no ground
#          clamp), lance (kind `lance`, team pennon) and heater shield (kind `heater`, team face) props.
#   rig_knight.py puts the rider on the saddle bone (object keys per frame, his own clip_<name> actions
#          as rider_clip_<name>); bake_sprites.py renders both bodies.
#   rsync -a art/pipeline/ spark:medieval/art/pipeline/; rsync -a art/source/knight/ spark:medieval/art/source/knight/
#   rsync -a art/out/knight/prep/ spark:trellis2/work/knight_horse/prep/
#   ssh spark 'cd ~/medieval && bash art/pipeline/run_knight_v1.sh 2>&1 | tee art/out/knight_v1/run.log'
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
T=$HOME/trellis2; W=/trellis2/work/knight_horse; P=$W/prep
LOCK="flock $HOME/fasth3_promo.lock"
B="$LOCK docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-shape,texture,merge,rider,horse,riderrig,combine,bake,previews}
DRY=${DRY:-}
FA=${FA:--y}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/knight_v1; OUT=art/out/knight_v1; MAA=art/out/man_at_arms_v4/motion
mkdir -p $V/_cache $OUT/previews $OUT/motion $T/work/knight_horse

if has shape; then
echo "== horse: shape from the side profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/horse_blue_right.png --out $W/shape --faces ${FACES:-40000})
echo "   shape: $(( $(date +%s) - T0 ))s"
fi
if has texture; then
for team in ${TEAMS:-blue red}; do
echo "== horse: texture passes, $team"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
    --raw $W/shape/raw.pt --out $W/tex_$team --view right=$P/horse_${team}_right.png --view left=$P/horse_${team}_left.png \
    --view front=$P/horse_${team}_front.png --view back=$P/horse_${team}_back.png)
echo "   texture $team: $(( $(date +%s) - T0 ))s"
done
fi
if has merge; then
for team in blue red; do
echo "== horse: merge $team (front axis $FA)"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex_$team --raw $W/shape/raw.pt \
    --out $W/horse_$team.glb --front-axis=$FA --view front=0 --view right=90 --view back=180 --view left=270 \
    --saturation ${SAT:-1.0} --value ${VAL:-1.0})
cp $T/work/knight_horse/horse_$team.glb $V/
echo "   merge $team: $(( $(date +%s) - T0 ))s"
done
fi
if has rider; then
echo "== rider: TRELLIS.2 (trellis_units_v1.sh rider)"; T0=$(date +%s)
$LOCK bash art/pipeline/trellis_units_v1.sh rider
cp art/models/rider_v1/rider_blue.glb art/models/rider_v1/rider_red.glb $V/
echo "   rider: $(( $(date +%s) - T0 ))s"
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
# idle: sitting the halted horse, breathing, a glance aside
$D --out $OUT/motion/rider_idle.json --cycle 3.0 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
# walk = the gallop: leaning forward, rocking once a stride with the horse
$D --out $OUT/motion/rider_walk.json --cycle 0.5 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
# attack: the lance couched under the arm (lance_lvl, placed at phase 0), drawn back over the
# horse's half-rear, then driven forward as it lands (impact 0.5); the torso and right shoulder follow;
# wrist_R cancels the forearm's pitch so the lance stays level (~8 deg down) and the thrust reads as a drive
$D --out $OUT/motion/rider_attack.json --cycle 1.2083 --loop --impact-phase 0.5 $ABS $SEAT \
    --curve "upperarm_R=0:5,0.15:-2,0.33:-14,0.42:18,0.5:48,0.62:48,1:5" --curve "elbow_R=0:85,0.33:90,0.42:62,0.5:28,0.62:28,1:85" \
    --curve "wrist_R=0:0,0.15:4.5,0.33:14,0.42:10,0.5:14,0.62:14,1:0" \
    --curve "arm_yaw_R=0:-10,1:-10" --curve "upperarm_L=0:14,1:14" --curve "elbow_L=0:76,1:76" --curve "arm_yaw_L=0:-14,1:-14" \
    --curve "torso=0:6,0.33:-2,0.5:18,0.62:18,1:6" --curve "chest_yaw=0:-5,0.33:-16,0.5:14,0.62:14,1:-5" --curve "head_yaw=0:0,1:0"
# death: struck (recoil, arms fly up), thrown from the saddle (rig_knight.py moves him off the horse),
# lying on his back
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
    --prop "name=heater;as=shield;bone=Biped_forearm_L;at=idle:0;along=0.45;pos=${SH_POS:-0.24,0,0};dir=${SH_DIR:-0,0.25,1};edge=0,1,0" \
    --out $V/rider_rig.blend --diag $OUT/previews/rider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   rider: $(( $(date +%s) - T0 ))s"
fi
if has combine; then
echo "== knight: rider on the horse (rig_knight.py)"; T0=$(date +%s)
$B $V/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/rider_rig.blend --out $V/knight_rig.blend \
    --seat-drop ${SEAT_DROP:-0.32} --seat-fwd ${SEAT_FWD:-0} --fall-to=${FALL_TO:--1.7,1.6} \
    --diag $OUT/previews/knight 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/knight_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name knight --teams blue,red --clip idle=12:${CELL_IDLE:-168} --clip walk=12:${CELL_WALK:-174} \
    --clip attack=12:${CELL_ATTACK:-150} --clip death=12:${CELL_DEATH:-182} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
echo "== previews"; T0=$(date +%s)
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name knight --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name knight --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=art/out/man_at_arms_v4/sprites@2x" --unit "archer=art/out/archer_v1/sprites@2x" \
    --unit "pike=art/out/pike_v1/sprites@2x" --unit "knight=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_knight_v1 ($STAGES)"
