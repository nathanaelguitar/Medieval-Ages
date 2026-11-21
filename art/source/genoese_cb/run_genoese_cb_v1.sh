#!/bin/bash
# Genoese Crossbowman with Pavise v1 (unit key genoese_cb; Italy's Castle Age crossbowman, owner brief 2026-11-21,
# concepts art/source/concepts/genoese_pavise/). NO new body: the shipped crossbowman body (crossbow_v1: blue
# surcoat, quilted sleeves, kettle hat) is reused, with a procedural PAVISE prop (rig_genoese.py kind `pavise`:
# tall board, ridge, red cross, iron rim, plank back with grip and a hinged stake) and his own animation set,
# because the crossbow rests ON the pavise rim and is never lowered between shots:
#   idle    kneels on the right knee behind the planted pavise, crossbow braced on the rim, alert, breathing, a glance
#   walk    the shipped crossbow march (crossbow carried across the body), the pavise slung on his back
#   attack  kneeling, aims over the rim, LOOSES at frame 2 (phase 1/6, same impact frame as the shipped crossbow),
#           recoil, cranks the string back (the crossbow only rocks on the rim; the head dips), lays a bolt, raises
#           to aim; 12 frames over a 2.0 s cycle (= the crossbow's cooldown, like the shipped 16-frame set)
#   death   from the braced kneel into the shipped crossbow death (hit, falls on his back); the crossbow is let go,
#           the pavise tips forward over its base and lies face down
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit). Runs in its own copy of the
# pipeline on the Spark (~/wt/genoese_cb), never in ~/medieval:
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/genoese_cb/art/pipeline/
#   rsync -a art/source/genoese_cb/ spark:wt/genoese_cb/art/source/genoese_cb/
#   ssh spark '~/bin/spark-claim -n "medieval genoese cb" -d "genoese rig+bake" -m 16 -g -- bash ~/wt/genoese_cb/art/source/genoese_cb/run_genoese_cb_v1.sh'
#   STAGES=clips,rig ...     # clips + diag filmstrips only
set -e
M=${M:-$HOME/wt/genoese_cb}; cd $M
MP=$HOME/mp/bin/python
XM=$HOME/medieval/art/models/crossbow_v1; V=art/models/genoese_cb_v1; OUT=art/out/genoese_cb_v1
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-clips,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
XB=${XB:-size=2.1;span=0.95}
PH=${PH:-2.3}; PW=${PW:-1.5}
PPOS=${PPOS:-0,-1.7,0}          # planted pavise: base centre in world (face toward -Y)
APOS=${APOS:-0,0,0}             # crossbow grip relative to the right hand at the aim
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $OUT/previews $OUT/motion
cp -n $HOME/medieval/art/models/man_at_arms_v4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
for team in blue red; do [ -f $V/genoese_$team.glb ] || cp $XM/crossbow_$team.glb $V/genoese_$team.glb; done

if has clips; then
echo "== 1. clips"
python3 art/source/genoese_cb/make_clips.py --xbow-motion $HOME/medieval/art/out/crossbow_v1/motion --out $OUT/motion
cp $HOME/medieval/art/out/crossbow_v1/motion/walk_clip.json $OUT/motion/walk_clip.json
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
$B --python art/source/genoese_cb/rig_genoese.py -- \
    --body $V/genoese_blue.glb --alt red=$V/genoese_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=pavise;as=pav_plant;bone=none;clips=idle|attack;pos=$PPOS;dir=0,0,1;edge=1,0,0;size=$PH;w=$PW;stake=1;stakex=${STAKEX:--0.5};plant=$PPOS" \
    --prop "name=pavise;as=pav_sling;bone=Biped_spine1;clips=walk;at=walk:0;along=0.5;pos=${SPOS:-0,0.6,-1.3};dir=${SDIR:-0,0.16,1};edge=-1,0,0;size=$PH;w=$PW;stake=0" \
    --prop "name=pavise;as=pav_down;bone=Biped_hip;clips=death;at=death:0;along=0.5;pos=0,0,0;dir=0,0,1;edge=1,0,0;size=$PH;w=$PW;stake=1;stakex=${STAKEX:--0.5};plant=$PPOS;drop=${PDROP:-0.18};fall=${PFALL:-0.5};rest=0,0,0;restdir=0,-1,0" \
    --prop "name=crossbow;as=xbow_carry;bone=Biped_hand_R;clips=walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$XB" \
    --prop "name=crossbow;as=xbow_rest;bone=none;clips=idle;pos=0,0,0;dir=0,-1,0;edge=-1,0,0;anchor=idle;apos=$APOS;adir=0,-1,0;aedge=-1,0,0;$XB" \
    --prop "name=crossbow;as=xbow_atk;bone=none;clips=attack;pos=0,0,0;dir=0,-1,0;edge=-1,0,0;anchor=attack;apos=$APOS;adir=0,-1,0;aedge=-1,0,0;anim=atk;$XB" \
    --prop "name=crossbow;as=xbow_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=$APOS;dir=0,-1,0;edge=-1,0,0;drop=${DROP:-0.08};fall=${FALL:-0.25};rest=${DOWN_POS:--1.2,0.4,0.1};restdir=${DOWN_DIR:-0.25,-1,0};restedge=1,0.25,0;$XB" \
    --out $V/genoese_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|anchor|keyed|wrote|   frame)|Traceback|Error|error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/genoese_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name genoese_cb --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} \
    --clip attack=12:${CELL_ATTACK:-104} --clip death=12:${CELL_DEATH:-112} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
for clip in attack death; do
    python3 art/pipeline/clip_contact.py --name genoese_cb --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name genoese_cb --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_genoese_cb_v1 ($STAGES)"
