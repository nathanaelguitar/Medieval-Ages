#!/bin/bash
# Background driver for every Codex image of the Siege Workshop art (art/source/siege/gen). Each engine:
# the right side profile first (from its 16-view sheet), then left/front/back with the side view attached.
# The crewman: the A-pose front first (crew sheet + the pikeman's A-pose), then back/left/right.
cd "$(dirname "$0")"; R=../castle_age/ref; PK=../pikeman/gen; S=../../../ios/WebGame/sprites
run(){ [ -s gen/$1.png ] && { echo "have $1"; return; }; ./run_codex.sh "$@" || echo "FAIL $1"; }
engine(){ run ${1}_right $R/${1}_crew_16view.png; [ -s gen/${1}_right.png ] || return
  for v in left front back; do run ${1}_$v $R/${1}_crew_16view.png gen/${1}_right.png & done; wait; }
crew(){ run crew_blue_apose_front $R/mangonel_crew_16view.png $PK/blue_apose_front.png; [ -s gen/crew_blue_apose_front.png ] || return
  for v in back left right; do run crew_blue_apose_$v gen/crew_blue_apose_front.png $PK/blue_apose_$v.png & done; wait; }
run workshop_view $S/med_barracks.png $S/med_stable.png &
crew & engine ram & engine mangonel & engine springald &
wait; echo ALLDONE
