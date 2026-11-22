#!/bin/bash
# Realistic cog bake on the Spark (TRELLIS hull incl. castles + procedural mast / rig; sail and flags from ship_sail_render.js with NOCLOTH=1).
#   ~/bin/spark-claim -n 'medieval ships real' -d 'cog_r bake' -m 16 -- bash ~/wt/ships_real/art/source/ships_real/run_cog_r.sh
# Env: OUT, PPU (10), SS (2), SAMPLES (128), STATES, TEAMS, ONLY (state,dir,frame), NOCLOTH, HULL_* (placement), CPUS.
set -e
M=${M:-$HOME/wt/ships_real}; cd $M
OUT=${OUT:-art/out/cog_r}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-128}; STATES=${STATES:-sail=8,moored=1}; TEAMS=${TEAMS:-blue,red}
EXTRA=""; [ -n "$ONLY" ] && EXTRA="--only $ONLY"; [ -n "$NOCLOTH" ] && EXTRA="$EXTRA --no-cloth"
cp -n ~/trellis2/work/ships_real/cog/shape/body_gen.glb art/out/cog_hull.glb 2>/dev/null || true
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 -e HULL_GLB=/work/art/out/cog_hull.glb -e HULL_FLIP=${HULL_FLIP:-0} -e HULL_LEN=${HULL_LEN:-46} -e HULL_BEAM=${HULL_BEAM:-15.5} -e HULL_WL=${HULL_WL:-0.17} -e HULL_DY=${HULL_DY:-0} -e HULL_ZS=${HULL_ZS:-0.54} \
  --cpus ${CPUS:-12} -v $M:/work -w /work medieval-blender nice -n 10 blender --background \
  --python art/source/ships_real/bake_cog_r.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --states $STATES --teams $TEAMS $EXTRA
