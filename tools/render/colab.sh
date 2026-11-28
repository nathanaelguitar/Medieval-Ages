#!/usr/bin/env bash
# Render a roam-world job on a Google Colab runtime, keeping the frames here.
#
#   colab new -s spark                   # once; the browser/CLI sign-in is yours
#   tools/render/colab.sh --frames 120 --out ~/render/colab-job
#
# The renderer is CPU only and needs no GPU. A plain session is enough; --gpu
# TYPE asks colab for one anyway (for example --gpu L4).
#
# What it does
#   1. stages the inputs the renderer needs into /content/work on the runtime
#      (game tree, two test helpers, the baked world, this tool) one time per
#      content revision;
#   2. installs playwright + chromium in /content/work/venv if missing;
#   3. pushes the manifest and any frames this machine already has, renders,
#      then pulls back the manifest and every frame whose sha256 it lacks.
#
# /content is wiped when the session stops, so this machine holds the durable
# copy. Rerun the same command after a death and only missing frames render.
# The script never signs in and prints no credentials; it uses the ssh host from
# ~/.ssh/config (default "colab-gpu"), whose ProxyCommand is the colab CLI.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"

target=colab-gpu
work=/content/work
job=/content/render/job
out="$HOME/render/colab-job"
frames=12
pybin=""
session=spark
gpu=""
do_stage=1
dry=0
rest=()
while [ $# -gt 0 ]; do
  case "$1" in
    --frames)   frames="${2:?--frames needs a number}"; shift 2 ;;
    --out)      out="${2:?--out needs a directory}"; shift 2 ;;
    --target)   target="${2:?--target needs an ssh host}"; shift 2 ;;
    --work)     work="${2:?--work needs a directory}"; shift 2 ;;
    --job)      job="${2:?--job needs a directory}"; shift 2 ;;
    --python)   pybin="${2:?--python needs a path}"; shift 2 ;;
    --session)  session="${2:?--session needs a name}"; shift 2 ;;
    --gpu)      gpu="${2:?--gpu needs a type}"; shift 2 ;;
    --no-stage) do_stage=0; shift ;;
    --dry-run)  dry=1; shift ;;
    -h|--help)  sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --)         shift; rest=("$@"); break ;;
    *)          echo "unknown argument: $1 (renderer options go after --)" >&2; exit 2 ;;
  esac
done
for a in "${rest[@]+"${rest[@]}"}"; do
  case "$a" in
    --out|--out=*|--frames|--frames=*)
      echo "pass --out and --frames to colab.sh, not after --" >&2; exit 2 ;;
  esac
done

venv="$work/venv"
browsers="$work/pw-browsers"
[ -n "$pybin" ] || pybin="$venv/bin/python"
pwver="$(python3 -c 'import importlib.metadata as m; print(m.version("playwright"))' 2>/dev/null || true)"
pwver="${pwver:-1.58.0}"

# remote commands are built as shell strings, so these paths must survive one
# round of remote re-parsing: reject what would change meaning or break quotes
case "$frames" in
  ''|*[!0-9]*) echo "--frames must be a whole number, got: $frames" >&2; exit 2 ;;
esac
for v in "$work" "$job" "$out" "$pybin"; do
  case "$v" in
    *"'"*|*'"'*|*'$'*|*'`'*|*$'\n'*)
      echo "path not supported on the remote shell (quote, dollar or backtick): $v" >&2
      exit 2 ;;
  esac
done

quoted_rest=""
for a in "${rest[@]+"${rest[@]}"}"; do quoted_rest+=" $(printf '%q' "$a")"; done
ssh_run() { ssh -o ConnectTimeout=10 -o BatchMode=yes -o ServerAliveInterval=30 \
                -o ServerAliveCountMax=4 "$target" "$@"; }
stage=(ios/WebGame tests/test_overworld.py tests/pw_common.py art/source/world_out tools/render)

if [ "$dry" = 1 ]; then
  echo "target:     $target"
  echo "work:       $work  (staging: $([ "$do_stage" = 1 ] && echo yes || echo no))"
  echo "job:        $job"
  echo "pull to:    $out"
  echo "python:     $pybin"
  echo "playwright: $pwver, browsers in $browsers"
  echo "gpu:        ${gpu:-none (CPU only)}"
  echo "render:     --frames $frames --out $job$quoted_rest"
  exit 0
fi

if ! ssh_run true >/dev/null 2>&1; then
  start="colab new -s $session"
  [ -n "$gpu" ] && start="$start --gpu $gpu"
  echo "no runtime answers as '$target'." >&2
  echo "start one:  $start" >&2
  echo "then rerun. A Colab runtime lasts only while its session is open." >&2
  exit 3
fi

