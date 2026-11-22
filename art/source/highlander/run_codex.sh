#!/bin/bash
# One Codex image-generation call: run_codex.sh NAME OUTDIR [ref.png ...]  (on the Spark)
# Prompt = prompts/_pose.txt + prompts/NAME.txt (+ prompts/_view_<v>.txt for views); output lands in OUTDIR/NAME.png
set -e; export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd); name=$1; OUT=$2; shift 2; mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
body=$HERE/prompts/$name.txt; [ -f "$body" ] || body=$HERE/prompts/${name%_*}.txt
cd "$OUT" && { cat "$body"; cat $HERE/prompts/_pose.txt; [ -f $HERE/prompts/_$name.txt ] && cat $HERE/prompts/_$name.txt; echo "Save as exactly: $name.png"; echo "When done, print the file path."; } \
  | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > "log_$name.txt" 2>&1
# Codex's own file copy can fail under the Spark sandbox: the generated image path is in the log, copy it ourselves
if [ ! -s "$OUT/$name.png" ]; then g=$(grep -oE '/home/[^ `"]*generated_images/[^ `"]*[.]png' "$OUT/log_$name.txt" | tail -1); [ -n "$g" ] && cp "$g" "$OUT/$name.png"; fi
tail -2 "log_$name.txt"; ls -la "$OUT/$name.png"
