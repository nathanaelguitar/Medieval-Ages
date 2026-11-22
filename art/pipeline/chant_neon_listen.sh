#!/bin/zsh
# Ask Gemini Neon (agy) to listen to a round of chant clips. Usage: chant_neon_listen.sh ROUND_DIR  (mp3s inside)
# Logs go to /tmp/agy_chant/<clip>.log; copy the useful ones into art/source/chant/neon_critiques/.
mkdir -p /tmp/agy_chant
for f in "$1"/*_logic_loop.mp3; do
  n=$(basename "$f" _loop.mp3)
  zsh -ic "command agy --dangerously-skip-permissions --model gemini-4-neon-high -p 'Listen to the audio file $f . If you cannot read audio files, say so in the first line. Otherwise describe what you hear (voices, rhythm, legato, vibrato, room) and rate 1-10 how authentic it is as monastic Gregorian plainchant (male unison, legato, free rhythm, no choral pad, no vibrato, church acoustic). Give concrete fixes.'" > /tmp/agy_chant/$n.log 2>&1 &
done
wait
