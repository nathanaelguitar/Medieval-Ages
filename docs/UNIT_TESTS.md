# Unit tests (tests/unit/)

Fast, deterministic, DOM-free unit tests for the open-world modules. Plain Node 22, no dependencies, no browser, no network. Measured on the Mac
(2026-11-21): 4.4 to 5.7 s wall for the whole suite over 10 consecutive runs (about 16 s of CPU across 4 worker processes) at a load average of
11 to 25; 10 to 23 s while the machine sat at a load average of 30 to 200. 144 tests, 807 assertion sites, about 4,800 assertions executed. They pin down the pure logic and the edge cases; the
headless-browser integration tests (`tests/test_roam_*.py`, `test_window_spike.py`, ... on the Spark) stay the end-to-end layer.

## Run

```sh
node tests/unit/run_all.cjs            # every *.test.cjs, 4 processes at a time; summary table; exit 1 on any failure
node tests/unit/run_all.cjs -v         # also every test line
node tests/unit/run_all.cjs home save  # only the files whose name contains a word
node tests/unit/home.test.cjs          # one file
```

Output per file: tests, passed, `known` (expected failures, see below), FAIL, `asserts` (assertion calls executed: a loop counts every turn) and
`sites` (assertion calls written in the source). Each test line shows its own assertion count and time.

