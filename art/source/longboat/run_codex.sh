#!/bin/bash
# One Codex image-generation call for the longboat references: run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_common.txt + prompts/NAME.txt; refs attached with -i. Output lands in gen/NAME.png.
# Meant to run on the Spark:  ~/bin/spark-claim -n 'medieval longboat' -d 'codex image NAME' -m 4 -- bash run_codex.sh NAME
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/_common.txt" "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
# the sandbox sometimes blocks the save step: the image is then at the path the log reports ("Generated PNG: [..](path)")
if [ ! -f "$OUT/$name.png" ]; then
  src=$(grep -o '/[^)]*generated_images[^)]*\.png' "log_$name.txt" | tail -1)
  [ -n "$src" ] && cp "$src" "$OUT/$name.png"
fi
tail -2 "log_$name.txt"; ls -la "$OUT/$name.png"
