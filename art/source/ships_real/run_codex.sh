#!/bin/bash
# One Codex image call (on the Spark): run_codex.sh NAME [ref ...]; output gen/NAME.png (copied out of ~/.codex/generated_images if the sandbox blocks the save).
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/_common.txt" "$HERE/prompts/$name.txt" | /home/linuxbrew/.linuxbrew/bin/codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1 || true
if [ ! -f "$OUT/$name.png" ]; then
  src=$(grep -o '/[^)]*generated_images[^) ]*\.png' "log_$name.txt" | tail -1)
  [ -n "$src" ] && cp "$src" "$OUT/$name.png"
fi
tail -2 "log_$name.txt"; ls -la "$OUT/$name.png"
