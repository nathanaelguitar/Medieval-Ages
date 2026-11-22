#!/bin/bash
# Codex image generation for the Cavalier and the Gendarme views (run on the Spark, in the repo copy):
#   KEYS="cavalier gendarme" bash art/source/cavalier/gen_all.sh      # 4 rider A-pose + 4 horse views per key, 4 Codex calls at a time
# Pose/framing refs are the shipped knight views (art/source/knight/gen), the armour looks are the owner's inspiration pictures.
set -e
S=$(cd "$(dirname "$0")/.." && pwd); IMP=$S/concepts/imperial/inspiration_plate_man_at_arms.jpeg; STEEL=$S/concepts/condottiero/inspiration_steel_captain.jpeg
KEYS=${KEYS:-cavalier gendarme}; ONLY=${ONLY:-}
for key in $KEYS; do
  LOOK=$IMP; [ $key = cavalier ] && LOOK=$STEEL
  for v in front back left right; do
    n=rider_blue_apose_$v; [ -n "$ONLY" ] && [[ " $ONLY " != *" $key/$n "* ]] && continue
    [ -f $S/$key/gen/$n.png ] && [ -z "$FORCE" ] && continue
    bash $S/$key/run_codex.sh $n $S/knight/gen/$n.png $LOOK > /dev/null 2>&1 &
    while [ $(jobs -r | wc -l) -ge ${PAR:-4} ]; do sleep 5; done
  done
  for v in right left front back; do
    n=horse_blue_$v; [ -n "$ONLY" ] && [[ " $ONLY " != *" $key/$n "* ]] && continue
    [ -f $S/$key/gen/$n.png ] && [ -z "$FORCE" ] && continue
    bash $S/$key/run_codex.sh $n $S/knight/gen/$n.png > /dev/null 2>&1 &
    while [ $(jobs -r | wc -l) -ge ${PAR:-4} ]; do sleep 5; done
  done
done
wait; ls $S/*/gen/*.png | grep -E "cavalier|gendarme"