# ---- inputs, one stage per content revision ---------------------------------
if [ "$do_stage" = 1 ]; then
  fp="$(cd "$root" && find "${stage[@]}" -type f -print0 2>/dev/null \
        | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-32)"
  stamp="$work/.stage-$fp"
  if ssh_run "test -f '$stamp' && test -f '$work/ios/WebGame/index.html' && test -f '$work/tests/test_overworld.py'" >/dev/null 2>&1; then
    echo "inputs already staged at $target:$work"
  else
    echo "staging inputs to $target:$work (one time per content revision)"
    tar -C "$root" --exclude='__pycache__' --exclude='*.pyc' -cf - "${stage[@]}" \
      | ssh_run "mkdir -p '$work' && tar -C '$work' -xf - && touch '$stamp'"
  fi
else
  echo "input staging skipped (--no-stage)"
fi

# ---- playwright + chromium on the runtime -----------------------------------
# a heredoc keeps the remote script readable instead of stacking quotes
ssh_run bash -s <<RSH
set -e
mkdir -p '$job' '$browsers'
if [ ! -x '$pybin' ]; then
  python3 -m venv '$venv' || { apt-get -qq update && apt-get -qq install -y python3-venv && python3 -m venv '$venv'; }
fi
have=\$('$pybin' -c 'import importlib.metadata as m; print(m.version("playwright"))' 2>/dev/null || true)
if [ "\$have" != '$pwver' ]; then
  echo "installing playwright $pwver on the runtime (now: \${have:-none}); frames resume only between equal versions"
  '$pybin' -m pip -q install --upgrade 'playwright==$pwver'
fi
if ! find '$browsers' -maxdepth 1 -type d \( -name 'chromium-*' -o -name 'chromium_headless_shell-*' \) -print -quit | grep -q .; then
  PLAYWRIGHT_BROWSERS_PATH='$browsers' '$pybin' -m playwright install --with-deps chromium \
    || PLAYWRIGHT_BROWSERS_PATH='$browsers' '$pybin' -m playwright install chromium
fi
echo "runtime python \$('$pybin' -c 'import sys;print(sys.version.split()[0])')"
RSH

# ---- hand the runtime the frames this machine already has --------------------
# The host is authoritative. A runtime job left over from a different seed,
# viewport, step or engine version is not reused: the local manifest is pushed
# over it, and the renderer clears those frames itself because the job changed.
mkdir -p "$out"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
remote_manifest="$tmp/remote-manifest.json"
if ssh_run "test -f '$job/manifest.json'" >/dev/null 2>&1; then
  ssh_run "cat '$job/manifest.json'" < /dev/null > "$remote_manifest"
else
  : > "$remote_manifest"
fi
push="$(OUT="$out" REMOTE="$remote_manifest" python3 - <<'PYCOMPARE'
import hashlib, json, os, sys
out, rpath = os.environ["OUT"], os.environ["REMOTE"]
KEYS = ("scene", "seed", "viewport", "step", "ticks", "engine", "pwVersion",
        "browserVersion")
try:
    rm = json.load(open(rpath))
except Exception:
    rm = None
try:
    lm = json.load(open(os.path.join(out, "manifest.json")))
except Exception:
    lm = None
if not isinstance(lm, dict):
    print("keep-manifest"); sys.exit(0)
# this tree's renderer does not record pwVersion/browserVersion; when both
# sides lack them they compare equal, so an absent build id does not block
compatible = (isinstance(rm, dict) and all(rm.get(k) == lm.get(k) for k in KEYS))
push_manifest = not compatible          # no remote job, or a different job
rim = (rm or {}).get("items", {}) if isinstance(rm, dict) else {}
print("push-manifest" if push_manifest else "keep-manifest")
for k, rec in sorted(lm.get("items", {}).items(), key=lambda kv: int(kv[0])):
    name = "frame_%05d.png" % int(k)
    p = os.path.join(out, name)
    if not os.path.exists(p) or rec.get("sha256") is None:
        continue
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != rec["sha256"]:
        continue                       # never hand the runtime a frame we cannot vouch for
    if push_manifest or rim.get(k, {}).get("sha256") != rec["sha256"]:
        print(name)
PYCOMPARE
)" || { echo "cannot compare local and runtime manifests" >&2; exit 6; }

first="$(printf '%s\n' "$push" | head -1)"
n_push="$(printf '%s\n' "$push" | tail -n +2 | sed '/^$/d' | wc -l)"
if [ "$first" = push-manifest ] || [ "$n_push" -gt 0 ]; then
  echo "pushing resume state to $target:$job (manifest: ${first#push-}, frames: $n_push)"
  { [ "$first" = push-manifest ] && printf 'manifest.json\n'
    printf '%s\n' "$push" | tail -n +2 | sed '/^$/d'; } \
    | tar -C "$out" -cf - -T - | ssh_run "tar -C '$job' -xf -"
