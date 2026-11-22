#!/bin/bash
# Gendarme v2 (owner's french_blue reference, 2026-11-22): new rider (royal blue velvet surcoat semy-de-lis, blue + white ostrich plume, sash, arming sword)
# and new horse (blue velvet caparison semy-de-lis with gold braid and tassels to the knees, royal arms on the hip, steel chamfron / crinet / peytral) as Codex edits
# of the v1 views (rider base: gen/rider_blue_apose_* = the feather-plume edits; horse base: gen/horse_blue_*). The owner's reference picture goes in as a style image only.
# Output: art/source/gendarme/gen_v2/. Run on the Spark in the repo copy.
set -e
S=$(cd "$(dirname "$0")/.." && pwd); G=$S/gendarme/gen; O=$S/gendarme/gen_v2; REF=$S/concepts/gendarme/owner_reference_french_blue.jpeg
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH; mkdir -p $O
for v in front back left right; do n=rider_blue_apose_$v
  ( cd $O && cat $S/gendarme/prompts/v2/$n.txt | codex exec --skip-git-repo-check - -i $G/$n.png -i $REF > log_$n.txt 2>&1 ) &
done
for v in right left front back; do n=horse_blue_$v
  ( cd $O && cat $S/gendarme/prompts/v2/$n.txt | codex exec --skip-git-repo-check - -i $G/with_comb_plume/../$n.png -i $REF > log_$n.txt 2>&1 ) &
  while [ $(jobs -r | wc -l) -ge ${PAR:-8} ]; do sleep 5; done
done
wait; ls $O/*.png
