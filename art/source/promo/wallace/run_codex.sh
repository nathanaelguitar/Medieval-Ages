#!/bin/bash
# One Codex image-generation call for the Wallace keyframes: run_codex.sh NAME SIDE [ref.png ...]
# Refs: ios/WebGame/img/herald_lions3.png (English, for the Falkirk banner); the Wallace batch needs none.
# Prompt = prompts/_common.txt + prompts/_SIDE.txt (english|wallace) + prompts/NAME.txt; the refs are attached
# with -i (herald_lions3.png for the English). Output PNGs land in
# art/out/promo/wallace/keys/ under the names the prompt gives.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/../../../out/promo/wallace/keys; mkdir -p "$OUT"
name=$1; side=$2; shift 2; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/_common.txt" "$HERE/prompts/_$side.txt" "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -5 "log_$name.txt"
