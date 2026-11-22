#!/bin/bash
# Re-does only the four Gendarme rider views of gen_v2.sh with NO plume (the plume is drawn at runtime by knight_variants.js).
set -e
S=$(cd "$(dirname "$0")/.." && pwd); G=$S/gendarme/gen; O=$S/gendarme/gen_v2; REF=$S/concepts/gendarme/owner_reference_french_blue.jpeg
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH; mkdir -p $O
for v in front back left right; do n=rider_blue_apose_$v
  ( cd $O && cat $S/gendarme/prompts/v2/$n.txt | codex exec --skip-git-repo-check - -i $G/$n.png -i $REF > log_$n.txt 2>&1 ) &
done
wait; ls $O/rider*.png
