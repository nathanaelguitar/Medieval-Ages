#!/bin/bash
# Portuguese Arcabuzeiro (arquebusier, unit key `arquebusier`; owner brief 2026-11-21, concept art
# art/source/concepts/arcabuzeiro/{arquebus_prop,mock_arquebus}.png) on the Spark.
# NO new body, NO new clips: the Mounted Hand Cannoneer on foot (`mhcf`, art/pipeline/run_hand_cannoneer_foot_v1.sh: the
# TRELLIS Spanish body art/models/hcrider_v1 standing, its footage-tracked aim / fire / reload attack clip, the
# crossbowman's idle / walk / death) is rigged again with ONE change: the straight-tiller hand cannon is replaced by a
# procedural matchlock arquebus (rig_arquebusier.py, kind `arquebus`: ~1.2 m, curved stock, serpentine lever, slow match,
# flash pan). Same hand attachment, same clips, same camera / lighting / 14.34 px/unit, same frame counts as mhcf:
# idle 12, walk 12, attack 16, death 12. The body (helmet, tunic with its team-colour panel) is the cannoneer's.
# Runs in its own copy of the pipeline on the Spark (~/wt/arquebusier), never in ~/medieval, queued with spark-claim:
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/arquebusier/art/pipeline/
#   rsync -a art/source/arquebusier/ spark:wt/arquebusier/art/source/arquebusier/
#   ssh spark '~/bin/spark-claim -n "medieval arquebusier" -d "arquebusier rig+bake" -m 16 -g -- \
#       bash ~/wt/arquebusier/art/source/arquebusier/run_arquebusier_v1.sh' 2>&1 | tee run.log
#   STAGES=rig ...     # rig + diag filmstrips only
set -e
M=${M:-$HOME/wt/arquebusier}; cd $M
S=$HOME/medieval        # shipped inputs (read only): the hand cannoneer's body and clips
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-inputs,rig,bake,previews}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/arquebusier_v1; OUT=art/out/arquebusier_v1; XB=$OUT/motion
mkdir -p $V $OUT/previews $XB
if has inputs; then
  cp $S/art/models/hcrider_v1/hcrider_blue.glb $S/art/models/hcrider_v1/hcrider_red.glb $V/
  cp $S/art/out/crossbow_v1/motion/{idle,walk,death}_clip.json $XB/
  cp $S/art/out/mhcf_v1/attack_clip.json $XB/attack_clip.json
  mkdir -p art/source/zeroad_clips; rsync -a $S/art/source/zeroad_clips/ art/source/zeroad_clips/
fi
AQ=${AQ:-size=3.1}
if has rig; then
echo "== arquebusier: rig"; T0=$(date +%s)
$B --python art/source/arquebusier/rig_arquebusier.py -- \
    --body $V/hcrider_blue.glb --alt red=$V/hcrider_red.glb --sword none --height ${H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$XB/idle_clip.json \
    --clip walk=$XB/walk_clip.json --clip attack=$XB/attack_clip.json --clip death=$XB/death_clip.json \
    --prop "name=arquebus;as=aq_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.7,-0.3,0.45};edge=${CEDGE:-0.54,0,-0.84};$AQ" \
    --prop "name=arquebus;as=aq_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;along=0.5;pos=${APOS:-0,0,0.06};dir=0,-1,0;edge=${AEDGE:--1,0,0};${AMIR:-mirror=1;}$AQ" \
    --prop "name=arquebus;as=aq_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.7,-0.3,0.45};edge=${CEDGE:-0.54,0,-0.84};drop=0.06;fall=0.25;rest=-1.0,0.3,0.1;restdir=0.25,-1,0;restedge=1,0.25,0;$AQ" \
    --out $V/arquebusier_rig.blend --diag $OUT/previews/rig_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake arquebusier"; T0=$(date +%s)
rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/arquebusier_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name arquebusier --teams blue,red --clip idle=12:${CELL_IDLE:-96} --clip walk=12:${CELL_WALK:-96} --clip attack=16:${CELL_ATTACK:-104} --clip death=12:${CELL_DEATH:-104} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
for clip in attack death; do python3 art/pipeline/clip_contact.py --name arquebusier --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png; done
fi
echo "DONE run_arquebusier_v1 ($STAGES)"
