#!/bin/bash
# quick low-sample preview of some tiles (blue only): "state,dir,frame" args, out dir art/out/cog_prev
for o in "$@"; do st=${o%%,*}; n=8; [ $st = moored ] && n=1; OUT=art/out/cog_prev PPU=${PPU:-8} SAMPLES=${SAMPLES:-48} TEAMS=blue STATES=$st=$n ONLY=$o bash $(dirname $0)/run_cog_v1.sh 2>&1 | tail -2; done
