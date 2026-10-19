#!/bin/bash
# One Codex image-generation call for the longbow Short's keyframes (meant for the Spark, in the repo mirror
# ~/medieval/promo_longbow; on 2026-10-19 the Spark codex hung at start-up, so they ran on the Mac with CODEX=codex):
# run_codex.sh NAME SIDE [ref.png ...]
# Prompt = prompts/_common.txt + prompts/_SIDE.txt (english|french) + prompts/NAME.txt; refs attached with -i
# (ios/WebGame/img/herald_lions3.png for the English; art/source/heraldry/france_ancient_banner.png and
# ios/WebGame/img/herald_france.png for the French). PNGs land in art/out/promo/longbow_epic/keys/.
set -e
CODEX=${CODEX:-/home/linuxbrew/.linuxbrew/bin/codex}
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/../../../out/promo/longbow_epic/keys; mkdir -p "$OUT"
name=$1; side=$2; shift 2; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
cd "$OUT" && cat "$HERE/prompts/_common.txt" "$HERE/prompts/_$side.txt" "$HERE/prompts/$name.txt" \
  | nice -n 10 "$CODEX" exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
tail -5 "log_$name.txt"
