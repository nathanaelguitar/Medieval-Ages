#!/bin/bash
# Two-Handed Swordsman v1 (Castle Age: every civ's men-at-arms become one at III) on the Spark: TRELLIS.2 body
# (trellis_units_v1.sh twohand, run first; Codex views in art/source/two_hander: sallet, brigandine, team sleeves
# and skirt). No video: every clip is derived (derive_clip.py) from the man-at-arms v4 clips and keyed by hand,
# and the Zweihander is a procedural prop (rig_body.py kind `greatsword`, ~1.65 m) in the right hand, in three
# placements:
#   gs_carry  idle, walk  shouldered: the right hand in front of the right shoulder, the blade up and back over
#                         it (hand pitch 200: 180 = straight up); in the idle the left hand is on the grip too
#   gs_cut    attack      placed at the shouldered start of the cut (phase 0), so the same hand pitch = blade angle
#   gs_down   death       shouldered as he is hit, let go early (rig_body.py drop=), lies beside him
# Attack (user: "a big overhead or diagonal cut"): one 1.3 s cycle = the two-hander's swing (ucdr: 1.0 + 0.3),
# 12 frames, impact at phase 0.5 (frame 6): shouldered -> both hands lift the sword overhead, the blade dropping
# behind the head, the right shoulder drawn back (chest_yaw) -> a diagonal cut down and across, the body driving
# forward into the man-at-arms' lunge (his v4 attack legs) -> the blade low in front at the follow-through ->
# back to the shoulder. Keyed by hand; a Gemini/Veo side-view reference of the cut would let video_to_clip.py
# refine it.
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit), larger cells.
#   cd ~/medieval && bash art/pipeline/run_two_hander_v1.sh 2>&1 | tee art/out/two_hander_v1/run.log
#   STAGES=extract,rig bash art/pipeline/run_two_hander_v1.sh     # iterate on the clips (diag filmstrips)
#   BODY=art/models/man_at_arms_v4/man_at_arms STAGES=extract,rig ...  # key the clips on another body first
#   DRY=--dry-run STAGES=bake bash art/pipeline/run_two_hander_v1.sh   # cell margins only
# Every Blender run takes the shared GPU lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
V=art/models/twohand_v1; OUT=art/out/two_hander_v1
MAA=art/out/man_at_arms_v4/motion
BODY=${BODY:-$V/twohand}
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
GS=${GS:-size=3.85}
# rig_body.py is shared with other units' pipelines: make sure it has this unit's prop kinds
grep -q "kind == \"greatsword\"" art/pipeline/rig_body.py && grep -q "shape=kite" art/pipeline/rig_body.py || { echo "rig_body.py lacks the greatsword / kite props"; exit 1; }
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n art/models/man_at_arms_v4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the shouldered carry (hand pitch 200 = blade up and 20 deg back over the right shoulder): right hand in
# front of the shoulder; left hand on the grip below it (idle; the walk swings it)
CU_R=${CU_R:-30}; CE_R=${CE_R:-100}; CP=${CP:-200}
CARRY_R="--curve upperarm_R=0:$CU_R,1:$CU_R --curve elbow_R=0:$CE_R,1:$CE_R --curve arm_yaw_R=0:${CY_R:-6},1:${CY_R:-6} --hand-pitch R=0:$CP,1:$CP"
CARRY_L="--curve upperarm_L=0:${CU_L:-32},1:${CU_L:-32} --curve elbow_L=0:${CE_L:-88},1:${CE_L:-88} --curve arm_yaw_L=0:${CY_L:--34},1:${CY_L:--34}"

if has extract; then
echo "== 1. clips (derived; no video)"
# walk: the man-at-arms march, right arm keyed to the shouldered carry, the left arm swinging free (x1.8)
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $CARRY_R \
    --scale upperarm_L=${WSW:-1.8}
