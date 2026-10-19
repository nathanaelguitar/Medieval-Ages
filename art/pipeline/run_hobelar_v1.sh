#!/bin/bash
# Hobelar v1 (Castle Age light scout cavalry) on the Spark: the knight pipeline (run_knight_v1.sh) with a shaggy garron
# (a hobby) instead of the destrier and a light rider. Horse and rider are generated separately.
#   pony   Codex side profile + views on flat magenta (art/source/hobelar, prompts/pony_*; no caparison, a
#          plain team saddle cloth), keyed on the Mac by prep_magenta.py into art/out/hobelar/prep, synced to
#          ~/trellis2/work/hob_pony/prep; TRELLIS.2 shape + blue/red textures; rig_quadruped.py --knight.
#   rider  Codex A-pose views (prompts/rider_*: kettle hat, mail collar, quilted aketon, short team tabard,
#          sword), TRELLIS.2 through trellis_units_v1.sh hobrider; rig_body.py seated clips; a light spear
#          (kind `lance`, pennon=0), slanted forward at idle and on the gallop; the attack is an overhand
#          jab from the saddle (wrist keys hold the spear's angle); in death he is thrown and the spear falls.
#   rig_knight.py puts him on the saddle; bake_sprites.py renders both bodies (--name hobelar).
#   rsync -a art/pipeline/ spark:medieval/art/pipeline/; rsync -a art/source/hobelar/ spark:medieval/art/source/hobelar/
#   rsync -a art/out/hobelar/prep/ spark:trellis2/work/hob_pony/prep/
#   ssh spark 'cd ~/medieval && bash art/pipeline/run_hobelar_v1.sh 2>&1 | tee art/out/hobelar_v1/run.log'
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
T=$HOME/trellis2; W=/trellis2/work/hob_pony; P=$W/prep
LOCK="flock $HOME/fasth3_promo.lock"
B="$LOCK docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-shape,texture,merge,rider,horse,riderrig,combine,bake,previews}
DRY=${DRY:-}
FA=${FA:--y}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/hobelar_v1; OUT=art/out/hobelar_v1; MAA=art/out/man_at_arms_v4/motion
mkdir -p $V/_cache $OUT/previews $OUT/motion $T/work/hob_pony

if has shape; then
echo "== horse: shape from the side profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/pony_blue_right.png --out $W/shape --faces ${FACES:-40000})
echo "   shape: $(( $(date +%s) - T0 ))s"
fi
if has texture; then
for team in ${TEAMS:-blue red}; do
echo "== horse: texture passes, $team"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
    --raw $W/shape/raw.pt --out $W/tex_$team --view right=$P/pony_${team}_right.png --view left=$P/pony_${team}_left.png \
    --view front=$P/pony_${team}_front.png --view back=$P/pony_${team}_back.png)
echo "   texture $team: $(( $(date +%s) - T0 ))s"
done
fi
if has merge; then
for team in blue red; do
echo "== horse: merge $team (front axis $FA)"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex_$team --raw $W/shape/raw.pt \
    --out $W/pony_$team.glb --front-axis=$FA --view front=0 --view right=90 --view back=180 --view left=270 \
    --saturation ${SAT:-1.0} --value ${VAL:-1.0})
cp $T/work/hob_pony/pony_$team.glb $V/
echo "   merge $team: $(( $(date +%s) - T0 ))s"
done
fi
if has rider; then
echo "== rider: TRELLIS.2 (trellis_units_v1.sh hobrider)"; T0=$(date +%s)
$LOCK bash art/pipeline/trellis_units_v1.sh hobrider
cp art/models/hobrider_v1/hobrider_blue.glb $V/rider_blue.glb; cp art/models/hobrider_v1/hobrider_red.glb $V/rider_red.glb
echo "   rider: $(( $(date +%s) - T0 ))s"
fi
if has horse; then
echo "== horse: rig (rig_quadruped.py --knight)"; T0=$(date +%s)
$B --python art/pipeline/rig_quadruped.py -- --body $V/pony_blue.glb --alt red=$V/pony_red.glb --height ${HORSE_H:-3.7} --yaw ${YAW:-0} \
    --knight --leg-z ${LEGZ:-0.08} --poll ${POLL:-0.5} --saddle-y ${SADDLE_Y:-0.4} --gallop-frames 10 --attack-frames 26 --rear ${REAR:-0.35} \
    --out $V/horse_rig.blend --diag $OUT/previews/horse 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   horse: $(( $(date +%s) - T0 ))s"
