#!/bin/bash
# One Codex image-generation call for the mounted shooters' riders (run_mounted_v1.sh): run_codex.sh NAME [ref.png ...]
# NAME = <rider>_blue_apose_<view>, rider xb (Mounted Crossbowman) or lb (Mounted Longbowman). Prompt = the front or views
# head + prompts/_<rider>.txt (the kit) + prompts/_tail.txt (pose, framing) + prompts/NAME.txt (the view). Refs attached with -i.
# Output lands in gen/NAME.png. The red views are made from these by red_views.py (no Codex call).
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/gen; mkdir -p "$OUT"
CODEX=${CODEX:-$(command -v codex || echo /home/linuxbrew/.linuxbrew/bin/codex)}
name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"); done
rider=${name%%_*}; head=$HERE/prompts/_head_views.txt; [[ $name == *_apose_front ]] && head=$HERE/prompts/_head_front.txt
# the prompt goes as the argument and stdin is /dev/null (codex exec otherwise also waits on stdin)
prompt=$(cat "$head" "$HERE/prompts/_$rider.txt" "$HERE/prompts/_tail.txt" "$HERE/prompts/$name.txt")
cd "$OUT" && timeout ${CODEX_TIMEOUT:-900} "$CODEX" exec --skip-git-repo-check "$prompt" "${imgs[@]}" < /dev/null > "log_$name.txt" 2>&1 || true
# On the Spark the Codex shell sandbox fails (linux-sandbox: legacy landlock), so the image tool's PNG often stays in
# ~/.codex/generated_images/<session id>/ and is never copied here: take the newest one from this run's session.
if [ ! -s "$OUT/$name.png" ]; then
  sid=$(grep -m1 "session id:" "log_$name.txt" | awk '{print $3}')
  img=$(ls -t "$HOME/.codex/generated_images/$sid/"*.png 2>/dev/null | head -1)
  [ -n "$img" ] && cp "$img" "$OUT/$name.png" && echo "copied $img"
fi
tail -3 "log_$name.txt"; ls -la "$OUT/$name.png"
