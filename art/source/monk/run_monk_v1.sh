#!/bin/bash
# Monk v1 (trained at the Monastery, Castle Age; docs/MONASTERY_RELICS.md) on the Spark, in its own copy of the repo
# pipeline (~/wt/monk), never in ~/medieval.
# Body   TRELLIS.2 from four Codex image-generation A-pose views in art/source/monk/gen (undyed brown wool habit to
#        mid-calf, hood down, tonsure, rope belt, sandals; a royal-blue SCAPULAR down the front and back = team cloth),
#        exactly the berserker recipe: python3 art/source/monk/red_views.py, then
#        M=~/wt/monk bash art/pipeline/trellis_units_v1.sh monk   (INF_SRC has `monk`; red views by recolour).
# Rig    rig_body.py through rig_monk.py (procedural ash staff, prayer book, reliquary), clips derived (derive_clip.py)
#        from the man-at-arms v4 clips, keyed by hand, no video:
#   idle    calm, the staff planted in the right hand, the left arm relaxed; breathing / a glance
#   walk    a soft, shortened stride (the habit hem) with the staff carried in the right hand, left arm swings a little
#   heal    stops, both hands raised to the chest with the prayer book held open, a slow lift-and-lower pulse (loop 1.6 s)
#   carry   (optional) the walk with both hands holding a reliquary at the chest (a monk carrying a relic)
#   death   the man-at-arms death; the staff is let go and falls beside him
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit); idle 12, walk 12, heal 12, carry 12, death 12.
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/monk/art/pipeline/
#   rsync -a --exclude refs art/source/monk/ spark:wt/monk/art/source/monk/
#   ssh spark '~/bin/spark-claim -n "medieval monk" -d "monk rig+bake" -m 16 -g -- bash ~/wt/monk/art/source/monk/run_monk_v1.sh'
#   STAGES=extract,rig ...     # clips + diag filmstrips only
set -e
M=${M:-$HOME/wt/monk}; cd $M
V4=$HOME/medieval/art/models/man_at_arms_v4; V=art/models/monk_v1; OUT=art/out/monk_v1
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.05}
BODY=${BODY:-$V/monk}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $V/alt $OUT/previews $OUT/motion
cp -n $V4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the staff hand: right hand at the hip, forearm a little forward, the staff vertical (the prop's dir is world +Z)
SU_R=${SU_R:-8}; SE_R=${SE_R:-28}; SY_R=${SY_R:-0}; SP=${SP:-90}
STAFF_R="--curve upperarm_R=0:$SU_R,1:$SU_R --curve elbow_R=0:$SE_R,1:$SE_R --curve arm_yaw_R=0:$SY_R,1:$SY_R --hand-pitch R=0:$SP,1:$SP"
REST_L="--curve upperarm_L=0:${RU_L:-8},1:${RU_L:-8} --curve elbow_L=0:${RE_L:-26},1:${RE_L:-26}"

if has extract; then
echo "== 1. clips (derived from the man-at-arms v4 clips; no video)"
# walk: shorter stride (the hem), right arm holds the staff still, left arm swings a little
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $STAFF_R \
    --scale thigh_R=${WTH:-0.72} --scale thigh_L=${WTH:-0.72} --scale knee_R=${WKN:-0.72} --scale knee_L=${WKN:-0.72} \
    --scale upperarm_L=${WSW:-0.8}
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $STAFF_R $REST_L
# heal: the idle stance held; both hands brought to the chest holding the book, a slow pulse: the book lifts a little
# (phase 0.5) as if offered, then settles. Hand pitch 90 = level forward, 180 = straight up.
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/heal_clip.json $ABS \
    --cycle ${HCYCLE:-1.6} --loop \
    --curve "upperarm_R=0:${HU:-30},0.5:${HU2:-60},1:${HU:-30}" --curve "elbow_R=0:${HE:-84},0.5:${HE2:-68},1:${HE:-84}" \
    --curve "arm_yaw_R=0:${HY:-22},0.5:${HY:-22},1:${HY:-22}" --hand-pitch "R=0:${HP:-100},0.5:${HP2:-118},1:${HP:-100}" \
    --curve "upperarm_L=0:${HUL:-30},0.5:${HUL2:-60},1:${HUL:-30}" --curve "elbow_L=0:${HEL:-84},0.5:${HEL2:-68},1:${HEL:-84}" \
    --curve "arm_yaw_L=0:${HYL:--22},0.5:${HYL:--22},1:${HYL:--22}" \
    --curve "torso=0:5,0.5:2,1:5"
# carry: the walk with both hands low at the chest holding the reliquary
python3 art/pipeline/derive_clip.py --base $OUT/motion/walk_clip.json --out $OUT/motion/carry_clip.json $ABS \
    --curve "upperarm_R=0:${CU:-32},1:${CU:-32}" --curve "elbow_R=0:${CE:-82},1:${CE:-82}" --curve "arm_yaw_R=0:${CY:-20},1:${CY:-20}" \
    --curve "upperarm_L=0:${CU:-32},1:${CU:-32}" --curve "elbow_L=0:${CE:-82},1:${CE:-82}" --curve "arm_yaw_L=0:${CYL:--20},1:${CYL:--20}" \
    --hand-pitch "R=0:${CP:-95},1:${CP:-95}"
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
BOOK=${BOOK:-size=0.62}
$B --python art/source/monk/rig_monk.py -- \
    --body ${BODY}_blue.glb --alt red=${BODY}_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip heal=$OUT/motion/heal_clip.json --clip carry=$OUT/motion/carry_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=monkstaff;as=staff_idle;bone=Biped_hand_R;clips=idle;at=idle:0;pos=${SPOS:-0,0,0};dir=0,0,1;edge=1,0,0;size=${SSIZE:-4.3};butt=${SBUTT:-2.34}" \
    --prop "name=monkstaff;as=staff_walk;bone=Biped_hand_R;clips=walk;at=walk:0;pos=${SPOS:-0,0,0};dir=0,0,1;edge=1,0,0;size=${SSIZE:-4.3};butt=${WBUTT:-2.05}" \
    --prop "name=monkstaff;as=staff_down;bone=Biped_hand_R;clips=death;at=death:0;pos=0,0,0;dir=0,0,1;edge=1,0,0;drop=${DROP:-0.12};fall=${FALL:-0.3};rest=${DOWN_POS:--1.1,0.2,0.08};restdir=${DOWN_DIR:-0.15,-1,0};restedge=${DOWN_EDGE:-1,0.15,0};size=${SSIZE:-4.3};butt=${SBUTT:-2.34}" \
    --prop "name=prayerbook;as=book;bone=Biped_hand_R;clips=heal;at=heal:0;pos=${BPOS:-0.15,0,-0.1};dir=${BDIR:-0,-0.35,0.94};edge=${BEDGE:-1,0,0};$BOOK" \
    --prop "name=reliquary;as=relic;bone=Biped_hand_R;clips=carry;at=carry:0;pos=${RPOS:-0.2,0,-0.4};dir=${RDIR:-1,0,0};edge=${REDGE:-0,0,1};size=0.7" \
    --out $V/monk_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/monk_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name monk --teams blue,red --clip idle=12:${CELL_IDLE:-80} --clip walk=12:${CELL_WALK:-80} \
    --clip heal=12:${CELL_HEAL:-80} --clip carry=12:${CELL_CARRY:-80} --clip death=12:${CELL_DEATH:-96} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=${BODY}_blue.glb" --mesh "red team=${BODY}_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name monk --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in heal carry death; do
    python3 art/pipeline/clip_contact.py --name monk --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk heal carry death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name monk --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "man_at_arms=$HOME/medieval/art/out/man_at_arms_v5/sprites@2x" --unit "villager_m=$HOME/medieval/art/out/villager_male_v1/sprites@2x" \
    --unit "monk=$OUT/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_monk_v1 ($STAGES)"
