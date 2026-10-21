#!/bin/bash
# Siege Workshop engines v1 (Castle Age) on the Spark: the Ram, the Mangonel and the Springald, each a rigid engine with keyed parts
# plus a crew of 3-4 men built from ONE crewman body (docs/CASTLE_AGE.md, "The Siege Workshop"). Engine and crewman are generated
# SEPARATELY, as with the knight's horse and rider (one TRELLIS pass on both fuses them).
#   crew     Codex A-pose views on grey (art/source/siege/prompts/_crew_*.txt, from the user's crew sheets), the red views made from the
#            blue ones by turning the tunic red (art/source/siege/red_views.py); TRELLIS.2 like trellis_units_v1.sh (BiRefNet cut-outs,
#            shape from the blue front, a texture pass per team), kept here so the shared script is untouched.
#   engines  Codex views of each engine alone on flat magenta (prompts/_engine.txt + <engine>_<view>.txt, the 16-view crew sheets in
#            art/source/castle_age/ref attached), keyed on the Mac by prep_magenta.py into art/out/siege/prep and synced to
#            ~/trellis2/work/siege_<engine>/prep; one shape from the side profile (<engine>_right, the front toward +x of the image),
#            one texture pass (the engine has no team cloth: the crew's tunics and a procedural pennon carry the colour).
#   rsync -a art/pipeline/run_siege_v1.sh art/pipeline/rig_siege.py spark:medieval/art/pipeline/
#   rsync -a art/source/siege/ spark:medieval/art/source/siege/
#   for e in ram mangonel springald; do rsync -a art/out/siege/prep/${e}_*.png spark:trellis2/work/siege_$e/prep/; done
#   ssh spark 'cd ~/medieval && bash art/pipeline/run_siege_v1.sh 2>&1 | tee art/out/siege_v1/run.log'
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
T=$HOME/trellis2; HY=$HOME/hunyuan3d/.venv/bin/python
LOCK="flock $HOME/fasth3_promo.lock nice -n 10"
B="$LOCK docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
STAGES=${STAGES:-crew,engines}
ENGINES=${ENGINES:-ram mangonel springald}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/siege_v1; OUT=art/out/siege_v1
mkdir -p $V $OUT/previews $OUT/motion

if has crew; then
W=/trellis2/work/siege_crew; P=$W/prep; mkdir -p $T/work/siege_crew/prep
echo "== crew: cut-outs"; T0=$(date +%s)
names=""; for team in blue red; do for v in front back left right; do names="$names crew_${team}_apose_$v"; done; done
nice -n 10 $HY $T/prep_views.py --in $M/art/source/siege/gen --out $T/work/siege_crew/prep $names
echo "   prep: $(( $(date +%s) - T0 ))s"
echo "== crew: shape from the blue front"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/crew_blue_apose_front.png --out $W/shape --faces 40000)
echo "   shape: $(( $(date +%s) - T0 ))s"
for team in blue red; do
    echo "== crew: texture passes, $team"; T0=$(date +%s)
    (cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
        --raw $W/shape/raw.pt --out $W/tex_$team \
        --view front=$P/crew_${team}_apose_front.png --view back=$P/crew_${team}_apose_back.png \
        --view left=$P/crew_${team}_apose_left.png --view right=$P/crew_${team}_apose_right.png)
    (cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex_$team --raw $W/shape/raw.pt \
        --out $W/crew_$team.glb --view front=0 --view back=180 --view left=90 --view right=270 --front-axis=-y \
        --saturation 1.3 --value 1.1)
    cp $T/work/siege_crew/crew_$team.glb $V/
    echo "   texture+merge $team: $(( $(date +%s) - T0 ))s"
done
fi

if has crewskin; then
# TRELLIS paints bare skin a saturated orange (as on the archer and the pikeman): pull the skin hue band down
echo "== crew: skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/crew_${team}_merge.glb ] || cp $V/crew_$team.glb $V/alt/crew_${team}_merge.glb
    nice -n 10 $HOME/mp/bin/python art/pipeline/recolor_glb.py --in $V/alt/crew_${team}_merge.glb --out $V/crew_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 --preview $OUT/previews/crew_skin_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has crewclips; then
