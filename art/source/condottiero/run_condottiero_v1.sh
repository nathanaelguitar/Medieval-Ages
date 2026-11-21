#!/bin/bash
# Condottiero v1 (Italy's elite mercenary captain; owner plan change 2026-11-21, docs/OVERWORLD_DESIGN.md "Condottiero
# plan change", inspiration art/source/concepts/condottiero/inspiration_steel_captain.jpeg) on the Spark.
# NO new body: the steel full-harness man-at-arms body of the October pipeline (art/models/man_at_arms_v4: kettle-hat
# sallet, plate arms and legs, breastplate under a parti-coloured tabard) is reused. Its difference is the ANIMATION
# and the sword:
#   sword   rig_condottiero.py kind `bastard`: a long hand-and-a-half sword (~1.3 m), straight cross-guard, big gilt
#           wheel pommel; no shield, no buckler.
#   idle    the man-at-arms idle; the sword resting back on the RIGHT SHOULDER in the right hand alone (the blade
#           sloping up and back over the shoulder), the left arm relaxed at his side.
#   walk    the man-at-arms march with the same one-handed shoulder carry; the left arm swings free.
#   attack  heavier and deliberate: a short wind-up off the shoulder (the left hand joins the grip), a two-handed
#           overhead chop driven down with the body (the man-at-arms attack's lunge legs), the blade low in front,
#           back onto the shoulder. 10 frames, 1.2 s, impact at frame 5.
#   death   the man-at-arms death; the sword is let go early and falls beside him.
# Colour: the tabard's undyed half is turned black (recolor_glb.py), the team half stays the team colour (masks).
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit); idle 12, walk 12, attack 10,
# death 12 frames.
# Runs in its own copy of the repo pipeline on the Spark (~/wt/condottiero), never in ~/medieval:
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/condottiero/art/pipeline/
#   rsync -a art/source/condottiero/ spark:wt/condottiero/art/source/condottiero/
#   ssh spark '~/bin/spark-claim -n "medieval condottiero" -d "condottiero rig+bake" -m 10 -- \
#       bash ~/wt/condottiero/art/source/condottiero/run_condottiero_v1.sh' 2>&1 | tee run.log
#   STAGES=extract,rig ...     # clips + diag filmstrips only
set -e
M=${M:-$HOME/wt/condottiero}; cd $M
MP=$HOME/mp/bin/python
V4=$HOME/medieval/art/models/man_at_arms_v4; V=art/models/condottiero_v1; OUT=art/out/condottiero_v1
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
DRY=${DRY:-}
SW=${SW:-size=3.05}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $V/alt $OUT/previews $OUT/motion
cp -n $V4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
for team in blue red; do [ -f $V/alt/maa4_$team.glb ] || cp $V4/man_at_arms_$team.glb $V/alt/maa4_$team.glb; done

ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the one-handed shoulder carry: right hand in front of the right shoulder, elbow down, hand pitch CP
# (90 = level forward, 180 = straight up): ~235 lays the blade back over the shoulder at ~35 deg above level
CU_R=${CU_R:-2}; CE_R=${CE_R:-115}; CP=${CP:-235}; CY_R=${CY_R:-4}
CARRY_R="--curve upperarm_R=0:$CU_R,1:$CU_R --curve elbow_R=0:$CE_R,1:$CE_R --curve arm_yaw_R=0:$CY_R,1:$CY_R --hand-pitch R=0:$CP,1:$CP"
REST_L="--curve upperarm_L=0:${RU_L:-8},1:${RU_L:-8} --curve elbow_L=0:${RE_L:-28},1:${RE_L:-28}"

