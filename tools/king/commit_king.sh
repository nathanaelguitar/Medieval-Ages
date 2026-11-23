#!/bin/bash
# usage: commit_king.sh "message" file... (extra new/changed files taken from kw/, relative paths). Re-applies the hooks onto HEAD's CURRENT blobs and commits via a temporary index.
set -e
S=/private/tmp/claude-501/-Users-nathanaelguitar/77367593-131b-4688-8590-24630c0220e3/scratchpad
R=/Users/nathanaelguitar/ma-telemetry; MSG="$1"; shift
T=$(mktemp -d); cd $R
H=$(git rev-parse HEAD)
for f in ios/WebGame/index.html ios/WebGame/save.js ios/WebGame/remoteconfig.js telemetry-worker/src/config.js; do mkdir -p $T/$(dirname $f); git show $H:$f > $T/$f; done
if [ "$APPLY" = 1 ]; then python3 $S/kw/tools/king/apply_hooks.py $T; fi
node --check $T/ios/WebGame/save.js; node --check $T/ios/WebGame/remoteconfig.js; node $S/chkinline.js $T/ios/WebGame/index.html
IDX=$(mktemp -u); export GIT_INDEX_FILE=$IDX; git read-tree $H
add() { local sha=$(git hash-object -w "$1"); git update-index --add --cacheinfo 100644,$sha,"$2"; }
if [ "$APPLY" = 1 ]; then for f in ios/WebGame/index.html ios/WebGame/save.js ios/WebGame/remoteconfig.js telemetry-worker/src/config.js; do add $T/$f $f; done; fi
for f in "$@"; do node_chk=; case $f in *.js|*.cjs) node --check $S/kw/$f;; esac; add $S/kw/$f $f; done
[ "$(git rev-parse HEAD)" = "$H" ] || { echo "HEAD moved; rerun"; exit 2; }
git diff --cached --stat | tail -8
git commit -q -m "$MSG"; git log -1 --format='%h %s'
rm -f $IDX; rm -rf $T
