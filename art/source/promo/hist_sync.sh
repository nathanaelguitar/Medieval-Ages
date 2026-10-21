#!/bin/bash
# Mirror what a history Short's render needs onto the Spark (~/medieval/promo_hist, the repo layout), from the Mac
# worktree: hist_sync.sh <dir> [lang]   (dir = wallace2 | hyw_deep | elcid). Takes and VO picks are pulled from the
# Spark's own run dirs into the mirror first (gen/ <- ~/fasth3_<x>/out, vox_<lang>/pick <- ~/voice/out_<x>_<lang>/pick).
set -e
D=$1; ROOT=$(cd "$(dirname "$0")/../../.." && pwd); M=spark:medieval/promo_hist
case $D in wallace2) X=w2;; hyw_deep) X=hd;; elcid) X=cid;; esac
cd "$ROOT"
rsync -aR art/source/promo/assemble_v.py art/source/promo/sheets.py art/source/promo/chess/assemble_chess.py \
  art/source/promo/bannockburn/assemble_bannockburn.py art/source/promo/$D art/source/intro/edit/music_march_decoded.m4a \
  art/source/promo/music/Siege_of_the_Iron_Gate.mp3 art/source/music/survivors_vow.m4a art/out/promo/bannockburn/sfx \
  art/out/promo/$D/clips art/out/promo/$D/text_es art/out/promo/$D/text_en $M/
ssh spark "cd ~/medieval/promo_hist/art/out/promo/$D && mkdir -p gen && for t in ~/fasth3_$X/out/*/; do n=\$(basename \$t); [ -f \$t/\$n.mp4 ] && cp -u \$t/\$n.mp4 gen/; done; for l in es en; do [ -d ~/voice/out_${X}_\$l/pick ] && mkdir -p vox_\$l && rsync -a --delete ~/voice/out_${X}_\$l/pick/ vox_\$l/pick/; done; ls gen vox_*/pick 2>/dev/null | tr '\n' ' '"
