#!/bin/bash
# Longbowman v1 (Castle Age: England's archers) on the Spark: TRELLIS.2 body (trellis_units_v1.sh longbow, run
# first; Codex views in art/source/longbow: a team surcoat with England's three gold lions passant guardant on the
# chest, over mail, the mail sleeves and coif showing, a kettle hat) on the archer v1 rig and clips (walk and death from
# the archer's Veo clips, the keyed idle; the shot is the archer's, nocked from the hip and aimed up: v2, below), the
# procedural longbow in the left hand.
# The lions are gold in both team bakes, so make_team_masks.py leaves them out of the team mask: a red (England)
# or a tinted army keeps gold lions on its own cloth.
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit).
#   cd ~/medieval && bash art/pipeline/run_longbow_v1.sh 2>&1 | tee art/out/longbow_v1/run.log
#   STAGES=rig bash art/pipeline/run_longbow_v1.sh       # diag filmstrips only
# Every Blender run takes the shared GPU lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
MP=$HOME/mp/bin/python
V=art/models/longbow_v1; OUT=art/out/longbow_v1
ARC=art/out/archer_v1/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,skin,rig,bake,previews}
AIM=${AIM:-30}     # degrees the draw is raised above the archer's level aim (v2, user: "aim upwards to get better range")
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n art/models/man_at_arms_v4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
cp $ARC/idle_clip.json $ARC/walk_clip.json $ARC/death_clip.json $OUT/motion/

if has extract; then
# v2 attack (user, 2026-10-19: "the longbow motion could be better ... ideally he should aim upwards to get better range";
# reference: art/source/longbow/video/gemini_longbow_shoot.mp4, the user's Gemini clip; a front/over-the-shoulder
# multi-shot, so it is a timing and pose reference, not tracked). The archer v1 shot (1.5 s, release at phase 0.5)
# with: the draw hand first reaching back to the arrow bag at the right hip to take and nock an arrow (0.04-0.13);
# then the whole draw raised by AIM degrees (both arms' absolute angles + the same offset, so the T of bow arm and
# draw arm turns up about the shoulders and the bow tilts back with the bow arm), rising as he draws, held through the
# loose and the follow-through, lowered with the bow; and a lean back from the waist into the high aim.
echo "== 1. attack clip (the archer's shot, nocked from the hip and aimed up $AIM deg)"
A=$AIM
python3 art/pipeline/derive_clip.py --base $ARC/attack_clip.json --out $OUT/motion/attack_clip.json \
    --add "upperarm_R=0:0,0.04:0,0.08:-22,0.13:0,1:0" --add "elbow_R=0:0,0.04:0,0.08:40,0.13:0,1:0" \
    --add "arm_yaw_R=0:0,0.04:0,0.08:-14,0.13:0,1:0" \
    --add "upperarm_L=0:0,0.14:$((A/4)),0.3:$((A*3/4)),0.38:$A,0.56:$A,0.68:$((A*4/5)),0.78:$((A/3)),1:0" \
    --add "upperarm_R=0:0,0.14:$((A/4)),0.3:$((A*3/4)),0.38:$A,0.56:$A,0.68:$((A*4/5)),0.78:$((A/3)),1:0" \
    --add "torso=0:0,0.3:-6,0.38:-10,0.56:-10,0.78:-3,1:0"
fi

if has skin; then
# TRELLIS paints bare skin a saturated orange (as on the archer); pull the skin hue band down. The band
# (hue 12-28, saturation-gated) sits below the lions' gold (hue ~40-50).
echo "== 1b. skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/longbow_${team}_merge.glb ] || cp $V/longbow_$team.glb $V/alt/longbow_${team}_merge.glb
    nice -n 10 $MP art/pipeline/recolor_glb.py --in $V/alt/longbow_${team}_merge.glb --out $V/longbow_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 \
        --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig (base .dae first: the bow is placed at its frame 1)"; T0=$(date +%s)
$B --python art/pipeline/rig_body.py -- \
    --body $V/longbow_blue.glb --alt red=$V/longbow_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=bow;bone=Biped_hand_L;pos=${BOW_POS:-0,-0.05,-0.1};dir=${BOW_DIR:-0,-0.22,1};edge=0,-1,0;size=4.0" \
    --out $V/longbow_rig.blend --diag $OUT/previews/rig_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/longbow_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name longbow --teams blue,red --clip idle=12:${CELL_IDLE:-72} --clip walk=12:${CELL_WALK:-72} \
    --clip attack=12:${CELL_ATTACK:-96} --clip death=12:${CELL_DEATH:-88} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=$V/longbow_blue.glb" --mesh "red team=$V/longbow_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name longbow --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name longbow --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name longbow --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "archer=art/out/archer_v1/sprites@2x" --unit "crossbow=art/out/crossbow_v1/sprites@2x" \
    --unit "longbow=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_longbow_v1 ($STAGES)"
