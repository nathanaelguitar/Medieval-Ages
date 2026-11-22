#!/bin/bash
# Viking longboat v1 bake on the Spark (procedural model, no image-to-3D): art/source/longboat/README.md.
#   rsync -a art/source/longboat/ spark:wt/longboat/art/source/longboat/ (v1 lives in v1/ now) ; rsync -a art/pipeline/ spark:wt/longboat/art/pipeline/
#   ssh -n spark '~/bin/spark-claim -n "medieval longboat" -d "longboat bake" -m 16 -- bash ~/wt/longboat/art/source/longboat/v1/run_longboat_v1.sh' 2>&1 | tee run.log
# Env: PPU (10), SS (2), SAMPLES (160; this Blender has no denoiser), STATES, TEAMS, ONLY (state,dir,frame), CPU (docker --cpus).
set -e
M=${M:-$HOME/wt/longboat}; cd $M
OUT=art/out/longboat; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; STATES=${STATES:-sail=8,row=8,beached=1}; TEAMS=${TEAMS:-blue,red}
EXTRA=""; [ -n "$ONLY" ] && EXTRA="--only $ONLY"
T0=$(date +%s)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work medieval-blender nice -n 10 blender --background \
  --python art/source/longboat/v1/bake_longboat.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --states $STATES --teams $TEAMS $EXTRA
echo "bake: $(( $(date +%s) - T0 )) s"
