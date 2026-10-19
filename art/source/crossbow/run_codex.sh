#!/bin/bash
# One Codex image-generation call for the crossbowman A-pose views: run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_common.txt (or prompts/_red.txt for NAME red_*) + prompts/NAME.txt; refs attached with -i.
# Output lands in gen/NAME.png.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
common=$HERE/prompts/_views.txt; [[ $name == blue_apose_front ]] && common=$HERE/prompts/_common.txt; [[ $name == red_* ]] && common=$HERE/prompts/_red.txt
cd "$OUT" && cat "$common" "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -3 "log_$name.txt"; ls -la "$OUT/$name.png"
