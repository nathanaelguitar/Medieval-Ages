#!/bin/bash
# Long Swordsman v1 (Castle Age, III: men-at-arms become Long Swordsmen; owner, 2026-10-20) on the Spark: TRELLIS.2 body
# (trellis_units_v1.sh longsword, run first; Codex views in art/source/longsword: a great helm over a mail coif, a mail
# hauberk over a padded gambeson, mail chausses, a plain team surcoat; about 1250-1300) on the man-at-arms v4/v5 rig and
# clips exactly (walk, attack and death from the v4 Veo clips, the keyed idle; idle 12, walk 12, attack 10, death 12),
# a longer hand-and-a-half sword (the v4 procedural sword, 2.7 long with a 0.5 grip: rig_body.py --sword-grip) and a
# smaller heater shield (rig_body.py kind heater, size 1.6, a team-colour face) where the v4 shield was. Set longsword,
# chosen in dirSet() for the Long Swordsman.
# Baked with the v4 camera / lighting / contrast / scale (14.34 px/unit).
#   cd ~/medieval && bash art/pipeline/run_longsword_v1.sh 2>&1 | tee art/out/longsword_v1/run.log
#   STAGES=rig bash art/pipeline/run_longsword_v1.sh             # diag filmstrips only
# Every Blender run takes the shared GPU lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
MP=$HOME/mp/bin/python
V4=art/models/man_at_arms_v4; V=art/models/longsword_v1; OUT=art/out/longsword_v1
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-skin,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
KITE=${KITE:-size=1.6;teamk=0.6;smooth=1}   # a smaller heater than the Feudal kite; placement as the man-at-arms v5 kite (v4 shield: 2.1 tall, at the same spot (hand_L head + 0.35,-0.15,-0.3 at the base frame); face turned to -0.2,-0.98,0 (v4: 0.35,-0.94), or the idle shows it edge-on at d0-d1; the team face darkened (teamk) and smooth-shaded
# rig_body.py is shared with other units' pipelines: make sure it has this unit's prop kinds
grep -q "kind == \"greatsword\"" art/pipeline/rig_body.py && grep -q "shape=kite" art/pipeline/rig_body.py || { echo "rig_body.py lacks the greatsword / kite props"; exit 1; }
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n $V4/_cache/*.glb $V/_cache/ 2>/dev/null || true
cp art/out/man_at_arms_v4/motion/*_clip.json $OUT/motion/

if has skin; then
echo "== 1b. skin tone"; T0=$(date +%s)
mkdir -p $V/alt
for team in blue red; do
    [ -f $V/alt/longsword_${team}_merge.glb ] || cp $V/longsword_$team.glb $V/alt/longsword_${team}_merge.glb
    nice -n 10 $MP art/pipeline/recolor_glb.py --in $V/alt/longsword_${team}_merge.glb --out $V/longsword_$team.glb \
        --hue 12,28 --feather 4 --target-hue 20 --sat-mul ${SKIN_SAT:-0.62} --sat-min 0 --val-mul 1.0 --val-max 1.0 \
        --mask-sat 0.42,0.58 --mask-sat-max 0.70,0.82 \
        --preview $OUT/previews/skin_recolor_$team.png
done
echo "   skin: $(( $(date +%s) - T0 ))s"
fi

if has rig; then
echo "== 2. rig (base .dae first: the sword is placed at its frame 1)"; T0=$(date +%s)
$B --python art/pipeline/rig_body.py -- \
    --body ${BODY:-$V/longsword}_blue.glb --alt red=${BODY:-$V/longsword}_red.glb \
    --clip base=art/source/zeroad_clips/biped/infantry/swordsman/idle_relax_shield_01.dae \
    --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --sword-length ${SWL:-2.7} --sword-grip ${SWG:-0.5} --sword-blade-w 0.12 --sword-guard-w 0.46 --sword-dir 0,0.15,-1 \
    --prop "name=heater;as=kite;bone=Biped_hand_L;along=0;pos=${SH_POS:-0.35,-0.15,-0.3};dir=${SH_DIR:-0,0,1};edge=${SH_EDGE:-0.98,-0.2,0};$KITE" \
    --out $V/longsword_rig.blend --diag $OUT/previews/rig_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/longsword_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name longsword --teams blue,red --clip idle=12:${CELL_IDLE:-72} --clip walk=12:${CELL_WALK:-72} \
    --clip attack=10:${CELL_ATTACK:-96} --clip death=12:${CELL_DEATH:-88} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|sword tip|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=$V/longsword_blue.glb" --mesh "red team=$V/longsword_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name longsword --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name longsword --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name longsword --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_longsword_v1 ($STAGES)"
