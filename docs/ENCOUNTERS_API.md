# Encounters Module API (`ios/WebGame/encounters.js`)

Standalone, DOM-free, deterministic encounter placement and interaction logic for the open-world overworld (`docs/OVERWORLD_DESIGN.md`, `docs/MONASTERY_RELICS.md`).

- Classic script (UMD): attaches `window.PE_ENC` in browsers/WKWebView and exports via `module.exports` in Node.
- Uses a seeded PRNG (`mulberry32` seeded with FNV-1a / integer mixing) exclusively; never calls `Math.random`.
- Works with decoded worlds from `world_decode.js` (`{W, H, terrain, nav, river, region, nodes}`) as well as minimal synthetic worlds (`{W, H, terrain, nodes}`).

## API Reference

### `PE_ENC.tuneDefault()`
Returns a fresh deep copy of the master tuning table (see **Tune Table** below). Callers can pass partial overrides into `placeAll(world, seed, tune)`.

### `PE_ENC.placeAll(world, seed, tune)`
Deterministically places encounters across walkable land cells (`3 <= terrain <= 6`, and `nav & 1` when `world.nav` is present), excluding cells within `settlementClearance` of any settlement.

Returns an array of place records:
```js
{ id, kind, x, y, tier, data }
```
- `kind`: `'bandits' | 'monastery' | 'relic' | 'merchant' | 'hunt' | 'ruin'`
- `x, y`: integer cell coordinates on walkable land
- `tier`: `1..4`, increasing monotonically with distance from the home settlement
- `data`: kind-specific deterministic metadata:
  - `bandits`: `{ name, stance: 'defensive', defensiveStance: true, chases: false, canDisengage: true, civ, mapSeed, onRoad, loot }`
    - Never placed inside `tune.graceRadius` (8 cells) of the home settlement (the first-contact camp lies just outside it too).
    - Exactly one first-contact camp (`id: 'bandits-fc'`, `data.firstContact: true, gentle: true`, tier 1) is placed first, 10..12 cells from home over open walkable land (`tune.firstContact*`); `banditForce(1, civ, true)` is its three-man roster.
    - Biased toward chokepoints (carved passes `nav & 4`, pinched corridors, river crossings) and approximated road links between nearby settlements.
  - `monastery`: `{ name, healCost: 0, monkCost: 100, monksAvailable, relicId, relicName }`
  - `relic`: `{ name, relicId, relicName, goldPerMin: 24 }`
  - `merchant`: `{ name, offers: [{ id, give: {res, qty}, get: {res, qty}, label }, ...] }`
  - `hunt`: `{ name, food }`
  - `ruin`: `{ name, gold }`

Home resolution priority: `tune.home` -> `world.home` -> `tune.civ` lookup in `world.nodes` -> `world.nodes[0]` -> map center.

### `PE_ENC.banditForce(tier, civ)`
Returns a fresh roster `{ unitType: count }` scaled by `tier` (`1..4`) and optional `civ` (`'sco' | 'eng' | 'fra' | 'spa'`). All unit IDs match `DEFS` in `ios/WebGame/index.html` (`swords`, `archer`, `pike`, `hob`, `knight`, `mxbow`, `mlong`, `mhc`, `jn`).

### `PE_ENC.banditForce(tier, civ, gentle)` (third argument)
`gentle` = `true` (or a roster object) returns the small first-contact roster instead of the tier table.

### `PE_ENC.graceActive(t, gs, tune)`
Pure. `t` game seconds, `gs = { ca, sn }` (second the Castle Age was reached / the first camp seen, 0 = not yet), `tune` = `PE_OW.tune` keys. Returns `{ active, end, why: 'cap' | 'seen' | 'castle' }`.

### `PE_ENC.banditLoot(tier, tune)`
Returns the gold reward for defeating a bandit band of `tier` (`1..4`): defaults `120 / 240 / 420 / 680`.

