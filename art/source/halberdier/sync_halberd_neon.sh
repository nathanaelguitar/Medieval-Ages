#!/bin/bash
# Own sync for the Neon-directed halberd head: pushes only its files to the Spark dir ~/wt/halberd_neon (never another agent's dir).
#   bash art/source/halberdier/sync_halberd_neon.sh
set -e
cd "$(dirname "$0")/../../.."
ssh -n spark 'mkdir -p ~/wt/halberd_neon/art/source/halberdier ~/wt/halberd_neon/art/pipeline ~/wt/halberd_neon/art/source/concepts/halberd_neon'
rsync -a --exclude __pycache__ --exclude gen --exclude cand art/source/halberdier/ spark:wt/halberd_neon/art/source/halberdier/
rsync -a art/source/concepts/halberd_neon/ spark:wt/halberd_neon/art/source/concepts/halberd_neon/
rsync -a --exclude __pycache__ art/pipeline/ spark:wt/halberd_neon/art/pipeline/
