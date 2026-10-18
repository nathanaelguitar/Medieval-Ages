#!/bin/bash
# Pikeman v1 (Castle Age) on the Spark: TRELLIS.2 body (trellis_units_v1.sh pike, run first), no
# video: every clip is derived (derive_clip.py) from the man-at-arms v4 clips and keyed, and the pike
# is a procedural prop (rig_body.py kind `pike`, ~1.7x his height) in three placements:
#   pike_up   walk          upright in the right hand (the hand at his side, butt clear of the ground)
#   pike_lvl  idle, attack  levelled forward ~9 deg up and 22 deg off the facing, two-handed: the braced stance
#   pike_down death         levelled in his hands as he is hit, let go at 0.24 of the clip, falls to the
#                           ground beside him (rig_body.py drop=; v1 had it lying there from frame 0)
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit), larger cells.
#   cd ~/medieval && bash art/pipeline/run_pike_v1.sh 2>&1 | tee art/out/pike_v1/run_pike_v1.log
#   STAGES=extract,rig bash art/pipeline/run_pike_v1.sh     # iterate on the clips (diag filmstrips)
#   DRY=--dry-run STAGES=bake bash art/pipeline/run_pike_v1.sh   # cell margins only
# Every Blender run takes the shared GPU lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
V=art/models/pike_v1; OUT=art/out/pike_v1
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
# v2 pike (weak-spot pass, 2026-10-17): a thicker, lighter haft (radius 0.12) and a 1.5x leaf head in
# pale, mostly dielectric steel (the metallic grey picked up the sky fill and read blue), so it reads at
# ~30 px; levelled ~9 deg up and yawed 22 deg off the facing (was 19 deg up, straight ahead: at the
# camera's 30 deg pitch a pike levelled toward the camera foreshortened to a stub)
PIKE=${PIKE:-radius=0.12;head=1.5;mats=v2}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n art/models/man_at_arms_v4/_cache/biped.glb $V/_cache/ 2>/dev/null || true

if has extract; then
echo "== 1. clips (derived; no video)"
# walk: the man-at-arms march; the pike hand's swing damped to 0.12 (the archer's bow arm is 0.3; a 7-unit pike magnifies any rock) so
# the upright pike only rocks; the left arm keeps the shield-arm swing (gain 0.3 in the retarget)
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json \
    --scale upperarm_R=0.12 --scale elbow_R=0.12
# idle = braced: left foot forward, knees bent, leaning into the pike (torso 12 deg), left shoulder
# leading (pelvis/chest yaw), both arms keyed absolute to a two-handed levelled grip: the right hand
# low by the hip, the left forward at chest height under the shaft. 3.6 s loop with two breaths
# and a small settle of the grip; feet planted.
python3 art/pipeline/derive_clip.py --base $OUT/motion/walk_clip.json --out $OUT/motion/idle_clip.json \
    --hold-phase 0 --cycle 3.6 --loop \
    --curve "thigh_L=0:22,1:22" --curve "knee_L=0:28,0.25:30,0.5:28,0.75:30,1:28" --curve "foot_L=0:0,1:0" \
    --curve "thigh_R=0:-14,1:-14" --curve "knee_R=0:8,0.25:10,0.5:8,0.75:10,1:8" --curve "foot_R=0:0,1:0" \
    --curve "torso=0:12,0.25:13.5,0.5:12,0.75:13.5,1:12" \
    --curve "pelvis_yaw=0:-12,1:-12" --curve "chest_yaw=0:-6,1:-6" \
    --curve "head_yaw=0:6,0.5:6,0.6:-6,0.75:-6,0.85:6,1:6" \
    --curve "upperarm_R=0:15,0.25:16,0.5:15,0.75:16,1:15" --curve "elbow_R=0:45,1:45" \
    --curve "upperarm_L=0:50,0.25:51.5,0.5:50,0.75:51.5,1:50" --curve "elbow_L=0:30,1:30" \
    --curve "arm_yaw_L=0:-14,1:-14" \
    --set retarget.arm_mode='"absolute"' --set retarget.shield_mode='"absolute"' \
    --set retarget.torso_mode='"absolute"' --set retarget.torso_ref=0 --set retarget.head_counter=0.7 \
    --set retarget.foot_lock=true