### State & Proximity Helpers
- `PE_ENC.newState()` -> fresh JSON-serializable encounter state `{ v: 1, seen, cleared, relics, monasteryVisited, monksHired, armyLost: false, gameOver: false, skirmishesWon, skirmishesLost, disengaged }`.
- `PE_ENC.visibleFrom(places, armyXY, sight, state)` -> array of places within `sight` cells of `armyXY` (`{x, y}` or `[x, y]`). If `state` is provided, already-cleared places are excluded.
- `PE_ENC.canInteract(place, armyXY, radius)` -> boolean (`true` when within `radius`, default `2.5` cells).

### `PE_ENC.interact(place, state, roster, treasury, opts)`
Pure handler (clones inputs before updating) returning `{ ok, msg, roster, treasury, state, ... }`:
- `monastery`: default rests and heals `roster.wounded` back to `0`, and on first visit grants `place.data.relicId` (if present) into `state.relics`. Pass `{ action: 'hireMonk' }` to buy a `monk` for `monkCost` gold.
- `relic`: one-time collectible shrine; adds `relicId` (from `PE_ENC.RELICS`) to `state.relics` and marks cleared.
- `ruin`: one-time gold cache; adds `place.data.gold` to treasury and marks cleared.
- `hunt`: one-time hunting ground; adds `place.data.food` to treasury and marks cleared.
- `merchant`: without `offerId`/`offerIndex`, returns `offers` table; with `{ offerId }` or `{ offerIndex }`, executes the trade if resources suffice.
- `bandits`: returns `{ ok: false, combat: true, defensiveStance: true, canDisengage: true, ... }` (combat is launched via `startSkirmish`).

Treasury keys accept either canonical short keys `{ g, f, w, s }` or long aliases `{ gold, food, wood, stone }`.

### Skirmish & Design-Rule Helpers
- `PE_ENC.startSkirmish(place, opts)` -> RTS skirmish config `{ placeId, tier, civ, enemyRoster, mapSeed, defensiveStance: true, chases: false, canDisengage: true, loot }`.
- `PE_ENC.resolveSkirmish(place, state, outcome, roster, treasury)` -> handles `'win'`, `'disengage'`, or `'loss'` (or `{ result, survivors, wounded }`):
  - `'win'`: clears the bandit place and awards `loot` gold.
  - `'disengage'`: always allowed; bandits remain at their post and do not pursue.
  - `'loss'`: zeroes combat roster and sets `state.armyLost = true`, `state.gameOver = false` (losing an army is never game over; walk back to base and rebuild).
- `PE_ENC.isArmyLost(state)`, `PE_ENC.markArmyLost(state)`, `PE_ENC.clearArmyLost(state)`, `PE_ENC.rebuildAtBase(state, newRoster)`
- `PE_ENC.canDisengage(place)` (`true`), `PE_ENC.doesChase(place)` (`false`)
- `PE_ENC.RELICS`, `PE_ENC.KINDS`, `PE_ENC.UNIT_IDS`

## Tune Table (`tuneDefault()`)

| Field | Default | Meaning |
| --- | --- | --- |
| `sight` | `14` | Default visibility radius in cells (56 km) |
| `interactRadius` | `2.5` | Default interaction radius in cells |
| `graceRadius` | `8` | Radius around home settlement where ordinary bandit camps never spawn |
| `firstContact` | `1` | 1 = place one gentle tier-1 first-contact camp (deterministic from the seed) |
| `firstContactMin` / `firstContactMax` | `10` / `12` | Its distance from home in cells (40..48 km); widened by up to 3 cells on a hostile coast, never inside `graceRadius` |
| `firstContactForce` | `{ swords: 2, archer: 1 }` | Its roster (an ordinary tier-1 camp has five men) |
| `maxTierDist` | `260` | Distance (cells) where tier reaches 4 on full-size maps |
| `settlementClearance` | `2` | Minimum cell clearance from settlement nodes |
| `minAnyDist` | `2` | Minimum spacing between encounters of different kinds |
| `roadLinkNeighbors` | `3` | Nearest settlement links per node for road approximation |
| `roadMaxLinkDist` | `75` | Max settlement-to-settlement link length in cells |
| `monasteryRelicChance` | `0.45` | Chance a placed monastery holds a relic gift |
| `monkCost` | `100` | Gold cost to hire a monk at a monastery |
| `banditLoot` | `[0, 120, 240, 420, 680]` | Gold loot by bandit tier `1..4` |

