#!/bin/bash
# Neon QA, end to end, from the Mac:  sync -> run on the Spark (spark-claim) -> pull results -> Neon review (agy, Mac) -> aggregate into docs/QA_NEON_FINDINGS_R2.md
#
#   tools/neon_qa/run_all.sh [--only substr[,substr]] [--browsers webkit,chromium] [--tag dry|smoke|full|experimental] [--no-neon] [--run-id ID] [--review-only ID] [--max-calls N]
#
# --review-only ID   skip sync+run: review (cached scenarios are skipped) and aggregate an existing pulled run /tmp/neon_qa_runs/ID
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
HOST=${SPARK_HOST:-spark}
ONLY=""; BROWSERS="webkit,chromium"; TAG=""; NEON=1; RUNID="r$(date +%m%d-%H%M%S)"; REVIEW_ONLY=""; MAXCALLS=60; WORKERS=1
while [ $# -gt 0 ]; do case $1 in
  --only) ONLY=$2; shift 2;; --browsers) BROWSERS=$2; shift 2;; --tag) TAG=$2; shift 2;; --no-neon) NEON=0; shift;;
  --run-id) RUNID=$2; shift 2;; --review-only) REVIEW_ONLY=$2; shift 2;; --max-calls) MAXCALLS=$2; shift 2;; --workers) WORKERS=$2; shift 2;;
  *) echo "unknown arg $1"; exit 64;; esac; done
LOCAL=/tmp/neon_qa_runs/${REVIEW_ONLY:-$RUNID}
if [ -z "$REVIEW_ONLY" ]; then
  "$ROOT/tools/neon_qa/sync_neonqa.sh" "$HOST"
  EXTRA=""; [ -n "$ONLY" ] && EXTRA="$EXTRA --only '$ONLY'"; [ -n "$TAG" ] && EXTRA="$EXTRA --tag '$TAG'"
  # the Spark claim: 4 GB light job, own dir ~/ma_neonqa; heavy waits for a free slot (the Spark is shared)
  ssh "$HOST" "cd ~/ma_neonqa && ~/bin/spark-claim -n 'medieval neon qa' -d 'neon qa' -m 4 -- python3 -u tools/neon_qa/run_qa.py --web ios/WebGame --out out/$RUNID --browsers $BROWSERS $EXTRA 2>&1 | tee out/$RUNID.log"
  mkdir -p "$LOCAL"
  rsync -a "$HOST:ma_neonqa/out/$RUNID/" "$LOCAL/"
  echo "results pulled to $LOCAL"
fi
if [ "$NEON" = 1 ]; then
  python3 "$ROOT/tools/neon_qa/neon_review.py" --results "$LOCAL" --max-calls "$MAXCALLS" --workers "$WORKERS" || { rc=$?; [ $rc = 3 ] && echo "agy quota hit: rerun with --review-only $(basename $LOCAL) later" ; true; }
fi
python3 "$ROOT/tools/neon_qa/aggregate.py" --results "$LOCAL" --docs "$ROOT/docs"
