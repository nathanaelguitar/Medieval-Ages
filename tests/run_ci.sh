#!/bin/bash
# Whole test suite on the Spark, in parallel, one summary, one exit code.  Usage: tests/run_ci.sh [run_ci.py args]
#   from a Mac checkout : syncs THIS tree to ~/ma_ci_$USER-tag on the Spark (own dir, never others'), runs under spark-claim, prints the summary
#   on the Spark itself : runs directly under spark-claim if present
# Env: MA_CI_HOST (default "spark"), MA_CI_DIR (default ma_ci_run), MA_CI_MEM (GB for spark-claim, default 4)
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
host=${MA_CI_HOST:-spark}; dir=${MA_CI_DIR:-ma_ci_run}; mem=${MA_CI_MEM:-4}
what="medieval CI $(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo tree)"
if [ "$(uname)" = Linux ]; then
  if [ -x "$HOME/bin/spark-claim" ]; then exec "$HOME/bin/spark-claim" -n 'medieval ci' -d "$what" -m "$mem" -- python3 "$root/tests/run_ci.py" "$@"; fi
  exec python3 "$root/tests/run_ci.py" "$@"
fi
# Mac: never run tests here (owner rule); ship the tree (art/source is left out except art/source/world_out, which the Open World tests read; art/pipeline and art/out go along) and run on the Spark
rsync -a --delete --exclude .git --include "art/source/" --include "art/source/world_out/***" --exclude "art/source/*" --exclude docs/qa_shots --exclude docs/qa_shots_r2 --exclude docs/test-logs --exclude ci-logs "$root/" "$host:$dir/" || exit 2
ssh "$host" "cd $dir && ~/bin/spark-claim -n 'medieval ci' -d '$what' -m $mem -- python3 tests/run_ci.py $*"
rc=$?
exit $rc
