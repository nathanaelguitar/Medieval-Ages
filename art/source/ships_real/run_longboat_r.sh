#!/bin/bash
# Realistic longboat bake on the Spark (TRELLIS hull + procedural sail/oars/crew): inside spark-claim, own dir ~/wt/ships_real.
#   ~/bin/spark-claim -n 'medieval ships real' -d 'longboat_r bake' -m 16 -- bash ~/wt/ships_real/art/source/ships_real/run_longboat_r.sh
# Env: OUT, PPU (10), SS (2), SAMPLES (160), STATES, TEAMS, ONLY (debug tiles), HULL_FLIP/HULL_LEN/HULL_BEAM/HULL_WL/HULL_DY, CPUS (12).
set -e
M=${M:-$HOME/wt/ships_real}; cd $M
OUT=${OUT:-art/out/longboat_r}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; STATES=${STATES:-sail=8,row=8,beached=1}; TEAMS=${TEAMS:-blue,red}
EXTRA=""; [ -n "$ONLY" ] && EXTRA="--only $ONLY"; [ -n "$NOCLOTH" ] && EXTRA="$EXTRA --no-cloth"
cp -n ~/trellis2/work/ships_real/longboat/shape/body_gen.glb art/out/longboat_hull.glb 2>/dev/null || true
T0=$(date +%s)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 -e HULL_GLB=/work/art/out/longboat_hull.glb -e HULL_FLIP=${HULL_FLIP:-0} -e HULL_LEN=${HULL_LEN:-51} -e HULL_BEAM=${HULL_BEAM:-10.4} -e HULL_WL=${HULL_WL:-0.2} -e HULL_DY=${HULL_DY:-0} -e HULL_ZS=${HULL_ZS:-0.85} \
  --cpus ${CPUS:-12} -v $M:/work -w /work medieval-blender nice -n 10 blender --background \
  --python art/source/ships_real/bake_longboat_r.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --states $STATES --teams $TEAMS $EXTRA
echo "bake: $(( $(date +%s) - T0 )) s"
