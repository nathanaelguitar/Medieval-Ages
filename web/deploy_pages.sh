#!/bin/bash
# Publish the web build to Cloudflare Pages (project medieval-ages, https://medieval-ages.pages.dev,
# pretty URLs: /play, /privacy, /support). The old https://nathanaelguitar.github.io/Medieval-Ages/
# address is only a redirect stub repo now (github.com/nathanaelguitar/Medieval-Ages, remote `site`);
# never push game or site content there.
#
#   web/deploy_pages.sh [REV]      (default HEAD)
#
# RULE: NEVER deploy a campaign / Castle Age build. That content must not be published to the web
# until the user says so. The guard below refuses any game build that contains it, so pass a
# pre-campaign revision (the live game is 0332391d). Do not weaken or bypass the guard.
#
# The game is ios/WebGame exactly as committed at REV (git archive), never the working tree, so
# uncommitted or in-progress edits are not shipped. scripts/pages_add_landing.sh then moves the game
# to play.html and installs the web/ homepage, as every site deploy must.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
REV="$(git -C "$REPO" rev-parse --short "${1:-HEAD}")"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
git -C "$REPO" archive "$REV" ios/WebGame | tar -x -C "$OUT"
SITE="$OUT/ios/WebGame"
find "$SITE" -name '_*.html' -delete            # stray test pages, if any were ever committed

# Campaign / Castle Age guard (game build only; the homepage copy may mention what is coming).
if ls "$SITE"/audio/camp_* >/dev/null 2>&1 || grep -qiE 'campaign|castle ?age' "$SITE"/*.html; then
    echo "REFUSING: $REV contains campaign / Castle Age content, which must never be deployed." >&2
    exit 1
fi

"$REPO/scripts/pages_add_landing.sh" "$SITE"

# Self-links to the old GitHub Pages address point at the Cloudflare site instead.
grep -rlE 'nathanaelguitar\.github\.io/Medieval-Ages/' "$SITE" --include='*.html' --include='*.js' \
    | while IFS= read -r f; do
        sed -i '' -E 's#(https?://)?nathanaelguitar\.github\.io/Medieval-Ages/#https://medieval-ages.pages.dev/#g' "$f"
    done

cd "$SITE"
npx --yes wrangler pages deploy "$SITE" --project-name medieval-ages --branch main --commit-dirty=true
echo "deployed web build of $REV to https://medieval-ages.pages.dev"
