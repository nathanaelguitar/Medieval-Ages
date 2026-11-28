# Ships: gameplay design (balance from AoE2, behaviour from our game)

Status: PHASE A DONE (2026-11-22, see 'Phase A done' below); the rest is still design. Companion to `docs/SHIPS.md` (roster, ages, troops aboard, grapple, art notes),
`docs/OVERWORLD_DESIGN.md`, `docs/RAIDS.md`, `ios/WebGame/viking.js`, `ios/WebGame/ship_sails.js`, `ios/WebGame/gunacc.js`.

## Phase A done (2026-11-22)
Built: the Harbor (150 wood, 35 s, Feudal; an AoE-style dock on shore water tiles, built from the land), cog / caravel / carrack as units on a water layer, a water A* with turning, boarding by right-click or the Board button (slots: foot 1, mounted 2, siege 3 to 5), unloading with 'Unload all' / 'Unload' (ship within 3 tiles of land), the cargo count on the hull, the window shift (trUnit) and the dormant export / SaveV1 carrying ships and cargo, a minimal deck fight (archers aboard x0.85, the caravel's bow, the carrack's guns with `SHIP_GUN_ACC`, arrows x0.35 on a hull), Spanish strings (Puerto, Coca, Carabela, Carraca). Code: `ios/WebGame/ships.js` (SHIPS table, pure `PE_SHIPS.core`), hooks in index.html (spawnFrom, updUnit, drawUnit, drawBuilding, canPlace, tap, command card, kill, damage, unitAtScreen), window.js (trUnit, shiftTo, dormant export), save.js (`sh`). Tests: tests/unit/ships.test.cjs, tests/test_ships_dock.py.
Open questions, the recommended defaults were USED: (1) real-ship capacities, mounted 2, siege 3 to 5; (2) sunk ships lose their men (phase A: each man 50%, the rest swim ashore to land within 6 tiles) and captured ships come with the grapple in phase B; (3) intercepting Vikings: phase B (the raid is untouched); (4) the regional civ table is NOT applied yet: every civ builds all three ships (age-gated); (5) voyages across chunks: phase B (phase A sails inside the 56-tile window and the window follows the ship).
Phase B needs: grapple / boarding, galley / nef / galleon (art), siege and gunners firing from the deck, trade cogs, fishing, the Viking boat as a real hostile ship, voyages over parked chunks (generalise viking.js `build()` into a `PE_SEA` route over baked cells), the regional `CIV.ships` table, pop cost by slots, a baked Harbor sprite, longboat platforms (24 slots), team-mask tinting of the hull (phase A team colour = sails, pennants and a team ring).

Owner rules that frame everything below:
1. "Look up AoE rules" means **balance only**: stats, counters, tiers, transport and trade numbers.
2. **Behaviour stays ours**: units fight FROM INSIDE the ship (archers, crossbowmen, arquebusiers, and siege engines aboard fire from the deck), and a ship can
   **throw an anchor / grapple onto an enemy ship**, lock together, and fight with melee troops (boarding). No AoE-style pure ship-vs-ship stat duels as the core of combat.
3. Simple and fun first. Everything before 1600.

---------------------------------------------------------------------------------------------------------------------------------------

## Ship guns (2026-11-22: they shoot, and work like siege)

