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
    - Never placed inside `tune.graceRadius` of the home settlement.
    - Biased toward chokepoints (carved passes `nav & 4`, pinched corridors, river crossings) and approximated road links between nearby settlements.
  - `monastery`: `{ name, healCost: 0, monkCost: 100, monksAvailable, relicId, relicName }`
  - `relic`: `{ name, relicId, relicName, goldPerMin: 24 }`
  - `merchant`: `{ name, offers: [{ id, give: {res, qty}, get: {res, qty}, label }, ...] }`
  - `hunt`: `{ name, food }`
  - `ruin`: `{ name, gold }`

Home resolution priority: `tune.home` -> `world.home` -> `tune.civ` lookup in `world.nodes` -> `world.nodes[0]` -> map center.

### `PE_ENC.banditForce(tier, civ)`
Returns a fresh roster `{ unitType: count }` scaled by `tier` (`1..4`) and optional `civ` (`'sco' | 'eng' | 'fra' | 'spa'`). All unit IDs match `DEFS` in `ios/WebGame/index.html` (`swords`, `archer`, `pike`, `hob`, `knight`, `mxbow`, `mlong`, `mhc`, `jn`).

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
| `graceRadius` | `18` | Radius around home settlement where bandits never spawn |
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