else
  echo "runtime already holds this job and every frame this machine has"
fi

# ---- render -----------------------------------------------------------------
echo "rendering $frames frame(s) on $target:$job"
rc=0
ssh_run "cd '$work' && PLAYWRIGHT_BROWSERS_PATH='$browsers' '$pybin' -u tools/render/render_frames.py --frames '$frames' --out '$job'$quoted_rest" || rc=$?

# ---- pull back, also after a failure ---------------------------------------
# same temp dir and manifest path as the push step: this one is refetched now,
# after the render, and is what the pull and the merge below work from
if ssh_run "test -f '$job/manifest.json'" >/dev/null 2>&1; then
  ssh_run "cat '$job/manifest.json'" < /dev/null > "$remote_manifest"
else
  : > "$remote_manifest"
fi
have_remote=1
if [ ! -s "$remote_manifest" ]; then
  have_remote=0
  echo "the runtime wrote no manifest, so there is nothing to pull back" >&2
fi

# the runtime's job must be the job this machine holds before anything is
# pulled: otherwise a run with another seed/step/engine would overwrite good
# local frames. Nothing is touched when they disagree.
if [ "$have_remote" = 1 ]; then
  cjrc=0
  OUT="$out" REMOTE="$remote_manifest" python3 - "${rest[@]+"${rest[@]}"}" <<'PYJOB' || cjrc=$?
import json, os, sys
out, remote = os.environ["OUT"], os.environ["REMOTE"]
KEYS = ("scene", "seed", "viewport", "step", "ticks", "engine", "pwVersion",
        "browserVersion")
rm = json.load(open(remote))
try:
    lm = json.load(open(os.path.join(out, "manifest.json")))
except Exception:
    lm = {}
if not lm or not (lm.get("items") or any(lm.get(k) for k in KEYS)):
    # first run, no local manifest: adopt the runtime's job only when it is the
    # job this command just asked for, with a recorded engine build
    want = dict(scene="roam-world-home", seed=20261127, viewport=[1280, 720],
                step=0.05, ticks=40, engine="chromium")
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if "=" in a and a.startswith("--"):
            k, _, v = a.partition("=")
        elif a.startswith("--") and i + 1 < len(args):
            k, v = a, args[i + 1]
        else:
            continue
        if k == "--seed":
            want["seed"] = int(v)
        elif k == "--step":
            want["step"] = float(v)
        elif k == "--ticks":
            want["ticks"] = int(v)
        elif k == "--width":
            want["viewport"][0] = int(v)
        elif k == "--height":
            want["viewport"][1] = int(v)
        elif k == "--browser":
            want["engine"] = v
    bad = [k for k, v in want.items() if rm.get(k) != v]
    if not rm or bad:
        print("the runtime holds no manifest for this job (%s); nothing was pulled"
              % (", ".join(bad) or "no engine version recorded"), file=sys.stderr)
        sys.exit(3)
    sys.exit(0)
diff = [(k, lm.get(k), rm.get(k)) for k in KEYS if lm.get(k) != rm.get(k)]
if diff:
    print("the runtime rendered a different job than this output directory holds:",
          file=sys.stderr)
    for k, a, b in diff:
        print("  %-9s local %r, runtime %r" % (k, a, b), file=sys.stderr)
    print("nothing was pulled. Use a fresh --out for a job with different settings,"
          " or rerun without changing them.", file=sys.stderr)
    sys.exit(3)
PYJOB
  if [ "$cjrc" -ne 0 ]; then
    if [ "$rc" -eq 0 ]; then
      echo "the runtime now holds a different job; local frames are untouched" >&2
    else
      echo "the remote render exited $rc; local frames are untouched" >&2
    fi
    exit "$cjrc"
  fi
fi

pdir="$out/.pull"
mkdir -p "$pdir"
pull="$(OUT="$out" REMOTE="$tmp/remote-manifest.json" python3 - <<'PY'
import hashlib, json, os, sys
out, remote = os.environ["OUT"], os.environ["REMOTE"]
try:
    items = json.load(open(remote)).get("items", {})
except Exception as exc:
    print("remote manifest is unreadable: %s" % exc, file=sys.stderr)
    sys.exit(1)
for k, rec in sorted(items.items(), key=lambda kv: int(kv[0])):
    name = "frame_%05d.png" % int(k)
    p = os.path.join(out, name)
    try:
        if os.path.getsize(p) == rec["bytes"]:
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() == rec["sha256"]:
                continue
    except Exception:
        pass
    print(name)
PY
)" || { echo "cannot read the remote manifest" >&2; exit 6; }

pulled=0
while [ "$have_remote" = 1 ] && read -r name; do
  [ -n "$name" ] || continue
  want="$(REMOTE="$tmp/remote-manifest.json" NAME="$name" python3 -c '