Why: the baked hulls carry painted guns but nothing visible fired (the old code spawned one small arrow-like shot from the hull's middle with a bow sound, rare hits, and a ship took no orders at all: every non-move order was wiped each tick). Now a ship's guns are real guns (`GUNS` in `ios/WebGame/ships.js`, tests `tests/test_ships_guns.py`).

**Controls.** Select ships with guns (double-click a carrack or caravel selects every one of that type on screen, as for engines), then **T** (or Shift+T) or the **Ground** button, then click (browser) or tap (app: Ground button, then a spot): the ships sail to WATER within gun range of the spot (the carrack turns her broadside to it) and fire every reload until another order, friends or not. A right-click on an enemy building, man or ship within reach is a normal attack order (the ship goes into range and bombards it). If no sea tile within range of the spot is reachable, a toast says "Out of reach: no water within gun range of that spot" (Spanish in ships.js) and the order is dropped. Only the cog (no guns) cannot ground-attack. Attack ground takes the cannon-type `ball` profile only; grape is automatic and never ground-ordered.

**Ranges (tiles, same units as DEFS).** Mangonel 7, bombard 11, trebuchet 16: carrack 10, caravel 6.

**The gun profiles, from history (period before 1600).** `shot`: `ball` = long range, one blast, strong against buildings and hulls, scatters with range; `grape` = canister / langrage / hailshot: short range, wide spread, hits every man in it, almost nothing against buildings and hulls, auto-fired at men only, never hurts your own side; `chain` (rigging) is data for the galleon. `n` balls per salvo (0.22 s apart, from the ports on the side facing the target), `atk` damage of one ball (of the charge at its centre for grape), `cdr` s between salvos, `spread` blast radius, `vsBld` / `vsShip` multipliers, `arcs` where the guns bear.

| ship | profile | shot | n | atk | rng | cdr | spread | vsBld | vsShip | arcs |
|---|---|---|---|---|---|---|---|---|---|---|
| cog | none (crew only) | | | | | | | | | |
| caravel | falconet | ball | 1 | 10 | 6 | 2.0 | 0.8 | 0.4 | 0.8 | rail |
| caravel | swivel | grape | 1 | 5 | 3.5 | 1.0 | 1.4 | 0.05 | 0.1 | rail |
| carrack | broadside | ball | 3 | 22 | 10 | 6.0 | 1.2 | 1.0 | 1.0 | broadside |
| carrack | castle swivels | grape | 2 | 6 | 4 | 1.5 | 1.6 | 0.05 | 0.1 | rail |
| galley (later) | bow chaser | ball | 1 | 30 | 9 | 7.0 | 1.2 | 1.0 | 1.0 | bow |
| galleon (later, mostly after 1600) | broadside + chain | ball, chain | 5 / 2 | 26 / 8 | 11 / 5 | 7.0 / 5.0 | | | | broadside |

A carrack salvo is 3 x 22 = 66 per 6 s against a building (a bombard shot is 34 x 2.0 = 68 per 7.5 s), so she is a siege ship about as strong as a bombard, but she can also hit ships and men from the water. The caravel's falconet is about a sixth of that in damage per second against a building and weak against hulls: the scout that harasses. Reasons (also in each `why` string): a caravel (c.1450-1500) carried a few light breech-loading bombards / lombards and falconets and swivels on the rail: quick to serve, a small ball, short range; the carrack (late 15th - 16th c.) carried a few heavy muzzle-loaders in main-deck gunports (the Mary Rose in 1545: 12 port pieces, 4 cannon, 2 culverins) plus dozens of light pieces on the castles (30 bases, 20 hailshot pieces, canister packed with flints) against boarders; swivel guns (from the 14th c.) fired canister / grapeshot at short range against boarders and boats, several chambers readied so they rattle off, and could not sink a ship; grapeshot is anti-personnel at short range, round shot at long range.

**Accuracy and damage.** Each ball lands with a gaussian scatter, sigma = (0.3 + 0.9 x range/rng) x (1.4 - the civ's naval gun accuracy, gunacc.js SHIP_GUN_ACC) tiles, x1.5 while the ship is sailing (grape x0.5), and splashes at its radius (damage falls to 60% at the rim), on units, ships (blast radius +1.6 for the hull) and buildings. Ordered ground fire hurts your own side at FULL damage (own ships and men on the spot included, the firing ship excepted); the guns' own auto-fire at half, as the trebuchet's stone; grape never hurts friends. A ball on water raises a column of spray, on land a burst of dust.

**Arrows and men aboard.** An empty gun ship fires guns only and no arrows. A ship without guns that has a bow (the hidden longboat, not yet buildable) shoots arrows from its own crew; the cog has no weapon and none is invented. Men aboard ANY ship fire on their own cooldowns from the deck: archers and crossbowmen shoot arrows (x0.85 damage, more archers = more arrows, bow sound), gunners (arquebusiers, hand cannoneers) fire their hand guns (ball, flash, light report); infantry do nothing.

**Effects.** At each port: a flash, a puff of smoke, the screen shakes a little (carrack), the bombard's `cannon_shot` report (carrack at 0.9, caravel falconet at 0.5) and the lighter `hand_gonne_shot` for swivels. The painted gun positions are approximated from the heading (port offsets in `port()`); no hull is rebaked.

**Sources.** https://en.wikipedia.org/wiki/Swivel_gun (from 1364; grapeshot against personnel, short range, quick chamber swap, cannot sink ships), https://en.wikipedia.org/wiki/Mary_Rose (armament table: heavy 5-24 anti-ship, 64-79 anti-personnel; hailshot, bar and chain shot, canister), https://en.wikipedia.org/wiki/Grapeshot (anti-personnel at short range, solid shot at long range; naval grape cuts rigging), https://en.wikipedia.org/wiki/Caravel and https://en.wikipedia.org/wiki/Carrack (no armament detail in the articles themselves: the caravel's light rail guns are the usual account, treated as an assumption here).

## 1. AoE2 naval rules, summarised (for balance)

Source quality, stated plainly: the Fandom wiki pages (ageofempires.fandom.com) returned HTTP 402 to every fetch, so unit-by-unit stat tables could NOT be read
directly. What follows is (a) text actually fetched from the official Definitive Edition naval-update post and Wikipedia, (b) search-result summaries of the
Fandom / AoECoach pages, (c) memory of the game. Numbers marked `~` are approximate and the sources disagree by a few points between patches; **verify against
https://aoe2techtree.net or the in-game tech tree before tuning**. Counters, dock rules and trade rules are solid (they are in the fetched official text).

### 1.1 Unit roles and counters (solid)
| AoE2 unit | Role | Counter / weakness |
|---|---|---|
| Galley line (Galley, War Galley, Galleon) | Main line warship: cheap, fast, arrows (pierce), decent range | Strong vs fire ships and demolition ships (they die before touching). In DE: bonus damage vs "Long Ranged Ships" (cannon galleons), but no bonus vs other ships. Weak to Hulk/Carrack grapplers. |
| Fire ship line (Fire Ship, Fast Fire Ship) | Short range, very fast fire rate: shreds ships it touches | Dies to galleons at range; in DE it only has a bonus vs Long Ranged Ships (cannon galleons) and "loses bonuses against other ships". |
| Demolition ship line | Suicide explosive, huge damage in a tiny radius, blows up on contact | Cheap galleys shoot it first; fast fire ships; stops dead behind a screen of ships |
| Cannon Galleon (Elite) | Outranges everything, huge damage vs ships AND buildings (shore bombardment), min range | Slow (speed ~1.05), fragile (~120 HP), can't hit close targets: fast ships and fire ships close the gap |
| Hulk / War Hulk / Carrack (DE, 2023 update) | Short-ranged grappling-hook attacker, uses melee upgrades | "Hulks counter Fire Ships but are weak against Galleys" (official post) |
| Transport Ship | Carries land units; unarmed | Anything with an attack |
| Fishing Ship / Whaling | Eco: food (and gold from whales in DE), can garrison in the Dock (5 slots) | Anything |
| Trade Cog | Gold between two docks, auto-repeat, gold grows with distance | Pirates (enemy ships); trading with enemy docks allowed but exposed |

The classic naval triangle (pre-DE and still the player model): **Galleons > Fire ships > Demolition > ... but Cannon Galleons outrange all and are
countered by Fast Fire Ships / Galleons that close**; in practice "galleon mass + a few cannon galleons + fire ships to finish". DE simplified this to one bonus
(vs Long Ranged Ships), melee vs pierce damage types, and Medium/Heavy Warship upgrades that cover galley + fire ship + hulk together
(150w 100g, then 400w 315g, University). Source: https://www.ageofempires.com/news/a-new-naval-warfare-in-age-of-empires-ii-definitive-edition/

### 1.2 Stats (approximate; patch-dependent)
| Unit | HP | Attack | Range | Speed | Notes |
|---|---|---|---|---|---|
| Galley | ~120 | ~6 pierce | ~6 | ~1.4 | cheap, Feudal; Galleon ~165 HP, atk ~9, range 7, speed 1.36-1.43 (search sources 155 vs 165, 1.36 vs 1.43) |
| Fire ship | ~75-100 | tiny, very fast ROF | ~2 | fast (~1.6) | melee damage in DE |
| Demolition ship | ~45-60 | ~110 explosion | 1 (contact) | ~1.6 | dies on use; Heavy: ~250w 350g |
| Cannon Galleon | ~120 (Elite ~150) | ~50 (Elite +10, +75 vs buildings) | up to ~13 (Elite ~15), min range ~5 | ~1.05 | slow, fragile |
| Transport ship | ~100 | none | - | ~1.2-1.4 | for reference ONLY (our capacity is real-ship based, 3.1): carries about 20 (older patches 10, upgraded to 15 / 20-25 by Careening / Dry Dock; since the DE naval update those techs no longer change capacity; Saracens carry more) |
| Fishing ship | ~45 | none | - | ~1.3 | carries ~15-20 food; Gillnets +10% rate, +5 carry; Fishing Lines precursor |
| Trade cog | ~80-100 | none | - | ~1.3 | gold per trip rises with distance; DE gives 3 gold/wood ratio options |

Upgrades that matter: Dock-era armour (Dry Dock +1 pierce armour, Careening, Shipwright cheaper ships) moved to the University in DE; Carvel Hull and Clinker
Construction +10% ship speed each; siphons/incendiaries for fire ships. All of that is "tier-ups", which for us become simply "hull tier by Age" (section 3).

### 1.3 Docks (solid)
- One building trains all ships and researches all naval techs (DE: one interface page).
- **Garrisoned Docks shoot arrows like a garrisoned Town Center**; Fishing Ships garrison in Docks (5 slots) and Docks repair garrisoned ships (garrison to heal).
- Docks must touch water; ships spawn from them; the Dock is also the trade endpoint.
- Trade: a Trade Cog set between two docks runs automatically; **gold earned rises with the distance travelled**; enemy docks can be traded with but the cog can be sunk.
  Source: https://en.wikipedia.org/wiki/Age_of_Empires_II (Gameplay: "Markets and docks can earn gold by sending trade carts or cogs ... rises with the distance").

### 1.4 Garrison and unload (our adaptation reads this)
- Units board by right-clicking the transport at the shore (or the transport right-clicks a shore point to unload everyone). Unload goes to a **chosen shore point**; units step off
  at the nearest land to the clicked tile. Units garrisoned in a ship cannot act. A sunk ship loses everyone aboard.
- Ships can garrison in a Dock to heal; Docks and Castles shoot ships in range.

### 1.5 Historical note on fire ships (our before-1600 rule)
Fire ships are older than the AoE2 timeline (Greek fire ships from 673, improvised fire ships in the Crusades) and the famous **Gravelines fire ships (1588)** and
Antwerp "hellburners" (1585) fall inside our cutoff. Source: https://en.wikipedia.org/wiki/Fire_ship. So a fire ship fits, but only as a late (Imperial,
after about 1550) one-shot "brander" if ever; the owner wants simple first: **not in the first build**.

---------------------------------------------------------------------------------------------------------------------------------------

## 2. What exists today (code audit, 2026-11-22)

Short version: **art and data exist; there is NO ship gameplay in the engine.** Nothing sails, nothing is a unit, nothing carries anyone. The one ship in motion is the Viking longboat, and it is a cosmetic.

### 2.1 Ship art and data (exists)
- Baked sprite sets (8 headings, team masks, sails): `longboat`, `cog`, `caravel`, `carrack` (sprites in `ios/WebGame/sprites/`, sources `art/source/<name>/`). `galley` has a model and a bake script
  (`art/source/galley/`); `nef` and `galleon` are not started.
- `ios/WebGame/ship_sails.js` (`PE_SHIPS`): per-civ sail heraldry (`sailFor`), **capacity table** `CAP = { longboat 20, cog 34, caravel 24, galley 40, nef 45, carrack 60, galleon 70 }`
  and `X.capacity(type)`, which reads `capacity` from the sprite manifest header first. Hull lengths in metres (`lengthM`). `cargoHeavy(type)` = cog, nef, carrack. "No gameplay code lives here."
- **Deck platforms** (where live unit sprites stand, per heading, in the manifest header): cog = 20 deck + 6 forecastle + 6 sterncastle + 2 top = 34 (castles are ranged only, +15% high ground,
  `art/source/cog/README.md`); caravel = 14 deck + 4 fore + 6 stern = 24; carrack = 36 deck + 6 fore + 10 half + 8 poop = 60. Checked by `art/pipeline/ship_platforms_check.py`. The hulls are baked empty:
  passengers are meant to be the live unit sprites drawn at slot offsets.
- `ios/WebGame/longboat_sail.js`: runtime sail for the longboat (`PE_LONGBOAT.drawAt`), hooked by tagged lines (LONGBOAT-SAIL) in `index.html` and `viking.js drawBoat`.
- `ios/WebGame/gunacc.js`: `SHIP_GUN_ACC` per civ (por .80, spa .78, ita .72, fra/eng .60, hre .58, sco .55; `moving` x0.75 vs a moving target) and the capability flags `CIV_GUNS.shipGuns`. Marked "placeholder: no ship code in the engine yet".
- Design text only (no code): `docs/SHIPS.md` has the roster by age, troops fighting from the deck, **Grapple and board** and "no ramming" rules, a "slots" table, and the Harbor as the only naval building.

### 2.2 The longboat today (`viking.js`, `raid.js`)
- A Viking raid (threat, then pay or refuse, then raid) picks a sea route from a **BFS over baked sea cells connected to the Nordic coast** (`build()`, parent pointers per cell, rivers that run out of that sea
  up to `riverLen`), checks `eligibility()` (coastal within `reach`, or river within `riverReach`) and sets `vk.berth` (one tile out to sea from the shore) and `vk.shore`.
- `landing(a, tc)` gives `raid.js spawnLive` the shore tile nearest the village inside the window; raiders then spawn there as ordinary team-1 land units.
- The boat (`boatNow()`, `drawBoat`, `X.draw`) is **derived from the raid state** and drawn after the units. It is not a unit: no HP, no selection, no collision, no targeting.
  It sails the telegraphed route, docks, and leaves (`boats[]` holds only the leaving ones, 9 s fade). The minimap shows the sea route as a dashed line and the boat as a dot.
- Result: you can already SEE a raid arrive from the sea, but you cannot touch the boat.

### 2.3 Water and movement (the real gap)
- Water is `tiles[k] === 2`. Rivers are `4` (passable, drawn as water with a deck for the bridge), bog `5`, mud `6`. `window.js` sets `grid[k] = (t === 2 || (FL & 4)) ? 0 : 1` (lines ~276 and ~291):
  **water is simply blocked for every unit and building.** There is one `grid`, one `findPath(sx,sy,gx,gy,team)` (`index.html` ~1756), land only. **No ship pathfinder, no second grid.**
- `window.js` keeps 7 bytes per global tile (T E FD WD CI DC FL), sliding 56-tile window (`MAP = PE_WIN_SIZE || 56`), chunks of 28, dormant chunks parked. Units outside the window are
  `PE_WINDOW.parkUnit / moveUnit` parties (scouts use this in `scout.js`; they never cross water).
- `index.html` has water reads: `tiles[...] === 2` for shoreline checks (~4487 `isShore`-style test, ~5991 beach logic), `waterD` for the water paint, and "water is not buildable" in placement (~1737). **There is no Dock building** (no `dock` in DEFS; the only "port" text is overworld design).
- Land units refuse water because `grid` is 0 there and `findPath` only expands `grid === 1`. There is no embark order, no unload order, no shore-adjacent logic.

### 2.4 Garrison machinery to copy (exists, for the ram)
- `DEFS.ram` has `gcap: 4`; `u.garrison = []; u.gcap = d.gcap` (~1599). `enterGarrison(u, h)` (~1633) works for a building or a ram holder; `order.type === 'board'` with `order.ram` (~1641-1645) walks units to the holder, counts free room including units already en route, toasts "{0} boarding the ram · {1}/{2} inside", and `ungarrison(b)` (~1665) lets them out. Garrisoned units are skipped by everything (selection, targeting, AI).
- **Not present**: shooting FROM a garrison by individual units (buildings add "+N arrows" per garrisoned man instead; a ship needs per-unit shots, see 4.2), mounted = 2 slots, siege = 3 to 5 slots, a sinking handler, a grapple.

### 2.5 Ground-truth summary
| Piece | State |
|---|---|
| Hull art (longboat, cog, caravel, carrack), sails, platforms, capacity table | done |
| Galley, nef, galleon art | galley modelled; nef and galleon not started |
| Ship as a unit (hp, order queue, selection, minimap) | missing |
| Water layer + ship pathfinder (window and across dormant chunks) | missing (viking.js has a sea BFS on baked world cells, reusable) |
| Dock / Harbor building | missing |
| Board / unload orders | missing (ram `board` is the template) |
| Firing from deck, ship hp, sinking | missing |
| Grapple and boarding | design only (`docs/SHIPS.md`) |
| Naval gun accuracy per civ | table exists (`gunacc.js`), no caller |
| Longboat raid visual | exists, cosmetic only |
| AI fleets, trade, fishing | missing |

Doc conflict to resolve (superseded by the real-ship table in 3.1): `docs/SHIPS.md` lists capacities Nef 8 / Galley 12 / Cog 20 / Caravel 8 / Carrack 30 as deck slots; the code table and the baked platforms say
**20 / 34 / 24 / 40 / 45 / 60 / 70**. This document uses the code table (it matches the baked art). SHIPS.md should be edited to match when the build starts.

---------------------------------------------------------------------------------------------------------------------------------------

## 3. How it adapts to our game

### 3.1 Capacity from REAL ship sizes (owner 2026-11-22: not AoE's transport numbers)
There are no dedicated transport ships: any ship carries up to `PE_SHIPS.capacity(type)` deck slots. AoE2's 10 / 15 / 20 is NOT used. Capacity comes from what the real ship carried.

**Rules**
- Real count = **embarked fighting men** (soldiers, archers, marines, passengers on deck). Sailors, gunners' crew and galley oarsmen are the ship's crew and are drawn into the hull, not counted
  (the exception is the Viking longship, where the oarsmen are the warband: see the longboat row).
- **Formula: `slots = round(4 x sqrt(real men))`**, i.e. 1:1 up to 16 men (4 x sqrt(16) = 16), then compressed so a 200-man nau is about 57 slots rather than 200 (our battle view shows dozens of units, not hundreds).
  1 slot ~ 1 man for small ships, ~ 2.5 men at cog size, ~ 3.5 men at carrack size, ~ 4.5 at galleon size. Hard cap 80 slots for readability.
  Check: the formula reproduces four of the five first-proposal numbers (cog 34, caravel 24, carrack 60, galleon 70), so most of the baked platforms stay.
- **Slot cost per unit**: foot soldier / villager / monk 1; **mounted unit 2** (owner; replaces the 3 in `docs/SHIPS.md`; a horse is about 2-3 men of deck, real horse space was stalls "in threes" on slings); **siege engine 3 to 5**: springald 3, mangonel 4, bombard or deck cannon 4, trebuchet 5 (taken down); ram 4 (as now).
  Siege and mounted only on hulls that real ones carried them (table below).
- Hull length in the sprite manifests and `ship_sails.js lengthM` are the real lengths, so the art scale and the capacity come from the same row.

**Real data (sources below) to game slots**
| Ship (game set) | Real length x beam, tonnage | Real crew | Real embarked men (source) | Formula slots | Mounted allowed (2 slots each) | New / kept |
|---|---|---|---|---|---|---|
| Longboat (Gokstad class) | 23.8 x 5.1 m, 16 pairs of oars (Gokstad); Skuldelev 5 snekkja 17.3 m about 30 men; Skuldelev 2 skeid 30 x 3.8 m 65-80 men | 32 oarsmen ARE the warband | about 35 warriors (a larger skeid 70) | 4 x sqrt(35) = **24** (70 men: 33) | no | **20 -> 24** (add 4 slots) |
| Galley (Mediterranean, about 40 m) | about 40 x 5 m; great galley up to 46 m, 140-250 t cargo (Wikipedia Galley) | 150-180 rowers, drawn in the hull | 50-100 marines and crossbowmen; use 100 packed | 4 x sqrt(100) = **40** | no (rowing benches; a horse-carrier is the nef) | 40 kept |
| Nef / nave (usciere class) | usciere built for Louis IX 1268: 25.76 x 6.1 m, two decks; 150-300 t round ships | about 30-40 sailors | about 120-130 men; or 20-40 horses (tarida 15-20 in the 14th c., 42 per ship at Alexandria 1174, usciere "up to 100" claimed) | 4 x sqrt(127) = **45** | yes: up to 20 horsemen | 45 kept |
| Cog (Bremen / Tallinn class) | 15-25 x 5-8 m, Tallinn 24 x 9 m, Oresund 28 x 9 m; 30-200 t burthen (Wikipedia Cog) | 1 sailor per 10 t; a 240 t military cog carried 60 crew | about 70-80 men-at-arms and archers with castles; or 8-20 horses (northern ships, 13th c.) | 4 x sqrt(72) = **34** | yes: up to 12 horsemen (cap by slots: 17 would be the arithmetic, real fleets say 8-20) | 34 kept |
| Caravel (Nina class / caravela redonda) | 15-20 x 6 m, 50-75 t (Nina, Wikipedia Caravel); redonda about 100 t | about 25 | about 36 fighters; a round caravel carried up to about 60 men total | 4 x sqrt(36) = **24** | no (a scout and picket, 60 t is too small for stalls) | 24 kept |
| Carrack / nao (Mary Rose / Portuguese nau class) | Santa Maria about 19-25 m, about 108 t burthen; Mary Rose keel 32 m, beam 12 m, 500-700 t; Portuguese carracks often over 1,000 t displacement | Santa Maria 40; Mary Rose about 200 sailors | Mary Rose wartime: 185 soldiers + 20-30 gunners about 215 (700+ for a raid); a 400-t nau 100-300 | 4 x sqrt(215) = **59** | yes: up to 10 horsemen | 60 kept |
| Galleon (1550-1600, Spanish 400-1,000 t) | no length data in the article; 400-900 t, long, narrow hull | San Pelayo 1565: 77 crew + 18 gunners | San Pelayo (900 t) 317 soldiers + 26 families | 4 x sqrt(317) = **71** | yes: up to 12 horsemen | 70 kept |
| Scottish cannon galleon (Great Michael, 1511; later) | about 73 m overall, about 1,000 t displacement | 300 sailors + 120 gunners | up to 1,000 soldiers (claimed) | 4 x sqrt(1000) = 126, **capped 80** | yes | 80 (unique, later) |

What this settles: only the **longboat changes (20 -> 24)**. Everything else the first proposals gave is within one slot of the real-ship formula, so the cog, caravel and carrack platforms already baked stay valid (the sprite agent does not rebake them).
The tonnage was only reliable as a cross-check (1 slot per 3-5 t burthen for cog and nao, which is about what the sources imply); the men counts decide.

**Platforms the sprite agent must add or adjust** (manifest header `capacity` and `platforms`, checked by `art/pipeline/ship_platforms_check.py`):
| Ship | Change | Suggested split |
|---|---|---|
| Longboat | **Change**: 20 -> 24 and ADD platforms (none baked; the 24 oarsmen stay in the hull as the row animation) | deck 24: two rows of 12 amidships between the benches and the mast, plus none at the dragon prow |
| Cog | none (34 = 20 deck + 6 fore + 6 stern + 2 top) | - |
| Caravel | none (24 = 14 deck + 4 fore + 6 stern) | - |
| Carrack | none (60 = 36 deck + 6 fore + 10 half + 8 poop) | - |
| Galley | NEW set, 40 | deck 24 (centre gangway, two files) + fore 8 (crossbow platform, `arrumbada`) + stern 8 |
| Nef | NEW set, 45 | deck 30 + fore 6 + stern 9 |
| Galleon | NEW set, 70 | deck 40 + fore 6 + half 8 + quarterdeck 6 + poop 10 |
The longboat is the only set whose capacity changes; if the owner wants the bigger Skuldelev-2 "skeid" (30 m, 65-80 men) later it is a second hull, 33 slots.

**Raids vs capacity:** `raid.js` allows up to 40 raiders (`raidMaxMen`) while one longboat holds 24. A raid of more than 24 men arrives in `ceil(men / 24)` boats (the first raid is 3 to 6 men: one boat). Each boat is a separate hostile ship in 3.9.

### 3.2 Roster, civ access, age (balance table; HP and damage are placeholders to tune against `DEFS`)
Rule of thumb for numbers: a ship's HP is 5 to 8 of the hardiest unit at its age (AoE2 galleon ~165 HP is about 3 soldiers; we are slower and more tactile, so more), and arrow
damage on a hull is cut to 35% (planks, not mail) while guns, fire and boarding are full damage. This single "hull" multiplier replaces AoE2's armour tiers.

| Ship | Age | Slots | HP | Speed (infantry = 1.0) | Draft | Role in one line |
|---|---|---|---|---|---|---|
| Longboat | Feudal | 24 | 260 | 2.2 (oars + sail) | river OK | Fast raider, river and coast landings; Vikings only, until a Scottish birlinn |
| Galley | Feudal | 40 | 320 | 1.9 (oars: ignores nothing, no wind in v1) | coast + river mouths | The workhorse: bulky for its speed, boarders |
| Nef | Feudal | 45 | 360 | 1.4 | sea | Cheap bulk transport, no castles |
| Cog | Castle | 34 | 420 | 1.5 | sea | Hanse cog: archers on the castles (+15% high ground), trade, transport |
| Caravel | Imperial (Castle for Spain) | 24 | 300 | 2.4 | sea | Fast scout and picket, +sight at sea |
| Carrack | Imperial | 60 | 700 | 1.7 | sea | Big gunned transport, carries siege, high sides |
| Galleon | Imperial, late (after about 1550) | 70 | 800 | 1.9 | sea | The only ship-of-the-line, last item built |

Draft: `river OK` ships may use river tiles (`tiles === 4` and wide river cells); sea ships stay on `tiles === 2`. A ship never enters a tile that is land; ships and docks need water tiles on one side.

Civ access (a `CIV.ships` table, which `docs/SHIPS.md` already anticipated; this narrows its 2026-11-19 "every civ gets every ship for now"):
| Civ | Ships |
|---|---|
| Vikings (NPC raiders) | longboat only; never player-built |
| Scotland | cog, galley now; birlinn later (owner: not now) |
| England | cog, galley; carrack late |
| France | cog, galley; carrack late |
| Holy Roman Empire | cog (Hanse) only at first |
| Italy | galley, nef; carrack and galleon late (galleasses are a later Italian unique) |
| Spain, Portugal | nef, caravel (a full age early), carrack, galleon |
| Everyone | no galleon before the Imperial Age; no fire ship/brander in v1 |

### 3.3 Docks
A new building, one per civ-art set (Harbor in `docs/SHIPS.md` terms; "Dock" in AoE). Rules lifted from AoE2:
- must touch water, 3x3, HP like a Barracks, trains the ships of its civ, gated by Age like the hulls;
- garrison ships inside: heals them (AoE2) and **garrisoned soldiers add arrows like the Town Center** (existing building garrison code);
- units can embark at a Dock without the ship moving; a Dock is the endpoint of trade;
- in the roam world a Dock is only buildable on a coast tile of your home area (and later in a captured/allied port), using the existing building placement test with "touches water" instead of "not water".

### 3.4 Board, unload, shore landing (our version of AoE2 garrison/unload)
- **Board:** order a unit to a ship (right-click or tap the ship). It walks to the nearest shore tile adjacent to the ship (or into the Dock) and enters the ship's `garrison[]`: this is the existing ram `board` order, with room counted in slots.
  A ship must be within 2 tiles of a land tile for boarding; if not, the order says "Bring the ship to the shore" (no teleporting aboard).
- **Unload:** order "Unload at point" on any shore. The ship sails to the nearest water tile adjacent to that shore tile (or stops one tile out if a shoal is in the way) and units step off at the land tiles around the chosen point, queued so they do not stack.
  Shore landing = **any land tile that has a water tile among its 4 neighbours** (no Dock needed), matching AoE2's unload anywhere on the coast. Landing from a longboat on a river works the same.
- **Cannot** unload onto a tile occupied by an enemy building: the ship stops and fights.
- **Sinking:** units aboard are lost, except those within 2 tiles of land who swim ashore (`docs/SHIPS.md`); the engine just checks distance to the nearest `isShore`.

### 3.5 Fighting from inside the ship (the owner's rule)
1. **Ranged and gun troops fire from the deck** at any target in their own range, ship or land. They keep their normal unit stats from `DEFS`; the ship is a moving platform with modifiers:
   - rolling deck: **accuracy x0.85** for archers/crossbows, **x0.8** for hand guns and arquebusiers while the ship is nearly still; **x0.6** while the ship sails at full speed (they "aim only when slow", `docs/SHIPS.md`);
   - high ground: **+15% ranged on castle platforms** (cog forecastle / sterncastle / top, carrack castles), which uses the existing hill bonus; none on a galley or a longboat;
   - range: +1 tile for a top-castle or half-deck shooter (height), nothing for deck.
2. **Siege aboard** (owner: mangonels, springalds, bombards, trebuchets, cannons fire from the deck): heavy hulls only (`cargoHeavy`: cog, nef, carrack, galleon). They use the deck slots (3 to 5 each, 3.1), fire only while the ship is still (a gun on a moving ship misses by design), accuracy from `GUNACC.T.SHIP_GUN_ACC[civ]` for bombards and cannons (base, x0.75 if the target moves), and trebuchet/mangonel use land accuracy x0.8. Siege engines aboard can shoot at coastal towns, which is the whole point of the carrack.
3. **Melee troops aboard** can do nothing until they cross to another ship (grapple, below) or land. This keeps ships honest: a longboat full of axemen is a landing party, not a warship.
4. **Ships themselves** deal no damage in v1 except a small fixed oar-and-bowman crew shot: galley and longboat get a small bow volley so an empty ship is not helpless (suggest 3 arrows per volley, hull-armoured, range 5). Everything else comes from soldiers on the deck. This is the biggest simplification against AoE2 (where the hull has its own attack).

### 3.6 Grapple and boarding (extends `docs/SHIPS.md`; this makes the numbers concrete)
- **Range:** the hull of the attacker within 1.5 tiles of the enemy hull (AoE2's carrack grapple is short-range; SHIPS.md used 1.2; pick 1.5 for phone tapping).
- **Throw:** order "Grapple" on an enemy ship. The ship closes automatically, the grapnel lands in **2 s**; enemy ranged troops can still shoot the thrower during those 2 s.
- **Lock:** both ships slow to 25% drift and lock together (relative position fixed, turning together at the slower speed). Ships already locked cannot grapple a third.
- **Cut free:** the defender can cut the line (3 s) as long as it still has living soldiers or crew; the attacker can cut too (3 s). Break chance is not random: **the cut order simply takes 3 s uninterrupted**, and any soldier attack on the cutters interrupts it. Fun and legible.
- **Who can cross:** any melee troop on the attacking deck (foot and mounted are NOT: horses stay aboard, 2 slots each stay reserved) crosses by an automatic plank in 2 s. Ranged troops can cross too but usually stay and shoot.
  Same speed as on land, normal unit stats (no stat changes in melee from being on a ship: **boarding uses the unit stats unmodified**).
- **Deck crowding limit:** the attacker may land at most **as many fighters as there are free deck slots on the target hull** (the target's `capacity - its own occupants`), counting the target's defender slots as already used. A cog (34) cannot be boarded by 60 men at once; a longboat (20) is crowded by 20. Reinforcements cross as slots free up.
- **Defender advantage from height:** boarding **up** to a higher deck (longboat or galley boarding a cog or a carrack) gives the defenders **+15%** melee, the same existing hill term. Boarding down (carrack to longboat) gives the attacker the bonus.
- **Win:** the side that has **no living soldier left on the target deck** loses it. The attacker **captures** the ship (it joins the captor's fleet at its current hp, hp floor 25%, with the boarders aboard); the owner may instead order **Scuttle** (burn it: no capture, sinks in 6 s, boarders must return first). An empty ship with no soldiers is captured by one boarder after 3 s.
- **Captured ships:** keep the original hull and sail, re-tinted by team; the engine keeps the existing team mask tint. They need at least one soldier aboard or they just drift.
- **Sinking while locked:** both ships sink together only if one is sunk by fire; v1 has no fire. Hp reaches 0 by arrows/guns: the sunk ship's units are lost (except the swim-ashore rule), the other ship is freed.

### 3.7 Counters for our era (no fire-ship/demolition triangle in v1)
AoE2's triangle exists because AoE ships fight by statistics. Ours fight with the deck, so the counters fall out of range, speed and boarding:

| Beats | Why | Loses to |
|---|---|---|
| **Gunned ships** (carrack, galleon, cannon ships) beat everything at range | bombards and cannons outrange arrows and do full damage to hulls, but they only fire when nearly still and have a **minimum range of about 3 tiles** (AoE2 cannon galleon min range ~5 of 13) | **Oared boarders** (galley, longboat): the gun cannot hit at 1.5 tiles, the swarm closes and grapples |
| **Archer-heavy cogs/galleys** at medium range | volleys kill the exposed crew on an open deck; arrows hit the hull for only 35% but fully hit soldiers aboard (cover: castle platforms halve arrow damage to the occupants) | **Gunned ships** (outrange them) |
| **Oared boarders** at 1.5 tiles | a fast longboat or galley closes the gap in seconds and boards a high carrack's low deck to take it | **Archer cogs** (kill the rowers as they approach) |
This is a rock-paper-scissors (guns > archers > boarders > guns) that matches Hundred Years' War / Armada era history. Wind is not simulated; oared hulls get +10% speed turning (galley, longboat), sailed hulls get +10% speed in a straight line (cog, nef, caravel, carrack, galleon), both visible only as a tooltip number, never a wind arrow.
Optional later, after 1550: a **brander** (fire ship) at the Imperial Dock: slow, one-shot, burns and sinks anything it grapples (it uses the same grapple, and the owner can then turn the crowd's damage 60 in 2 s). Anchored fleets are vulnerable to it (Gravelines 1588). Build only after the grapple feels good.

### 3.8 The roam world specifics
- **Layers:** a second walkable grid `seaGrid[k] = (tiles[k] === 2 || river tile and ship draft allows)`, filled where `window.js` fills `grid` (two places, lines ~276 and ~291). Ships use a pathfinder copy of `findPath` over `seaGrid`; land units keep `grid`.
- **Dormant chunks:** ships can leave the 56-tile window. The window follows the group (`window.js group()`), so a transport with the player's army inside moves the window with it (the army is the group). A ship alone far away becomes a **parked party** like scouts (`PE_WINDOW.parkUnit/moveUnit`), travelling a precomputed **sea route over baked world cells** reused from `viking.js build()` (BFS with parent pointers). Generalise that BFS into a `PE_SEA` module: sea mask for any region, `route(fromCell, toCell)`, shore-nearest lookup. The Viking route becomes one use.
- **Coasts and rivers come from the real map data** (`world.rivers` polylines, sea cells), exactly as the Viking route does. A river navigable by longboats is a ribbon of river cells with the existing `riverLen` limit; larger rivers (Thames, Seine, Loire, Rhine) are the first ones to mark navigable.
- **Landing next to an enemy town:** the transport sails to the shore nearest the town, unloads at the chosen shore point, and the existing siege/visit code (chunk of 56x56 around the town, `docs/SHIPS.md` "coastal variant") takes over. A beach is a shore tile where `isShore` holds.
- **Pop cost:** ships count as population like units (a cog = 3 pop, a galleon = 6, scaled by slots), which stops fleet spam without a separate fleet cap.

### 3.9 Viking raid interplay
- The longboat in a raid is currently a drawn decoration. In the build plan it becomes a real **hostile ship entity** (team 1) with 20 raiders garrisoned aboard (`raid.js` already fits the roster to defence value, so the boat just carries the live raiders; if they are fewer than 20 slots, fewer men aboard).
- **Interception:** the boat sails the telegraphed route (75+ s warning, `raidWarnSec`). If a player ship is within sight of the boat before it lands (your fleet is on the route near your coast), the player can attack or grapple it: shoot it down with archers/guns, or grapple and board to capture it (a free longboat, and the raiders are the defenders you kill on the deck).
  If the boat is **sunk or captured before landing, the raid is cancelled** with the normal repelled bounty (`raidBountyMax 120`, x0.5 if sunk with no fight, full if boarded); survivors swim ashore only within 2 tiles (so out at sea they are lost).
- If the player has no ship on the route, nothing changes: the existing landing and live fight still work exactly as today (`PE_VIKING.landing`), so **v1 never breaks the current raid**.
- A Dock with garrisoned archers (arrows like a Town Center) shoots a longboat that berths within its range, the cheap passive counter. Harbor towers (3.12) do the same.

### 3.10 Trade (cogs between docks)
- AoE2: gold per trip rises with distance, auto-repeat, enemy docks allowed but risky. Ours: a **cog assigned to two Docks** (yours, an ally's, or a neutral city that has a Port flag) sails automatically along the sea route.
  `gold per trip = round(0.45 x km between the docks x (1 + 0.1 x (cogs on that pair - 1 capped at 3)))`, capped at 200; the cog's `cargoHeavy` flag lets it carry the cargo. A 100 km pair is worth about 45 gold a trip and a Channel crossing of 40 km is about 18; a cog speed of 1.5 on a 1 km tile map makes the Channel a one-to-two-minute round trip, so 15 gold a minute per cog pair, which matches the cart trade at a Market (docs/OVERWORLD_DESIGN.md says gold also comes from trade carts and cogs).
- Trade with a neutral town's dock is free (no diplomacy needed); with an enemy it is allowed but the cog can be sunk by any warship, **and in the open sea a Viking longboat or a bandit ship (later) may raid cogs**.
- Dormant simulation: a cog on a pair keeps trading while you are elsewhere, computed as `trips = elapsed / roundTripTime` on return, capped at 10 trips, no escort needed. Saved as `{pair, due}` in the roam save (same pattern as the raid clock).

### 3.11 Fishing
- A small **fishing boat** (not in the baked set: a new low-priority skiff or the nef hull scaled), 1 slot, gathers from fish shoals (a `fish` resource on water tiles, deterministic from the seed like other resources) and drops at a Dock; carry 20 food, same rate as a forager plus 10%, garrisons in the Dock to repair (5 per Dock).
- Starts with the Dock so a coastal home has an economy option; **inland homes never see it**. Gillnets-style tech is a single research at the Dock.
- **Built (queue item 34).** The boat is `SHIPS.fish` in `ios/WebGame/ships.js`: **75 wood, 20 s, Feudal Age, hp 90, 2.7 tiles/s, no deck slots, no weapon**, drawn with the cog's baked set at its own 3.4-tile hull and bare poles, with a hoop net and two creels over the side. It has one order, `{type:'fish', res:<shoal tile>, phase:'go'|'work'|'ret'}`, and the same water-only A* as the cog (it is an ordinary ship unit and never leaves water).
- **The numbers live in two places.** `ships.js` `FISH = {carry: 20, rate: 1.21, seek: 26}`: the rate is `GATHER_RATE` (1.1 food/s) x 1.1, read at run time as "a forager plus 10%", and 20 food is a trip. `window.js` `FISH = {tile: 250}`: a shoal tile holds 250 food and a shoal is 4 to 6 tiles (1 000 to 1 500 food), so one boat works a shoal for about 15 minutes of fishing, plus the trips.
- **The shoal** is generated per chunk in `window.js` `chunkRes` from its own seeded stream (so every existing land resource sits exactly where it did): one or two clusters in any chunk that holds both sea and shore, each tile open water (>= 5 of 8 neighbours wet), at least 1 tile off the land and with land within 2 tiles, never on a river tile or under a city. It is drawn on the water in `drawRes` (dark water, spreading ripples, a school that thins as the shoal is worked out), on the minimap in pale blue, and it **depletes**: each tile runs out at 250 food and `deplete()` clears it like a felled tree, the boat moving on to the next tile. A shoal claims no `resMap`/`grid` slot (like game animals), so it never blocks a Harbor pad or a path, and villagers cannot gather it (`setGather` refuses with "A fishing boat works a shoal").
- **The Harbour** offers the boat beside the cog when there is a shoal it could reach (200 tiles; a skirmish map has no shoals, so no boat that could never fish), and the boat's card carries a **Fish** button (nearest shoal, "No shoal in these waters" when there is none) beside the tap on a shoal itself. The catch is landed at the nearest finished Harbour: 20 food into the store with a floating `+N` over the Harbour, then out again for the next trip. The food pill in the existing resource bar is the progress, and the selected boat shows `catch/20` on its hull and in its stats line. The order survives save and reload (the shoal is a resource reference the save code already round-trips); a window shift rebinds the boat to the nearest shoal still awake (`window.js` `rebindOrder`). Test: `tests/test_fishing.py`.

### 3.12 AI and naval defence of towns
- **AI:** keep it dumb and deterministic. A coastal AI realm that is at war with you with a port builds one transport-sized ship per raid (not a fleet) and sends the existing raid through the sea (the Viking path generalised: `raid.js` asks `PE_SEA.route` for any raider source with a port). On the defensive side it garrisons its Dock/Harbor tower. No AI ship-vs-ship tactics in v1.
- **Naval defence of towns:** Docks with soldiers (arrows), **Harbor Tower** (Guard Tower variant on a shore tile, range 6 tiles, hull arrows x0.35 so mostly a deterrent against longboats), and a **harbor chain** (a gate across a harbour mouth: ships cannot pass until the chain is cut by a grapple or siege; cheap to add after the Dock). Castles already outrange ships by 8 tiles and shoot them.
- **Coastal towns and plunder/subjugate/raze from the sea** (the warring city-states world): a transport lands the army at the beach, the existing plunder / subjugate / raze verbs run on land; ships are never the siege engine except carracks and galleons with siege aboard (3.5). A city with a walled harbour demands a fleet or a landing outside the harbour mouth.

---------------------------------------------------------------------------------------------------------------------------------------

## 4. Build plan (prioritised, rough effort)

Each phase must leave the game playable. Estimates are agent-days for one focused engineer, no art unless stated; all Mac builds respect the idle-only rule.

| # | Piece | Effort | Files touched (new in **bold**) |
|---|---|---|---|
| P0 | **Sea layer:** `seaGrid` beside `grid`, a ship `findPath` copy, `isShore`, `PE_SEA` (sea BFS lifted from `viking.js build()`) | 3 d | `window.js` (grid fill lines ~276, ~291, ~367), `index.html` (findPath ~1756, shoreline helpers ~4487, ~5991), **`sea.js`**, `viking.js` (re-use) |
| P1 | **Dock + ship as a unit + board/unload:** DEFS for the ships with `gcap = PE_SHIPS.capacity`, a Dock building that touches water, spawn, draw using manifests and platforms, generalise ram `board` into a holder-agnostic board with slot costs (1 / 2 / 3 to 5), unload at a shore point, ships on the minimap | 6 d | `index.html` (DEFS ~1029, enterGarrison ~1633, board order ~1641, ungarrison ~1665, placement ~1737, render), `ship_sails.js` (read-only), **`ships.js`**, sprite manifests, `save.js` (units with garrison) |
| P2 | **Fight from the deck:** per-unit shots from garrison, deck modifiers, ship hp and the hull multiplier, sinking and swim-ashore, ship bow volley, hook `SHIP_GUN_ACC`, siege aboard (still-only), bombards/cannons on carrack | 5 d | `index.html` (attack code, damage()), `gunacc.js` (callers only), `ships.js` |
| P3 | **Grapple and board:** throw, lock, cut, plank, deck-crowding limit, high-deck bonus, capture/scuttle, tests | 4 d | `ships.js`, `index.html` (selection UI buttons: Grapple, Unload, Board), `lang_es.js` |
| P4 | **Viking interplay:** the raid's longboat becomes a real team-1 ship carrying the raiders; intercept = cancel raid with bounty; unchanged fallback | 2 d | `viking.js` (boatNow becomes an entity), `raid.js` (spawnLive, resolve), `ships.js` |
| P5 | **Voyages in the roam world:** long sails across dormant chunks (parked parties on the sea route), ships carrying an army move the window, landing next to a town | 4 d | `window.js` (parkUnit/moveUnit), `roam.js` (walkers), `overworld.js` (map orders), `sea.js` |
| P6 | **Counters and tuning:** guns vs archers vs boarders balance pass, `CIV.ships`, age gating, pop costs | 2 d | `ships.js`, `civpicker.js`/CIV table |
| P7 | **AI sea raids + harbor defences** (Dock arrows, harbor tower, chain) | 4 d | `raid.js`, `viking.js`, `index.html` (DEFS), `ships.js` |
| P8 | **Trade cogs** between Docks with a dormant tick | 3 d | `ships.js`, `roam.js`/`save.js` (pair clock), market UI |
| P9 | **Fishing boat + fish shoals** | 2 d (+ art 1 d on the Spark) | `index.html` (resources), `window.js` (fish per chunk), art |
| P10 | Remaining art: galley bake, nef, galleon, brander (optional) | Spark, outside this plan | `art/source/*`, manifests |

Minimum fun slice = **P0 + P1 + P2 + P3** (about 18 days): you can build a Dock, load an army on a cog, sail it along the coast, unload at a chosen beach, and fight longboat vs cog with archers on the deck and boarding. Ship it behind the World flag first. Ship P4 straight after (high delight, existing raid already telegraphed).

Tests to write per phase (the repo already uses unit and browser tests): P0 a path test on a synthetic window (sea vs land), P1 board/unload slot accounting with mounted and siege, P2 accuracy multipliers table, P3 a deterministic grapple capture on two hulls, P4 a regression that the Viking raid still lands with no player ship present.

---------------------------------------------------------------------------------------------------------------------------------------

## 5. Open questions for the owner (max 5, recommended default each)

1. **Capacity numbers.** `docs/SHIPS.md` says 8 / 12 / 20 / 8 / 30 slots; real-ship data with `slots = round(4 x sqrt(men))` (3.1) gives 24 / 40 / 45 / 34 / 24 / 60 / 70 (longboat, galley, nef, cog, caravel, carrack, galleon; the only change to the code table is longboat 20 -> 24). Default: **use the real-ship table, mounted = 2 slots, siege = 3 to 5**; update SHIPS.md and `ship_sails.js CAP` (longboat 24).
2. **Sinking and captured ships.** Troops aboard a sunk ship are lost unless they are within 2 tiles of land (swim ashore). Captured ships join your fleet at 25% minimum hp. Default: **yes, both as written**; add "Scuttle" so you never have to keep a ship you can't crew.
3. **Intercepting Vikings.** If your ship sinks or captures the raiding longboat before it lands, the raid is cancelled and you earn the normal bounty. Default: **yes** (it rewards owning a Dock on a Viking coast and never changes the existing raid for players without ships).
4. **Civ access.** Regional hulls (north cog, Mediterranean galley/nef, Iberians caravel/carrack, galleon late) narrow SHIPS.md's "every civ gets every ship". Default: **regional table as in 3.2** (it matches your list), Scottish birlinn later.
5. **Voyages while you are elsewhere.** Should a ship you order to a far Dock keep sailing automatically across off-screen chunks (the way scouts walk), or only move inside the window? Default: **auto-sail along the sea route** (essential for trade cogs and Channel crossings), manual steering inside the window.

Not decided, parked on purpose: fire ships (brander) after the grapple works; Scottish birlinn; wind; boarding by horse; naval AI tactics.

---------------------------------------------------------------------------------------------------------------------------------------

## Sources
- AoE2 DE naval update (official): https://www.ageofempires.com/news/a-new-naval-warfare-in-age-of-empires-ii-definitive-edition/ (fetched; counters, dock, trade, upgrades, fishing, cannon galleon armour class)
- Age of Empires II (Wikipedia, Gameplay: docks, trade cogs, fishing): https://en.wikipedia.org/wiki/Age_of_Empires_II (fetched)
- Fire ship history (Gravelines 1588, Antwerp 1585, Crusades): https://en.wikipedia.org/wiki/Fire_ship (fetched)
- Unit stat figures, from search summaries only (pages themselves not readable, Fandom HTTP 402): https://ageofempires.fandom.com/wiki/Galleon_(Age_of_Empires_II), https://ageofempires.fandom.com/wiki/Cannon_Galleon, https://ageofempires.fandom.com/wiki/Elite_Cannon_Galleon, https://aoecoach.com/en/resources/units/galleon/, https://aoecoach.com/en/resources/units/cannon-galleon/, https://aoe2db.com/units
- Transport capacity history (conflicting): https://forums.ageofempires.com/t/transport-ships-in-ragnar-scenario-capped-at-10-units/287965, https://forums.ageofempires.com/t/transports-upgraded/62792
- Other fetched or searched pages not readable: https://ageofempires.fandom.com/wiki/Transport_Ship, https://ageofempires.fandom.com/wiki/Trade_Cog (402)
- Real ship data (fetched): https://en.wikipedia.org/wiki/Gokstad_ship (23.8 x 5.1 m, 32 oars), https://en.wikipedia.org/wiki/Skuldelev_ships (Skuldelev 2: about 30 m, 65-80 men; Skuldelev 5 snekkja about 30), https://en.wikipedia.org/wiki/Cog_(ship) (15-25 x 5-8 m, 30-200 t, 240 t cog with 60 crew), https://en.wikipedia.org/wiki/Caravel (15-20 m, 50-75 t), https://en.wikipedia.org/wiki/Santa_Mar%C3%ADa_(ship) (about 19 m, 108 t burthen, crew 40), https://en.wikipedia.org/wiki/Mary_Rose (500-700 t, 185 soldiers, about 200 sailors, 20-30 gunners, over 700 on raids), https://en.wikipedia.org/wiki/Great_Michael (about 73 m, 1,000 t, 300 sailors, 120 gunners, up to 1,000 soldiers), https://en.wikipedia.org/wiki/Galleon (San Pelayo 1565, 900 t, 317 soldiers), https://en.wikipedia.org/wiki/Galley (great galley up to 46 m, 150-180 rowers), https://en.wikipedia.org/wiki/Horse_transports_in_the_Middle_Ages (8-20 horses per northern ship, tarida 15-20, usciere 25.76 x 6.1 m, 1,500 horses on 36 tarides in 1174). Not found in those pages and flagged as estimates here: Bremen cog length/beam/cargo, Nina crew count, galley marine counts (50-100 is the usual figure quoted), sprites per slot.
- In-repo: `docs/SHIPS.md`, `docs/OVERWORLD_DESIGN.md`, `docs/RAIDS.md`, `docs/OPEN_WORLD_DATA.md`, `ios/WebGame/{viking,raid,ship_sails,longboat_sail,gunacc,window,roam,scout}.js`, `ios/WebGame/index.html`, `art/source/{cog,caravel,carrack,longboat,galley}/README.md`.
