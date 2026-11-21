# Unit test findings (2026-11-21)

Bugs and questions found while writing the unit layer (`tests/unit/`, see `docs/UNIT_TESTS.md`). **No game code was changed to fix them.**
Each bug has a test tagged `KNOWN BUG Fn` that runs as a strict expected failure: the suite stays green while the bug reproduces, and goes red
(`XPASS`) the day it is fixed, so whoever fixes it turns that test into a plain `test(...)` and closes the entry here.

All reproductions run from the repo root with plain `node` (Node 22).

| Id | Module | Severity | Summary |
| --- | --- | --- | --- |
| F1 | baked world data (`world_inline.js`) | low | 14 carved-pass cells (`nav & 4`) have the walk bit cleared |
| F2 | `cities.js` | medium (visible) | a city whose water is east or west gets its quay and its open side on the LAND side about half the time (48 of 206 walled port cities) |
| F3 | `window.js` | low | a river is stamped over the settlement tile itself: 78 of 756 site tiles are water (Paris, Rouen, Hamburg, Turin ...) |
| F4 | `endless.js` | low | `importFog` trusts the run list: a sidecar without `runs` aborts the roam start, runs past the grid inflate the discovered count |
| F5 | `home.js` | medium (economy) | the catch-up credits time twice to a builder who finishes a drop site and to a villager trained mid-interval |
| F6 | `scout.js` | high | `campOK` never keeps a parked scout out of a camp's margin (entering is allowed, backing out is refused): he rides into bandit camps he has seen |
| F7 | `encounters.js` | medium (content) | 135 relic shrines share the 6 relic ids; in the roam world every shrine of a relic you hold loses its Take relic button |
| F8 | `save.js` | low | `unpack` throws synchronously on malformed text, and a truncated gzip leaves an unhandled promise rejection |
| Q1 | `window.js` | question | resources stand on hills (1189 of 3882 on the hill fixture, 742 of 7845 sampled on the baked world): the request said never on hills |

---

## F1: carved pass cells that are not walkable (bake data)

`docs/OPEN_WORLD_DATA.md` "Mountain passes": the corridors stay open (class downgraded to mountains, `nav` bit 4). 14 cells carry the pass
bit with the walk bit cleared (checked against `PASSES` in `art/pipeline/world_bake.py` by unprojecting the cells): Brenner (478,370..372),
St Gotthard, both legs (424,381..382 / 423,383 and 427..429,391..393), Roncesvalles (224,492) and Perthus (316,499..500). They sit on the edge of the corridors; the routes still connect (Innsbruck reaches Bolzano,
Verona, Pamplona, Toulouse: tested), so this is a flag inconsistency, not a cut road. Fix in `world_bake.py` (clear bit 4 where bit 1 is cleared,
or keep those cells walkable).

```js
const H = require('./tests/unit/harness.cjs');
H.bakedWorld().then(w => { const l = []; for (let i = 0; i < w.nav.length; i++) if ((w.nav[i] & 4) && !(w.nav[i] & 1)) l.push([i % w.W, (i / w.W) | 0]); console.log(l.length, l); });
// 14 [ [478,370], [478,371], [478,372], [424,381], ... ]
```
Test: `world_decode.test.cjs` "KNOWN BUG F1".

## F2: east/west harbours face the land (`cities.js`)

`xf(k, mir, x, y, size)` rotates the virtual layout (quay at virtual +y) by `k` quarter turns and THEN mirrors x. For water north or south
(k = 0 or 2) the mirror only swaps along the shore, as intended. For water east or west (k = 3 or 1) the rotated quay axis IS x, so the mirror
(`hash2(sid, 6, 1) < 0.5`, about half the ids) flips the quay, the wood yards and the wall-less side to the landward side, and the full wall
faces the water. On the baked world (a 2048-tile map round the middle of the data) 48 of the 206 walled cities with water are affected,
among them Copenhagen, Dublin, Valencia, Rouen, Belfast, Zurich, Basel.

```js
const C = require('./tests/unit/harness.cjs').hostScript('cities.js').PE_CITY;
const c = C.layout({ id: 'xx-town-2', t: 2, gx: 1000, gy: 1000, G: 4096 }, (x, y) => x - 1000 > 14 ? 0 : 1, null);
console.log(c.k, c.water, c.parts.filter(p => p.role === 'quay').map(p => p.x - 1000));
// 3 [ 17, 0 ] [ -9, -10, -10, -9 ]   water is EAST, every quay part is WEST; the wall at x+11 is complete (14 tiles), x-11 has none
```
Likely fix: mirror the virtual x before the rotation (mirror along the shore in virtual space), not the real x after it. Changing it changes
those cities' layouts (and anything checksummed from them). Tests: `cities.test.cjs` "KNOWN BUG F2" (both the quay and the open side).

## F3: rivers stamped over the town tile (`window.js`)

`genChunk` rasterises river polylines without regard for settlement sites, so a river town's own tile becomes water (FL = river | site).
78 of 756 sites in a 2048-tile map (Paris, Mannheim, Hamburg, Turin, Florence, Zurich, Rotterdam, Basel, Hannover, Zaragoza, Rouen,
Strasbourg, Nantes, Szczecin ...). The city layout routes round it (its probe returns 0 for water), so nothing crashes. Today no code reads the
site tile itself (no reader of `FL & 2` outside window.js), so the visible effect is the river running through the town square and the documented rule
"the ground near every settlement site is flattened" (ENGINE_WINDOW_SPIKE.md) not holding there; anything later keyed on the site tile (a spawn
point, a marker) would land in the river. Possible fix: skip the stamp within a tile of a site (a bridge or ford in town), or snap the site to the
nearest dry tile.

```js
const H = require('./tests/unit/harness.cjs');
H.bakedWorld().then(w => { const r = H.hostScript('cities.js'); H.hostScript('window.js', r); const PW = r.PE_WINDOW, n = w.nodes.find(n => n.id === 'fr-rouen');
  const st = PW.create(w, { G: 224, F: 4, win: 56, cx: n.x + .5, cy: n.y + .5 }); const s = st.sites.find(s => s.id === 'fr-rouen');
  PW.ensure(st, Math.floor(s.gx / 28), Math.floor(s.gy / 28)); console.log(st.T[s.gy * st.G + s.gx], st.FL[s.gy * st.G + s.gx]); });
// 2 3   (water, river + site)
```
Test: `window.test.cjs` "KNOWN BUG F3".

## F4: `importFog` trusts the run list (`endless.js`)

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
