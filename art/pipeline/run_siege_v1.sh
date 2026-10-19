#!/bin/bash
# Siege Workshop engines v1 (Castle Age) on the Spark: the Ram, the Mangonel and the Springald, each a rigid engine with keyed parts
# plus a crew of 3-4 men built from ONE crewman body (docs/CASTLE_AGE.md, "The Siege Workshop"). Engine and crewman are generated
# SEPARATELY, as with the knight's horse and rider (one TRELLIS pass on both fuses them).
#   crew     Codex A-pose views on grey (art/source/siege/prompts/_crew_*.txt, from the user's crew sheets), the red views made from the
#            blue ones by turning the tunic red (art/source/siege/red_views.py); TRELLIS.2 like trellis_units_v1.sh (BiRefNet cut-outs,
#            shape from the blue front, a texture pass per team), kept here so the shared script is untouched.
#   engines  Codex views of each engine alone on flat magenta (prompts/_engine.txt + <engine>_<view>.txt, the 16-view crew sheets in
#            art/source/castle_age/ref attached), keyed on the Mac by prep_magenta.py into art/out/siege/prep and synced to
#            ~/trellis2/work/siege_<engine>/prep; one shape from the side profile (<engine>_right, the front toward +x of the image),
#            one texture pass (the engine has no team cloth: the crew's tunics and a procedural pennon carry the colour).
#   rsync -a art/pipeline/run_siege_v1.sh art/pipeline/rig_siege.py spark:medieval/art/pipeline/
#   rsync -a art/source/siege/ spark:medieval/art/source/siege/
#   for e in ram mangonel springald; do rsync -a art/out/siege/prep/${e}_*.png spark:trellis2/work/siege_$e/prep/; done
#   ssh spark 'cd ~/medieval && bash art/pipeline/run_siege_v1.sh 2>&1 | tee art/out/siege_v1/run.log'
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
T=$HOME/trellis2; HY=$HOME/hunyuan3d/.venv/bin/python
LOCK="flock $HOME/fasth3_promo.lock nice -n 10"
B="$LOCK docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
STAGES=${STAGES:-crew,engines}
ENGINES=${ENGINES:-ram mangonel springald}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/siege_v1; OUT=art/out/siege_v1
mkdir -p $V $OUT/previews $OUT/motion

if has crew; then
W=/trellis2/work/siege_crew; P=$W/prep; mkdir -p $T/work/siege_crew/prep
echo "== crew: cut-outs"; T0=$(date +%s)
names=""; for team in blue red; do for v in front back left right; do names="$names crew_${team}_apose_$v"; done; done
nice -n 10 $HY $T/prep_views.py --in $M/art/source/siege/gen --out $T/work/siege_crew/prep $names
echo "   prep: $(( $(date +%s) - T0 ))s"
echo "== crew: shape from the blue front"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/crew_blue_apose_front.png --out $W/shape --faces 40000)
echo "   shape: $(( $(date +%s) - T0 ))s"
for team in blue red; do
    echo "== crew: texture passes, $team"; T0=$(date +%s)
    (cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
        --raw $W/shape/raw.pt --out $W/tex_$team \
        --view front=$P/crew_${team}_apose_front.png --view back=$P/crew_${team}_apose_back.png \
        --view left=$P/crew_${team}_apose_left.png --view right=$P/crew_${team}_apose_right.png)
    (cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex_$team --raw $W/shape/raw.pt \
        --out $W/crew_$team.glb --view front=0 --view back=180 --view left=90 --view right=270 --front-axis=-y \
        --saturation 1.3 --value 1.1)
    cp $T/work/siege_crew/crew_$team.glb $V/
    echo "   texture+merge $team: $(( $(date +%s) - T0 ))s"
done
fi

if has engines; then
for E in $ENGINES; do
W=/trellis2/work/siege_$E; P=$W/prep
[ -f $T/work/siege_$E/shape/uvmesh.pt ] && [ -z "$REDO" ] || {
echo "== $E: shape from the side profile"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py shape --image $P/${E}_right.png --out $W/shape --faces ${FACES:-60000})
echo "   shape: $(( $(date +%s) - T0 ))s"; }
# the springald's left view came out with its springs turned (not the right view's mirror): its texture pass leaves it out
VIEWS="--view right=$P/${E}_right.png --view front=$P/${E}_front.png --view back=$P/${E}_back.png"; MV="--view front=0 --view right=90 --view back=180"
[ "$E" != springald ] && { VIEWS="$VIEWS --view left=$P/${E}_left.png"; MV="$MV --view left=270"; }
echo "== $E: texture passes"; T0=$(date +%s)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
    --raw $W/shape/raw.pt --out $W/tex $VIEWS)
(cd $T && $LOCK ./run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex --raw $W/shape/raw.pt \
    --out $W/$E.glb --front-axis=${FA:--y} $MV --saturation 1.0 --value 1.0)
cp $T/work/siege_$E/$E.glb $V/
echo "   texture+merge: $(( $(date +%s) - T0 ))s"
done
fi
echo "DONE run_siege_v1 ($STAGES)"
