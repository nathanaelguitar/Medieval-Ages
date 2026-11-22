#!/bin/bash
# Bake a procedural ship (caravel / carrack) on the Spark inside the medieval-blender container. Run it inside spark-claim:
#   ~/bin/spark-claim -n 'medieval ships imperial' -d 'caravel bake' -m 16 -- bash ~/wt/ships_imp/art/pipeline/run_ship_bake.sh caravel
# Env: M (work dir, default ~/wt/ships_imp), PPU (10), SS (2), SAMPLES (160), MINS (160: floor without a denoiser), STATES, TEAMS, FRAMES (debug), OUTSUB, CPUS (12), ONLY.
set -e
SHIP=$1
M=${M:-$HOME/wt/ships_imp}; cd $M
OUT=art/out/${OUTSUB:-$SHIP}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; TEAMS=${TEAMS:-blue,red}
EXTRA=""
[ -n "$STATES" ] && EXTRA="$EXTRA --states $STATES"
[ -n "$FRAMES" ] && EXTRA="$EXTRA --frames $FRAMES"
[ -n "$ONLY" ] && EXTRA="$EXTRA --only $ONLY"
T0=$(date +%s)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work medieval-blender nice -n 10 blender --background \
  --python art/pipeline/bake_ship.py -- --model art/source/$SHIP/${SHIP}_model.py --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --min-samples ${MINS:-160} --teams $TEAMS $EXTRA
echo "bake: $(( $(date +%s) - T0 )) s"
