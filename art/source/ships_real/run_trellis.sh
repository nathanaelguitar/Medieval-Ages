#!/bin/bash
# TRELLIS.2 hull bodies for the realistic ships (on the Spark, inside spark-claim -g): key the concept, then `shape` (body_gen.glb + uvmesh.pt).
#   ~/bin/spark-claim -n 'medieval ships real' -d 'trellis hulls' -m 40 -g -- bash ~/wt/ships_real/art/source/ships_real/run_trellis.sh longboat cog
set -e
H=$HOME/wt/ships_real/art/source/ships_real; W=$HOME/trellis2/work/ships_real
for s in "$@"; do
  mkdir -p $W/$s
  $HOME/mp/bin/python $H/key_ship.py $H/gen/${s}_hull.png $W/$s/in.png $H/gen/${s}_key_prev.png
  [ -f $W/$s/shape/uvmesh.pt ] || $HOME/trellis2/run.sh python /trellis2/trellis_body.py shape --image /trellis2/work/ships_real/$s/in.png --out /trellis2/work/ships_real/$s/shape --faces 60000 --texture 4096
done
