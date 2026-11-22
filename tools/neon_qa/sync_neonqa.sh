#!/bin/bash
# Sync the game + this tool into the Spark's OWN dir ~/ma_neonqa (never into anyone else's ma_* dir). Uniquely named so nobody else's sync script is reused.
# usage: tools/neon_qa/sync_neonqa.sh [spark-host]   (default: spark)
set -e
HOST=${1:-spark}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
# NEON_FROM_HEAD=1: test the COMMITTED game (git archive HEAD of ios/WebGame + this tool), not the working tree other agents are editing
if [ "${NEON_FROM_HEAD:-0}" = 1 ]; then X=$(mktemp -d /tmp/neon_head.XXXX); git -C "$ROOT" archive HEAD ios/WebGame tools/neon_qa tests/pw_common.py | tar -x -C "$X"; ROOT=$X; echo "exported HEAD $(git -C "$(cd "$(dirname "$0")/../.." && pwd)" rev-parse --short HEAD) to $X"; fi
DEST='~/ma_neonqa'
ssh "$HOST" 'mkdir -p ~/ma_neonqa/ios ~/ma_neonqa/tools ~/ma_neonqa/tests ~/ma_neonqa/out'
rsync -a --delete --exclude '.DS_Store' "$ROOT/ios/WebGame/" "$HOST:ma_neonqa/ios/WebGame/"
rsync -a --delete --exclude '__pycache__' --exclude 'cache' --exclude 'out' "$ROOT/tools/neon_qa/" "$HOST:ma_neonqa/tools/neon_qa/"
rsync -a "$ROOT/tests/pw_common.py" "$HOST:ma_neonqa/tests/"   # blocks the production Worker hosts for every QA context
echo "synced to $HOST:~/ma_neonqa (game from $ROOT/ios/WebGame, uncommitted changes included)"
