#!/bin/bash
# After the bake (on the Spark, in the trebuchet's own scratch tree ~/wt/trebuchet/inst): quantize the frames, install them next to a manifest_trebuchet.js
# with install_unit_sprites.py, derive the team masks from the blue+red pair (make_team_masks.py --prune) into a SCRATCH manifest_masks.js, and leave
# everything under inst/ios/WebGame/sprites for art/source/trebuchet/merge_into_game.py (copies the files into the game, merges only the trebuchet
# entry into manifest_masks.js).  Run niced: it is Pillow/numpy only.
set -e
M=${M:-$HOME/wt/trebuchet}; cd $M
OUT=art/out/${OUTSUB:-trebuchet_v1}
I=$M/inst; rm -rf $I; mkdir -p $I/art/pipeline $I/ios/WebGame/sprites
cp art/pipeline/install_unit_sprites.py art/pipeline/make_team_masks.py art/pipeline/quantize_sprites.py $I/art/pipeline/
[ -n "$NOQUANT" ] || nice -n 10 python3 art/pipeline/quantize_sprites.py $OUT/sprites@2x trebuchet_
mkdir -p $I/$OUT; cp -r $OUT/sprites@2x $I/$OUT/   # install_unit_sprites.py wants the source inside its own tree
(cd $I && nice -n 10 python3 art/pipeline/install_unit_sprites.py $OUT/sprites@2x trebuchet)
(cd $I && nice -n 10 python3 art/pipeline/make_team_masks.py trebuchet --prune --preview $M/$OUT/previews/masks)
du -sh $I/ios/WebGame/sprites; ls $I/ios/WebGame/sprites | head -3; ls $I/ios/WebGame/sprites/masks | wc -l
