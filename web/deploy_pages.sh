#!/bin/bash
# Publish the web build to Cloudflare Pages (project medieval-ages, https://medieval-ages.pages.dev,
# pretty URLs: /play, /privacy, /support). The old https://nathanaelguitar.github.io/Medieval-Ages/
# address is only a redirect stub repo now (github.com/nathanaelguitar/Medieval-Ages, remote `site`);
# never push game or site content there.
#
#   web/deploy_pages.sh [REV]      (default HEAD)
#
# The campaign and Castle Age ship on the web too: the user lifted the old "no campaign on the web" rule on
# 2026-10-18 ("Everything" to the site). Before that, a guard here refused any build that contained them.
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

"$REPO/scripts/pages_add_landing.sh" "$SITE"

# Self-links to the old GitHub Pages address point at the Cloudflare site instead.
{ grep -rlE 'nathanaelguitar\.github\.io/Medieval-Ages/' "$SITE" --include='*.html' --include='*.js' || true; } \
    | while IFS= read -r f; do
        sed -i '' -E 's#(https?://)?nathanaelguitar\.github\.io/Medieval-Ages/#https://medieval-ages.pages.dev/#g' "$f"
    done

cd "$SITE"
npx --yes wrangler pages deploy "$SITE" --project-name medieval-ages --branch main --commit-dirty=true
echo "deployed web build of $REV to https://medieval-ages.pages.dev"
