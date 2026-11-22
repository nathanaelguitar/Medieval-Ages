#!/bin/bash
# Pre-release checklist (docs/PRODUCTION_READINESS.md section 5). Read-only: builds, uploads, signs and deploys NOTHING.
#   scripts/prerelease_check.sh                       all static checks (+ the browser load check when Playwright is present)
#   scripts/prerelease_check.sh --plist-old PATH      also diff the Info.plist endpoints/keys of the new build (release/Info.plist) against PATH
#                                                      (the Info.plist inside the last good .xcarchive / .ipa)
#   scripts/prerelease_check.sh --no-browser --no-zip --quick
# The browser load check (file:// AND http, Begin pressed, three seconds played) runs only where Playwright exists, i.e. the Spark: use
#   ssh spark "cd ~/<your dir> && ~/bin/spark-claim -n 'medieval prerelease' -d check -m 4 -- scripts/prerelease_check.sh"
# Exit code 0 = no FAIL lines. WARN lines need a human look.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
exec python3 "$root/scripts/prerelease_check.py" "$@"
