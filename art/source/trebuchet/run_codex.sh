#!/bin/bash
# One Codex image-generation call for the trebuchet art (run on the Spark in ~/wt/trebuchet): run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_engine.txt + prompts/NAME.txt (frame_* names) or prompts/NAME.txt alone; refs attached with -i. Output: gen/NAME.png.
# On this Spark the sandbox helper cannot copy the picture into the cwd (Codex then loops), so the picture is taken from the session's
# ~/.codex/generated_images/<session id>/ as soon as it appears, and that Codex process (only this one) is stopped.
set -e
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
common=/dev/null; case $name in frame_*) common=$HERE/prompts/_engine.txt;; esac
cd "$OUT"; rm -f "log_$name.txt"
( cat "$common" "$HERE/prompts/$name.txt" | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1 ) &
cp=$!
for i in $(seq 1 240); do
  sid=$(grep -m1 "^session id:" "log_$name.txt" 2>/dev/null | awk '{print $3}')
  f=$( [ -n "$sid" ] && ls -t "$HOME/.codex/generated_images/$sid/"*.png 2>/dev/null | head -1 )
  if [ -n "$f" ]; then sleep 3; cp "$f" "$OUT/$name.png"; break; fi
  kill -0 $cp 2>/dev/null || break
  sleep 5
done
pkill -P $cp 2>/dev/null || true; kill $cp 2>/dev/null || true
ls -la "$OUT/$name.png"