fi
if has riderrig; then
echo "== rider: seated clips + rig"; T0=$(date +%s)
D="python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --hold-phase 0"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0 --set retarget.foot_lock=false --set retarget.ground_clamp=false --set retarget.pelvis_yaw_deg=0 --set retarget.chest_yaw_deg=0"
SPREAD=${SPREAD:-20}; TH=${TH:-55}; KN=${KN:-58}
SEAT="--curve thigh_L=0:$TH,1:$TH --curve thigh_R=0:$TH,1:$TH --curve knee_L=0:$KN,1:$KN --curve knee_R=0:$KN,1:$KN --curve foot_L=0:12,1:12 --curve foot_R=0:12,1:12 --curve thigh_spread_L=0:$SPREAD,1:$SPREAD --curve thigh_spread_R=0:$SPREAD,1:$SPREAD"
ARMS="--curve upperarm_R=0:22,1:22 --curve elbow_R=0:70,1:70 --curve arm_yaw_R=0:-10,1:-10 --curve upperarm_L=0:14,1:14 --curve elbow_L=0:76,1:76 --curve arm_yaw_L=0:-14,1:-14"
# idle: sitting the halted horse, breathing, a glance aside
$D --out $OUT/motion/rider_idle.json --cycle 3.0 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
# walk = the pony's gallop (10 frames, 0.42 s): leaning forward, rocking once a stride
$D --out $OUT/motion/rider_walk.json --cycle 0.4167 --loop $ABS $SEAT $ARMS \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
# attack: an overhand spear jab (spear_lvl, placed at phase 0: the hand raised beside the head, the spear
# pointing forward and down): drawn back and up over the first third, driven down and forward at the
# impact (0.5), held, recovered; wrist_R holds the spear's angle as the forearm swings
$D --out $OUT/motion/rider_attack.json --cycle 1.0833 --loop --impact-phase 0.5 $ABS $SEAT \
    --curve "upperarm_R=0:125,0.15:132,0.33:140,0.42:118,0.5:95,0.62:95,1:125" --curve "elbow_R=0:40,0.33:55,0.42:30,0.5:5,0.62:5,1:40" \
    --curve "wrist_R=0:0,0.15:-12,0.33:-30,0.42:12,0.5:65,0.62:65,1:0" \
    --curve "arm_yaw_R=0:-8,1:-8" --curve "upperarm_L=0:14,1:14" --curve "elbow_L=0:76,1:76" --curve "arm_yaw_L=0:-14,1:-14" \
    --curve "torso=0:4,0.33:-4,0.5:16,0.62:16,1:4" --curve "chest_yaw=0:-6,0.33:-14,0.5:12,0.62:12,1:-6" --curve "head_yaw=0:0,1:0"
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
    --prop "name=lance;as=lance_up;bone=Biped_hand_R;clips=idle|walk;at=idle:0;size=5.6;radius=0.085;pennon=0;grip=0.35;along=0.6;dir=${UP_DIR:-0.05,-0.47,0.88};edge=0,1,0" \
    --prop "name=lance;as=lance_lvl;bone=Biped_hand_R;clips=attack;at=attack:0;size=5.6;radius=0.085;pennon=0;grip=0.45;along=0.6;dir=${LVL_DIR:-0.14,-0.9,-0.42};edge=0,0,1" \
    --prop "name=lance;as=lance_down;bone=Biped_hand_R;clips=death;at=death:0;size=5.6;radius=0.085;pennon=0;grip=0.35;along=0.6;dir=${UP_DIR:-0.05,-0.47,0.88};edge=0,1,0" \
    --out $V/rider_rig.blend --diag $OUT/previews/rider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   rider: $(( $(date +%s) - T0 ))s"
fi
if has combine; then
echo "== hobelar: rider on the pony (rig_knight.py)"; T0=$(date +%s)
$B $V/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/rider_rig.blend --out $V/hobelar_rig.blend \
    --seat-drop ${SEAT_DROP:-0.3} --seat-fwd ${SEAT_FWD:-0} --fall-to=${FALL_TO:--1.7,1.6} \
    --diag $OUT/previews/hobelar 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/hobelar_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name hobelar --teams blue,red --clip idle=12:${CELL_IDLE:-140} --clip walk=12:${CELL_WALK:-146} \
    --clip attack=12:${CELL_ATTACK:-140} --clip death=12:${CELL_DEATH:-150} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
echo "== previews"; T0=$(date +%s)
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name hobelar --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name hobelar --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=art/out/man_at_arms_v4/sprites@2x" --unit "archer=art/out/archer_v1/sprites@2x" \
    --unit "pike=art/out/pike_v1/sprites@2x" --unit "knight=art/out/knight_v1/sprites@2x" --unit "hobelar=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_hobelar_v1 ($STAGES)"
