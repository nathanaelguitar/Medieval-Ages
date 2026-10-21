#!/bin/bash
# One Codex image-generation call for this Short's keyframes (on the Spark, in the repo mirror ~/medieval/promo_hist):
#   run_codex.sh NAME SIDES [ref.png ...]      SIDES = comma list of prompts/_<side>.txt blocks (wallace,english,scots)
# Prompt = prompts/_common.txt + the side blocks + prompts/NAME.txt; refs attached with -i
# (ios/WebGame/img/herald_lions3.png for the English; art/source/heraldry/golden_lion_rampant_banner.png for 1314).
# (danger-full-access: the Spark codex 0.154 linux sandbox helper panics under workspace-write and cannot read the -i refs
# or write the PNGs; the prompt only generates and saves images.) PNGs land in art/out/promo/<this dir>/keys/.
set -e
CODEX=${CODEX:-/home/linuxbrew/.linuxbrew/bin/codex}
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/../../../out/promo/$(basename "$HERE")/keys; mkdir -p "$OUT"
name=$1; sides=$2; shift 2; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
files=("$HERE/prompts/_common.txt"); IFS=, read -ra S <<< "$sides"; for s in "${S[@]}"; do files+=("$HERE/prompts/_$s.txt"); done
prompt=$(cat "${files[@]}" "$HERE/prompts/$name.txt")
cd "$OUT" && nice -n 10 "$CODEX" exec --skip-git-repo-check --sandbox danger-full-access "$prompt" "${imgs[@]}" < /dev/null > "log_$name.txt" 2>&1
tail -5 "log_$name.txt"
