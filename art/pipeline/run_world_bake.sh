#!/usr/bin/env bash
# Bake the overworld bundle (run on the Spark; source data lives in art/source/world).
#   ./art/pipeline/run_world_bake.sh            # bake + preview
# Python env: $WORLD_PY or ~/world_venv/bin/python (pip install pyshp shapely rasterio scipy pillow numpy)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="${WORLD_PY:-$HOME/world_venv/bin/python}"
SRC="${WORLD_SRC:-$ROOT/art/source/world}"
OUT="${WORLD_OUT:-$ROOT/art/source/world_out}"
NE="$SRC/ne"
# Natural Earth rivers supplement (not part of the base download): fetch once if missing
if [ ! -f "$NE/ne_10m_rivers_europe/ne_10m_rivers_europe.shp" ]; then
  mkdir -p "$NE/ne_10m_rivers_europe"
  curl -sfL -o "$NE/ne_10m_rivers_europe.zip" https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_rivers_europe.zip
  "$PY" -c "import zipfile,sys;zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$NE/ne_10m_rivers_europe.zip" "$NE/ne_10m_rivers_europe"
fi
# GeoNames cities5000 (CC BY 4.0): fills small-town density Natural Earth lacks
if [ ! -f "$SRC/geonames/cities5000.txt" ]; then
  mkdir -p "$SRC/geonames"
  curl -sfL -o "$SRC/geonames/cities5000.zip" https://download.geonames.org/export/dump/cities5000.zip
  "$PY" -c "import zipfile,sys;zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$SRC/geonames/cities5000.zip" "$SRC/geonames"
fi
nice -n 10 "$PY" "$HERE/world_bake.py" --src "$SRC" --out "$OUT" "$@"
nice -n 10 "$PY" "$HERE/world_preview.py" --bundle "$OUT" --out "${WORLD_PREVIEW_OUT:-$OUT}"
