#!/bin/bash
# One Codex image-generation call for the Siege Workshop art: run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_crew_views.txt or prompts/_crew_front.txt (crew_* names) or prompts/_engine.txt (ram_/mangonel_/springald_
# names) + prompts/NAME.txt; refs attached with -i. Output lands in gen/NAME.png.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
common=/dev/null
case $name in
  crew_blue_apose_front) common=$HERE/prompts/_crew_front.txt;;
  crew_*) common=$HERE/prompts/_crew_views.txt;;
  ram_*|mangonel_*|springald_*|bombard_*) common=$HERE/prompts/_engine.txt;;
esac
cd "$OUT" && cat "$common" "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -2 "log_$name.txt"; ls -la "$OUT/$name.png"
