#!/bin/bash
# Viking longship v2 bake on the Spark (procedural model): art/source/longboat/README.md.
#   rsync -a art/source/longboat/ spark:wt/longboat2/art/source/longboat/ ; rsync -a art/pipeline/ spark:wt/longboat2/art/pipeline/
#   ssh -n spark '~/bin/spark-claim -n "medieval longboat v2" -d "longship bake" -m 16 -- bash ~/wt/longboat2/art/source/longboat/run_longboat_v2.sh' 2>&1 | tee run.log
# Env: OUT (art/out/longboat), PPU (10), SS (2), SAMPLES (160; this Blender has no denoiser), STATES, TEAMS, ONLY (state,dir,frame),
#      CPUS (docker --cpus), EXTRA (more bake flags).
set -e
M=${M:-$HOME/wt/longboat2}; cd $M
OUT=${OUT:-art/out/longboat}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; STATES=${STATES:-sail=8,row=8,beached=1}; TEAMS=${TEAMS:-blue,red}
[ -n "$ONLY" ] && EXTRA="$EXTRA --only $ONLY"
T0=$(date +%s)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work -w /work medieval-blender nice -n 10 blender --background \
  --python art/source/longboat/bake_longboat2.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --states $STATES --teams $TEAMS $EXTRA
echo "bake: $(( $(date +%s) - T0 )) s"
