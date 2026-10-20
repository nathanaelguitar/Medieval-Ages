#!/bin/bash
# Background driver for the riders' Codex A-pose views: the blue front first (the hobelar's A-pose front for pose and style,
# plus a look reference: a frame of the user's Gemini video for the crossbowman, the Longbowman turntable for the
# longbowman), then back / left / right with that front and the hobelar's matching view attached. Then red_views.py.
cd "$(dirname "$0")"; H=../hobelar/gen; CA=${CA:-../castle_age}
run(){ [ -s gen/$1.png ] && { echo "have $1"; return; }; ./run_codex.sh "$@" || echo "FAIL $1"; }
rider(){ run ${1}_blue_apose_front $H/rider_blue_apose_front.png $2; [ -s gen/${1}_blue_apose_front.png ] || return
  for v in back left right; do run ${1}_blue_apose_$v gen/${1}_blue_apose_front.png $H/rider_blue_apose_$v.png & done; wait; }
rider xb ref/xb_video_4s.jpg & rider lb $CA/longbowman_turntable.png &
wait; python3 red_views.py; echo ALLDONE
