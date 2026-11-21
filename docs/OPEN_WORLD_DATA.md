# Open world overworld data (Phase 1: the bake)

The open world has two layers: a strategic **overworld** of Western Europe (settlements, marching
armies, ships) drawn from a pre-baked map bundled offline, and the existing 56x56 RTS instances that
load for every siege or city visit. This document covers the overworld bundle: how it is baked from real
geodata and how the client reads it. Nothing here touches `ios/WebGame/index.html`.

## Sources and attribution

| Data | Licence | Used for |
| --- | --- | --- |
| Natural Earth 10m (land, lakes, rivers_lake_centerlines, rivers_europe supplement, admin_0, admin_1, populated_places) | Public domain | coast, lakes, rivers, kingdom buckets, settlements |
| Copernicus DEM GLO-90 (1-degree COG tiles: 483 for the first bake, lon -11..16, plus 303 east-extension tiles, see below) | Free, attribution required | elevation, slope, relief, terrain classes |
| GeoNames cities5000 | CC BY 4.0, attribution required | small-town density (Natural Earth alone gives ~1 town per 10,000 km2) |

Credits text for the app (also in `manifest.json` `attribution`):

> Map data: Natural Earth (public domain). Contains modified Copernicus DEM GLO-90 data (c) DLR e.V. 2010-2014
> and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA;
> all rights reserved. Town positions and populations from GeoNames (geonames.org), CC BY 4.0.

### East extension (bake revision 2, 2026-11-20)

The bake was extended east from 615 to 756 columns and the void wedge removed. New inputs, nothing else changed:

| Data | Source | Licence | Where |
| --- | --- | --- | --- |
| 303 more Copernicus DEM GLO-90 tiles (every 1-degree tile touching the new grid that exists: Poland, Baltics, Belarus, Ukraine, Carpathians, Balkans, Scandinavia, N Africa) | `https://copernicus-dem-90m.s3.amazonaws.com/<tile>/<tile>.tif` (public AWS Open Data copy of the ESA/Copernicus product; no account) | same as above (free, attribution required) | `art/source/world/dem_east/` (new directory, not committed, 1.1 GB; ocean tiles do not exist and return 404) |
| Natural Earth 10m land, lakes, rivers, admin_0, populated_places | already in `art/source/world/ne/`, now read over the whole grid | public domain | |
| GeoNames cities5000 | already in `art/source/world/geonames/` | CC BY 4.0 | |

The tiles are only read as GeoTIFF rasters by rasterio; nothing downloaded is executed. The attribution text above already covers them.
Tile rule: every 1-degree tile touching the grid rectangle that is not already in `dem/`.

The kingdom/duchy regions are stylized for gameplay (derived from modern admin boundaries) and are
not historically exact.

## Running the bake

```
art/pipeline/run_world_bake.sh        # on the Spark: bake + previews
python3 tests/test_world_bake.py      # self-test (stdlib only; determinism test needs the source data)
```

Source data lives in `art/source/world/` (not committed): `ne/<layer>/*.shp`, `dem/*.tif`,
`geonames/cities5000.txt`. The wrapper fetches `ne_10m_rivers_europe` and `cities5000` if missing. Python deps
(venv `~/world_venv`): numpy scipy pyshp shapely rasterio pillow. The bake takes about a minute.
Output goes to `art/source/world_out/` (committed, under 1 MB). Previews (`preview_*.png`) are written by
`art/pipeline/world_preview.py` from the bundle only and are not committed.

The bake is deterministic: fixed seed (1415), sorted globs, fixed zlib level 9, sorted JSON keys, no
timestamps. Two runs give identical bytes (tested).

## Grid and projection

* Spherical **Lambert conformal conic**, R = 6371.0088 km, standard parallels 42 and 56 N, origin lat0 48 N, lon0 3 E.
  Conformal, so compass bearings and local shapes are right across France, England, Iberia and Germany.
* **1 cell = 4 km**. Why: a phone shows roughly 25x35 cells, i.e. 100x140 km, which holds 3 to 6 settlements
  (about one per 25-40 km radius) and the whole Dover strait (8 cells) reads at a glance. 4 km keeps
  Channel crossings and river valleys visible while the whole map stays under 0.4 MB compressed. An army marching
  25 km/day moves about 6 cells/day.
