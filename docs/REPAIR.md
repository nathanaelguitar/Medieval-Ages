# Repair

Owner, 2026-11-22: "Why can't my villagers repair my treb? It should cost gold but I should be able to do it. Make all buildings and siege engines/ships repairable for what they cost: wood, gold or stone (for castles and towers)."

Code: `ios/WebGame/repair.js` (the `REPAIR` tunable table and the pure model), the hooks in `index.html` (all guarded by `window.REPAIR`), strings in `lang_es.js`.
Tests: `tests/unit/repair.test.cjs` (rates, costs, stepwise payment, stopping when poor), `tests/test_repair.py` (Playwright WebKit: real right-clicks, touch taps, Spanish, save/load, the AI, the roam world).

## What can be repaired

`REPAIR.repairable(target, team)`; the single test everything goes through (so ships plug in without any other change, see below).

| | repairable when |
|---|---|
| Building | yours, finished (`b.done`), damaged (`hp < maxhp`), not scenery, not a roam encounter building (`b.use`), not an unclaimed free field |
| Siege engine | yours, damaged, `DEFS[type].siege` or `.engine`: Ram, Mangonel, Springald, Trebuchet, Bombard; not garrisoned |
| Ship (when ships land) | yours, damaged, `DEFS[type].ship` (or `kind === 'ship'`) |

Soldiers are not repairable (monks heal units, not machines). Enemy and neutral things never are (the roam world's town scenery included). A destroyed target cannot be repaired (the order ends).
Only villagers repair (`type === 'vill'`).

## Speed

One villager heals, per second:

* a building: `maxhp / (bldSecsMult x buildTime)`, `bldSecsMult = 2` (a House, 10 s to build, 20 s to repair from 0; a Castle 150 s; a Tower 36 s)
* a siege engine: `maxhp / siegeSecs`, `siegeSecs = 25` (a Trebuchet 6 hp/s)
* a ship: `maxhp / shipSecs`, `shipSecs = 40`

Several villagers on one target stack with diminishing returns: n villagers heal `n^stack` times one (`stack = 0.7`: 2 = 1.62x, 3 = 2.16x, 4 = 2.64x, 8 = 4.29x). (Building has no diminishing returns in the code today, it is linear; repair is the first thing to have them, and `stack = 1` makes it linear too.)

## Cost

A full repair costs `costShare = 0.5` of the thing's OWN build cost (`DEFS[type].cost`: units and buildings alike), in proportion to the hit points restored, paid continuously as it heals, in steps of `stepFrac = 0.01` (1% of maxhp). Whole resources only are debited: the fraction is carried on the target (`_repCarry`), so the full total is exact (and 40% of the hit points cost 40% of the full price).

| thing | build cost | full repair (from 0) |
|---|---|---|
| Trebuchet | 200 wood + 150 gold | 100 wood + 75 gold (60% hp missing: 40 wood + 30 gold) |
| Ram / Mangonel / Springald / Bombard | 160w 75g / 160w 135g / 75w 75g / 180w 160g | 80w 37g / 80w 67g / 37w 37g / 90w 80g (carry: the half unit is paid on the next repair) |
| Castle | 200 wood + 650 stone | 100 wood + 325 stone |
| Guard Tower | 80 wood + 100 stone | 40 wood + 50 stone |
| Town Center | 275 wood + 100 stone | 137 wood + 50 stone |
| Stone Wall / Gate | 25 stone / 20 wood + 20 stone | 12 stone / 10 wood + 10 stone |
| House | 30 wood | 15 wood |
| a thing with no cost table | free | free (scenery is never repairable anyway) |

The resources are the build cost's own: wood and gold for most things, stone for castles, towers, walls and gates. When the stockpile cannot pay the next step the repair STOPS: the villager goes idle with the toast `Not enough <resource> to repair` (`Sin ... suficiente para reparar` in Spanish), no hit points come back for free.

## Orders and UI

Desktop (the primary path): select villagers (one or several) and **right-click** the damaged friendly building or siege engine. Hovering one with villagers selected turns the cursor into a hammer and draws a soft green ring under it. Right-click on an enemy still attacks, on the ground still moves. (A right-click on a damaged Town Center / tower / castle with villagers selected repairs it instead of garrisoning them; at full health the right-click garrisons as before.) `R` or the card's **Repair** button (wrench) arms the same pick for a left click. A left click on a building still only selects it.

Touch (phone): select a villager, tap the **hammer**, then tap the damaged building or engine. The hammer arms Repair (`Tap a damaged building to repair`, the panel title says so, every valid target gets a green ring); the hammer again, the red X or Esc calls it off. An unfinished building of yours still wins the hammer (it helps build it). A direct tap on a damaged friendly building or engine with villagers selected does the same without arming. Tapping an undamaged one while armed says `Already at full health`, tapping anything else `Cannot repair that`; tapping the ground calls it off.

A selected damaged building or engine (no villagers selected) has a **Repair** button with the price in its tooltip and cost icons (`Repair: 40 wood + 30 gold (full)`); it sends the nearest `callMax = 4` villagers within `callTiles = 10` tiles. The villager's card has the Repair button too (hotkey `R` on the root card).

A repairing villager walks to the target, plays the build hammer clip (and its existing hammer sound, no new audio), kicks up the build dust, and the HP bar rises. When the target is whole the villager goes on to the nearest damaged friendly thing within `continueTiles = 6` tiles that the stockpile can pay for, else idles (Shift-queued orders come first).

The order is `{type:'repair', _t: target}`; `_t` starts with an underscore, which `save.js` leaves out, so a repair order is not saved: a loaded game has idle villagers. Hit points persist as before.

## Battle

Nothing special: a repairing villager is an ordinary target (that is the cost of repairing under fire), a target that is destroyed ends the order.

## AI

The skirmish AI (`aiRepair`, tunable `REPAIR.ai`): every `every = 4` s, the damaged thing of its own (under `below = 0.85` of maxhp, lowest first) that it can pay for and with NO enemy within `enemyTiles = 10` tiles of it, gets up to `maxVills = 2` villagers: idle ones first and, with `pull`, the nearest gatherers who carry nothing (AI villagers are seldom idle). `REPAIR.ai.on = false` switches it off. Never in the roam world (`PE_ROAM.active`): neutral towns and realm garrisons do not repair. The campaign AI has no villagers and does not repair; the player's villagers repair in every mode.

## How ships plug in (docs/SHIPS_GAMEPLAY.md)

Nothing in the repair code names a ship type. A ship unit counts as repairable when its DEFS entry has `ship: true` (or the entity has `kind === 'ship'`); `REPAIR.classOf` returns `'ship'`, the speed is `maxhp / shipSecs` and the cost is its own `DEFS.cost` at `costShare`. A ship must be repaired by villagers on the shore: the order walks to the nearest reachable point (`closestPoint`), so the Ships work only has to make a docked ship a valid walk target (at a Dock / quay), or to give `REPAIR.reachEngine` a larger reach for the hull. The cost table is the same `DEFS.cost`; per-class tuning is `REPAIR.shipSecs` and, if wanted, a `REPAIR.costShare` override per class.

## Tests

`node tests/unit/repair.test.cjs` and `python3 tests/test_repair.py` (screenshots `repair_treb_desktop.png`, `repair_castle_stone.png`, `repair_touch_armed.png` in `/tmp/ow_preview`).
