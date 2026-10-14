#!/bin/bash
# FastH3 render queue for the revenge short (copy of art/source/promo/runner.sh, plus keyframes and
# the shared GPU lock). Each line of ~/fasth3_revenge/queue.txt is
#     <take> [first_frame.png|-] [last_frame.png|-]          (paths relative to ~/fasth3_revenge/kf/)
# and a take renders once (its DONE/FAIL line in status.txt). Every generation holds
# ~/fasth3_promo.lock, shared with the other promo agents, so only one FastH3 run is on the GPU.
# Exits when the queue is drained and ~/fasth3_revenge/stop exists.
export PATH=$HOME/repos/FastVideo/.venv/bin:$PATH HF_HOME=$HOME/Downloads/hf_home
export FASTVIDEO_VSA_SM100A=0 FASTVIDEO_FA4=0 FASTVIDEO_ATTENTION_BACKEND=VIDEO_SPARSE_ATTN_H3 FASTVIDEO_STAGE_LOGGING=1
D=$HOME/fasth3_revenge
cd $HOME/repos/FastVideo
mkdir -p $D/logs $D/out; touch $D/status.txt $D/queue.txt
while true; do
  next=""; first=""; last=""
  while read -r name f l; do
    [ -z "$name" ] && continue
    grep -q "^\(DONE\|FAIL\) $name " $D/status.txt && continue
    next=$name; first=$f; last=$l; break
  done < $D/queue.txt
  if [ -z "$next" ]; then
    [ -f $D/stop ] && { echo "queue drained, stopping" >> $D/status.txt; exit 0; }
    sleep 20; continue
  fi
  args=()
  [ -n "$first" ] && [ "$first" != "-" ] && args+=(--first $D/kf/$first)
  [ -n "$last" ] && [ "$last" != "-" ] && args+=(--last $D/kf/$last)
  echo "WAIT $next $(date +%s)" >> $D/status.txt
  mkdir -p $D/out/$next
  flock $HOME/fasth3_promo.lock bash -c "echo START $next \$(date +%s) >> $D/status.txt; nice -n 10 python $D/h3_keyframe.py $D/$next.yaml ${args[*]} > $D/logs/$next.log 2>&1"
  rc=$?
  if [ $rc -eq 0 ] && ls $D/out/$next/*.mp4 >/dev/null 2>&1; then
    mv "$(ls -t $D/out/$next/*.mp4 | head -1)" $D/out/$next/$next.mp4 2>/dev/null
    echo "DONE $next $(date +%s)" >> $D/status.txt
  else
    echo "FAIL $next rc=$rc $(date +%s)" >> $D/status.txt
  fi
done