* Grid: **756 x 687 cells** (3024 x 2748 km). Revision 2 added 141 columns on the east; the north-west corner (`x0`, `ytop`) is unchanged, so every cell
  coordinate of the first bake (615 x 687) is still valid (`manifest.revision` = 2). Cell `(i, j)`: `i` east, `j` south, row-major, `j = 0` is the northern row.
  Cell centre in km: `x = x0 + (i + 0.5) * 4`, `y = ytop - (j + 0.5) * 4`, with `x0 = -1276`, `ytop = 1408`
  (also in `manifest.grid`).
* Forward (lon, lat degrees to km), `phi/lambda` radians:

```
t(p) = tan(pi/4 + p/2)
n    = ln(cos p1 / cos p2) / ln(t(p2) / t(p1))        p1 = 42 deg, p2 = 56 deg
F    = cos p1 * t(p1)^n / n
rho(phi) = R * F / t(phi)^n          rho0 = rho(48 deg)
x = rho * sin(n * (lambda - lambda0))     y = rho0 - rho * cos(n * (lambda - lambda0))
cell_x = (x - x0) / 4        cell_y = (ytop - y) / 4          (floor for the integer cell)
```

* Inverse: `dy = rho0 - y; rho = hypot(x, dy); theta = atan2(x, dy); phi = 2 atan((R F / rho)^(1/n)) - pi/2; lambda = lambda0 + theta/n`.
  `world_decode.js` implements both (`project`, `unproject`); the test checks JS against Python.
* **The grid is a clean rectangle of real data: there is no void (255) cell.** The first bake only had DEM tiles for lon -11..16 / lat 36..60, and the
  grid's bounding box in projected km stuck out of that lon/lat rectangle, leaving a diagonal void wedge (67,422 cells through Poland, Bohemia, Austria,
  the Adriatic, Calabria). Now DEM tiles cover the whole rectangle (lat ~34..64 on the north and south edges; the east edge is a vertical line in
  projected km, lon 22 E at the Ionian Sea to 33 E in the north-east) and the Natural Earth polygons are clipped to a lon/lat box that contains the grid.
  Class 255 stays in the class table for compatibility but is never emitted. Settlements are still only placed inside lat 36..60.
  The Adriatic is now linked to the western seas through Otranto.

## Bundle files (`art/source/world_out/`)

| File | Content |
| --- | --- |
| `manifest.json` | grid, projection, layer table (raw size, SHA-1), classes, bit tables, regions, counts, attribution |
| `terrain.z` `elev.z` `river.z` `nav.z` `region.z` | one Uint8 layer each, `W*H` bytes row-major, **zlib-wrapped deflate** (RFC 1950) |
| `lanes.z` | sea-lane graph, zlib, little-endian binary |
| `nodes.json` | settlements |
| `geo.json` | river polylines and lake polygons for drawing |
| `world_inline.js` | optional: everything above as `window.MA_WORLD = {...}` (base64) so it loads from `file://` with no fetch |

Size (bytes, without `world_inline.js`): about 575 KB (was 386 KB); the inline script adds about 681 KB (was 458 KB), 1,256 KB in all (was 843 KB). The caps are 3 MB
for France+England and 8 MB for everything; the whole map fits both (checked by the tests).

### Decoding

`inflate` = zlib inflate: `DecompressionStream('deflate')` (WKWebView / Safari 16.4+), Node `zlib.inflateSync`, or
`fflate.unzlibSync` as a fallback. Then:

```js
const w = await MAWorld.load('world/');              // fetch the files (art/pipeline/world_decode.js)
const w = await MAWorld.fromInline(window.MA_WORLD); // inlined variant, works under file://
w.terrain[cy * w.W + cx]                             // Uint8Array(W*H), also w.elev, w.river, w.nav, w.region
```

`world_decode.js` is a plain script (UMD, not an ES module); under Node use `MAWorld.loadNode(dir)`.

### Layers

**terrain** class byte:

| id | class | movement |
| --- | --- | --- |
| 0 | sea | ships only |
| 1 | coast (sea within 2 cells of land, shallows) | ships only |
| 2 | lake | impassable to land units **and** ships |
| 3 | plains | fast |
| 4 | forest (forest-prone lowland) | slow, cover |
| 5 | hills | slower |
| 6 | mountains | walkable, slowest |
| 7 | snow / high mountains | impassable except carved passes |
| 255 | void | outside the data (fog), impassable |

