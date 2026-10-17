#!/bin/sh
# Turn a staged web build (the gh-pages tree) into the public site:
# the game moves to play.html and web/ becomes the homepage.
# Usage: scripts/pages_add_landing.sh <staged gh-pages dir>
set -e
D="$1"; R="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$D/index.html" ] || { echo "no index.html in $D"; exit 1; }
if grep -q 'id="startBtn"' "$D/index.html"; then mv "$D/index.html" "$D/play.html"; fi
cp "$R/web/index.html" "$D/index.html"
rm -rf "$D/assets" && cp -R "$R/web/assets" "$D/assets"
