#!/bin/bash
# own sync to ~/wt/ships_real (never another agent's dir): bash art/source/ships_real/sync.sh from the repo root
set -e; cd "$(dirname "$0")/../../.."
ssh -n spark 'mkdir -p ~/wt/ships_real/art/source ~/wt/ships_real/art/pipeline'
rsync -a --exclude 'gen/*.png' --exclude 'gen/*.jpg' art/source/ships_real/ spark:wt/ships_real/art/source/ships_real/
rsync -a art/source/longboat/longboat2_model.py spark:wt/ships_real/art/source/longboat/ 2>/dev/null || { ssh -n spark 'mkdir -p ~/wt/ships_real/art/source/longboat'; rsync -a art/source/longboat/longboat2_model.py spark:wt/ships_real/art/source/longboat/; }
ssh -n spark 'mkdir -p ~/wt/ships_real/art/source/cog'; rsync -a art/source/cog/cog_model.py spark:wt/ships_real/art/source/cog/
rsync -a art/pipeline/ship_sail_js.py art/pipeline/post_ship.py art/pipeline/post_ship_sail.py art/pipeline/ship_contact.py art/pipeline/make_team_masks.py art/pipeline/install_unit_sprites.py art/pipeline/cycles_device.py spark:wt/ships_real/art/pipeline/ 2>&1 | grep -v "No such" || true
