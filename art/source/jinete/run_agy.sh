#!/bin/bash
# agy A-pose view generator. Usage: run_agy.sh <name>   where <name>=jn_blue_apose_<view>
set -u
AGY=/opt/homebrew/bin/agy
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/gen"; mkdir -p "$OUT"
name="$1"
HOBG="$HERE/../hobelar/gen"
LOOK="$HERE/ref/jinete_javelin_turnaround_360.png"
front="$OUT/jn_blue_apose_front.png"
case "$name" in
  jn_blue_apose_front)
    view=front
    img1="$HOBG/rider_blue_apose_front.png"
    img1desc="A-POSE and STYLE reference from another game rider. Match its strict A-pose stance, body proportions, framing, size-in-frame, flat grey studio background and render style exactly. Ignore its clothing and colours."
    img2="$LOOK"
    img2desc="A 16-view turnaround of THIS man on horseback. Use only his clothing, headwear, shield, javelins, materials and proportions. Ignore the horse, poses, camera, backgrounds and any team-cloth colour."
    ;;
  *)
    view="${name##*_}"
    img1="$front"
    img1desc="Front view of this exact same man. Match his face, headwear, tunic, padded jacket, sash, sword, javelins, hose and boots exactly. Same proportions, same size-in-frame, same flat grey studio background, same render."
    img2="$HOBG/rider_blue_apose_${view}.png"
    img2desc="A pose reference showing the camera direction for this view. Use its orientation and framing only. Ignore its clothing and colours."
    ;;
esac
PROMPT="Use your image-generator subagent to create ONE image and save it to disk as a file. Portrait 1024x1536. Flat mid-grey studio background, soft even studio light, orthographic-looking camera at chest height, subtle floor shadow.
Before generating, open and view these two reference files with your image-view tool:
IMG1: $img1 -- $img1desc
IMG2: $img2 -- $img2desc
Now generate the image per this description:

$(cat "$HERE/prompts/_jn.txt" "$HERE/prompts/_tail.txt" "$HERE/prompts/${name}.txt" 2>/dev/null)

After generating, open the saved file to confirm it shows the WHOLE figure in A-pose. Then print its absolute file path."
LOG="$OUT/gen_${name}.log"
BASE=$(mktemp /tmp/agybase.XXXXXX); touch "$BASE"
NEWF=$(mktemp /tmp/agynew.XXXXXX)
echo "GEN $name @ $(date)" > "$LOG"
( cd "$HERE" && "$AGY" --print-timeout 0 --dangerously-skip-permissions --prompt "$PROMPT" ) >> "$LOG" 2>&1
echo "agy_rc=$? @ $(date)" >> "$LOG"
find "$HOME/.gemini/antigravity-cli/brain" -maxdepth 3 \( -name '*.png' -o -name '*.jpg' \) -not -path '*/.system_generated/*' -newer "$BASE" 2>/dev/null > "$NEWF"
find "$HERE" \( -name '*.png' -o -name '*.jpg' \) -not -path "*/ref/*" -newer "$BASE" 2>/dev/null >> "$NEWF"
pick=$(sort -u "$NEWF" | xargs ls -t 2>/dev/null | head -1)
if [ -n "${pick:-}" ] && [ -f "$pick" ]; then
  cp "$pick" "$OUT/${name}.png"; echo "COPIED $pick -> gen/${name}.png" | tee -a "$LOG"
else
  echo "NO NEW IMAGE found" | tee -a "$LOG"
fi
rm -f "$BASE" "$NEWF"
