#!/bin/bash
# Trebuchet (Imperial Age siege engine) on the Spark, in its OWN dir ~/wt/trebuchet (never another agent's), queued with spark-claim:
#   bash art/source/trebuchet/sync_spark.sh
#   ssh spark '~/bin/spark-claim -n "medieval trebuchet" -d "trebuchet frame shape+texture" -m 16 -g -- env STAGES=shape,texture bash ~/wt/trebuchet/art/source/trebuchet/run_trebuchet_v1.sh'
#   STAGES=rig ...   (+ DIAG filmstrips)   STAGES=bake ...   (CPU Cycles: OE_BAKE_CPU=1)
# Process = the other units': concept (owner reference -> Codex clean sheet, art/source/concepts/trebuchet) -> Codex magenta views of the FRAME
# only (art/source/trebuchet/prompts/frame_*.txt) keyed on the Mac by prep_magenta.py -> TRELLIS.2 frame body (shape from the side view, one
# texture pass) -> rig_trebuchet.py (frame cut into body + wheels; procedural arm, hinged box counterweight, rope sling, winch cable, pennon;
# the Siege Workshop crewman x3) -> bake_sprites.py (units' camera, light and 14.34 px/unit) -> post / masks / install (see README.md).
set -e
M=${M:-$HOME/wt/trebuchet}; cd $M
T=$HOME/trellis2
S=$HOME/medieval        # shipped inputs, read only: the Siege Workshop crew rigs
LOCK="flock $HOME/fasth3_promo.lock nice -n 10"
B="docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-14} -v $M:/work medieval-blender nice -n 10 blender --background"
STAGES=${STAGES:-shape,texture,rig,bake}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/trebuchet_v1; OUT=art/out/${OUTSUB:-trebuchet_v1}
W=/trellis2/work/treb_frame; P=$W/prep
mkdir -p $V $OUT/previews
if has shape; then
echo "== frame: shape from the side profile"; T0=$(date +%s)
mkdir -p $T/work/treb_frame/prep
cp $M/art/out/trebuchet_v1/prep/frame_*.png $T/work/treb_frame/prep/
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/frame_right.png --out $W/shape --faces ${FACES:-80000})
echo "   shape: $(( $(date +%s) - T0 ))s"
fi
if has texture; then
echo "== frame: texture + merge"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
    --raw $W/shape/raw.pt --out $W/tex --view right=$P/frame_right.png --view front=$P/frame_front.png --view left=$P/frame_left.png)   # the back view came out on white, not magenta: left out (as the springald's left was)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex --raw $W/shape/raw.pt \
    --out $W/frame.glb --front-axis=${FA:--y} --view front=0 --view right=90 --view left=270 --saturation 1.0 --value 1.0)
cp $T/work/treb_frame/frame.glb $V/
echo "   texture+merge: $(( $(date +%s) - T0 ))s"
fi
if has rig; then
echo "== trebuchet: frame + moving parts + crew rig"; T0=$(date +%s)
for r in crank load; do [ -f $V/crew_${r}_rig.blend ] || cp $S/art/models/siege_v1/crew_${r}_rig.blend $V/; done
$B --python art/pipeline/rig_trebuchet.py -- --body $V/frame.glb --length ${LENGTH:-11} ${RIGARGS:---no-wheels --axle=-0.9,9.3} \
    --crew crank=$V/crew_crank_rig.blend --crew load=$V/crew_load_rig.blend \
    --out $V/${RIGNAME:-trebuchet_rig}.blend --diag $OUT/previews/treb 2>&1 | grep -E "^==|^   |Traceback|Error|File |line "
echo "   rig: $(( $(date +%s) - T0 ))s"
fi
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
if has bake; then
echo "== trebuchet: bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
C=${CELL:-340}; CELL_FIRE=${CELL_FIRE:-480}; CELL_DEATH=${CELL_DEATH:-480}; CELL_WIND=${CELL_WIND:-380}
$B $V/${RIGNAME:-trebuchet_rig}.blend --python art/pipeline/bake_sprites.py -- \
    --name trebuchet --teams blue,red --clip fire=16:${CELL_FIRE:-$C} --clip wind=${NWIND:-12}:${CELL_WIND:-$C} --clip idle=${NIDLE:-6}:${CELL_IDLE:-$C} \
    --clip move=${NMOVE:-8}:${CELL_MOVE:-$C} --clip death=${NDEATH:-12}:${CELL_DEATH:-$C} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY $LIGHT --contrast 0.35 ${BAKEARGS} 2>&1 | grep -E "^==|span|clip |prop|second|margin|exceed|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_trebuchet_v1 ($STAGES)"