Derivation: land/sea from the Natural Earth land polygon (4x4 supersample, majority); lakes from the NE lake
polygons; DEM tiles are reduced to 720 m block means, then per cell mean, max and relief (range of block means).
Hills: relief >= 200 m, or effective height >= 800 m with relief >= 120. Mountains: effective height
`(mean+max)/2 >= 1100 m`, or relief >= 700 m with mean >= 500 m. Snow: effective height >= 2300 m. Forest has no
land-cover source: it is seeded smooth noise (fixed seed) biased by latitude, elevation, rivers, coast, a list of named
medieval forests (Ardennes, Black Forest, Landes, Sherwood, Weald, Fontainebleau ...) and open ground (Beauce, Champagne,
Meseta ...), thresholded at the 70th percentile of northern lowlands, with towns kept in cleared land.

**elev**: horizontal delta filter (`out[x] = (v[x] - v[x-1]) mod 256` per row, `out[0] = v[0]`); decode with a running sum
mod 256. Metres = `4800 * (b / 255)^2` (gamma 2: fine detail in the lowlands, 255 = 4800 m). Sea is 0.

**nav** bits: `1` walkable by land units, `2` sailable (sea or coast in a water body of >= 150 cells, 4-connected),
`4` carved pass cell, `8` coastal land (a sailable cell within 1.5 cells). Walkable and sailable never overlap; lakes,
void and snow have neither. **Land units must only be placed on or routed through `nav & 1` cells, ships only through `nav & 2`.**

**river** bits: `1` river passes through the cell, `2` major river (large rivers by name or Natural Earth scale rank <= 8:
Seine, Loire, Garonne, Rhone, Rhine, Thames, Severn, Tagus, Ebro, Elbe, Danube ...), `4` river mouth (next to sailable water).
Rivers do not block movement by themselves; crossing penalties are up to the client.

**region** id (0 = sea / none):

| id | region | | id | region |
| --- | --- | --- | --- | --- |
| 1 | England | | 11 | Languedoc and Provence |
| 2 | Wales | | 12 | Castile |
| 3 | Scotland | | 13 | Aragon |
| 4 | Ireland | | 14 | Navarre |
| 5 | France (crown lands) | | 15 | Portugal |
| 6 | Normandy | | 16 | Holy Roman Empire |
| 7 | Brittany | | 17 | Italian States |
| 8 | Aquitaine (Guyenne, Gascony, Poitou) | | 18 | Other Lands |
| 9 | Burgundy (duchy, Franche-Comte) | | 19 | Savoy |
| 10 | Burgundian Low Countries | | 20 | Bohemia (Czechia) |
| 21 | Poland | | 22 | Hungary (HUN SVK HRV) |
| 23 | Teutonic Order and Livonia (EST LVA) | | 24 | Lithuania and the Eastern Lands (LTU BLR UKR RUS MDA) |
| 25 | Balkans (SRB BIH MNE ALB MKD BGR GRC ROU) | | 26 | Scandinavia (DNK SWE NOR FIN) |

Built from Natural Earth admin_0 and admin_1 (England/Wales/Scotland from `geonunit`, French departments and regions,
Spanish autonomous communities); land cells no polygon covers take the nearest region. Roussillon is Aragon, Alsace and
Lorraine are Imperial, Savoie and Piedmont are Savoy. Colours and short codes are in `manifest.regions`.

### East frontier (no black edges)

Land near the east edge fades into impassable wilderness (`frontier()` in `world_bake.py`, constants in `manifest.frontier`): over the last 36 columns a smooth
noise field plus a ramp turns open ground into primeval forest and ridges, with impassable thickets and bogs (`nav & 1` cleared) growing denser
toward the edge; the last 10 columns are fully blocked. Blocked cells keep a natural class (plains become forest, hills become mountains, mountains and
snow stay) with the walk bit cleared, so **walk code must keep reading `nav & 1`, not the terrain class** (forest and mountains near the edge can be
impassable). Sea is untouched (ships-only water meets the edge in the Ionian/Aegean and Baltic, like the Atlantic edges). The other three edges get a thin
land rim (10 cells fading, 3 fully blocked) so no walkable terrain is cut by the map edge (Norway/Sweden at the top, the Atlas at the bottom). No settlement
is placed in the east margin (36 cells) or the rim. The Carpathian arc and Dinaric/Balkan ranges are real DEM mountains; the Belarus lowlands and the Baltic
hinterland dissolve into the forest wall.

