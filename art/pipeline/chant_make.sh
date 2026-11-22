#!/bin/bash
# Chant clips: synth (chant_synth.py) -> loudness (-23 LUFS integrated, one static gain so the loop
# stays seamless) -> loop WAV + 1.5 s fade-in/out WAV + OGG (game-size) + MP3 (picker).
# Run on the Spark:  ~/bin/spark-claim -n 'medieval chant' -d 'chant clips' -m 8 -- ./chant_make.sh ~/wt/chant/out
set -euo pipefail
OUT=${1:?outdir}
HERE=$(cd "$(dirname "$0")" && pwd)
[ -n "${SKIP_SYNTH:-}" ] || [ -f "$OUT/e_te_deum_raw.wav" ] || python3 "$HERE/chant_synth.py" "$OUT"
cd "$OUT"
for raw in *_raw.wav; do
  n=${raw%_raw.wav}
  # integrated loudness of the raw loop
  I=$(ffmpeg -nostats -i "$raw" -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{f=1} f&&/I:/{print $2; exit}')
  G=$(python3 -c "print(-23.0-($I))")
  echo "$n raw ${I} LUFS -> gain ${G} dB"
  D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$raw")
  ffmpeg -y -v error -i "$raw" -af "volume=${G}dB,alimiter=limit=0.89:level=disabled" -ar 44100 -ac 2 -c:a pcm_s16le "${n}_loop.wav"
  FO=$(python3 -c "print($D-1.5)")
  ffmpeg -y -v error -i "${n}_loop.wav" -af "afade=t=in:d=1.5,afade=t=out:st=${FO}:d=1.5" -c:a pcm_s16le "${n}_fade.wav"
  for v in loop fade; do
    ffmpeg -y -v error -i "${n}_${v}.wav" -c:a libvorbis -q:a 4 "${n}_${v}.ogg"
  done
  ffmpeg -y -v error -i "${n}_loop.wav" -c:a libmp3lame -b:a 112k "${n}_loop.mp3"
  ffmpeg -nostats -i "${n}_loop.wav" -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{f=1} f&&/I:/{print "   final I", $2} /True peak:/{p=1} p&&/Peak:/{print "   TP", $2; p=0}'
done
