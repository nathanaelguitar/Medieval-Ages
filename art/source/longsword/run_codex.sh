#!/bin/bash
# One Codex image-generation call for this unit's A-pose views: run_codex.sh NAME [ref.png ...]
# Prompt = prompts/_common.txt (blue_apose_front) or prompts/_views.txt (the other blue views), then prompts/NAME.txt;
# refs attached with -i; the prompt is an argument and stdin is /dev/null (a piped prompt hangs Codex on the Spark).
# Output lands in gen/NAME.png. The red views come from red_views.py (no Codex call).
set -e
CODEX=${CODEX:-$(command -v codex || echo /home/linuxbrew/.linuxbrew/bin/codex)}
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
common=$HERE/prompts/_views.txt; [[ $name == blue_apose_front ]] && common=$HERE/prompts/_common.txt;
cd "$OUT" && "$CODEX" exec --skip-git-repo-check --sandbox workspace-write "$(cat "$common" "$HERE/prompts/$name.txt")" "${imgs[@]}" > "log_$name.txt" 2>&1 < /dev/null || true
# If the shell sandbox fails, the image tool's PNG stays in ~/.codex/generated_images/<session id>/: take the newest.
if [ ! -s "$OUT/$name.png" ]; then
  sid=$(grep -m1 "session id:" "log_$name.txt" | awk '{print $3}')
  img=$(ls -t "$HOME/.codex/generated_images/$sid/"*.png 2>/dev/null | head -1)
  [ -n "$img" ] && cp "$img" "$OUT/$name.png" && echo "copied $img"
fi
tail -3 "log_$name.txt"; ls -la "$OUT/$name.png"
