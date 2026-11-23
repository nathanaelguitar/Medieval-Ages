#!/bin/bash
# the king verification lane (one spark-claim lane, sequential): lineup + wardrobe shots, test_king, unit tests, single-player regressions.
cd "$(dirname "$0")/.." || exit 1
OUT=${1:-/tmp/king_run}; mkdir -p "$OUT"
export PYTHONDONTWRITEBYTECODE=1
echo "== king_lineup";  python3 tests/king_lineup.py --out "$OUT/shots" 2>&1 | tail -12
echo "== test_king";    python3 tests/test_king.py --out "$OUT/shots" 2>&1 | tail -70
echo "== unit";         node tests/unit/run_all.cjs 2>&1 | tail -8
for t in test_errors test_continue test_save test_imperial test_roam_civ_picker test_spain test_remote_config; do echo "== $t"; python3 tests/$t.py 2>&1 | tail -6; done
echo "== done"
