# Engine spike: sliding active window over a global tile map (2026-11-20 spike, branch worktree-agent-a9af0f8be7e6fe0c9)

Question (docs/OVERWORLD_DESIGN.md, "Engine decision"): can the existing JavaScript RTS engine play an open, compressed Europe by simulating a
small ACTIVE WINDOW around the player's group while everything else is a global typed-array map plus dormant per-chunk state? Answer: yes. The
prototype below works end to end, the shift costs about 1 ms (0.15 to 0.4 ms once warm), and the engine needed ONE changed line plus two script tags.

## What was built (all behind `index.html#roam`, not wired to any menu)

| File | Role |
| --- | --- |
| `ios/WebGame/window.js` | `PE_WINDOW`: global map, chunk generator, window fill, shift, dormant store, JSON export. Inert unless the hash is `#roam`; then it publishes `window.PE_WIN_SIZE`. |
| `ios/WebGame/roam.js` | The demo: Feudal start (Town Center + 3 villagers, 350/600/250/100, nothing else) beside a real settlement site, a global walk goal with hop steering, smooth camera, HUD (West / East / North / South / Town Center buttons), settlement flags, test hooks `PE_ROAM.go/ff/info/snap`. |
| `ios/WebGame/index.html` | `const MAP=window.PE_WIN_SIZE\|\|56` and the two `<script>` tags. Nothing else. |
| `tests/test_window_spike.py` | Headless test and benchmark (below). |

URLs: `#roam` (window 56, G 1024, F 4, start Reims), `#roam&win=96&g=2048&f=6&start=fr-orleans&margin=8`.

### Global map (window.js)

* G x G tiles, one tile = 4000/F m (`f` parameter, default F=4: 1 tile = 1 km). Layers, 7 bytes per tile: tile type (engine codes 0 grass, 1 dirt, 2 water, 3 sand),
  elevation 0..2, forest density, water depth, colour index, decor, flags (river, site, impassable rock). The start settlement sits at the centre.
* Derived deterministically from the baked world: terrain class per cell with a value-noise jitter on the lookup (organic coasts), smooth bilinear
  "hilliness" and "forest" fields from the class table (hills/mountains/snow raise elevation, forest cells raise density), sea/coast/lake/void are water,
  beaches are sand, rivers from `geo.json` polylines rasterised per chunk (width 1 or 2 tiles, a ford every 36 tiles so a river never walls the map),
  the ground near every settlement site is flattened, sites are flagged from `nodes.json` (272 sites inside G=1024 at F=4).
* Hash and noise are integer-only (`Math.imul`, no `Math.sin`, no `Math.random`), so a chunk is a pure function of (world, seed, chunk key).
* Chunk size CH = window / 2. Tile layers are generated lazily per chunk; resources (trees from the forest layer, gold and stone patches weighted by hills,
  berries, boar, plus the village-style home resources next to a settlement site) are generated per chunk on demand by a seeded generator and
  returned as plain descriptors (`chunkRes`), so they can be checksummed.

### The window (window.js)

* The engine arrays (`tiles`, `elev`, `grid`, `decor`, `waterD`, `tileCol`, `vhCache`) keep their size MAP x MAP = the window; `fillWindow` copies the window out of the
  global layers. Engine entities live in LOCAL window coordinates (global = local + origin).
