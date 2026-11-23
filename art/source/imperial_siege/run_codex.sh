#!/bin/bash
# One Codex image call for the Imperial siege art (run on the Spark in ~/wt/imp_siege/art/source/imperial_siege): run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_concept.txt (concept_*) or prompts/_engine.txt (views) + prompts/NAME.txt; refs with -i. Output gen/NAME.png, taken from
# ~/.codex/generated_images/<session id>/ (the sandbox copy step fails on this box); only this Codex process is stopped.
set -e
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
common=/dev/null; case $name in concept_*) common=$HERE/prompts/_concept.txt;; view_*) common=$HERE/prompts/_engine.txt;; esac
cd "$OUT"; rm -f "log_$name.txt"
( cat "$common" "$HERE/prompts/$name.txt" | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1 ) &
cp=$!
for i in $(seq 1 240); do
  f=$(grep -o "$HOME/.codex/generated_images/[^) ]*png" "log_$name.txt" 2>/dev/null | tail -1)
  [ -n "$f" ] && [ ! -f "$f" ] && f=""
  if [ -n "$f" ]; then sleep 3; cp "$f" "$OUT/$name.png"; break; fi
  kill -0 $cp 2>/dev/null || break
  sleep 5
done
kill $cp 2>/dev/null || true
ls -la "$OUT/$name.png"
