#!/bin/bash
# Push the cog sources to the Spark (own directory only: ~/wt/ships_cog).
cd "$(dirname "$0")/../../.." && ssh -n spark 'mkdir -p ~/wt/ships_cog/art/source/cog' && rsync -a --exclude out --exclude __pycache__ art/source/cog/ spark:wt/ships_cog/art/source/cog/
