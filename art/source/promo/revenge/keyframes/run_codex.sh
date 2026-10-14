#!/bin/bash
# Generate one keyframe still with Codex image generation: run_codex.sh NAME [ref.png ...]
# Prompt: art/source/promo/revenge/keyframes/NAME.txt; output: art/out/promo/revenge/keyframes/NAME.png
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/../../../../out/promo/revenge/keyframes
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$r"); done
cd "$OUT" && codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" < "$HERE/$name.txt" > "log_$name.txt" 2>&1
ls -la "$OUT/$name.png"; rm -f "log_$name.txt"
