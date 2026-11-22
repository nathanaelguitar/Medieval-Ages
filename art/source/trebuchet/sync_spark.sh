#!/bin/bash
# Own sync for the trebuchet: pushes only its files to the Spark dir ~/wt/trebuchet (never another agent's dir).  bash art/source/trebuchet/sync_spark.sh
set -e
cd "$(dirname "$0")/../../.."
ssh -n spark 'mkdir -p ~/wt/trebuchet/art/source ~/wt/trebuchet/art/pipeline'
rsync -a --exclude gen --exclude __pycache__ art/source/trebuchet/ spark:wt/trebuchet/art/source/trebuchet/
rsync -a --exclude __pycache__ art/pipeline/ spark:wt/trebuchet/art/pipeline/