# idle: the man-at-arms idle (breathing, a glance aside), both hands on the shouldered sword
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $CARRY_R $CARRY_L
# attack: the man-at-arms v4 attack's legs, torso and lunge (feet planted) with both arms keyed. Phases:
# 0 shouldered, 0.25 overhead (wind-up top), 0.42 the cut half way, 0.5 impact (arms extended, blade forward
# and down), 0.62 follow-through low, 0.85 lifting back, 1 shouldered.
python3 art/pipeline/derive_clip.py --base $MAA/attack_clip.json --out $OUT/motion/attack_clip.json $ABS \
    --cycle ${CYCLE:-1.3} --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:$CU_R,0.12:${WU1:-90},0.25:${WU:-162},0.36:${WU2:-140},0.44:110,0.5:${IU:-72},0.62:${FU:-38},0.85:${RU:-30},1:$CU_R" \
    --curve "elbow_R=0:$CE_R,0.12:95,0.25:${WE:-75},0.36:55,0.44:25,0.5:${IE:-12},0.62:${FE:-15},0.85:${RE:-70},1:$CE_R" \
    --curve "arm_yaw_R=0:${CY_R:-6},0.25:${WY:-12},0.5:${IY:--10},0.62:${FY:--18},1:${CY_R:-6}" \
    --hand-pitch "R=0:$CP,0.12:${WP1:-238},0.25:${WP:-282},0.36:${WP2:-262},0.44:150,0.5:${IP:-80},0.62:${FP:-35},0.85:${RP:-120},1:$CP" \
    --curve "upperarm_L=0:${CU_L:-32},0.12:85,0.25:${WUL:-155},0.36:135,0.44:105,0.5:${IUL:-68},0.62:${FUL:-36},0.85:28,1:${CU_L:-32}" \
    --curve "elbow_L=0:${CE_L:-88},0.12:95,0.25:${WEL:-80},0.36:60,0.44:30,0.5:${IEL:-18},0.62:20,0.85:75,1:${CE_L:-88}" \
    --curve "arm_yaw_L=0:${CY_L:--34},0.25:${WYL:--30},0.5:${IYL:--30},0.62:${FYL:--30},1:${CY_L:--34}" \
    --curve "chest_yaw=0:0,0.25:${WC:--22},0.36:-18,0.5:${IC:-16},0.62:${FC:-20},0.85:6,1:0" \
    --curve "pelvis_yaw=0:0,0.25:-8,0.5:6,0.62:8,0.85:2,1:0" \
    --curve "torso=0:9,0.25:${WT:-2},0.36:4,0.5:${IT:-20},0.62:${FT:-24},0.85:14,1:9"
# death: the man-at-arms death (hit, stagger, buckle, fall back); the sword is let go early and falls beside him
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has skin; then
# TRELLIS paints bare skin a saturated orange (as on the archer); pull the skin hue band down
echo "== 1b. skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/twohand_${team}_merge.glb ] || cp $V/twohand_$team.glb $V/alt/twohand_${team}_merge.glb
    nice -n 10 $HOME/mp/bin/python art/pipeline/recolor_glb.py --in $V/alt/twohand_${team}_merge.glb --out $V/twohand_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 \
        --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
CDIR=${CDIR:--0.12,0.34,0.93}; CEDGE=${CEDGE:-0,-0.94,0.34}
$B --python art/pipeline/rig_body.py -- \
    --body ${BODY}_blue.glb --alt red=${BODY}_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=greatsword;as=gs_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$GS" \
    --prop "name=greatsword;as=gs_cut;bone=Biped_hand_R;clips=attack;at=attack:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$GS" \
    --prop "name=greatsword;as=gs_down;bone=Biped_hand_R;clips=death;at=death:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=${DDIR:-0.1,-0.5,0.86};edge=${DEDGE:-0,-0.86,-0.5};drop=${DROP:-0.12};fall=${FALL:-0.3};rest=${DOWN_POS:--1.1,0.2,0.08};restdir=${DOWN_DIR:-0.15,-1,0};restedge=0,0,1;$GS" \
    --out $V/twohand_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/twohand_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name two_hander --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} \
    --clip attack=12:${CELL_ATTACK:-124} --clip death=12:${CELL_DEATH:-112} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=${BODY}_blue.glb" --mesh "red team=${BODY}_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name two_hander --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name two_hander --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name two_hander --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=art/out/man_at_arms_v5/sprites@2x" --unit "two_hander=$OUT/sprites@2x" \
    --unit "pike=art/out/pike_v1/sprites@2x" --unit "longbow=art/out/longbow_v1/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_two_hander_v1 ($STAGES)"
