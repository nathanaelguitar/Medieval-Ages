# Unit test findings (2026-11-21)

Bugs and questions found while writing the unit layer (`tests/unit/`, see `docs/UNIT_TESTS.md`). **Fixed so far (2026-11-21, see each entry): F1, F2, F3 (with QA F13), F4, F5, F6, F7, F8; Q1 stays open (owner decision).**
Each open bug has a test tagged `KNOWN BUG Fn` that runs as a strict expected failure: the suite stays green while the bug reproduces, and goes red
(`XPASS`) the day it is fixed, so whoever fixes it turns that test into a plain `test(...)` and closes the entry here.

All reproductions run from the repo root with plain `node` (Node 22).

| Id | Module | Severity | Summary |
| --- | --- | --- | --- |
| F1 | ~~baked world data~~ **FIXED** (decoder patch) | low | 14 carved-pass cells (`nav & 4`) have the walk bit cleared |
| F2 | `cities.js` **FIXED** | medium (visible) | a city whose water is east or west gets its quay and its open side on the LAND side about half the time (48 of 206 walled port cities) |
| F3 | `window.js` **FIXED** (with QA F13) | low | a river is stamped over the settlement tile itself: 78 of 756 site tiles are water (Paris, Rouen, Hamburg, Turin ...) |
| F4 | `endless.js` | low | FIXED: `importFog` ignores a sidecar whose runs are missing, not whole non-negative integers, or do not add up to CW x CW (was: `importFog` trusts the run list: a sidecar without `runs` aborts the roam start, runs past the grid inflate the discovered count) |
| F5 | `home.js` | medium (economy) | FIXED: per-unit time budget in the catch-up (a finishing builder and a mid-interval trainee are credited once) (was: the catch-up credits time twice to a builder who finishes a drop site and to a villager trained mid-interval) |
| F6 | `scout.js` | high | FIXED: `campOK` refuses a step that gets closer than the margin (was: `campOK` never keeps a parked scout out of a camp's margin (entering is allowed, backing out is refused): he rides into bandit camps he has seen) |
| F7 | `encounters.js` | medium (content) | FIXED: relic id is unique per shrine (`type@place id`), old plain ids migrate (was: 135 relic shrines share the 6 relic ids; in the roam world every shrine of a relic you hold loses its Take relic button) |
| F8 | `save.js` | low | FIXED: `unpack` always returns a promise and handles the stream errors (was: `unpack` throws synchronously on malformed text, and a truncated gzip leaves an unhandled promise rejection) |
| Q1 | `window.js` | question | resources stand on hills (1189 of 3882 on the hill fixture, 742 of 7845 sampled on the baked world): the request said never on hills |

---

## F1: carved pass cells that are not walkable (bake data): FIXED

`docs/OPEN_WORLD_DATA.md` "Mountain passes": the corridors stay open. 14 cells carried the pass bit (`nav & 4`) with the walk bit cleared: Brenner (478,370..372),
St Gotthard (424,381..382 / 423,383 and 427..429,391..393), Roncesvalles (224,492), Perthus (316,499..500). The routes still connected; it was a flag inconsistency.
**Fix:** `world_decode.js` `build()` sets the walk bit on every cell with the pass bit (and no sail bit) right after the layers are inflated, with the 14 cells listed in a
comment. The baked bundle (`world_inline.js`, `art/source/world_out`) is NOT rebaked, so the data stays as it is. `w.nav` / `isWalk` (the overview map, armies, the component
flood) see the patched layer; `w.navBake` keeps the layer as baked and `encounters.js` seeds the places from it (`navOf`), because 14 more walkable mountain cells would
shift the candidate lists and move or renumber camps, ruins and shrines (and every saved cleared / visited flag). Test: `world_decode.test.cjs` "every carved pass cell (nav & 4) is walkable (nav & 1)" (plain test now). Follow-up for the bake: clear/keep bit 4 consistently in `world_bake.py` (the decoder patch then becomes a no-op).

## F2: east/west harbours faced the land (`cities.js`): FIXED

`xf()` rotated the virtual layout (quay at +y) and THEN mirrored real x, so for water east or west (k = 1 or 3) the mirror flipped the quay axis for about half the ids (48 of 206
walled port cities: Copenhagen, Dublin, Valencia, Rouen, Belfast, Zurich, Basel).
**Fix:** mirror virtual x (along the shore) BEFORE the quarter turn. For k = 0 and 2 the result is identical to before (same mirror, same tiles), so only the east/west harbours change;
the choice is still `hash2(sid, 6, 1) < 0.5`, deterministic by site id. The wall-less side and the quay now face the water, the full walls face the land.
Tests: `cities.test.cjs` "quay faces the water when the sea is east or west (any mirror)" and "the wall-less (quay) side of an east/west harbour faces the water" (plain tests now).
Scenery is regenerated from the world seed and is not saved, so old saves keep working; they simply show the corrected layout.

## F3: rivers stamped over the town tile (`window.js`): FIXED (also QA F13)

`genChunk` rasterised river polylines over the settlement's own tile (78 of 756 sites: Paris, Rouen, Hamburg ...) and over the walled city's centre and gates (QA F13: Tours, Paris,
walls ending in the river, label and teleport target in the water).
**Fix:** after the river stamp, each site clears the river in a bridge/ford cross: its two 3-tile-wide cross streets (the axes the gates sit on, from the centre out to wall radius + 4,
i.e. past the gates) and the 5 x 5 centre become dry sand (`T = 3`, never water, never rock). The sea and lakes are never touched (`baseWater`), and the rest of the river inside
the walls stays water, so the wall ring is open only where the river itself crosses it (a water gate: the river closes it) and the bridge crosses on the gate axis; the
layout probe sees the new land, so the centre, the gates and the roads between them are connected and houses never sit on water. Passability is unchanged (water = `T === 2`).
Tests: `window.test.cjs` "every settlement site tile is dry land" (plain), new "river towns: centre and gates on land, every gate reachable from the centre over walkable ground",
and the seed-independence test now allows seed-dependent tiles on a town's cross streets (the town bridges depend on where the fords fall).
Scenery is regenerated from the world seed (not saved), old saves keep working (verified by the unit tests, which regenerate everything from the world + seed).
Known limit, not fixed here: a group dropped INSIDE Paris (river through the walls, bridges only on the two cross streets) stalls the roam hop steering on the way out (it gives up at the first dead end);
`tests/test_roam_world.py` therefore leaves Paris out of its city-to-city walk (and picks a pair with no bandit camp within 16 tiles of the line).

## F4: `importFog` trusts the run list (`endless.js`)

**FIXED (2026-11-21).** `importFog` now returns false (and changes nothing) unless `runs` is an array of non-negative integers that add up to CW x CW. Tests: `endless.test.cjs` F4 (plain tests now). Old repro kept below as the regression note.

`E.importFog(o)` checks `v` and `CW` but not `runs`: a sidecar without `runs` throws a TypeError. `roam.js` calls it through `PE_ENDLESS.begin` inside
the start's `try`, whose `catch` sets `R.err` and returns false: a corrupt `pe_roam_v1.fog` aborts the roam start instead of being ignored; runs that add up to more than CW x CW count cells past the end
of the grid into `nDisc` (`fogInfo().discovered` 17544 > 12544 cells in the test), so the scout's "a new cell was discovered" clock and the
minimap signature are off. Fix: validate (`Array.isArray(runs)`, non-negative integers, sum == CW * CW) and return false otherwise.

```js
// in a page (or tests/unit/endless.test.cjs setup()): PE_ENDLESS.importFog({ v: 1, CW: 112, runs: [0, 12544 + 5000] }); PE_ENDLESS.fogInfo().discovered  // 17544
// PE_ENDLESS.importFog({ v: 1, CW: 112 })   // TypeError: Cannot read properties of undefined (reading 'forEach')
```
Tests: `endless.test.cjs` "KNOWN BUG F4" x2.

## F5: catch-up credits time twice (`home.js` `simulate`)

**FIXED (2026-11-21).** `simulate` keeps a per-unit `budget`: a builder who finished a building is set to 0 (he already spent the interval building + gathering the rest), a unit trained mid-interval gets only the seconds left after training. Pass 3 gathers `budget` instead of the full `dt`. Tests: `home.test.cjs` F5 x2 (plain tests now). Old repro below.

The catch-up runs three passes over the same `p.dt`: builders, trainers, gatherers. Two paths gather in pass 3 for the FULL interval although
their work started part way through it:

1. **A builder who finishes a drop site** (mill, wood yard, mine, farm) in pass 1 is given a job (`setJob`) and gathers the time LEFT (`dt - need`),
   then `jobOf()` finds that job again in pass 3 and he gathers the whole `dt` a second time. 100 s catch-up, mill built in 11 s, berries 2.5 tiles
   away: 189.65 food instead of 89.31 (more than twice).
2. **A villager trained mid-interval** (`spawnSleeper` gives him a job and pushes him into `p.units`) gathers the whole `dt` in pass 3. Trained after
   12 s of 100 s: 83.28 wood instead of 73.29.

Each sleeping chunk is capped at 1800 game s, so the over-credit is bounded, but it is systematic for every village that builds or trains while
asleep, and all of it becomes gold. Fix: keep a per-unit time budget (time already spent building/training subtracted) or mark the units served
in pass 1/2 and skip them in pass 3.

```js
// tests/unit/home.test.cjs setup(), then:
// var rec = sleep('6,6', 0), ml = zB('mill', 176, 176, { done: false, progress: 0 }); rec.buildings.push(ml); rec.res.push(zR('berry', 179, 177, 1e6));
// rec.units.push(zU('vill', 175, 176, { order: { type: 'build', b: ml } })); PE_HOME.catchUp(100).raw.f   // 189.65, expected 89.31
```
Tests: `home.test.cjs` "KNOWN BUG F5" x2.

## F6: the parked scout's camp rule lets him into the camp (`scout.js` `campOK`)

**FIXED (2026-11-21).** `campOK` now refuses `d < dist(from) - 0.01`: from outside a margin no step may enter it, inside it only a step that does not get closer (away or sideways) is allowed. Tests: `scout.test.cjs` F6 x2 (plain tests now). Old repro below.

The comment says "Already inside a camp's margin he may only move away from it", but the code is
`if (fx === undefined || d >= dist(fx, fy, c.x, c.y) - 0.01) return false;`: inside the margin, a step that does NOT get closer is refused, and any
step that gets closer is accepted, INCLUDING the step from outside the margin into it. So for a parked scout (`partyStep`: exploring, riding home,
long walks, every step of the half of his trip outside the window) the margin is never enforced, and backing out of it is blocked. `partyStep` heads
straight for the furthest waypoint within 16 tiles, so the straight line can cut the corner of a camp the route went round. In the test an
exploring scout 10.5 tiles from a seen camp, heading for a point past it, rides to 0.25 tiles from its centre in six steps. (The route planner
`plan()` has the right direction: blocks closer than the start are refused.) Fix: refuse `d < dist(fx, fy, c.x, c.y) - 0.01` (and a start outside).

```js
// tests/unit/scout.test.cjs: PE_SCOUT._test.campOK([{ x: 0, y: 0 }], 9, 0, 11, 0, 10)  // true  (entering the margin allowed)
//                            PE_SCOUT._test.campOK([{ x: 0, y: 0 }], 6, 0, 5, 0, 10)   // false (moving away refused)
//                            PE_SCOUT._test.campOK([{ x: 0, y: 0 }], 4, 0, 5, 0, 10)   // true  (moving closer allowed)
```
Tests: `scout.test.cjs` "KNOWN BUG F6" x2.

## F7: relic shrines reuse the 6 relic ids (`encounters.js`)

**FIXED (2026-11-21).** `placeAll` gives every relic shrine and monastery gift its own id `<type>@<place id>` (`data.relicId`; `data.relicKind` = the type; `ENC.relicBase(id)` strips the suffix, used by `findRelic` and `livingroad.js` for names). Old saves that hold a plain type id (`true_cross`) are migrated in `roamenc.js` `init`: the plain id becomes the first untaken shrine of that type (marked visited), so income and count stay and nothing is lost. Tests: `encounters.test.cjs` F7 x2. Old repro below.

`placeAll` deals relics from a shuffled 6-card deck that wraps (`relicCursor % relicDeck.length`). With the default density (0.6 shrines per 1000
land cells) the baked world gets 135 relic shrines (seed 20261120, home Stirling) sharing 6 ids, plus the monasteries' gifts. Through the API a second
shrine of a relic you hold says "Claimed relic" and adds nothing. In the roam world a relic SHRINE offers "Take relic" only while `!X.cleared(id)`, and
`cleared` for a shrine is `S.relics.indexOf(relicId) >= 0`, so taking the True Cross once removes the button from every True Cross shrine on the map
(monasteries key their relic gift on `visited` instead, so each monastery still offers its relic once). Design choice needed: cap shrines at the number of relics,
add more relics, or give a duplicate shrine another reward.

```js
const H = require('./tests/unit/harness.cjs'), ENC = H.umd('encounters.js');
H.bakedWorld().then(w => { const r = ENC.placeAll(w, 20261120, { home: 'sc-stirling' }).filter(p => p.kind === 'relic'); console.log(r.length, new Set(r.map(p => p.data.relicId)).size); });
// 135 6
```
Test: `encounters.test.cjs` "KNOWN BUG F7".

## F8: `PE_SAVE.unpack` error paths (`save.js`)

**FIXED (2026-11-21).** `unpack` is wrapped so every failure (bad JSON, bad base64, truncated gzip) is a rejected promise, and the writer-side promises have a no-op catch (the read carries the error). Tests: `save.test.cjs` F8 x2 (plain tests now). Old description below.

Documented as async (`pack(snap) / unpack(s) -> async`). `unpack('j:{bad')` and `unpack('z:!!')` throw synchronously (JSON.parse / atob run before a
promise exists), so `unpack(s).catch(...)` does not catch them; and for a truncated gzip payload the writer side (`w.write`, `w.close`, not awaited)
rejects with nobody listening: an "Uncaught (in promise)" in the WebView, a crash in Node by default. Not wired to anything yet (Phase 2 upload).
Fix: wrap the body in `Promise.resolve().then(...)` and attach a no-op `catch` to the writer promises.

Tests: `save.test.cjs` "KNOWN BUG F8" x2.

---

## Notes (not filed as bugs: decide or document)

* **Q1, resources on hills (spec question, a strict expected-failure test).** The request said resources never on hills; `window.js chunkRes` places
  on any land that is not rock, water, sand, a city or a site, and the spike doc says ore is weighted toward hilly chunks. On the hill fixture 1189 of
  3882 resources stand on raised tiles (E 1 or 2); on the baked world 742 of 7845 sampled. The tests assert never on water / river / sand / rock, and
  `window.test.cjs` "KNOWN BUG Q1" asserts never on a raised tile: if hills are meant to stay clear, add `st.E[gi] === 0` to `ok()` and that test turns
  XPASS; if hills are fine, delete the Q1 test.
* **N2, trigonometry in placement.** `window.js` says "integer hash only, no Math.sin": true for `hash2` / `vn` (tested), but `chunkRes` (`around`)
  and `encSpot` place with `Math.cos` / `Math.sin`. V8 and JavaScriptCore can differ in the last bit of sin/cos, which could in rare cases move a
  resource by a tile between the Mac test runner and the iPhone. Low risk; a lookup table or integer offsets would remove it.
* **N3, seed aliasing in `encounters.js`.** Numeric seeds go through `seed | 0`: 2^32 gives the same world as 0, 1.5 the same as 1, and `null` is the
  STRING "1415" (not the number 1415). Harmless with the fixed `ECON.seed`; documented by a test.
* **N4, `resolveSkirmish('win')` does not check `cleared`.** Two wins on the same band pay the loot twice. The living road calls it once per battle
  and has its own regrow clock, so it is not reachable today; the API itself does not guard it.
* **N5, the economy's renderer is heavy in tests.** `overworld.js prepare()` renders two map levels even when only the economy is wanted
  (about 1.5 s of the unit run); a `prepare({ noRender: true })` would make the economy tests near-instant.