# One crewman, three jobs. Every clip is derived from the man-at-arms v4 walk (derive_clip.py), no video. The engine's
# clips take these frame ranges (rig_siege.py), so all roles share the cycle lengths: idle 3.0 s, walk 1.3 s, attack 1.2 s
# (impact at phase 0: the blow / the release; the game spreads the 6 baked frames over the engine's cooldown), death = the
# man-at-arms death.
echo "== crew: clips"
MAA=art/out/man_at_arms_v4/motion; D="python3 art/pipeline/derive_clip.py"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0.7"
STANCE="--hold-phase 0 --curve thigh_L=0:16,1:16 --curve knee_L=0:22,1:22 --curve foot_L=0:0,1:0 --curve thigh_R=0:-10,1:-10 --curve knee_R=0:10,1:10 --curve foot_R=0:0,1:0 --set retarget.foot_lock=true"
for role in ram crank load; do mkdir -p $OUT/motion/$role; cp $MAA/death_clip.json $OUT/motion/$role/death_clip.json; done
# walk: pushing (ram, crank) with the body leant into the beam, hands forward at chest height; hauling (load) on a rope over the
# shoulder, leant forward, the near hand back
$D --base $MAA/walk_clip.json --out $OUT/motion/ram/walk_clip.json --cycle 1.3 --loop $ABS \
    --curve "torso=0:30,0.5:33,1:30" --curve "upperarm_R=0:68,1:68" --curve "elbow_R=0:30,1:30" --curve "upperarm_L=0:68,1:68" --curve "elbow_L=0:30,1:30" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/crank/walk_clip.json --cycle 1.3 --loop $ABS \
    --curve "torso=0:34,0.5:37,1:34" --curve "upperarm_R=0:82,1:82" --curve "elbow_R=0:18,1:18" --curve "upperarm_L=0:82,1:82" --curve "elbow_L=0:18,1:18" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/load/walk_clip.json --cycle 1.3 --loop $ABS \
    --curve "torso=0:28,0.5:31,1:28" --curve "upperarm_R=0:-22,1:-22" --curve "elbow_R=0:45,1:45" --curve "upperarm_L=0:35,1:35" --curve "elbow_L=0:70,1:70" --curve "head_yaw=0:0,1:0"
# idle: the ram's men hold the log; the windlass men stand ready; the loader waits, arms down
$D --base $MAA/walk_clip.json --out $OUT/motion/ram/idle_clip.json --cycle 3.0 --loop $ABS $STANCE \
    --curve "torso=0:14,0.5:15.5,1:14" --curve "upperarm_R=0:55,0.5:56,1:55" --curve "elbow_R=0:42,1:42" --curve "upperarm_L=0:55,0.5:56,1:55" --curve "elbow_L=0:42,1:42" --curve "head_yaw=0:0,0.5:8,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/crank/idle_clip.json --cycle 3.0 --loop $ABS $STANCE \
    --curve "torso=0:10,0.5:11.5,1:10" --curve "upperarm_R=0:30,1:30" --curve "elbow_R=0:45,1:45" --curve "upperarm_L=0:30,1:30" --curve "elbow_L=0:45,1:45" --curve "head_yaw=0:0,0.4:0,0.5:-12,0.7:-12,0.8:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/load/idle_clip.json --cycle 3.0 --loop $ABS $STANCE \
    --curve "torso=0:3,0.5:4.5,1:3" --curve "upperarm_R=0:8,1:8" --curve "elbow_R=0:15,1:15" --curve "upperarm_L=0:8,1:8" --curve "elbow_L=0:15,1:15" --curve "head_yaw=0:0,0.3:10,0.6:10,0.8:0,1:0"
# attack: the ram's men drive the log home at phase 0, let it swing back, haul it back and swing again; the windlass men crank
# (both hands round the handle); the loader stands clear at the release, stoops for a stone, lifts it into the cup / the bolt
# into the groove
$D --base $MAA/walk_clip.json --out $OUT/motion/ram/attack_clip.json --cycle 1.2 --loop --impact-phase 0 $ABS $STANCE \
    --curve "torso=0:28,0.18:20,0.4:6,0.62:-4,0.82:12,1:28" --curve "upperarm_R=0:86,0.18:74,0.4:56,0.62:42,0.82:62,1:86" \
    --curve "elbow_R=0:8,0.18:20,0.4:40,0.62:58,0.82:32,1:8" --curve "upperarm_L=0:86,0.18:74,0.4:56,0.62:42,0.82:62,1:86" \
    --curve "elbow_L=0:8,0.18:20,0.4:40,0.62:58,0.82:32,1:8" --curve "root_fwd=0:0.18,0.4:0,0.62:-0.16,0.82:0,1:0.18" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/crank/attack_clip.json --cycle 1.2 --loop --impact-phase 0 $ABS $STANCE \
    --curve "torso=0:22,0.5:30,1:22" --curve "upperarm_R=0:45,0.25:70,0.5:88,0.75:64,1:45" --curve "elbow_R=0:75,0.25:45,0.5:26,0.75:55,1:75" \
    --curve "upperarm_L=0:45,0.25:70,0.5:88,0.75:64,1:45" --curve "elbow_L=0:75,0.25:45,0.5:26,0.75:55,1:75" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/load/attack_clip.json --cycle 1.2 --loop --impact-phase 0 $ABS --hold-phase 0 \
    --curve "torso=0:2,0.3:52,0.55:46,0.8:14,1:2" --curve "upperarm_R=0:10,0.3:58,0.55:66,0.8:104,1:10" --curve "elbow_R=0:15,0.3:10,0.55:25,0.8:32,1:15" \
    --curve "upperarm_L=0:10,0.3:58,0.55:66,0.8:104,1:10" --curve "elbow_L=0:15,0.3:10,0.55:25,0.8:32,1:15" \
    --curve "thigh_L=0:10,0.3:42,0.55:38,0.8:16,1:10" --curve "knee_L=0:12,0.3:55,0.55:48,0.8:18,1:12" --curve "thigh_R=0:-6,0.3:30,0.55:26,0.8:-4,1:-6" \
    --curve "knee_R=0:8,0.3:50,0.55:42,0.8:10,1:8" --curve "foot_L=0:0,1:0" --curve "foot_R=0:0,1:0" --set retarget.foot_lock=true --curve "head_yaw=0:0,1:0"
