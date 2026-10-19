#!/bin/bash
# Crossbowman v1 (Castle Age: every civ's archers but England's) on the Spark: TRELLIS.2 body
# (trellis_units_v1.sh crossbow, run first; Codex views in art/source/crossbow). The attack is tracked from
# the user's Gemini video (below); idle, walk and death are derived (derive_clip.py) from the archer v1
# clips with the arms keyed to the carry, and the crossbow is a procedural prop
# (rig_body.py kind `crossbow`) in the right hand, in three placements:
#   xbow_carry  idle, walk  held across the body in both hands, prod up by the left shoulder
#   xbow_aim    attack      placed at the loose (phase 0.125) levelled straight ahead at the right shoulder;
#                           the rest of the clip turns it with the right hand (nose down for the span)
#   xbow_down   death       as he is hit, let go at once (0.06 of the clip), lies beside him
# The reload is folded into the attack clip: one 2.0 s cycle = the crossbow's cooldown (ucdr: archer 1.5
# + 0.5), 16 frames, the loose at phase 0.125 (frame 2; the game phases the clip so the impact frame is
# on screen as the bolt leaves): aim -> loose -> recoil -> lower -> nose down, foot in the stirrup, stoop
# and span the string -> straighten up, lay a bolt -> raise -> aim.
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit).
#   cd ~/medieval && bash art/pipeline/run_crossbow_v1.sh 2>&1 | tee art/out/crossbow_v1/run.log
#   STAGES=extract,rig bash art/pipeline/run_crossbow_v1.sh     # iterate on the clips (diag filmstrips)
#   DRY=--dry-run STAGES=bake bash art/pipeline/run_crossbow_v1.sh   # cell margins only
# Every Blender run takes the shared GPU lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
V=art/models/crossbow_v1; OUT=art/out/crossbow_v1
ARC=art/out/archer_v1/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
XB=${XB:-size=2.1;span=0.95}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n art/models/man_at_arms_v4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the two-handed carry: right hand at the belly on the grip, left hand up at the chest on the fore-stock
CARRY="--curve upperarm_R=0:18,1:18 --curve elbow_R=0:62,1:62 --curve arm_yaw_R=0:${CY_R:-28},1:${CY_R:-28} \
 --curve upperarm_L=0:${CU_L:-30},1:${CU_L:-30} --curve elbow_L=0:${CE_L:-80},1:${CE_L:-80} --curve arm_yaw_L=0:${CY_L:-4},1:${CY_L:-4}"

if has extract; then
echo "== 1. clips (attack from the Gemini video; the rest derived)"
# walk: the archer's march with both arms keyed to the carry (the crossbow only rides the body's bob)
python3 art/pipeline/derive_clip.py --base $ARC/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $CARRY
# idle: the archer's idle stance (breathing, a glance aside) with the carry
python3 art/pipeline/derive_clip.py --base $ARC/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $CARRY
# attack (aim, loose, span, reload, raise): the user's Gemini side-view video (gemini_shoot_span_side.mp4,
# 10 s, facing right: aim 0-1.15 s, loose ~1.15 s, lower 2-3 s, foot in the stirrup and span 3.5-6 s,
# straighten and lay a bolt 6.5-8.5 s, raise and aim 9-9.5 s) tracked with MediaPipe and time-warped
# into one 2.0 s loop with the loose at phase 0.125. The right arm (near side, on the grip) and the left
# (on the fore-stock, then the string) are tracked; then derive_clip.py keys the right arm from the tracked
# values (the side plane cannot see the raised elbow, so the tracked aim holds the crossbow at arm's length:
# keyed tucked, butt at the shoulder; and the video's right hand lets go of the stock to lay the bolt, but
# the prop rides it), bridges a left-elbow glitch, and keys the crossbow's attitude: hand pitch
# (upperarm + elbow + wrist; 90 = levelled, 0 = nose straight down).
VID=art/source/crossbow/video/gemini_shoot_span_side.mp4
nice -n 10 $HOME/mp/bin/python art/pipeline/video_to_clip.py oneshot --video $VID \
    --start 0.5 --end 9.6 --facing right --model $HOME/mp/models/pose_landmarker_heavy.task \
    --keys 0.6=0,1.15=0.125,1.6=0.19,2.5=0.3,3.5=0.4,4.75=0.52,6.0=0.62,7.0=0.7,8.0=0.8,8.8=0.88,9.3=0.94 \
    --loop --cycle 2.0 --impact-phase 0.125 --samples 48 --smooth-s ${SMOOTH:-0.25} --far-arm track \
    --gain arm=1.0,crouch=${CROUCH:-1.2},foot=0.7,torso=1.0 \
    --phase-curve "arm_yaw_R=0:12,0.19:12,0.3:16,0.36:20,0.66:20,0.8:16,0.94:12,1:12" \
    --phase-curve "arm_yaw_L=0:-26,0.19:-26,0.3:-20,0.36:-26,0.66:-30,0.8:-24,0.94:-26,1:-26" \
    --phase-curve "chest_yaw=0:-14,0.19:-16,0.3:-8,0.36:0,0.66:0,0.8:-6,0.94:-14,1:-14" \
    --phase-curve "pelvis_yaw=0:-6,0.3:-4,0.36:0,0.66:0,0.8:-3,0.94:-6,1:-6" \
    --phase-curve "head_yaw=0:0,1:0" \
    --arm-mode absolute --shield-mode absolute --foot-lock --head-counter 0.5 \
    --out $OUT/motion/attack_tracked.json --previews $OUT/previews/motion_attack \
    2>&1 | grep -v -E "^(W0|I0|INFO|WARNING)"
