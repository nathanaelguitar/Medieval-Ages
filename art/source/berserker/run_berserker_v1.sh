#!/bin/bash
# Berserker v1 (Viking raiders' axeman; a Viking raid / later mercenary unit; owner request 2026-11-21, docs/OVERWORLD_DESIGN.md
# "Vikings / Nordic realm", inspiration art/source/concepts/vikings/inspiration_raiders.jpeg: the large central axeman)
# on the Spark, in its own copy of the repo pipeline (~/wt/berserker), never in ~/medieval.
# Body   TRELLIS.2 from four Gemini (agy) A-pose views in art/source/berserker/gen (nasal helm + mail aventail, wolf pelt,
#        mail hauberk under a dark green wool tunic, belt, bracers; royal-blue wool sash and wrist cuffs = team cloth), exactly
#        the man-at-arms v5 recipe: art/pipeline/trellis_units_v1.sh berserker (M=~/wt/berserker).
# Rig    rig_body.py through rig_berserker.py (a procedural Dane axe: ash shaft ~1.5 m, big bearded steel head, iron socket
#        collar), clips derived (derive_clip.py) from the man-at-arms v4 clips, keyed by hand, no video:
#   idle    the axe held two-handed across the body, head up and forward-left; breathing and a glance (man-at-arms idle)
#   walk    a jog (man-at-arms march) with the same two-handed low carry
#   attack  heavy two-handed chop: a short wind-up (the axe lifted back over the head), a diagonal overhead cut driven down
#           with the body (the man-at-arms lunge legs), follow-through low, back to the carry. 10 frames, 1.2 s, impact at 5.
#   death   the man-at-arms death; the axe is let go early and falls beside him.
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit); idle 12, walk 12, attack 10, death 12.
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/berserker/art/pipeline/
#   rsync -a --exclude refs --exclude 'gen/v?' --exclude 'gen/w_*' art/source/berserker/ spark:wt/berserker/art/source/berserker/
#   ssh spark '~/bin/spark-claim -n "medieval berserker" -d "berserker rig+bake" -m 10 -- bash ~/wt/berserker/art/source/berserker/run_berserker_v1.sh'
#   STAGES=extract,rig ...     # clips + diag filmstrips only
set -e
M=${M:-$HOME/wt/berserker}; cd $M
MP=$HOME/mp/bin/python
V4=$HOME/medieval/art/models/man_at_arms_v4; V=art/models/berserker_v1; OUT=art/out/berserker_v1
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
AX=${AX:-size=3.5;head=0.75}
BODY=${BODY:-$V/berserker}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $V/alt $OUT/previews $OUT/motion
cp -n $V4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the two-handed low carry (hand pitch 90 = level forward, 180 = straight up): the right hand at the right hip, the
# left hand ahead on the shaft across the body; the axe head up and forward-left
CU_R=${CU_R:-14}; CE_R=${CE_R:-42}; CY_R=${CY_R:--8}; CP=${CP:-125}
CU_L=${CU_L:-30}; CE_L=${CE_L:-48}; CY_L=${CY_L:--38}
CARRY_R="--curve upperarm_R=0:$CU_R,1:$CU_R --curve elbow_R=0:$CE_R,1:$CE_R --curve arm_yaw_R=0:$CY_R,1:$CY_R --hand-pitch R=0:$CP,1:$CP"
CARRY_L="--curve upperarm_L=0:$CU_L,1:$CU_L --curve elbow_L=0:$CE_L,1:$CE_L --curve arm_yaw_L=0:$CY_L,1:$CY_L"

