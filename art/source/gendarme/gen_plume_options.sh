#!/bin/bash
# Gendarme plume concept B (long flowing horsehair from a steel crest) as quick edits of the original harness views into gen/option_b/
# (option A = the ostrich feathers of gen_feathers.sh). Run on the Spark in the repo copy.
set -e
S=$(cd "$(dirname "$0")/.." && pwd); G=$S/gendarme/gen; mkdir -p $G/option_b
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
for v in ${VIEWS:-front back left right}; do
  n=rider_blue_apose_$v
  ( cd $G/option_b && cat $S/gendarme/prompts/horsehair/$n.txt | codex exec --skip-git-repo-check - -i $G/with_comb_plume/$n.png > log_$n.txt 2>&1 ) &
done
wait; ls $G/option_b/*.png