The files are `.cjs` on purpose: a `package.json` with `"type": "module"` above the repo (the owner's `~/package.json`) turns every `.js` into an
ES module, which broke the old `tests/test_encounters.js` (`require is not defined`). That file now lives here as `encounters.test.cjs`.

## Coverage (2026-11-21)

| Module | File | Tests | What is pinned down |
| --- | --- | --- | --- |
| `world_decode.js` | `world_decode.test.cjs` | 15 | 756 x 687; every layer's SHA-1 matches the manifest (lanes too); elev delta decode; classes 0..7 only (no 255); nav bit semantics (walk only on 3..6, sail only on 0..1, never both, lakes neither); river / region ranges; settlements unique, one per cell, on walkable land; ports have a sailable dock; every lane edge only over sailable cells; ports connect (Dover-Calais under 90 km, Bordeaux-Marseille via Gibraltar); passes connect (Innsbruck-Bolzano, Pamplona-Toulouse); projection round trip; the browser `DecompressionStream` path and the `fflate` fallback (overworld.js `unzlibSync`) give the same bytes as node zlib; the fallback rejects a truncated stream |
| `window.js` (+ `roamenc.js` ground) | `window.test.cjs` | 19 | integer hash / noise ranges; no `Math.random` in any generator; chunk bytes identical on fresh instances and in any generation order, a lone chunk = the same chunk among neighbours; all 64 chunks distinct; the seed only moves river fords; shore rule across every chunk border; layer invariants (water, rivers, rock, elevation); site flags; city parts never overlap between cities or sit on water/rock/slopes; resources never on water, river, sand, rock, a city, next to a site or outside their chunk, no tile twice, deterministic; encounter ground free of resources and cities; `encSpot`; `open()` window copy; shift away and back (unit and house sleep and return to the same tile, a felled tree stays gone, origin clamped); `exportDormant` / `importDormant` round trip with sleep stamps. A second, HILL fixture (hills, mountains, snow rock, the east wilderness) reruns the determinism, site, city, encSpot and resource rules where slopes and rock exist, and holds the Q1 spec question (resources on hills) |
| `cities.js` | `cities.test.cjs` | 13 | every rank x 30 ids: no overlapping parts, only on free flat ground, inside `extent()` and `ext`, never on taken ground; deterministic by id, rigid under translation, different ids differ; wall ring closed except the gates (BFS with gates shut cannot leave the town, with gates open every gate is reached from the market); hamlets have no walls; water detection and rotation `k` for N/E/S/W; quay toward the water for N/S; inland orientations; wall axes |
| `village.js` | `village.test.cjs` | 6 | `generate()` a pure function of the settlement (twice, fresh page) with `Math.random` throwing; different ids / profiles differ; AoE start for every rank (TC, 5 villagers, 350/600/250/100, Feudal), rival TC; gold scales with `rich`; TC on dry flat ground, no resource on water or under a building, the sea on the profile's side |
| `endless.js` | `endless.test.cjs` | 12 | fog grid size; sight disc covers exactly the cells within r; discs are idempotent and order independent; blur values in [0, 255] with the binomial weights, cache = fresh `blurAt`; feathering monotonic along 32 rays; `light()` values in [0, 1], monotone falloff, max not sum; easing monotone and converging exactly (fade in and out, dt 0, huge dt); run-length export/import round trip (empty, full, alternating, huge runs, mixed); foreign grid refused; ghost terrain deterministic inside and beyond the map |
| `home.js` | `home.test.cjs` | 16 | the constants come from index.html (GATHER_RATE, GATHER_CARRY, villager speed, market prices); one gatherer's exact rate formula; linear in time; caps (1800 game s, under 2 s nothing, non-player chunks do not trigger); offline (x 0.2, 6 h cap, carried into the next catch-up); depletion and moving to the next node; never negative; conversion at `mktSell` (a dearer market, stone at 111); determinism and order independence; builders (progress, hp, built once); trainers (queue order, full house waits, age advance); farms; `pack()`; the marching party (`leave`, residents stay, `originFor`) |
| `scout.js` | `scout.test.cjs` | 13 | nearest frontier; start block; never leaves the radius; null when all explored; around the lake, never on water; camp margin; `campOK`; deterministic tie-breaking; home mode ends at the slot; refused blocks avoided until they expire; termination; the parked party step (never on water, radius rule, long walks may leave it) |
| `home.js` raids (`PE_HOME.raidResolve`, `docs/RAIDS.md`) | `raid.test.cjs` | 11 | the tuning defaults and the `raid*` overrides (wrong types ignored); unit power from DEFS; determinism (50 runs, fresh engine); input order independence; monotone in the defence (ratio, outcome, gold, damage) and in the raid; outcomes by ratio; loot caps (15% / 250 partial, 25% / 450 breached, never above the stock, never negative, integers); tunable caps; the first two raids are never breached, nothing is deleted, the Town Center and the defences are never hit, damage stops at the hp floor, outlying buildings first |
| `encounters.js` | `encounters.test.cjs` | 27 | the original 14, plus: empty / degenerate worlds; no settlements; seeds 0, negative, huge, fractional, NaN, Infinity, strings, null (and their aliasing); dense spacing; tier monotonic with distance for every kind and explicit thresholds; data ranges; repeated interact (relic, ruin, hunt, monastery relic once; inputs untouched); roster / treasury never negative; `startSkirmish` / `resolveSkirmish` invariants; `banditForce` / `banditLoot` edge inputs; `visibleFrom` / `canInteract` boundaries; the baked world (all on land, clear of settlements, deterministic) |
| `overworld.js` (ECON) | `overworld.test.cjs` | 10 | init per civ; placement identical on rebuild and in a fresh page; deposits on walkable cells, total within 6% of `expected()`, every block floor(e) or ceil(e); purses multiples of 5 within the jitter; `richMul` / `densMul` monotone, flat past farD, remote multiplier past remoteD, ring averages rise; merc camps (walkable, 3 cells apart, every region, one near home); prices (320 / 320 / 225 / 255 / 735, offers from the tier pool, deterministic); discovery purse paid once; deposit pays once and regrows; treasury and roster cleaning, hiring refuses what you cannot pay |
| `save.js` | `save.test.cjs` | 13 | serialize -> JSON -> validate (references as ids, NaN/Infinity tags, Sets, ghosts); hydrate round trip (serialize again = same snapshot); tamper detection; garbage and broken internals give a reason, never throw; unknown fields kept; version / kind / map size refused; refusals outside a skirmish; a failed hydrate rolls back; localStorage slots, `:prev` fallback, truncated slot, quota; RLE / byte planes for every size and pattern; FNV-1a; pack / unpack (z: and j:, odd sizes incl. the 0x6000 chunk boundary) |

## The harness (`tests/unit/harness.cjs`)

* **Runner.** `test(name, fn)` (sync or async), `knownBug(id, name, fn)`, `run()`. Every assertion goes through `t` (`t.ok t.no t.eq t.ne t.deep
  t.notDeep t.near t.ge t.gt t.le t.lt t.none t.throws t.doesNotThrow t.rejects`) or the counted `H.assert` (node's `assert`, every call counted).
  `t.deep` compares JSON copies, so objects from another realm compare by value. `t.none(list, msg)` asserts an empty violation list (one
  assertion for a whole scan, so tile-by-tile scans do not inflate the count). `unhandledRejection` is a failure.
* **Known bugs.** `knownBug('F5', ...)` (and the spec question `Q1`) is a STRICT expected failure: green while the body throws (`XFAIL`), red when it passes (`XPASS`), so a fixed
  bug cannot go unnoticed. Each id has an entry in `docs/UNIT_TEST_FINDINGS.md`.
* **Loading game code without `require()`.** UMD files (`encounters.js`, `world_decode.js`) are compiled with `vm.compileFunction(src, ['module',
  'exports', 'require'])` (`H.umd(file)`). Self-contained classic scripts can be compiled in this realm with a fake `self` (`H.hostScript('cities.js')`).
  Everything that reaches the engine's globals runs in a fresh realm: `H.makeContext(opts)` then `H.load(ctx, 'window.js')`, `H.ev(ctx, code)`.
* **The realm.** `vm.createContext(vm.constants.DONT_CONTEXTIFY)` (Node 22.8+): the global is an ordinary object, so global lookups are as fast as in a
  page (a classic contextified sandbox is 20 to 500 times slower on the chunk generator). The prelude is SOURCE evaluated inside the realm:
  `self = window = globalThis`, `__PE_TEST__ = true`, `MAP` (opts.map, default 56), a fake DOM (`document`, elements, a Proxy 2D context whose
  `createImageData` returns real arrays, `localStorage`, `location`, `performance`), the engine fakes (typed arrays, `units`, `buildings`,
  `resources`, `mkUnit`, `mkBuilding`, `gridBlock`, `setGather`, `passable`, `popOf`, `freeTileAround`, `toast`, ...) and the REAL index.html
  definitions extracted by name (`DEFS`, `KCT`, `DROP_SERVES`, `GATHER_RATE` / `GATHER_CARRY`, `MKT` / `mktSell`, `SIGHT`, `sightOf`, `vnoise`,
  `GRASS` / `DIRT` / `SAND`, `grassPick`, `dirtPick`, `clamp`, `dist2`, `elevAt`, `elevBlocked`, `clampElev`, `nearBldRaw`, `rnd`, `openBeside`,
  `findResByKind`): `fromIndex(names)` scans the big inline script with a comment- and string-aware brace matcher and rewrites `const`/`let` to `var`.
  `Math.random` THROWS in the realm (opts.random: 'allow' to relax), so any unseeded randomness in the code under test fails loudly.
  Options: `engine: false`, `dom: false`, `streams: false` (no CompressionStream / DecompressionStream: the fallback paths), `globals: {...}`.
* **The world.** `H.bakedWorld()` decodes `world_inline.js` once per process with `world_decode.js` (node zlib); `H.synthWorld(W, H, { paint })` makes a
  small world in the decoder's shape for fast window / fog / home / scout tests.

### Test hooks added to game files

Only these lines, each guarded by the harness flag (`root.__PE_TEST__`, never set in the app), read-only use:

| File | Export |
| --- | --- |
| `ios/WebGame/endless.js` | `PE_ENDLESS._test = { fog, fogFor, blurAt, light, setDisc, stepFog, discAt }` |
| `ios/WebGame/scout.js` | `PE_SCOUT._test = { plan, campOK, partyStep, rtOf }` |
| `ios/WebGame/save.js` | `PE_SAVE._test = { rle, unrle, packBytes, unpackBytes, fnv, b64e, b64d }` |

Everything else is tested through the modules' public APIs (`PE_WINDOW`, `PE_CITY`, `PE_HOME.catchUp / beforeWake / offline`, `PE_OW.econ`,
`PE_VILLAGE.generate`, `PE_ENC`, `PE_SAVE`, `PE_RENC`, `MAWorld`).

## Adding a test

```js
'use strict';
var H = require('./harness.cjs'), test = H.test;
test('a window over a synthetic world is 2 x 2 chunks', function (t) {
  var c = H.makeContext({ map: 56 }); H.load(c, 'cities.js'); H.load(c, 'window.js');
  c.__w = H.synthWorld(64, 64);                                     /* host values are visible in the realm as globals */
  t.eq(H.ev(c, 'PE_WINDOW.winChunks(PE_WINDOW.create(__w, { G: 224 }), 0, 0).length'), 4);
});
H.run();
```
Name it `tests/unit/<module>.test.cjs`; `run_all.cjs` picks it up. Keep tests deterministic (no clocks, no Math.random, fixed seeds) and fast.
A bug found by a test: do not fix game code from the test; add a `knownBug('Fn', ...)` and an entry in `docs/UNIT_TEST_FINDINGS.md`.