if has extract; then
echo "== 1. clips (derived from the man-at-arms v4 clips; no video)"
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $CARRY_R $CARRY_L
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $CARRY_R $CARRY_L
# attack phases: 0 carry; 0.14 lifting; 0.26 the axe back over the head (wind-up top, leaning back); 0.38 starting down;
# 0.5 impact (arms extended, the head forward and down, the body driving forward); 0.64 follow-through low; 0.86 coming
# back; 1 carry.
python3 art/pipeline/derive_clip.py --base $MAA/attack_clip.json --out $OUT/motion/attack_clip.json $ABS \
    --cycle ${CYCLE:-1.2} --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:$CU_R,0.14:${WU1:-85},0.26:${WU:-160},0.38:${WU2:-140},0.45:110,0.5:${IU:-72},0.64:${FU:-36},0.86:${RU:-30},1:$CU_R" \
    --curve "elbow_R=0:$CE_R,0.14:90,0.26:${WE:-70},0.38:50,0.45:25,0.5:${IE:-12},0.64:${FE:-15},0.86:${RE:-70},1:$CE_R" \
    --curve "arm_yaw_R=0:$CY_R,0.26:${WY:-10},0.5:${IY:--10},0.64:${FY:--16},1:$CY_R" \
    --hand-pitch "R=0:$CP,0.14:${WP1:-180},0.26:${WP:-228},0.38:${WP2:-205},0.45:150,0.5:${IP:-80},0.64:${FP:-35},0.86:${RP:-100},1:$CP" \
    --curve "upperarm_L=0:$CU_L,0.14:85,0.26:${WUL:-150},0.38:130,0.45:104,0.5:${IUL:-68},0.64:${FUL:-36},0.86:30,1:$CU_L" \
    --curve "elbow_L=0:$CE_L,0.14:90,0.26:${WEL:-78},0.38:58,0.45:30,0.5:${IEL:-18},0.64:20,0.86:60,1:$CE_L" \
    --curve "arm_yaw_L=0:$CY_L,0.26:${WYL:--30},0.5:${IYL:--30},0.64:${FYL:--30},1:$CY_L" \
    --curve "chest_yaw=0:0,0.26:${WC:--22},0.38:-18,0.5:${IC:-16},0.64:${FC:-20},0.86:6,1:0" \
    --curve "pelvis_yaw=0:0,0.26:-8,0.5:6,0.64:8,0.86:2,1:0" \
    --curve "torso=0:6,0.26:${WT:-0},0.38:4,0.5:${IT:-22},0.64:${FT:-26},0.86:12,1:6"
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has skin; then
# TRELLIS tends to paint bare skin a saturated orange; pull the skin hue band down (as maa5), only if SKIN=1
if [ "${SKIN:-0}" = 1 ]; then
echo "== 1b. skin tone"; T0=$(date +%s)
for team in blue red; do
    [ -f $V/alt/berserker_${team}_merge.glb ] || cp $V/berserker_$team.glb $V/alt/berserker_${team}_merge.glb
    nice -n 10 $MP art/pipeline/recolor_glb.py --in $V/alt/berserker_${team}_merge.glb --out $V/berserker_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
# the axe's shaft direction (world; character faces -Y, +Z up) and where the edge points
CDIR=${CDIR:-0.55,-0.55,0.63}; CEDGE=${CEDGE:-0.35,-0.75,-0.55}
$B --python art/source/berserker/rig_berserker.py -- \
    --body ${BODY}_blue.glb --alt red=${BODY}_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=daneaxe;as=ax_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$AX" \
    --prop "name=daneaxe;as=ax_cut;bone=Biped_hand_R;clips=attack;at=attack:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=$CDIR;edge=$CEDGE;$AX" \
    --prop "name=daneaxe;as=ax_down;bone=Biped_hand_R;clips=death;at=death:0;along=${ALONG:-0.5};pos=${CPOS:-0,0,0};dir=${DDIR:-0.1,-0.5,0.86};edge=${DEDGE:-0,-0.86,-0.5};drop=${DROP:-0.12};fall=${FALL:-0.3};rest=${DOWN_POS:--1.1,0.2,0.08};restdir=${DOWN_DIR:-0.15,-1,0};restedge=${DOWN_EDGE:-1,0.15,0};$AX" \
    --out $V/berserker_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/berserker_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name berserker --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} \
    --clip attack=10:${CELL_ATTACK:-124} --clip death=12:${CELL_DEATH:-112} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=${BODY}_blue.glb" --mesh "red team=${BODY}_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name berserker --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name berserker --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name berserker --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=$HOME/medieval/art/out/man_at_arms_v5/sprites@2x" --unit "condottiero=$HOME/wt/condottiero/art/out/condottiero_v1/sprites@2x" \
    --unit "berserker=$OUT/sprites@2x" --unit "two_hander=$HOME/medieval/art/out/two_hander_v1/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_berserker_v1 ($STAGES)"
