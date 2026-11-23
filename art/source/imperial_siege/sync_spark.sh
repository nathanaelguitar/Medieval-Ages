#!/bin/bash
# Own sync for the Imperial siege sets: pushes only its files to the Spark dir ~/wt/imp_siege (never another agent's dir).  bash art/source/imperial_siege/sync_spark.sh
set -e
cd "$(dirname "$0")/../../.."
ssh -n spark 'mkdir -p ~/wt/imp_siege/art/source ~/wt/imp_siege/art/pipeline'
rsync -a --exclude __pycache__ art/source/imperial_siege/ spark:wt/imp_siege/art/source/imperial_siege/
rsync -a --exclude __pycache__ art/pipeline/ spark:wt/imp_siege/art/pipeline/
rsync -a art/source/castle_age/ref/mangonel_crew_16view.png art/source/castle_age/ref/ram_crew_16view.png art/source/castle_age/ref/springald_crew_16view.png spark:wt/imp_siege/art/source/imperial_siege/ref/ 2>/dev/null || { ssh -n spark 'mkdir -p ~/wt/imp_siege/art/source/imperial_siege/ref'; rsync -a art/source/castle_age/ref/mangonel_crew_16view.png art/source/castle_age/ref/ram_crew_16view.png art/source/castle_age/ref/springald_crew_16view.png spark:wt/imp_siege/art/source/imperial_siege/ref/; }