# attack: a two-handed thrust from the brace (phase 0 = the idle's phase 0, where pike_lvl is
# placed). 1.3 s = the pikeman's cooldown. wrist_R cancels the right forearm's pitch so the pike
# stays level. v2 (weak-spot pass): the anticipation is spread over frames 1-4 (a deeper draw back,
# root -0.25) and the drive over frames 4-6 (an extra key at 0.42 so frame 5 shows the pike half
# way, not 7% of the way), the lunge reaches +0.55 at the impact (0.5 = frame 6 of 12), held to frame
# 7, then recovered over frames 8-11.
python3 art/pipeline/derive_clip.py --base $OUT/motion/idle_clip.json --out $OUT/motion/attack_clip.json \
    --hold-phase 0 --cycle 1.3 --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:15,0.15:5.0,0.33:-10,0.42:25.8,0.5:55,0.62:55,1:15" \
    --curve "elbow_R=0:45,0.15:45.0,0.33:45,0.42:39.5,0.5:35,0.62:35,1:45" \
    --curve "wrist_R=0:0,0.15:5,0.33:12,0.42:-16.6,0.5:-40,0.62:-40,1:0" \
    --curve "upperarm_L=0:50,0.15:40.0,0.33:25,0.42:58.0,0.5:85,0.62:85,1:50" \
    --curve "elbow_L=0:30,0.15:33.2,0.33:38,0.42:21.5,0.5:8,0.62:8,1:30" \
    --curve "torso=0:12,0.15:8.8,0.33:4,0.42:15.0,0.5:24,0.62:24,1:12" \
    --curve "chest_yaw=0:-6,0.15:-8.4,0.33:-12,0.42:-2.1,0.5:6,0.62:6,1:-6" \
    --curve "thigh_L=0:22,0.15:20.8,0.33:19,0.42:26.1,0.5:32,0.62:32,1:22" \
    --curve "knee_L=0:28,0.15:26.8,0.33:25,0.42:33.2,0.5:40,0.62:40,1:28" \
    --curve "thigh_R=0:-14,0.15:-12.8,0.33:-11,0.42:-18.1,0.5:-24,0.62:-24,1:-14" \
    --curve "knee_R=0:8,0.15:9.2,0.33:11,0.42:7.1,0.5:4,0.62:4,1:8" \
    --curve "root_fwd=0:0,0.15:-0.1,0.33:-0.25,0.42:0.19,0.5:0.55,0.62:0.55,1:0" \
    --curve "head_yaw=0:6,1:6"
# death: the man-at-arms death as is (hit, stagger, buckle, fall back); v2: he holds the pike levelled
# as he is hit, lets go at 0.24 of the clip and it falls to the ground beside him (rig_body.py drop=)
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has skin; then
# TRELLIS paints bare skin a saturated orange (as on the archer); pull the skin hue band down
echo "== 1b. skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/pike_${team}_merge.glb ] || cp $V/pike_$team.glb $V/alt/pike_${team}_merge.glb
    nice -n 10 $HOME/mp/bin/python art/pipeline/recolor_glb.py --in $V/alt/pike_${team}_merge.glb --out $V/pike_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 \
        --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
$B --python art/pipeline/rig_body.py -- \
    --body $V/pike_blue.glb --alt red=$V/pike_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=pike;as=pike_up;bone=Biped_hand_R;clips=walk;grip=${UP_GRIP:-0.2};along=0.6;pos=${UP_POS:-0,0,0};dir=${UP_DIR:-0,0.06,1};edge=1,0,0;$PIKE" \
    --prop "name=pike;as=pike_lvl;bone=Biped_hand_R;clips=idle|attack;at=idle:0;grip=${LVL_GRIP:-0.3};along=0.6;pos=${LVL_POS:-0,0,0};dir=${LVL_DIR:-0.37,-0.916,0.156};edge=0,0,1;$PIKE" \
    --prop "name=pike;as=pike_down;bone=Biped_hand_R;clips=death;at=death:0;grip=${LVL_GRIP:-0.3};along=0.6;pos=${LVL_POS:-0,0,0};dir=${DEATH_DIR:-0.37,-0.916,0.156};edge=0,0,1;drop=${DROP:-0.24};fall=${FALL:-0.32};rest=${DOWN_POS:--1.05,0.2,0.07};restdir=${DOWN_DIR:-0.12,-1,0};restedge=0,0,1;$PIKE" \
    --out $V/pike_rig.blend --diag $OUT/previews/rig_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/pike_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name pike --teams blue,red --clip idle=12:${CELL_IDLE:-100} --clip walk=12:${CELL_WALK:-116} \
    --clip attack=12:${CELL_ATTACK:-124} --clip death=12:${CELL_DEATH:-116} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=$V/pike_blue.glb" --mesh "red team=$V/pike_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name pike --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name pike --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name pike --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=art/out/man_at_arms_v4/sprites@2x" --unit "archer=art/out/archer_v1/sprites@2x" \
    --unit "pike=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_pike_v1"
