#!/bin/bash
# Re-does the Cavalier rider's four A-pose views WITHOUT the helmet comb (owner 2026-11-22): a Codex edit of each existing view
# (kept in gen/with_crest/), everything else identical. Run on the Spark in the repo copy; then red_views.py and the rider TRELLIS stages.
set -e
S=$(cd "$(dirname "$0")/.." && pwd); G=$S/cavalier/gen
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
for v in front back left right; do
  n=rider_blue_apose_$v; mkdir -p $G/nocomb
  ( cd $G && cat $S/cavalier/prompts/nocomb/$n.txt | codex exec --skip-git-repo-check - -i $G/with_crest/$n.png > log_nocomb_$n.txt 2>&1 ) &
done
wait; ls $G/rider_blue_apose_*.png
