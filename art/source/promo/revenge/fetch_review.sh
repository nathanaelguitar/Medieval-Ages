#!/bin/bash
# Pull finished FastH3 takes from the Spark and make a 2 fps review sheet of each new one.
# Usage: fetch_review.sh   -> art/out/promo/revenge/fasth3/<take>.mp4, sheets/h3_<take>.jpg
R=$(cd "$(dirname "$0")" && pwd)/../../../..; O=$R/art/out/promo/revenge
for t in $(ssh spark 'grep "^DONE" ~/fasth3_revenge/status.txt | cut -d" " -f2'); do
  [ -f $O/fasth3/$t.mp4 ] && continue
  scp -q spark:fasth3_revenge/out/$t/$t.mp4 $O/fasth3/ && python3 $R/art/source/promo/sheets.py $O/fasth3/$t.mp4 $O/sheets/h3_$t.jpg --fps 2 --cols 6 --w 240 >/dev/null && echo "new $t"
done