### Mountain passes

Snow cells are impassable except along hand-authored corridors that stay open (class downgraded to mountains,
`nav` bit 4): Roncesvalles, Somport, Perthus, Bielsa-Aragnouet, Port de Venasque, Puymorens, Brenner, Reschen, Mont
Cenis, Montgenevre, Great and Little St Bernard, Simplon, St Gotthard, Splugen, Col de Tende, Arlberg, Tauern,
Somosierra (table `PASSES` in `world_bake.py`). The test floods land from Paris and requires Zaragoza, Pamplona, Turin,
Innsbruck, Lyon, Madrid and Aachen to be reachable while London is not.

The bake left the pass bit set on 14 edge cells with the walk bit cleared (Brenner 478,370..372; St Gotthard 424,381..382, 423,383, 427..429,391..393; Roncesvalles 224,492;
Perthus 316,499..500). `world_decode.js` patches them at load: the walk bit is set wherever the pass bit is (the baked files are unchanged).

### nodes.json

```
{ "admin1": ["Greater London", ...],
  "nodes": [ { "id": "fr-paris", "n": "Paris", "x": 307, "y": 328, "lon": 2.3522, "lat": 48.8566,
               "t": 1, "pop": 9904000, "k": 5, "a": 0, "cur": 1, "port": 0, "dock": -1 }, ... ] }
```

* `id` is stable and unique: country prefix + ascii slug (`fr-`, `en-`, `sc-`, `wl-`, `ni-`, `es-`, `pt-`, `de-` ...; a
  duplicate name gets `-2`, `-3`). `x,y` is the walkable cell (the town is snapped to land; one node per cell).
* `t` tier 1..4 (>= 1 M, >= 250 k, >= 50 k, smaller), `pop` modern population (Natural Earth `POP_MAX` or GeoNames), `k` region id,
  `a` index into `admin1`, `cur` 1 for the 114 hand-curated medieval towns and Hundred Years' War sites (Crecy, Azincourt,
  Formigny, Harfleur, Castillon, Domremy ...; coordinates approximate to a few km).
* Selection (deterministic): curated first, then Natural Earth, then GeoNames cities5000, greedily by importance
  with at least 45 km between towns (12 km for cities over 1 M) so density is about one town per 25-40 km radius
  (France 3500 km2 per node, England 2300, Castile 4200).
* **Ports**: `port` 0 none, 1 coastal (a sailable cell within 2 cells), 2 river or hinted harbour (large river and sea within 16 cells,
  or a named harbour such as London, Southampton, Bordeaux, Lisbon, Rouen with sea within 8 cells). `dock` is the index of
  the port's vertex in the lane graph (always a sailable cell), -1 when not a port.

### lanes.z (sea-lane graph)

After inflate: `uint16 nV, uint16 nE`, then `nV` pairs of `uint16 x, y` (cell indices of sailable cells), then `nE`
pairs of `uint16 a, b` vertex indices (undirected; weight = Euclidean cell distance). Vertices are one open-water
waypoint per 8x8 block, port docks, and a few bridge vertices where a strait is too narrow for the waypoint lattice
(Gibraltar). **Every edge is a straight segment between two cell centres; sampling it every 0.25 cell (point in cell-centre coordinates, `floor` to the containing cell) only ever hits sailable cells**, so no lane crosses land. The bake drops any edge failing this check and the tests check them again. Path-find with Dijkstra from one `dock` to another.

### geo.json

`rivers: [{n, m, p}]` (`m` 1 = major; `p` = flat `[x0, y0, x1, y1 ...]` in **quarter cells**, divide by 4 for cell units, Douglas-Peucker
1.5 km) and `lakes: [{n, p}]` (outer rings, lakes over 150 km2). Use them to draw smooth rivers and lake shapes.

## Limits and decisions

* Natural Earth has no land cover or roads; forest is a documented heuristic and roads are not part of this bake.
* Modern populations are used for tiering (the only data available); the curated list corrects the medieval picture
  for England, France and a few others.
* Natural Earth rivers are the large ones only (328 lines, 7203 major-river cells); small streams are absent.
* Coast and shallows are one 4 km ring: there is no bathymetry.
* The top edge cuts Estonia and the Gulf of Finland (grid top is lat ~58 at 25 E: the north-west corner was kept so old cell coordinates stay valid).
