#!/bin/bash
# One Codex image-generation call for the knight views: run_codex.sh NAME [ref.png ...]
# Prompt = prompts/NAME.txt (self-contained); refs attached with -i. Output lands in gen/NAME.png.
set -e
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -3 "log_$name.txt"; ls -la "$OUT"/*.png 2>/dev/null | tail -5
