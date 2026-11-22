#!/bin/bash
# Bake a ship WITHOUT cloth for the runtime sails (ios/WebGame/ship_sail_render.js): base tiles, front tiles, sail_js anchors.
#   ~/bin/spark-claim -n 'medieval ship sails' -d 'caravel sail-less bake' -m 16 -- bash ~/wt/sails_js/art/pipeline/run_ship_nocloth.sh caravel
# Tiles already in art/out/<ship>/_tiles are kept (copy the moored / fire tiles and the shadow tiles of the earlier bake there first:
# the canvas is the same, so only the cloth clips' base and front tiles are rendered).
# Env: M (work dir, default ~/wt/sails_js), PPU (10), SS (2), SAMPLES (160), STATES, TEAMS, FRAMES (caravel / carrack: debug frame list), OUTSUB, CPUS (12).
set -e
SHIP=$1
M=${M:-$HOME/wt/sails_js}; cd $M
OUT=art/out/${OUTSUB:-$SHIP}; mkdir -p $OUT
PPU=${PPU:-10}; SS=${SS:-2}; SAMPLES=${SAMPLES:-160}; TEAMS=${TEAMS:-blue,red}
EXTRA="--no-cloth"
[ -n "$STATES" ] && EXTRA="$EXTRA --states $STATES"
T0=$(date +%s)
if [ "$SHIP" = cog ]; then
  docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work medieval-blender nice -n 10 blender --background \
    --python art/source/cog/bake_cog.py -- --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --teams $TEAMS $EXTRA
else
  [ -n "$FRAMES" ] && EXTRA="$EXTRA --frames $FRAMES"
  docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e OE_BAKE_CPU=1 --cpus ${CPUS:-12} -v $M:/work medieval-blender nice -n 10 blender --background \
    --python art/pipeline/bake_ship.py -- --model art/source/$SHIP/${SHIP}_model.py --out $OUT --ppu $PPU --ss $SS --samples $SAMPLES --min-samples ${MINS:-160} --teams $TEAMS $EXTRA
fi
echo "bake: $(( $(date +%s) - T0 )) s"
