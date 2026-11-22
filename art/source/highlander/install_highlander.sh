#!/bin/bash
# Install the baked Halberdier (or any KEY=...) into a scratch tree on the Spark: install_unit_sprites.py, make_team_masks.py --prune,
# quantize_sprites.py (needs libimagequant: the Spark's Pillow). Result in $INST/ios/WebGame/sprites (frames, masks/, manifest_<key>.js
# and a manifest_masks.js holding only this key): copy those to the repo. Same recipe as the monk.
#   KEY=highlander M=~/wt/highlander bash art/source/highlander/install_highlander.sh
set -e
KEY=${KEY:-highlander}; M=${M:-$HOME/wt/$KEY}; INST=${INST:-$HOME/wt/$KEY-inst}; PY=${PY:-$HOME/mp/bin/python}
rm -rf $INST; mkdir -p $INST/art/out $INST/ios/WebGame/sprites
rsync -a --exclude __pycache__ $M/art/pipeline/ $INST/art/pipeline/
mkdir -p $INST/art/out/${KEY}_v1 && rsync -a $M/art/out/${KEY}_v1/sprites@2x $INST/art/out/${KEY}_v1/
cd $INST
$PY art/pipeline/install_unit_sprites.py art/out/${KEY}_v1/sprites@2x $KEY
$PY art/pipeline/make_team_masks.py $KEY --prune
python3 art/pipeline/quantize_sprites.py ios/WebGame/sprites ${KEY}_
ls ios/WebGame/sprites | wc -l; du -sh ios/WebGame/sprites | tail -1