* `tick()` (called every frame from roam.js): when the centre of the selected group (else all the player's units) is within `margin` (8) tiles of a window edge,
  `shiftTo` moves the origin by one chunk (half a window) in that direction, so the group lands about 20 tiles from the near edge and 36 from the far one (no ping-pong).
* `shiftTo`: partition every unit, building, resource, arrow by chunk. Inside: translate every coordinate field (x y lx ly dx dy sax say workAt, path points,
  order x/y/ax/ay/pt, queued orders, building tx ty cx cy gx gy rally, resource tx ty gx gy hx hy goal, arrows, floating text) and shift the camera and the
  particles by the same iso offset, so the camera continues smoothly with no fade. Outside: translate to global and park under its chunk key in
  `dormant` (a Map). A chunk leaving keeps ITS surviving resources (depleted trees stay gone), a chunk entering restores its sleepers or generates fresh ones.
  Then rebuild `resMap`, `grid`, `gateAt`, `stakeAt`, repair order/target references that now point at sleeping things (the unit goes idle and is re-steered),
  filter `selection`, `groups`, `sheepSel`, refresh `ptc`/`etc`, `recalcPop`, `rebuildVH`. A garrisoned man follows his building; a building moves only if its whole footprint is inside the new window.
* `exportDormant()` / `importDormant()`: dormant chunks as plain JSON (references become ids or are dropped, orders go idle), round-trip tested.
* Hop steering (roam.js): the group has a GLOBAL goal; each unit plans 20-tile (30 at window 96) hops with `findPath`, trying 14 headings and re-planning after every shift.

## What assumes MAP in index.html, and the cost of changing it

* MAP is one `const` (line 848). It is read symbolically in ~83 places (render diagonals, `passable`, `findPath` key, `clampCam`, minimap scale, fog size `MAP*FOG_R`, `canPlace`,
  `wTile`, SaveV1 `meta.map`, village.js `C=28`). Every typed array is allocated once at load from it (`elev`, `vhCache`, `grid`, `tiles`, `decor`, `waterD`, `tileCol`).
* Minimal safe change (done): the constant takes its value from `window.PE_WIN_SIZE` at load. 56 and 96 both run with zero other edits. Cost: 1 line, 2 script tags.
* Making MAP a true runtime variable would mean re-allocating about eight arrays and `VS`; not needed, because the window size is fixed for a session.
* Hard-coded 56-isms that remain, all outside the roam path: village.js `C=28`, `genTerrain()` fixed resource coordinates and the boot camera `w2s(11,43)`, the campaign map scripts,
  SaveV1 (`meta.map` must equal MAP, so a 56 save never loads in a 96 session, and a roam save needs origin + dormant blob added).
* Not covered by the spike (needs work, see order of work): fog (null in roam, like villages; needs a global explored bitmap), the minimap (shows only the window), AI and enemy simulation
  (off), pop cap (`recalcPop` only counts live buildings, so a dormant Town Center gives cap 0), sleeping economy (dormant gatherers freeze; production while away needs an offline formula per chunk), control groups
  forget dormant units, corpses and blood stains are cleared at a shift, `PE_SAVE` of a roam is disabled (the roam never writes the Continue slot).

## Test

`python3 tests/test_window_spike.py [--browser webkit|chromium] [--win 56|96] [--bench]` (headless, file://; the Mac has no playwright: rsync to `spark-ts:~/ma_cont` and run under
`~/bin/spark-claim -n 'medieval window spike' -d '...' -m 3 -- ...`; the bench needs `-m 6` for WebKit; the plain skirmish baseline in WebKit needs `-m 8`). It checks:
a 3-villager Feudal start, deterministic regeneration (the same chunk twice on a fresh instance, same terrain and resource checksums), 8+ shifts walking east with villagers (3) and Town Center (1)
counts exact after every shift, the Town Center dormant while away and restored at the same global tile on the way back, a felled tree not growing back, the dormant JSON round trip, a real-time
walk with frame gaps, no page errors. All green on WebKit and Chromium at window 56 and 96 (9 shifts at 56, 8 at 96 walking east; 18 after the round trip). Screenshots (WebKit, window 56): `/tmp/ow_preview/win_before.png`,
`win_after.png`, `win_far_east.png`, `win_back_home.png` (Chromium run copies; the WebKit ones are on the Spark in `/tmp/ow_preview_webkit56/`).

## Measurements (DGX Spark, loaded: load average 8 to 11; viewport 844x390; times in ms)

WebKit headless is software-rendered and rounds `performance.now()` to 1 ms, so its shift numbers are coarse; the "warm" column averages 800 shifts and is exact.

| | WebKit 56 | WebKit 96 | Chromium 56 | Chromium 96 |
| --- | --- | --- | --- | --- |
| Shift p50 (30 shifts, includes resource generation and re-indexing, tiles prefetched) | 1 | 2 | 0.7 | 1.2 |
| Shift p95 | 3 | 5 | 1.3 | 3.2 |
| Shift max | 4 | 6 | 2.3 | 6.2 |
| Shift, warm mean (800 ping-pong shifts, nothing to generate) | 0.17 | 0.40 | 0.15 | 0.39 |
| Cold chunk tile generation not hidden by prefetch (first shift) | 0 to 2 | 2 | 0 | 2.6 |
| `findPath` corner to corner in an open window (60 paths) mean | 1.05 | 2.1 | 0.61 | 1.8 |
| ... of which returned null (not diagnosed: a blocked or enclosed target, or the 4000-step cap) | 5/60 | 5/60 | 5/60 | 5/60 |
| Hop searches while walking (about 120): mean / max | 0.45 / 8 | 0.72 / 8 | 0.17 / 5.1 | 0.52 / 3.4 |
| ... returned null (steering then tries another heading) | 9 | 15 | 3 | 17 |
| `render()` per frame, window centred on the group | 23 | n/m | 10.5 | 10.9 |
| Real-time walk: frame mean / p95 / max | 83 / 103 / 128 | 87 / 113 / 136 | 16.7 / 17 / 24.5 | 17.1 / 19 / 33.8 |
| Frames that carried a shift (2 each) | 98, 82 | 89 | 17.3, 17.2 | 18.3, 17.6 |
| Plain skirmish baseline (`#sandbox`, same browser): frame mean / render | 111 / 43 | | 16.7 / 15.5 | |
| Dormant JSON after 9 shifts (22 chunks) | 186 KB | 397 KB | 186 KB | 397 KB |
| Resources alive in the window at start | 660 | 1245 | 660 | 1245 |

Reading: Chromium holds a steady 60 fps (16.7 ms) at both window sizes, and the frames that carry a shift are indistinguishable from their neighbours, so no fade is needed. WebKit headless on this CPU
cannot reach 60 fps for ANY scene (the existing skirmish is slower, 111 ms), so the honest statement is: the roam is no slower than the current skirmish and the shift adds about 1 to 5 ms to one frame.
The 60 fps claim is therefore verified only on Chromium; on-device WKWebView numbers still need a run. (n/m: the WebKit window-96 render figure, 2.8 ms, is not trustworthy, camera probably off the group.)
`render()` cost does not grow with the window because tiles are culled to the screen; resource count does (sprites on screen only).

Global map memory and build (`PE_WINDOW.buildAll`, every chunk, in-browser):

| G | tiles | typed arrays (7 B/tile) | build all chunks WebKit / Chromium | per chunk | land / water+void | sites |
| --- | --- | --- | --- | --- | --- | --- |
| 1024 | 1.05 M | 7.0 MB | 250 ms / 152 ms | 0.1 to 0.2 ms | 843 k / 205 k | 272 |
| 2048 | 4.19 M | 28 MB | 433 ms / 414 ms | 0.08 to 0.2 ms | 2.10 M / 2.09 M | 643 |

Chromium JS heap after the whole run: 40 MB (56) / 51 MB (96), game included. Half of the G=2048 map is void or sea (the baked world is 615 x 687 cells, so at F=4 the whole data is 2460 x 2748 tiles; G=2048
at F=4 is 83% of its width and runs off the data to the east and south). Elevation steps differ by more than 1 between neighbours in 0 tiles of the window (checked).

Scale: London to Edinburgh is 133 cells = 533 tiles at F=4 (800 at F=6). A villager walks 2.4 tiles/s: 3.7 minutes. One shift every 28 tiles (12 s) at window 56, every 48 tiles (20 s) at window 96.

## Recommendation

* Window: 56 for the first version. Same size as every village and battle today (balance, AI, SaveV1, audio distances all tuned to it), the village-sized base fits, and the shift is 0.15 to 3 ms.
  96 works with the same code (set `#roam&win=96`), costs 2 to 3 times the pathfinding and renders the same, but needs the A* cap (4000 iterations) raised or a hop planner, and doubles the entities in play. Keep it as a later option, not a default.
* Chunk size: window/2 = 28 tiles, shift by one chunk, trigger margin 8 (must stay below CH/2 or the window ping-pongs).
* Compression: F=4 (1 tile = 1 km). A 56-tile window is 56 km: one or two towns, 25 to 40 km apart, which matches the Overworld data. London to Edinburgh is 3.7 minutes for a villager.
* Global map: G=2048 at F=4 (16 to 28 MB; pack tile+colour+decor into 4 bytes to get 16 MB). It builds in under half a second even eagerly, so lazy chunking is optional: build lazily and prefetch for hitch-free play, or build all behind the loading card.
  Covering the whole baked world at F=4 needs G=2752 or F=3.
* What must change in `index.html` (smallest list): (1) `MAP` from the window size (done); (2) a "world mode" that routes `autosaveNow` and SaveV1 to window origin + dormant blob + global edits;
  (3) `recalcPop` and the resource panels count dormant buildings; (4) fog becomes a global explored bitmap with the window as a view; (5) minimap and overview read the global layers; (6) the 4000-iteration A* cap, or the roam hop planner moved into the engine;
  (7) `aiThink` and enemy production need an offline formula per dormant chunk (parked time stored per chunk), CoC style; (8) mountains and snow need real tiles (impassable rock is drawn as dirt today); (9) control groups and selection tolerate dormant members.
* Risks: A* returning null on blocked or forest-enclosed targets (3 to 14% of hop searches, handled by heading fan-out); entities with references across a chunk boundary (garrison, attack targets, queued orders) are reset to idle, which is right for the player's group but wrong for
  combat in progress at a shift edge (do not shift while the group is engaged, or shift only from the first idle frame); a building whose footprint straddles the new window edge stays dormant and leaves a hole (rule exists, never triggered in tests); dormant JSON grows with every visited chunk (186 KB after 22 chunks: store only changed chunks and regenerate the rest, it is deterministic);
  river and coast shapes are 1 km tiles, so rivers are 1-tile ditches with fords and coasts are blobby (needs an art pass); integer hashing keeps chunks bit-identical across devices, but the engine's own `Math.sin` value noise (ground patterns) is not guaranteed identical across JS engines (cosmetic only);
  the baked data edge: void renders as water, so the east frontier of Eastern Europe still has to be baked; WKWebView memory and fps are unmeasured here.
* Order of work: (1) productise `window.js` as the engine layer (world-mode flag, SaveV1 meta for origin + dormant, dormant chunk delta storage); (2) global fog + global minimap; (3) pop cap and economy for dormant chunks, offline production; (4) settlement sites as real places
  (the city-layout generator, then the TC placement rules); (5) encounters and camps as chunk resources/entities (PE_ENC onto `chunkRes`); (6) A* cap / hierarchical hop planner in the engine, shift-while-engaged rule; (7) bake the eastern frontier; (8) on-device WKWebView perf run before any release.

## Home view and the window size (2026-11-21, owner bug "Home idled my villagers, two were not selectable")

Cause: `PE_ROAM.homeView` shifts the window onto the village and `PE_HOME.leave` turned every own unit the shift parked into the marching party, wiping its order. Villagers who worked
farther from the Town Center than the window reaches (measured at 37, 40 and 46 tiles) became idle ghosts that live in the dormant records, not in `units`: not selectable by tap or box, not counted by Idle.
Fix: workers near home never join the party (they keep their order and earn in the catch-up), the Home window is the chunk-aligned one holding the most of the village, a ghost of an own villager wakes on tap, box
select or the Idle button (one chunk shift), the Idle counter counts sleeping idle villagers, a worker whose node is parked by a shift is re-bound to the nearest live node of the same kind (or keeps a global job), ghosts are drawn dimmed without the team ring.
Test: `tests/test_roam_home_idle.py`.

Window size 56 / 84 / 96 (`tests/test_window_spike.py --bench`, Spark, loaded; the test's own "8 shifts east" / "TC dormant" checks assume a 56 or 96 walk and fail at 84 by design of the walk length, not of the engine):

| | WebKit 56 | WebKit 84 | WebKit 96 | Chromium 56 | Chromium 84 | Chromium 96 |
| --- | --- | --- | --- | --- | --- | --- |
| Shift p50 / p95 / max ms | 1 / 4 / 4 | 4 / 11 / 11 | 3 / 9 / 11 | 1.0 / 2.3 / 2.8 | 3.7 / 4 / 4 | 1.8 / 4.4 / 5.7 |
| Shift warm mean ms | 0.26 | 0.28 | 0.35 | 0.21 | 0.34 | 0.32 |
| `findPath` corner to corner mean ms | 1.07 | 2.03 | n/m | 1.09 | 0.85 | n/m |
| Hop search mean / max ms | 0.32 / 7 | 0.66 / 7 | 0.48 / 8 | 0.22 / 7.1 | 0.23 / 2.8 | 0.38 / 14.5 |
| Frame mean / p95 / max ms (real-time walk) | 126 / 191 / 218 | 116 / 174 / 222 | 95 / 124 / 214 | 17.1 / 20.5 / 28.7 | 17.0 / 21.2 / 33.3 | 16.8 / 20.4 / 31.6 |
| Dormant JSON after the walk | 192 KB | 55 KB (1 shift) | 442 KB | 192 KB | 55 KB | 442 KB |

Reading: every size shifts in under 12 ms and holds Chromium at 60 fps; 84 and 96 cost roughly twice the pathfinding on WebKit. Recommendation: keep 56. A larger window does not remove the bug
(a gatherer 46 tiles out is outside 56 but a 90 tile excursion is outside 96 too) and doubles the entities in play; waking a ghost on demand covers any distance with the same 1 to 5 ms shift. MAP stays a per-session constant.