### Per-Kind Density & Spacing (`tune.kinds`)

| Kind | `per1000` (per 1000 land cells) | `minDist` (cells) | `distScale` |
| --- | --- | --- | --- |
| `bandits` | `2.5` | `10` | `1.2` |
| `monastery` | `0.8` | `18` | `0.6` |
| `relic` | `0.6` | `22` | `1.0` |
| `merchant` | `1.0` | `16` | `0.5` |
| `hunt` | `1.8` | `12` | `0.4` |
| `ruin` | `1.4` | `14` | `1.1` |

## Roam world (slice R2): encounters are real entities (`ios/WebGame/roamenc.js`, `window.PE_RENC`)

In the roam world (the game view, docs/OVERWORLD_DESIGN.md "Open map ...") nothing opens a map prompt or a battle screen. `placeAll` (seed = `PE_OW.econ.tune.seed`, home = the start settlement) plus the economy's
mercenary camps (`PE_OW.econ.places('merc')`) are placed through the window's chunk generator: each place is snapped by `PE_WINDOW.encSpot` to flat open ground inside the chunk that holds its nominal cell, its
ground is kept clear of trees (`PE_RENC.reserved`), its buildings are scenery parts (`PE_RENC.parts`, flagged `use` for the one you walk up to) and its units / herd are spawned when the chunk wakes (`PE_RENC.wake`).

| Place | In the game view | Commands (normal command panel) |
| --- | --- | --- |
| bandit camp / fort (tier 3+) | team-1 units from `banditForce`, DEFENSIVE stance, leash `tune.enc.banditLeash`, tents, stakes, towers, campfire, banner | none: fight with the normal commands; cleared = `banditLoot` once ("+N gold"), regrows after `banditRegrowMin` |
| mercenary camp | stable building | `Hire 4 <unit>`: price = `PE_OW.econ.offersFor` (squad x DEFS cost x markup); units appear beside yours |
| monastery | church + bell tower | `Rest` (heals units within `healR`), `Take relic` (once; relics pay 24 gold a minute) |
| relic shrine | small shrine | `Take relic` (once) |
| ruin | ruined tower and wall | `Search the ruins` (gold cache, regrows after `ruinRegrowMin`) |
| merchant | market stall | one button per trade offer (refuses when short) |
| hunting ground | a herd of boars | hunt them; regrows after `huntRegrowMin` once hunted out |

State (sidecar `pe_roam_v1.enc`): `{rec: {id: {sp, cl, us}}, seen, relics, visited, inc}`; ids, never indices. Using a place needs one of your units within `tune.enc.useR` tiles. During the home grace period
(awareness model, `PE_ENC.graceActive(t, {ca, sn}, PE_OW.tune)`: ends at the earliest of `graceMin` = 25 min (cap), `graceAfterCastleMin` = 7 min after the Castle Age but not before `graceFloorMin` = 6, and the first camp seen when `graceOnSeen` = 1; see docs/OVERWORLD_DESIGN.md "Pacing") camps within `graceRadius x graceZone` cells of home hold Stand Ground. Raid targets (`PE_RENC.targets`, listed on the Map under "Targets", nearest first, tier pips, loot, "Send group") are the
camps and forts the group has seen. Known limit: there is no monk unit in the engine, so a monastery offers no "Hire monk" yet.
