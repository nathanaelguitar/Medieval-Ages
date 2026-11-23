#!/bin/bash
# Owner recording -> game clips (run on the Spark; see docs/CHANT_AUDIO.md).
#   chant_owner_make.sh NAME SRC.wav LOOP_START LOOP_END [XFADE=1.2] [HEAD_TRIM=0] [TAIL_FADE=0] [REST=2.5]
# Writes NAME_full.{ogg,mp3} (whole piece, -23 LUFS, 0.25 s fade-in, optional tail fade, then REST s of rest),
# NAME_loop.{wav,ogg,mp3} (LOOP_START..LOOP_END as a seamless loop: the material after LOOP_END is cross-faded
# under the loop head, equal power, so the join is continuous) and NAME_fade.ogg (loop with 1.5 s fade in/out).
set -euo pipefail
N=$1; S=$2; A=$3; B=$4; CF=${5:-1.2}; HT=${6:-0}; TF=${7:-0}; REST=${8:-2.5}
lufs() { ffmpeg -nostats -i "$1" -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{f=1} f&&/I:/{print $2; exit}'; }
norm() { # in out : static gain to -23 LUFS, limiter -1 dBFS
  local I G; I=$(lufs "$1"); G=$(python3 -c "print(-23.0-($I))"); echo "$N $(basename "$1") raw $I LUFS gain $G dB" >&2
  ffmpeg -y -v error -i "$1" -af "volume=${G}dB,alimiter=limit=0.89:level=disabled" -ar 44100 -ac 2 -c:a pcm_s16le "$2"; }
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$S")
# full
FO=$(python3 -c "print(max(0,$DUR-$HT-$TF))")
F="afade=t=in:d=0.25"; [ "$TF" = 0 ] || F="$F,afade=t=out:st=$FO:d=$TF"
ffmpeg -y -v error -ss "$HT" -i "$S" -af "$F,apad=pad_dur=$REST" -c:a pcm_s16le "${N}_full_raw.wav"
norm "${N}_full_raw.wav" "${N}_full.wav"
# seamless loop: out = x[A:B]; out[0:CF] = x[A:A+CF]*sin + x[B:B+CF]*cos
L=$(python3 -c "print($B-$A)")
ffmpeg -y -v error -ss "$A" -t "$L" -i "$S" -c:a pcm_s16le body.wav
ffmpeg -y -v error -ss "$A" -t "$CF" -i "$S" -af "afade=t=in:d=$CF:curve=qsin" -c:a pcm_s16le head.wav
ffmpeg -y -v error -ss "$B" -t "$CF" -i "$S" -af "afade=t=out:d=$CF:curve=qsin" -c:a pcm_s16le tail.wav
ffmpeg -y -v error -i body.wav -ss "$CF" -c:a pcm_s16le rest.wav
ffmpeg -y -v error -i head.wav -i tail.wav -filter_complex "amix=inputs=2:duration=longest:normalize=0" -c:a pcm_s16le blend.wav
ffmpeg -y -v error -i blend.wav -i rest.wav -filter_complex "[0][1]concat=n=2:v=0:a=1" -c:a pcm_s16le "${N}_loop_raw.wav"
norm "${N}_loop_raw.wav" "${N}_loop.wav"
LD=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "${N}_loop.wav")
ffmpeg -y -v error -i "${N}_loop.wav" -af "afade=t=in:d=1.5,afade=t=out:st=$(python3 -c "print($LD-1.5)"):d=1.5" -c:a pcm_s16le "${N}_fade.wav"
for v in loop fade full; do ffmpeg -y -v error -i "${N}_$v.wav" -c:a libvorbis -q:a 4 "${N}_$v.ogg"; done
ffmpeg -y -v error -i "${N}_loop.wav" -c:a libmp3lame -b:a 112k "${N}_loop.mp3"
ffmpeg -y -v error -i "${N}_full.wav" -c:a libmp3lame -b:a 64k -joint_stereo 1 "${N}_full.mp3"
for v in full loop; do echo "$N $v: $(ffprobe -v error -show_entries format=duration -of csv=p=0 ${N}_$v.wav) s"
  ffmpeg -nostats -i "${N}_$v.wav" -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{f=1} f&&/I:/{print "   final I", $2} /True peak:/{p=1} p&&/Peak:/{print "   TP", $2; p=0}'; done
rm -f body.wav head.wav tail.wav rest.wav blend.wav