fi

if has crewrig; then
for role in ${ROLES:-ram crank load}; do
echo "== crew: rig ($role)"; T0=$(date +%s)
$B --python art/pipeline/rig_body.py -- \
    --body $V/crew_blue.glb --alt red=$V/crew_red.glb --sword none --height ${HEIGHT:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/$role/idle_clip.json \
    --clip walk=$OUT/motion/$role/walk_clip.json --clip attack=$OUT/motion/$role/attack_clip.json \
    --clip death=$OUT/motion/$role/death_clip.json \
    --out $V/crew_${role}_rig.blend --diag $OUT/previews/crew_${role}_diag --strip-frames 6 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|strip|clip)|Traceback|Error"
echo "   rig $role: $(( $(date +%s) - T0 ))s"
done
fi

if has engines; then
for E in $ENGINES; do
W=/trellis2/work/siege_$E; P=$W/prep
[ -f $T/work/siege_$E/shape/uvmesh.pt ] && [ -z "$REDO" ] || {
echo "== $E: shape from the side profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/${E}_right.png --out $W/shape --faces ${FACES:-60000})
echo "   shape: $(( $(date +%s) - T0 ))s"; }
# the springald's left view came out with its springs turned (not the right view's mirror): its texture pass leaves it out
VIEWS="--view right=$P/${E}_right.png --view front=$P/${E}_front.png --view back=$P/${E}_back.png"; MV="--view front=0 --view right=90 --view back=180"
[ "$E" != springald ] && { VIEWS="$VIEWS --view left=$P/${E}_left.png"; MV="$MV --view left=270"; }
echo "== $E: texture passes"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
    --raw $W/shape/raw.pt --out $W/tex $VIEWS)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex --raw $W/shape/raw.pt \
    --out $W/$E.glb --front-axis=${FA:--y} $MV --saturation 1.0 --value 1.0)
cp $T/work/siege_$E/$E.glb $V/
echo "   texture+merge: $(( $(date +%s) - T0 ))s"
done
fi

LEN_OF() { case $1 in ram) echo 9.5;; mangonel) echo 9.0;; springald) echo 8.0;; bombard) echo 7.0;; esac; }
CREW_OF() { case $1 in ram) echo "--crew ram=$V/crew_ram_rig.blend";; *) echo "--crew crank=$V/crew_crank_rig.blend --crew load=$V/crew_load_rig.blend";; esac; }
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
if has rig; then
for E in $ENGINES; do
echo "== $E: engine + crew rig (rig_siege.py)"; T0=$(date +%s)
$B --python art/pipeline/rig_siege.py -- --engine $E --body $V/$E.glb --length ${LENGTH:-$(LEN_OF $E)} $(CREW_OF $E) \
    --out $V/${E}_rig.blend --diag $OUT/previews/$E 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   rig $E: $(( $(date +%s) - T0 ))s"
done
fi
if has bake; then
# 6 frames a clip (docs/CASTLE_AGE.md: enough for an engine), the units' camera, light and scale (14.34 px/unit)
for E in $ENGINES; do
echo "== $E: bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/$E/sprites $OUT/$E/sprites@2x $OUT/$E/_tiles
mkdir -p $OUT/$E
C=${CELL:-200}
$B $V/${E}_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name $E --teams blue,red --clip idle=6:${CELL_IDLE:-$C} --clip walk=6:${CELL_WALK:-$C} \
    --clip attack=6:${CELL_ATTACK:-$C} --clip death=6:${CELL_DEATH:-$C} \
    --size 72 --supersample 2 --out $OUT/$E --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|margin|exceed|wrote|Traceback|Error"
echo "   bake $E: $(( $(date +%s) - T0 ))s"
done
fi
echo "DONE run_siege_v1 ($STAGES)"
