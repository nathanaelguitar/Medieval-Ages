#!/bin/bash
# The springald Short on the Spark, end to end: capture the takes not yet on disk, then render ES (the master) and EN.
# Every heavy step runs under the shared promo lock, niced. Usage: run_all_spr.sh [scenes to (re)capture...]
R=~/medieval/promo_springald; H=$R/art/source/promo/springald; OUT=$R/art/out/promo/springald/clips
[ $# -gt 0 ] && bash $H/run_captures_spr.sh "$@"
FALL=$(grep -h "SPR fall frame" $OUT/log_spr_tc.txt | tail -1 | awk '{print $NF}')
echo "fall frame ${FALL:?no fall frame in log_spr_tc.txt}"
cd $H
for l in es en; do
  SPR_FALL_FRAME=$FALL flock ~/fasth3_promo.lock nice -n 10 python3 render_spr.py $l && echo "RENDERED $l" || echo "RENDER FAIL $l"
done
echo ALLDONE
