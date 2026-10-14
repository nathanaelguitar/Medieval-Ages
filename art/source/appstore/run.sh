#!/bin/bash
# On the Spark: serve ~/ma_appstore/WebGame on 127.0.0.1:8772, capture scenes (niced, CPU only).
# Usage: run.sh OUTDIR scene1 scene2 ... -- extra capture.py args
cd ~/ma_appstore
if ! curl -s -o /dev/null http://127.0.0.1:8772/index.html; then
  (cd WebGame && setsid nohup nice python3 -m http.server 8772 --bind 127.0.0.1 > ../server.log 2>&1 < /dev/null &)
  sleep 1
fi
out=$1; shift; mkdir -p $out
scenes=(); extra=()
while [ $# -gt 0 ]; do [ "$1" = "--" ] && { shift; extra=("$@"); break; }; scenes+=("$1"); shift; done
for s in "${scenes[@]}"; do
  nice -n 10 python3 capture.py "$s" $out --url http://127.0.0.1:8772/index.html "${extra[@]}" > $out/log_$s.txt 2>&1 && echo "OK $s" || echo "FAIL $s"
done
echo ALLDONE