if has extract; then
echo "== 1. clips (derived from the man-at-arms v4 clips; no video)"
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $CARRY_R \
    --scale upperarm_L=${WSW:-1.5}
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $CARRY_R $REST_L
# attack phases: 0 shouldered; 0.18 the short wind-up (sword lifted off the shoulder above the head, the left hand
# on the grip, leaning back); 0.34 the blade high, starting down; 0.5 impact (arms extended, blade forward-down,
# the body driving forward); 0.66 follow-through low; 0.84 lifting back; 1 shouldered.
python3 art/pipeline/derive_clip.py --base $MAA/attack_clip.json --out $OUT/motion/attack_clip.json $ABS \
    --cycle ${CYCLE:-1.2} --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:$CU_R,0.18:${WU:-128},0.34:${WU2:-120},0.44:95,0.5:${IU:-70},0.66:${FU:-36},0.84:${RU:-40},1:$CU_R" \
    --curve "elbow_R=0:$CE_R,0.18:${WE:-78},0.34:45,0.44:22,0.5:${IE:-10},0.66:${FE:-14},0.84:${RE:-90},1:$CE_R" \
    --curve "arm_yaw_R=0:$CY_R,0.18:${WY:--14},0.34:-14,0.5:-12,0.66:-14,1:$CY_R" \
    --hand-pitch "R=0:$CP,0.18:${WP:-262},0.34:${WP2:-205},0.44:140,0.5:${IP:-78},0.66:${FP:-32},0.84:${RP:-160},1:$CP" \
    --curve "upperarm_L=0:${RU_L:-8},0.12:60,0.18:${WUL:-122},0.34:115,0.44:92,0.5:${IUL:-66},0.66:${FUL:-34},0.84:20,1:${RU_L:-8}" \
    --curve "elbow_L=0:${RE_L:-28},0.12:70,0.18:${WEL:-84},0.34:52,0.44:28,0.5:${IEL:-16},0.66:20,0.84:35,1:${RE_L:-28}" \
    --curve "arm_yaw_L=0:0,0.12:-30,0.18:${WYL:--48},0.34:-46,0.5:-40,0.66:-40,0.84:-12,1:0" \
    --curve "chest_yaw=0:0,0.18:${WC:--12},0.5:${IC:-8},0.66:10,0.84:4,1:0" \
    --curve "pelvis_yaw=0:0,0.18:-5,0.5:4,0.66:5,1:0" \
    --curve "torso=0:6,0.18:${WT:--2},0.34:4,0.5:${IT:-22},0.66:${FT:-26},0.84:12,1:6"
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has skin; then
# the tabard's undyed (tan) half -> black velvet; the saturated rust leather and the team half are outside the mask
echo "== 1b. tabard recolour"; T0=$(date +%s)
for team in blue red; do
    nice -n 10 $MP art/pipeline/recolor_glb.py --in $V/alt/maa4_$team.glb --out $V/condottiero_$team.glb \
        --hue ${TH:-18,36} --feather 6 --target-hue 30 --sat-mul 0.25 --sat-min 0 --val-mul ${TV:-0.2} --val-max 1.0 \
        --mask-sat ${TS:-0.30,0.36} --mask-sat-max ${TSM:-0.55,0.62} \
        --preview $OUT/previews/tabard_recolor_$team.png
done
echo "   recolour: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
CDIR=${CDIR:-0.3,0.78,0.55}; CEDGE=${CEDGE:-0,-0.55,0.78}
$B --python art/source/condottiero/rig_condottiero.py -- \
    --body ${BODY:-$V/condottiero}_blue.glb --alt red=${BODY:-$V/condottiero}_red.glb --sword none \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=bastard;as=bs_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$SW" \
    --prop "name=bastard;as=bs_cut;bone=Biped_hand_R;clips=attack;at=attack:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$SW" \
    --prop "name=bastard;as=bs_down;bone=Biped_hand_R;clips=death;at=death:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=${DDIR:-0.1,-0.5,0.86};edge=${DEDGE:-0,-0.86,-0.5};drop=${DROP:-0.12};fall=${FALL:-0.3};rest=${DOWN_POS:--1.1,0.2,0.08};restdir=${DOWN_DIR:-0.15,-1,0};restedge=${DOWN_EDGE:-1,0.15,0};$SW" \
    --out $V/condottiero_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/condottiero_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name condottiero --teams blue,red --clip idle=12:${CELL_IDLE:-88} --clip walk=12:${CELL_WALK:-88} \
    --clip attack=10:${CELL_ATTACK:-112} --clip death=12:${CELL_DEATH:-104} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=$V/condottiero_blue.glb" --mesh "red team=$V/condottiero_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name condottiero --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name condottiero --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name condottiero --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=$HOME/medieval/art/out/man_at_arms_v5/sprites@2x" --unit "condottiero=$OUT/sprites@2x" \
    --unit "two_hander=$HOME/medieval/art/out/two_hander_v1/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_condottiero_v1 ($STAGES)"