import json, os
rec = json.load(open(os.environ["REMOTE"]))["items"][str(int(os.environ["NAME"][6:-4]))]
print(rec["sha256"], rec["bytes"])')"
  want_sha="${want% *}"; want_bytes="${want#* }"
  part="$pdir/$name.part"
  if ! ssh_run "cat '$job/$name'" < /dev/null > "$part"; then
    echo "pull of $name failed" >&2; exit 6
  fi
  got_bytes="$(wc -c < "$part" | tr -d ' ')"
  got_sha="$(sha256sum "$part" | cut -d' ' -f1)"
  if [ "$got_bytes" != "$want_bytes" ] || [ "$got_sha" != "$want_sha" ]; then
    echo "pull of $name failed verification (got $got_bytes bytes, $got_sha)" >&2
    exit 6
  fi
  mv -f "$part" "$out/$name"
  pulled=$((pulled + 1))
done <<< "$pull"
rmdir "$pdir" 2>/dev/null || true
echo "pulled $pulled frame(s) from $target:$job"

# merge the remote manifest into the local one: keep local records the runtime
# never had, take the runtime's record for every frame that now matches it, and
# refuse to merge at all if the runtime ran a different job (different seed,
# viewport, step, ticks, engine or playwright version)
mrc=0
if [ "$have_remote" = 1 ]; then
OUT="$out" REMOTE="$remote_manifest" python3 - <<'PYMERGE' || mrc=$?
import hashlib, json, os, sys
out, remote = os.environ["OUT"], os.environ["REMOTE"]
KEYS = ("scene", "seed", "viewport", "step", "ticks", "engine", "pwVersion",
        "browserVersion")
rm = json.load(open(remote))
lp = os.path.join(out, "manifest.json")
try:
    lm = json.load(open(lp))
except Exception:
    lm = {}
# no local manifest yet (first run): adopt the runtime's job record
diff = [] if not lm.get("items") and not any(lm.get(k) for k in KEYS) else \
       [k for k in KEYS if rm.get(k) != lm.get(k)]
if diff:
    print("the runtime ran a different job (%s); the local manifest was left alone"
          % ", ".join("%s %r != %r" % (k, lm.get(k), rm.get(k)) for k in diff),
          file=sys.stderr)
    sys.exit(3)
items = dict(lm.get("items", {}))
for k, rec in rm.get("items", {}).items():
    p = os.path.join(out, "frame_%05d.png" % int(k))
    try:
        if os.path.getsize(p) != rec["bytes"]:
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() == rec["sha256"]:
            items[k] = rec
    except Exception:
        continue
lm.update({k: v for k, v in rm.items() if k != "items"})
lm["items"] = items
tmp = lp + ".part"
with open(tmp, "w") as fh:
    fh.write(json.dumps(lm, indent=1)); fh.flush(); os.fsync(fh.fileno())
os.replace(tmp, lp)
PYMERGE
fi
if [ "$mrc" -ne 0 ]; then
  echo "manifest merge refused (exit $mrc); frames on this machine are untouched" >&2
  exit "$mrc"
fi

# ---- verify here, where the frames live ------------------------------------
vrc=0
OUT="$out" FRAMES="$frames" python3 - <<'PYVERIFY' || vrc=$?
import hashlib, json, os, sys
out, frames = os.environ["OUT"], int(os.environ["FRAMES"])
try:
    items = json.load(open(os.path.join(out, "manifest.json")))["items"]
except Exception as exc:
    print("verification failed: cannot read %s/manifest.json: %s" % (out, exc),
          file=sys.stderr)
    sys.exit(1)
bad = []
for i in range(frames):
    name = "frame_%05d.png" % i
    rec = items.get(str(i))
    if not isinstance(rec, dict):
        bad.append("%s: no manifest record" % name)
        continue
    path = os.path.join(out, name)
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        bad.append("%s: %s" % (name, exc))
        continue
    if size != rec.get("bytes"):
        bad.append("%s: size %d != %r" % (name, size, rec.get("bytes")))
        continue
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != rec.get("sha256"):
        bad.append("%s: sha256 mismatch" % name)
for b in bad:
    print("verification failed: " + b, file=sys.stderr)
if bad:
    sys.exit(1)
print("verified %d frame(s) in %s" % (frames, out))
PYVERIFY

if [ "$rc" -ne 0 ]; then
  echo "remote render exited $rc; frames so far are in $out (rerun to resume)" >&2
  exit "$rc"
fi
if [ "$vrc" -ne 0 ]; then
  echo "verification failed for $out" >&2
  exit 4
fi
echo "done: $frames frames in $out (runtime copy at $job, which dies with the session)"
