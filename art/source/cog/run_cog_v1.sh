#!/bin/bash
# Hanseatic cog bake on the Spark (procedural model): art/source/cog/README.md.
#   bash art/source/cog/sync_cog.sh   # rsync into ~/wt/ships_cog (own directory)
#   ssh -n spark '~/bin/spark-claim -n "medieval ship cog" -d "cog bake" -m 16 -g -- bash ~/wt/ships_cog/art/source/cog/run_cog_v1.sh'
# Env: PPU (10), SS (2), SAMPLES (160; this Blender has no denoiser), STATES, TEAMS, ONLY (state,dir,frame), CPUS (docker --cpus), OUT.
set -e
M=${M:-$HOME/wt/ships_cog}; cd $M
OUT=${OUT:-art/out/cog}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; STATES=${STATES:-sail=8,moored=1}; TEAMS=${TEAMS:-blue,red}
EXTRA=""; [ -n "$ONLY" ] && EXTRA="--only $ONLY"
T0=$(date +%s)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work medieval-blender nice -n 10 blender --background \
  --python art/source/cog/bake_cog.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --states $STATES --teams $TEAMS $EXTRA
echo "bake: $(( $(date +%s) - T0 )) s"
