#!/bin/bash
# Re-does the Gendarme rider's four A-pose views with 2-3 tall curved OSTRICH feathers (main feathers team blue, one white behind) instead of
# the single plume bunch (owner 2026-11-22): a Codex edit of each existing view (kept in gen/with_comb_plume/). Run on the Spark in the repo copy.
set -e
S=$(cd "$(dirname "$0")/.." && pwd); G=$S/gendarme/gen
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
for v in front back left right; do
  n=rider_blue_apose_$v
  ( cd $G && cat $S/gendarme/prompts/feathers/$n.txt | codex exec --skip-git-repo-check - -i $G/with_comb_plume/$n.png > log_feathers_$n.txt 2>&1 ) &
done
wait; ls $G/rider_blue_apose_*.png
