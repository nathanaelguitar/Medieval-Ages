#!/bin/bash
# Build the multiplayer probe from a git-archive snapshot of the current HEAD, install it on the owner's iPhone and run it with --console.
# Unattended: prints one clear error and exits non-zero if the phone is locked / untrusted / unreachable (at most ONE retry, only for a tunnel timeout, NWError 60).
# Recipe = docs/PHONE_BUILDS.md (xcodegen in release/, Debug, team YPHP5T7N84, bundle com.nathanaelguitar.medievalages, next build number, nice -n 15, Xcode only).
# It does NOT upload anything and does not touch anything on the phone except installing this build over the existing copy and launching it with -mpprobe.
# Usage: tools/mp/ios_probe.sh [--udid UDID] [--timeout SECONDS] [--no-build APP_PATH]
set -u
UDID=00008130-001A71E121F2001C; BUNDLE=com.nathanaelguitar.medievalages; TEAM=YPHP5T7N84; TIMEOUT=600; PREBUILT=""
while [ $# -gt 0 ]; do case "$1" in --udid) UDID=$2; shift 2;; --timeout) TIMEOUT=$2; shift 2;; --no-build) PREBUILT=$2; shift 2;; *) echo "unknown argument $1" >&2; exit 64;; esac; done
REPO=$(git rev-parse --show-toplevel) || { echo "ios_probe: run inside the repo" >&2; exit 64; }
DATE=$(date +%Y%m%d-%H%M%S); LOG="$REPO/docs/mp/ios_probe_${DATE}.log"; JSON="$REPO/docs/mp/ios_probe_${DATE}.json"
mkdir -p "$REPO/docs/mp"; : > "$LOG"
die() { echo "ios_probe: ERROR: $*" | tee -a "$LOG" >&2; exit 1; }

# ---- 1. build (skipped with --no-build) ----
if [ -z "$PREBUILT" ]; then
  W=$(mktemp -d /tmp/ma-iosprobe.XXXXXX); HEADSHA=$(git -C "$REPO" rev-parse HEAD)
  echo "snapshot of HEAD $HEADSHA in $W" | tee -a "$LOG"
  git -C "$REPO" archive HEAD release ios | tar -x -C "$W" || die "git archive failed"
  # the release project references ../ios/WebGame through release/open-empire-mobile (a symlink in git): archive keeps it
  LAST=$(git -C "$REPO" show HEAD:docs/PHONE_BUILDS.md | grep -o '([0-9]*)  *[0-9]* MB' | grep -o '^([0-9]*)' | tr -d '()' | sort -n | tail -1)
  CUR=$(grep -o 'CURRENT_PROJECT_VERSION: "[0-9]*"' "$W/release/project.yml" | grep -o '[0-9]*' | head -1)
  NEXT=$(( ( ${LAST:-0} > ${CUR:-0} ? ${LAST:-0} : ${CUR:-0} ) + 1 ))
  sed -i '' "s/CURRENT_PROJECT_VERSION: \"[0-9]*\"/CURRENT_PROJECT_VERSION: \"$NEXT\"/" "$W/release/project.yml"
  echo "build number $NEXT (last recorded $LAST, project.yml $CUR)" | tee -a "$LOG"
  ( cd "$W/release" && nice -n 15 xcodegen ) >> "$LOG" 2>&1 || die "xcodegen failed (see $LOG)"
  ( cd "$W/release" && nice -n 15 xcodebuild -project MedievalAges.xcodeproj -scheme MedievalAges -configuration Debug \
      -destination "id=$UDID" -derivedDataPath "$W/dd" DEVELOPMENT_TEAM=$TEAM -allowProvisioningUpdates build ) >> "$LOG" 2>&1 || die "xcodebuild failed (see $LOG); a locked or untrusted phone fails here too"
  APP=$(find "$W/dd/Build/Products" -maxdepth 2 -name '*.app' | head -1); [ -n "$APP" ] || die "no .app produced"
else APP=$PREBUILT; fi

# ---- 2. install ----
run_devicectl() {   # $1 = what; rest = command. One retry only for a tunnel timeout.
  local what=$1; shift; local out
  out=$("$@" 2>&1); local rc=$?
  if [ $rc -ne 0 ] && echo "$out" | grep -q "NWError.*60\|NWError error 60"; then echo "ios_probe: tunnel timeout during $what, retrying once" | tee -a "$LOG"; sleep 5; out=$("$@" 2>&1); rc=$?; fi
  echo "$out" >> "$LOG"
  if [ $rc -ne 0 ]; then
    if echo "$out" | grep -qi "locked\|passcode\|unlock"; then die "the phone is LOCKED: unlock it and keep it awake, then run again. devicectl said: $(echo "$out" | tail -3 | tr '\n' ' ')"; fi
    if echo "$out" | grep -qi "not trusted\|untrusted\|trust this"; then die "the phone does not TRUST this Mac: unlock it and tap Trust. devicectl said: $(echo "$out" | tail -3 | tr '\n' ' ')"; fi
    die "$what failed: $(echo "$out" | tail -5 | tr '\n' ' ')"
  fi
}
run_devicectl install xcrun devicectl device install app --device "$UDID" "$APP"

# ---- 3. launch with the probe argument, console to the log, wait for MPPROBE_DONE ----
CON=$(mktemp /tmp/ma-iosprobe-console.XXXXXX)
run_launch() { xcrun devicectl device process launch --device "$UDID" --console --terminate-existing "$BUNDLE" -mpprobe > "$CON" 2>&1 & LPID=$!; }
run_launch; sleep 8
if grep -qi "NWError.*60" "$CON" && ! grep -q "MPPROBE" "$CON"; then kill $LPID 2>/dev/null; echo "ios_probe: tunnel timeout on launch, retrying once" | tee -a "$LOG"; sleep 5; run_launch; sleep 8; fi
if grep -qi "locked\|passcode\|unlock" "$CON" && ! grep -q "MPPROBE" "$CON"; then kill $LPID 2>/dev/null; cat "$CON" >> "$LOG"; die "the phone is LOCKED: unlock it, then run again. devicectl said: $(tail -3 "$CON" | tr '\n' ' ')"; fi
if grep -qi "not trusted\|untrusted" "$CON"; then kill $LPID 2>/dev/null; cat "$CON" >> "$LOG"; die "the phone does not trust this Mac: $(tail -3 "$CON" | tr '\n' ' ')"; fi
START=$(date +%s)
while true; do
  if grep -q "MPPROBE_DONE" "$CON"; then break; fi
  if ! kill -0 $LPID 2>/dev/null; then sleep 2; grep -q "MPPROBE_DONE" "$CON" && break; cat "$CON" >> "$LOG"; die "the app exited before MPPROBE_DONE: $(tail -5 "$CON" | tr '\n' ' ')"; fi
  if [ $(( $(date +%s) - START )) -gt "$TIMEOUT" ]; then kill $LPID 2>/dev/null; cat "$CON" >> "$LOG"; die "no MPPROBE_DONE within ${TIMEOUT}s"; fi
  sleep 3
done
sleep 2; kill $LPID 2>/dev/null; wait $LPID 2>/dev/null
cat "$CON" >> "$LOG"; rm -f "$CON"
# ---- 4. the Documents fallback copy (best effort; the console already carries the full report line) ----
xcrun devicectl device copy from --device "$UDID" --domain-type appDataContainer --domain-identifier "$BUNDLE" --source Documents/mpprobe.json --destination "$JSON" >> "$LOG" 2>&1 \
  && echo "pulled Documents/mpprobe.json -> $JSON" | tee -a "$LOG" || echo "ios_probe: (no Documents copy; use the console report in $LOG)" | tee -a "$LOG"
echo "ios_probe: done. log: $LOG"
echo "next: python3 tools/mp/compare_ios.py $LOG --spark-webkit docs/mp/probe_webkit.json --spark-chromium docs/mp/probe_chromium.json"
