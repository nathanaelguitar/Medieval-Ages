#!/usr/bin/env bash
# Render frames on the cloud tier. Default runs on the dev VM over ssh.
# When a Colab runtime exists, pass --colab and the same job runs there instead,
# with its output kept on the runtime's local disk and copied back to Drive.
# usage: tools/render/run_remote.sh --frames 12 [--out ~/render/job] [--colab]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
frames=12; out='~/render/job'; colab=0; target=colab-vm
while [ $# -gt 0 ]; do
  case "$1" in
    --frames) frames="$2"; shift 2 ;;
    --out) out="$2"; shift 2 ;;
    --colab) colab=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
if [ "$colab" = 1 ]; then target=colab; fi
if ! ssh -o ConnectTimeout=10 "$target" true 2>/dev/null; then
  echo "no runtime at $target." >&2
  echo "A Colab runtime lasts only while its notebook is open; start one, then rerun." >&2
  exit 3
fi
root="$([ "$colab" = 1 ] && echo /content/work || echo ~/work)"
rsync -a "$here/" "$target:$root/tools/render/"
ssh "$target" "cd $root && python3 tools/render/render_frames.py --frames $frames --out $out"
echo "frames are in $target:$out"
echo "to keep them: rclone copy $out gdrive:ma-renders/\$(date +%F)/job"
