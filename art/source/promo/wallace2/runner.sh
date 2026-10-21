#!/bin/bash
# FastH3 render queue for this Short (Spark). Usage: runner.sh DIR (e.g. ~/fasth3_w2). Reads DIR/queue.txt, one take per line:
#     <name> [first.png|-] [last.png|-]          (keyframe paths relative to ~/fasth3_lbe/keys/)
# (keyframe paths relative to DIR/keys/) and renders each take whose DONE/FAIL line is not yet in status.txt (append to the queue freely).
# The GPU is shared with another promo agent: every generation runs under the shared lock
# ~/fasth3_promo.lock (flock) and niced. Exits when the queue is drained and ~/fasth3_lbe/stop exists.
export PATH=$HOME/repos/FastVideo/.venv/bin:$PATH HF_HOME=$HOME/Downloads/hf_home
export FASTVIDEO_VSA_SM100A=0 FASTVIDEO_FA4=0 FASTVIDEO_ATTENTION_BACKEND=VIDEO_SPARSE_ATTN_H3 FASTVIDEO_STAGE_LOGGING=1
D=${1:?usage: runner.sh DIR}
cd $HOME/repos/FastVideo
mkdir -p $D/logs $D/out; touch $D/status.txt
while true; do
  next=""
  while read -r name first last; do
    [ -z "$name" ] && continue
    grep -q "^\(DONE\|FAIL\) $name " $D/status.txt && continue
    next=$name; f=$first; l=$last; break
  done < $D/queue.txt
  if [ -z "$next" ]; then
    [ -f $D/stop ] && { echo "queue drained, stopping" >> $D/status.txt; exit 0; }
    sleep 20; continue
  fi
  args=""
  [ -n "$f" ] && [ "$f" != "-" ] && args="$args --first $D/keys/$f"
  [ -n "$l" ] && [ "$l" != "-" ] && args="$args --last $D/keys/$l"
  echo "WAIT $next $(date +%s)" >> $D/status.txt
  # memory guard (the Spark is shared: the owner's Qwen server needs ~105 GiB and a watchdog stops it under 6 GiB
  # free): FastH3 peaks at ~75 GiB, so a take starts only with >= 90 GiB available; otherwise wait.
  until [ "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)" -ge 90 ]; do
    [ -f $D/stop_now ] && exit 0; sleep 60; done
  mkdir -p $D/out/$next
  flock $HOME/fasth3_promo.lock bash -c "[ \$(awk '/MemAvailable/{print int(\$2/1048576)}' /proc/meminfo) -ge 90 ] || exit 75; echo START $next \$(date +%s) >> $D/status.txt; nice -n 10 python $D/fl2va.py $D/$next.yaml $args" > $D/logs/$next.log 2>&1
  rc=$?
  if [ $rc -eq 0 ] && ls $D/out/$next/*.mp4 >/dev/null 2>&1; then
    m=$(ls -t $D/out/$next/*.mp4 | head -1); [ "$m" != "$D/out/$next/$next.mp4" ] && mv "$m" $D/out/$next/$next.mp4
    echo "DONE $next $(date +%s)" >> $D/status.txt
  elif [ $rc -eq 75 ]; then
    sed -i "/^WAIT $next /d" $D/status.txt; sleep 60    # memory went low while waiting for the lock: retry
  else
    echo "FAIL $next rc=$rc $(date +%s)" >> $D/status.txt
  fi
done
