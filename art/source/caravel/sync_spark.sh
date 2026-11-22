#!/bin/bash
# Own sync for the imperial ships (caravel, carrack): pushes only their files to the Spark dir ~/wt/ships_imp (never another agent's dir).
#   bash art/source/caravel/sync_spark.sh        (from the repo root)
set -e
cd "$(dirname "$0")/../../.."
ssh -n spark 'mkdir -p ~/wt/ships_imp/art/source ~/wt/ships_imp/art/pipeline'
rsync -a --delete art/source/caravel/ spark:wt/ships_imp/art/source/caravel/
[ -d art/source/carrack ] && rsync -a --delete art/source/carrack/ spark:wt/ships_imp/art/source/carrack/
rsync -a art/pipeline/bake_ship.py art/pipeline/ship_lib.py art/pipeline/post_ship_sail.py art/pipeline/run_ship_bake.sh art/pipeline/cycles_device.py spark:wt/ships_imp/art/pipeline/
