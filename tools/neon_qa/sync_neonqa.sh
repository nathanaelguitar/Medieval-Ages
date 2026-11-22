#!/bin/bash
# Sync the game + this tool into the Spark's OWN dir ~/ma_neonqa (never into anyone else's ma_* dir). Uniquely named so nobody else's sync script is reused.
# usage: tools/neon_qa/sync_neonqa.sh [spark-host]   (default: spark)
set -e
HOST=${1:-spark}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
DEST='~/ma_neonqa'
ssh "$HOST" 'mkdir -p ~/ma_neonqa/ios ~/ma_neonqa/tools ~/ma_neonqa/out'
rsync -a --delete --exclude '.DS_Store' "$ROOT/ios/WebGame/" "$HOST:ma_neonqa/ios/WebGame/"
rsync -a --delete --exclude '__pycache__' --exclude 'cache' --exclude 'out' "$ROOT/tools/neon_qa/" "$HOST:ma_neonqa/tools/neon_qa/"
echo "synced to $HOST:~/ma_neonqa (game from $ROOT/ios/WebGame, uncommitted changes included)"
