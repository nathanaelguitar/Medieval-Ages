#!/usr/bin/env bash
# Render frames of this checkout on a remote machine (the dev VM by default).
#
#   tools/render/run_remote.sh --frames 12 --out ~/render/job
#
# The target needs a checkout of this repo at --dir, a python that can import
# playwright, and the chromium build that matches that playwright. The target's
# checkout is what renders: this script syncs only tools/render/ into it, so the
# game, tests and baked world come from the target, not from here.
#
# Options (a flag wins over the environment variable it shares):
#   --frames N        frames to render (12)
#   --out DIR         output directory on the target (~/render/job)
#   --target HOST     ssh host (RENDER_TARGET, colab-vm)
#   --dir DIR         checkout root on the target (RENDER_DIR, ~/work)
#   --python PATH     python on the target (RENDER_PYTHON, then PYTHON; default:
#                     the first of ~/venv/bin/python and python3 that can
#                     import playwright)
#   --colab           shorthand for --target colab --dir /content/work; the
#                     dedicated Colab runner is tools/render/colab.sh
#   --upload          copy the frames with rclone (off by default)
#   --upload-dest D   rclone destination (RENDER_UPLOAD_DEST,
#                     gdrive:ma-renders/$(date +%F)/job)
#   -h, --help        this text
#
# Exit codes: 2 bad argument, 3 target unreachable, 4 target not ready (no
# checkout or no python with playwright), otherwise the renderer's own code.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

frames=12
out='~/render/job'
target="${RENDER_TARGET:-colab-vm}"
root="${RENDER_DIR:-~/work}"
py="${RENDER_PYTHON:-${PYTHON:-}}"
upload="${RENDER_UPLOAD:-0}"
dest="${RENDER_UPLOAD_DEST:-}"

die() {
  local code="$1"; shift
  echo "error: $*" >&2
  exit "$code"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --frames)      [ $# -ge 2 ] || die 2 "--frames needs a number"; frames="$2"; shift 2 ;;
    --out)         [ $# -ge 2 ] || die 2 "--out needs a directory"; out="$2"; shift 2 ;;
    --target)      [ $# -ge 2 ] || die 2 "--target needs an ssh host"; target="$2"; shift 2 ;;
    --dir)         [ $# -ge 2 ] || die 2 "--dir needs a directory"; root="$2"; shift 2 ;;
    --python)      [ $# -ge 2 ] || die 2 "--python needs a path"; py="$2"; shift 2 ;;
    --colab)       target=colab; root=/content/work; shift ;;
    --upload)      upload=1; shift ;;
    --upload-dest) [ $# -ge 2 ] || die 2 "--upload-dest needs a destination"; dest="$2"; upload=1; shift 2 ;;
    -h|--help)     sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)             die 2 "unknown argument: $1" ;;
  esac
done

case "$frames" in
  ''|*[!0-9]*) die 2 "--frames must be a whole number, got: $frames" ;;
esac
case "$upload" in
  1|yes|true) upload=1 ;;
  *)          upload=0 ;;
esac
if [ "$upload" = 1 ] && [ -n "$dest" ]; then
  case "$dest" in
    *:*) ;;
    *)   die 2 "--upload-dest must be an rclone remote:path, got: $dest" ;;
  esac
fi

if ! ssh -o ConnectTimeout=10 "$target" true 2>/dev/null; then
  echo "no runtime at $target." >&2
  case "$target:$root" in
    colab*:/content/work) echo "A Colab runtime lasts only while its notebook is open; start one, then rerun." >&2 ;;
    *)                    echo "Check the host answers: ssh $target true" >&2 ;;
  esac
  exit 3
fi

rhome="$(ssh "$target" 'printf %s "$HOME"')"
to_abs() {   # $1 path, $2 base for a relative path
  case "$1" in
    '~')    printf '%s' "$rhome" ;;
    '~/'*)  printf '%s/%s' "$rhome" "${1#"~/"}" ;;
    /*)     printf '%s' "$1" ;;
    *)      printf '%s/%s' "$2" "$1" ;;
  esac
}
root="$(to_abs "$root" "$rhome")"
out="$(to_abs "$out" "$root")"
q() { printf '%q' "$1"; }

# rsync hands its remote path to the remote shell unquoted
case "$root" in
  *[[:space:]]*|*"'"*|*'"'*|*'$'*|*'`'*|*\\*)
    die 2 "remote checkout path not supported (space or shell character): $root" ;;
esac
case "$out" in
  *$'\n'*) die 2 "remote output path must not contain a newline" ;;
esac

for f in ios/WebGame/index.html tests/test_overworld.py art/source/world_out; do
  if ! ssh "$target" "test -e $(q "$root/$f")" 2>/dev/null; then
    die 4 "no checkout at $root on $target: missing $f (clone the repo there or pass --dir)"
  fi
done

if [ -z "$py" ]; then
  py="$(ssh "$target" 'for p in "$HOME/venv/bin/python" python3; do
    if "$p" -c "import playwright" >/dev/null 2>&1; then printf "%s\n" "$p"; break; fi
  done')"
  [ -n "$py" ] || die 4 "no python with playwright on $target: tried ~/venv/bin/python and python3 (pass --python or set PYTHON)"
else
  case "$py" in
    '~'|'~/'*) py="$(to_abs "$py" "$rhome")" ;;
    /*)        ;;
    */*)       py="$(to_abs "$py" "$root")" ;;
  esac
  if ! ssh "$target" "command -v $(q "$py") >/dev/null 2>&1"; then
    die 4 "python not found on $target: $py (from --python or PYTHON)"
  fi
  if ! ssh "$target" "$(q "$py") -c 'import playwright'" >/dev/null 2>&1; then
    die 4 "python on $target cannot import playwright: $py (install playwright or pass --python)"
  fi
fi
echo "python: $py"

echo "syncing tools/render to $target:$root/tools/render"
rsync -a "$here/" "$target:$root/tools/render/" \
  || die 5 "rsync of tools/render to $target failed"

echo "rendering $frames frame(s) on $target in $root"
rc=0
ssh "$target" "cd $(q "$root") && $(q "$py") -u tools/render/render_frames.py --frames $frames --out $(q "$out")" || rc=$?
[ "$rc" -eq 0 ] || die "$rc" "render failed on $target (exit $rc)"
echo "frames are in $target:$out"

if [ "$upload" = 1 ]; then
  [ -n "$dest" ] || dest="gdrive:ma-renders/$(date +%F)/job"
  remote="${dest%%:*}"
  if ! ssh "$target" 'command -v rclone >/dev/null 2>&1'; then
    echo "upload skipped: rclone is not installed on $target"
  elif ! ssh "$target" "rclone listremotes 2>/dev/null | grep -qx $(q "$remote:")"; then
    echo "upload skipped: rclone remote '$remote' is not configured on $target"
  else
    ssh "$target" "rclone copy $(q "$out") $(q "$dest")" \
      || die 5 "upload of $out to $dest failed"
    echo "uploaded $out to $dest"
  fi
fi