python3 art/pipeline/derive_clip.py --base $OUT/motion/attack_tracked.json --out $OUT/motion/attack_clip.json \
    --bridge elbow_L=0.76:0.86 \
    --curve "upperarm_R=0:${AU:-30},0.125:${AU:-30},0.19:30,0.25:20,0.31:9,0.375:2,0.44:-8,0.5:-2,0.56:-10,0.625:-10,0.7:-12,0.8:0,0.88:16,0.94:${AU:-30},1:${AU:-30}" \
    --curve "elbow_R=0:${AE:-120},0.125:${AE:-120},0.19:116,0.25:85,0.31:62,0.375:45,0.44:44,0.5:${SE:-48},0.56:44,0.625:40,0.7:70,0.8:85,0.88:105,0.94:${AE:-120},1:${AE:-120}" \
    --hand-pitch "R=0:90,0.125:90,0.16:${KICK:-98},0.22:88,0.3:${LOW:-35},0.36:${NOSE:-14},0.62:${NOSE:-14},0.7:50,0.78:78,0.88:86,0.94:90,1:90"
# death: the archer's death (struck in the chest, stagger, knees buckle, falls on his back); the crossbow
# is let go at once (0.06) and falls beside him
cp $ARC/death_clip.json $OUT/motion/death_clip.json
fi

if has skin; then
# TRELLIS paints bare skin a saturated orange (as on the archer); pull the skin hue band down
echo "== 1b. skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/crossbow_${team}_merge.glb ] || cp $V/crossbow_$team.glb $V/alt/crossbow_${team}_merge.glb
    nice -n 10 $HOME/mp/bin/python art/pipeline/recolor_glb.py --in $V/alt/crossbow_${team}_merge.glb --out $V/crossbow_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 \
        --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
$B --python art/pipeline/rig_body.py -- \
    --body $V/crossbow_blue.glb --alt red=$V/crossbow_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=crossbow;as=xbow_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$XB" \
    --prop "name=crossbow;as=xbow_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;along=0.5;pos=${APOS:-0,0,0.06};dir=0,-1,0;edge=1,0,0;$XB" \
    --prop "name=crossbow;as=xbow_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};drop=${DROP:-0.06};fall=${FALL:-0.25};rest=${DOWN_POS:--1.0,0.3,0.1};restdir=${DOWN_DIR:-0.25,-1,0};restedge=1,0.25,0;$XB" \
    --out $V/crossbow_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-16} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/crossbow_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name crossbow --teams blue,red --clip idle=12:${CELL_IDLE:-80} --clip walk=12:${CELL_WALK:-80} \
    --clip attack=16:${CELL_ATTACK:-104} --clip death=12:${CELL_DEATH:-96} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=$V/crossbow_blue.glb" --mesh "red team=$V/crossbow_red.glb" 2>&1 | tail -1
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name crossbow --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name crossbow --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=art/out/man_at_arms_v4/sprites@2x" --unit "archer=art/out/archer_v1/sprites@2x" \
    --unit "pike=art/out/pike_v1/sprites@2x" --unit "crossbow=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_crossbow_v1 ($STAGES)"
