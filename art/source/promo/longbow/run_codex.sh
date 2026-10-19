#!/bin/bash
# One Codex image-generation call for the longbow keyframes (as ../wallace/run_codex.sh): run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_common.txt + prompts/NAME.txt; refs (ios/WebGame/img/herald_lions3.png, herald_france.png) attached
# with -i. Output PNGs land in art/out/promo/longbow/keys/ under the names the prompt gives.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/../../../out/promo/longbow/keys; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/_common.txt" "$HERE/prompts/$name.txt" \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -5 "log_$name.txt"
