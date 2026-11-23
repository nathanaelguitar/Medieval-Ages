#!/bin/bash
# Imperial siege sets (onager, ram_armoured, springald_elite) on the Spark, own dir ~/wt/imp_siege, queued with spark-claim, one engine per run (E=...):
#   ssh spark '~/bin/spark-claim -n "medieval imperial siege" -d "onager shape+texture" -m 16 -g -- env E=onager STAGES=shape,texture bash ~/wt/imp_siege/art/source/imperial_siege/run_imperial_siege.sh'
#   STAGES=rig   ...   STAGES=bake (OE_BAKE_CPU=1, no GPU)
# Process = the Siege Workshop's (art/pipeline/run_siege_v1.sh) with the trebuchet's concept step: Codex concept -> Codex magenta views of the engine alone
# (prompts/view_*), keyed by prep_magenta.py -> TRELLIS.2 body (shape from the side view, one texture pass) -> rig_siege.py (keys onager / ram_armoured /
# springald_elite; the Siege Workshop crewman rigs) -> bake_sprites.py (units' camera, light, 14.34 px/unit).
set -e
M=${M:-$HOME/wt/imp_siege}; cd $M
: ${E:?set E=onager|ram_armoured|springald_elite}
T=$HOME/trellis2
S=$HOME/medieval        # shipped inputs, read only: the Siege Workshop crew rigs
LOCK="flock $HOME/fasth3_promo.lock nice -n 10"
B="docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-14} -v $M:/work medieval-blender nice -n 10 blender --background"
STAGES=${STAGES:-prep,shape,texture,rig,bake}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/imp_siege; OUT=art/out/imp_siege/$E
W=/trellis2/work/imp_$E; P=$W/prep
mkdir -p $V $OUT/previews $T/work/imp_$E/prep
VIEWS_OF() { case $E in ram_armoured) echo "right left";; *) echo "right front back left";; esac; }
if has prep; then
python3 art/pipeline/prep_magenta.py --in art/source/imperial_siege/gen --out $OUT/prep $(for v in right front back left; do echo view_${E}_$v; done)
for v in right front back left; do cp $OUT/prep/view_${E}_$v.png $T/work/imp_$E/prep/$v.png; done
fi
if has shape; then
echo "== $E: shape from the side profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/right.png --out $W/shape --faces ${FACES:-80000})
echo "   shape: $(( $(date +%s) - T0 ))s"
fi
if has texture; then
echo "== $E: texture + merge"; T0=$(date +%s)
TV=""; MV=""; for v in $(VIEWS_OF); do TV="$TV --view $v=$P/$v.png"; case $v in right) a=90;; front) a=0;; back) a=180;; left) a=270;; esac; MV="$MV --view $v=$a"; done
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt --raw $W/shape/raw.pt --out $W/tex $TV)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex --raw $W/shape/raw.pt \
    --out $W/$E.glb --front-axis=${FA:--y} $MV --saturation 1.0 --value 1.0)
cp $T/work/imp_$E/$E.glb $V/
echo "   texture+merge: $(( $(date +%s) - T0 ))s"
fi
LEN_OF() { case $1 in ram_armoured) echo 10.5;; onager) echo 10.8;; springald_elite) echo 9.2;; esac; }
CREW_OF() { case $1 in ram_armoured) echo "--crew ram=$V/crew_ram_rig.blend";; *) echo "--crew crank=$V/crew_crank_rig.blend --crew load=$V/crew_load_rig.blend";; esac; }
if has rig; then
echo "== $E: engine + crew rig (rig_siege.py)"; T0=$(date +%s)
for r in ram crank load; do [ -f $V/crew_${r}_rig.blend ] || cp $S/art/models/siege_v1/crew_${r}_rig.blend $V/; done
$B --python art/pipeline/rig_siege.py -- --engine $E --body $V/$E.glb --length ${LENGTH:-$(LEN_OF $E)} $(CREW_OF $E) $RIGARGS \
    --out $V/${E}_rig.blend --diag $OUT/previews/$E 2>&1 | grep -E "^==|^   |Traceback|Error|File |line "
echo "   rig: $(( $(date +%s) - T0 ))s"
fi
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
if has bake; then
echo "== $E: bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
C=${CELL:-230}
$B $V/${E}_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name $E --teams blue,red --clip idle=6:${CELL_IDLE:-$C} --clip walk=6:${CELL_WALK:-$C} \
    --clip attack=${NATK:-6}:${CELL_ATTACK:-$C} --clip death=6:${CELL_DEATH:-$C} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY $LIGHT --contrast 0.35 ${BAKEARGS} 2>&1 | grep -E "^==|span|clip |prop|second|margin|exceed|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_imperial_siege $E ($STAGES)"
