#!/bin/bash
# Crop Codex 1024x1536 (2:3) keyframes to 9:16 and size them for FastH3 (768x1344), then copy to the Spark.
# Usage: prep_kf.sh NAME...   (art/out/promo/revenge/keyframes/NAME.png -> .../kf/NAME.png -> spark:~/fasth3_revenge/kf/)
K=$(cd "$(dirname "$0")" && pwd)/../../../out/promo/revenge/keyframes; mkdir -p $K/kf
for n in "$@"; do
  ffmpeg -v error -y -i $K/$n.png -vf "crop=ih*768/1344:ih,scale=768:1344:flags=lanczos" $K/kf/$n.png && scp -q $K/kf/$n.png spark:fasth3_revenge/kf/ && echo "kf $n"
done
