#!/bin/bash
# Capture the springald Short's gameplay takes on the Spark (CPU, WebKit), one at a time under the promo lock, niced.
# Usage: run_captures_spr.sh [scenes...]   (default: all four) -> ~/medieval/promo_springald/art/out/promo/springald/clips/<scene>.mp4
R=~/medieval/promo_springald; OUT=$R/art/out/promo/springald/clips; mkdir -p $OUT
cd $R/art/source/promo/springald
for s in ${@:-spr_wide spr_bat spr_blob spr_tc}; do
  rm -rf $OUT/frames_$s
  flock ~/fasth3_promo.lock nice -n 10 python3 capture_spr.py $s $OUT --game $R/ios/WebGame > $OUT/log_$s.txt 2>&1 && echo "OK $s" || echo "FAIL $s"
  grep -h "SPR" $OUT/log_$s.txt
done
echo ALLDONE
