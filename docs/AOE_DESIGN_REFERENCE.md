# AoE design reference for the open-world generator (research + design, 2026-11-22)

Owner ask (2026-11-22): "look at how AOE campaigns and maps are generated, for reference of a fun experience, which varies in difficulty but still has complex enemy cities."
Docs only, no game code. Companion docs: `OVERWORLD_DESIGN.md`, `OPEN_WORLD_DATA.md`, `ENEMY_REALMS.md`, `RAIDS.md`, `DIFFICULTY.md`, `MONASTERY_RELICS.md`; `FORTIFIED_TOWNS.md` (sibling agent; not in HEAD when this was written: reconcile tier names and templates with it when it lands).

## 0. Evidence grading

Fandom (ageofempires.fandom.com), ugc.aoe2.rocks and support.ageofempires.com refused automated fetches (HTTP 402/403/404 on 2026-11-22). Only the sources in section 1 were actually read, several only as search-result summaries. **[V]** = read in a source below. **[U]** = from the author's memory of the games, **unverified**; treat numbers marked [U] as design inspiration, not fact. We do not need AoE's exact numbers: we need the patterns.

## 1. Sources (all read 2026-11-22)

| # | URL | What it gave |
|---|---|---|
| S1 | https://docs.racket-lang.org/aoe2-rms/blocks.html | RMS section/block types: create-player-lands, create-land, create-elevation (max-height 1..16), create-terrain (clumping-factor, land-percent, number-of-tiles), create-connect-* (all players, teams, all lands, DE zone connects), create-object, DE create-object-group (weighted pool) |
| S2 | https://docs.racket-lang.org/aoe2-rms/attributes.html (first 100k of 320k chars) | land-percent 0..100 (split equally among players for player lands; exclusive with number-of-tiles), base-size (team spacing double), terrain-type, resource-delta/guard-state; min/max-distance-to-players, set-gaia-object-only etc. named but not defined in the part read |
| S3 | search summary of the aoe2-rms docs index | OBJECTS-GENERATION places objects in order, normally one object per tile |
| S4 | https://forums.ageofempires.com/t/usage-of-find-closest-and-set-loose-grouping-in-map-scripts/221258 (search snippet only) | DE `find_closest` on create_object: min distance, no max, placed as close to the min as possible |
| S5 | https://forums.ageofempires.com/t/aoe-2-ai-difficulty/133062 (fetched) | Forum anecdotes: villager cap ~40 (Moderate) vs ~80 (Hard); AI attacks hit around Feudal/Castle; AI attacks only when you are inside its aggro range; map size changes arrival time; DE added a level to space difficulty; Moderate to Hard gap is big |
| S6 | https://forums.ageofempires.com/t/what-is-the-elo-of-aoe-ii-de-ai/84864 (search summary) | Community Elo guesses (Easiest 1100 ... Extreme 1725), doubted by the poster: weak evidence |
| S7 | https://airef.github.io/strategic-numbers/sn-index.html and https://airef.github.io/resources/articles/sn-defaults-to-change.html (search summaries) | AI = rules (.per) plus ~300 effective strategic numbers (SN); `sn-number-attack-groups`, `sn-percent-attack-soldiers`, `sn-gate-type-for-wall` (stone vs palisade gates); the AI cannot be commanded directly, SNs shape how it assigns units |
| S8 | https://forums.ageofempires.com/t/creating-simple-ai-scripts-for-your-custom-campaigns/210881 (search summary) | `sn-number-attack-groups = 0` makes an immobile defender AI for scenarios |
| S9 | https://forums.ageofempires.com/t/how-does-the-a-i-cheat-in-aoe4/179666 , https://forums.ageofempires.com/t/thanks-for-the-hardest-ai-s/223207 (search summaries) | AoE4: 7 skirmish levels; Hardest changed in 2023 to a fixed resource multiplier (forum claim); lower tiers non-cheating. No official numbers |
| S10 | https://strategywiki.org/wiki/Age_of_Empires_II:_The_Age_of_Kings/Walkthrough and tvtropes recaps (search summaries) | William Wallace = 7-scenario tutorial campaign (Marching and Fighting, Feeding the Army, Training the Troops, Research and Technology, Battle of Stirling, Forge an Alliance, Battle of Falkirk), weakest opponent by design; Joan of Arc = 6 scenarios, #5 (Paris) starts outnumbered; DE medals bronze/silver/gold = Standard/Moderate/Hard |
| S11 | AoE wiki Orinoco / Great Lakes pages (search summaries) | AoE3 treasures guarded by native animals or natives, fixed per map (e.g. 3-4 jaguars on a food treasure; 3 blowgunners + 3 jaguars on a 250-coin treasure). No scaling rule found |

## 2. Random maps (RMS)

**Structure [V S1].** Sections in a fixed order: PLAYER_SETUP, LAND_GENERATION, ELEVATION_GENERATION, TERRAIN_GENERATION, CONNECTION_GENERATION, OBJECTS_GENERATION (CLIFF too [U]). Land first (the skeleton), elevation and terrain as decoration, connections so lands are reachable, objects last.

**Land [V S1,S2].** `create_player_lands`: one land per player, `base_size` radius, `land_percent` shared equally; `create_land`: neutral lands (islands, a central plateau), with `zone` / `other_zone_avoidance_distance` keeping lands apart [U on semantics]. Forced connectivity: `create_connect_all_players_land` (every start can reach every other, through neutral land if cheap), `create_connect_teams_lands`, DE `create_connect_to_nonplayer_land`.

**Objects [V names, U semantics].** Example shape: `create_object GOLD { number_of_objects 4; number_of_groups 2; min_distance_to_players 8; max_distance_to_players 14; group_placement_radius 3; set_place_for_every_player; min_distance_to_map_edge 5; temp_min_distance_group_placement 20 }`. DE `find_closest` [V S4]; DE `create_object_group` [V S1] = weighted pool.

**Fairness [U].** Each player gets the same guaranteed starting bundle placed with min/max distance to the town centre (gold, stone, berries, forest, boars, deer, sheep), identical per player; the rest is random but equal in expectation: a `set_place_for_every_player` mine each, plus neutral gold in the middle (the contest). Variation is in layout, never in the starting economy.

**Map archetypes [U], and the take for us:**
| Map | Pattern | Take for us |
|---|---|---|
| Arabia | open land, scattered forests, resources in rings around the start | the default open-world feel |
| Black Forest | dense forests make corridors and chokepoints | roads and passes as structure |
| Arena | each player ringed by walls with a few gaps, neutral centre | "walled city" as the unit of play |
| Fortress | base on an elevated wall-ringed plateau, neutral central castle | hilltop castle + causeway as objective |
| Islands / Team Islands / Mediterranean | water separates, naval transport | port towns, harbor chain |
| Nomad | no town centre, find resources | exploration start |
| Regicide / King of the Hill / Capture the Relic | kill one king / hold a monument N minutes / return relics | named commander, hold point, relic loot |

**Generalizable rule:** quality comes from ORDERED PASSES with per-object spacing constraints (min/max distance to player, to each other, to the edge), group placement and guaranteed connectivity, not from noise. Our generator takes that shape (section 6).

**AoE3 / AoE4 [U].** AoE3 places treasures with native guardians [V S11 for the examples]; AoE4 adds landmarks and sacred sites/relics as neutral objectives. Both scale objective count by player count and map size.

## 3. Campaign scenario design

Observed [V S10]: first campaign is a tutorial (Wallace: move/fight, eco, training, tech, battle, alliance, finale) against the weakest opponent; later campaigns harder (Joan #5 starts outnumbered); DE medals tie difficulty to reward.

Patterns [U], with the take:
1. **Build up then conquer** a scripted AI base. Take: realm town sieges.
2. **Survive/defend until a timer**, waves from set directions. Take: raids (keep them telegraphed).
3. **Escort / find-and-return a hero or relic.** Take: relic trips between monasteries.
4. **Destroy one target** (castle, commander). Take: named-commander fortress.
5. **Capture neutral places** (monasteries, mercenary camps, trade posts). Take: healing stations and merc camps already are this.
6. **Set pieces**: timed reinforcement ("cavalry at 12:00"), triggers when you enter an area, objective-panel hints. The editor trigger system = condition (timer, unit in area, object owned, tech) + effect (spawn, change owner, message, change objective).
7. **Pacing**: calm start, first-contact skirmish, midgame siege, finale boss with one clear last objective. Difficulty comes mostly from objective and start condition (outnumbered, no TC, limited units), not AI cheating.
8. **Enemy base layout in scenarios** (hand-placed): wall ring with one or two gates facing the player's approach, towers at gates and corners, castle(s) inside, barracks/stable/siege workshop inside, farms and mills outside on the safe back side, monastery inside, units garrisoned in towers and castle, the army at a rally point behind the gate. Terrain (river, cliff) decides where the ring opens. The AI is set defend-only [V S8], so the base is a puzzle, not a threat.

## 4. The AI

- AoE2 AI = rules + strategic numbers [V S7]: scripted build order (villager target, houses, barracks, age up), walls and gate type by SN [V S7], attack groups sent when army-size conditions are met [V S7,S8], defence pulls soldiers/villagers to the threatened building [U].
- Difficulty ladder [V S5,S6, weak]: Easiest, Standard, Moderate, Hard, Hardest, Extreme. What changes: villager cap [V S5], timing and size of the first push [V S5], economy handicap at the top [U], awareness/aggro [V S5].
- AoE4 [V S9, forum-grade]: seven levels; top ones get fixed resource multipliers.
- Lesson: three independent dials: (a) economy/army size, (b) TIMING of aggression and age, (c) AWARENESS (does it hunt you). `DIFFICULTY.md` already has (a) and (b); (c) is the cheap fun gain (alert states, 6.4).
- **Complex cities come from a base template plus placement rules**, not clever AI [U]: TC first, military buildings within a radius, wall ring at distance R with gates toward the nearest enemy, towers at gates, castle on high ground, economy behind. Defenders: villagers garrison or flee, soldiers rally to the attacked point, towers/TC fire with garrison arrows.

## 5. Patterns that make content fun [U unless marked]

1. **Camps vs cities**: neutral guarded treasure (AoE3 guardians [V S11]) = camp tier; walled base = city tier; different rewards and different fights (kill guards vs crack walls).
2. **Difficulty by distance and by time**; never both steep at once. (We already do distance tiers and age scaling.)
3. **Variety = template x terrain x garrison mix x objective**, not more unit types.
4. **Rewards visible before the fight** (banner, glint): relics, gold, free units from a captured barracks, captured cities as tribute.
5. **Mini-bosses**: a named commander (Regicide logic), or a wonder-like hold timer.
6. **Neutral capturable structures** anchor a region.
7. **Rubber banding**: AoE does it statically via lobby handicap; our hidden adaptive multiplier (0.7..1.35) is already stronger. Keep it hidden and slow.
8. **Pacing curve**: calm explore, camp skirmish, first walled town, boss, repeat with a twist (water, pass, relic).
9. **Chokepoints** (Black Forest) and **high ground** (Fortress) give a city identity without extra content.
10. **Telegraph everything** (messages, hints; our raid horn and toast are right).

## 6. Mapping to our open world

Current state (from HEAD docs): realms put a garrison in every town 18 km+ from home, tier 1..4 by distance (`realmTierKm` 150), men capped (tier 1 max 6, overall 40); camps by tier; Easy/Medium/Hard + adaptive; raids; healing monasteries; walls/gates/towers are scenery "never targeted". The owner's complaint: foes weak, no fortified cities to crack. Fix: make the CITY a structured, attackable objective, and let TIER select the template.

### 6.1 Tiers (align names with FORTIFIED_TOWNS.md when it lands)

| Tier | AoE analogue | Template family | Defenders (Medium, age = yours) | Reward | Win condition |
|---|---|---|---|---|---|
| T0 Camp | AoE3 treasure guard | 6-10 post palisade or tents | 4-12 bandits, no towers | small purse + loot | kill garrison |
| T1 Hamlet | Gaia village | open or stakes, 1 watch tower | 6-10, one archer tower | 100-200 gold + food | kill garrison, hold 3.5 tiles |
| T2 Walled town | AoE2 base with palisade | palisade or low stone ring, 2 gates, 4 corner towers, inner square | 14-24 + garrisoned towers | town loot + tribute | breach, kill garrison |
| T3 Fortress | Fortress map / scenario castle | stone ring + inner keep, gatehouse, causeway, optional moat | 24-36 + castle arrows + mangonel/trebuchet pair | big purse + mercenary list or relic | take the keep or kill commander |
| T4 Capital castle | scenario final base | double ring, 2-3 towers per face, castle, monastery, barracks/stable yard, siege defenders | up to 40 (cap) + named commander | capital plunder, realm Subdued | commander + keep |
| T5 Set piece | wonder / Regicide boss | hand-authored layout (Black Prince fortress, Mont-Saint-Michel causeway, Marienburg) | boss + elite guard, scripted sortie | unique unit/relic + big tribute | scripted |

Phone budget: <= 40 live defenders (existing `realmMaxMen`); **structures count toward the budget** (tower = 2, gate = 1, wall segment = 0.25 as a static collision strip).

### 6.2 Spawn budget (RMS-style passes, run in this order)

Cells are 4 km. Spacing = min distance to any other tier-3+ site so big sites never stack.

| Pass | Tier | min km from home | max km | per 1000 land cells | min spacing, same pass | notes |
|---|---|---|---|---|---|---|
| P1 guaranteed start ring (fairness) | T0 | 25 | 50 | 2 groups, always | 20 km | the tutorial camp, tier 1, max 6 men (keep) |
| P2 hamlets | T1 | 18 | 400 | per baked settlement | n/a | already via `realmMinKm` |
| P3 walled towns | T2 | 40 | 400 | 1.2 | 35 km | baked "town" rank plus chokepoints |
| P4 fortresses | T3 | 120 | 600 | 0.5 | 70 km | baked "city" rank or high-slope cells |
| P5 capitals | T4 | 200 | any | 1 per realm | n/a | realm capital (most populous) |
| P6 set pieces | T5 | 250 | any | 1 per ~8 realms | 250 km | authored candidates, seed picks |
| P7 treasure guards | T0 variant | 60 | any | 3 | 25 km | bigger purse than a camp |
| P8 neutral stations | monastery / merc | existing | | existing | | unchanged |

Difficulty: Easy shifts a tier down above P3 (a T3 site uses the T2 template at 0.6 strength); Medium as the table; Hard adds +1 garrison tier on 30% of T2 sites and "ahead" age. Never change the SITE LIST by difficulty, only what stands on it (matches DIFFICULTY.md: a switch never resets the map).

### 6.3 Layout templates (rules the generator instantiates)

Frame: `center`, wall radius `R` tiles, `facing` (toward the nearest road/home; main gate faces it), `seed`. Max city footprint R = 14 (28x28 tiles) in the 56x56 instance.

**T2-A Ring wall, 2 gates, corner towers.** Square ring, half-side R 9..11; gates at mid-face toward `facing` and opposite; 4 corner towers; inside a central square (well/market), 6-10 houses on a grid, barracks and stable on the side away from the gate; farms outside on the back. Defenders: 4 on corner towers, the rest at the rally point just inside the main gate.

**T2-B Outer palisade + inner keep (bailey).** Palisade ring R 11 with one gate; a 3x3 keep at the centre inside its own small ring R 4 with a gate on a DIFFERENT face (forces a path through the bailey); archers on the inner ring. The outer is cheap to break, the keep is the fight.

**T3-A Hilltop castle with causeway.** Site with elevation above its surroundings (DEM slope tag): castle on the high point, one 3-wide causeway road, wall following the contour where slope < threshold and bare cliff where it is steeper (cliff replaces wall, cheap), gatehouse at the causeway head, 2 flanking towers, a trebuchet/mangonel behind the wall covering the causeway.

**T3-B River/port town, harbor and chain.** River or coast cell: wall on land sides only; harbor mouth closed by a "chain" between two towers (ships cannot pass until a tower falls); docks inside; a ship or two as defenders. Needs docs/SHIPS.md rules.

**T3-C Monastery-fortress.** Rectangular cloister wall with one gate, chapel keep, 2 corner towers, monks inside who heal the garrison (siege fast or it recovers). Reward: relic. Uses the real abbey sites (Canterbury, Santiago, Cologne, Mont-Saint-Michel, Fulda, Durham, Tours, Aachen, York). Once taken it becomes a healing station.

**T3-D Mountain-pass fort.** At a high-slope chokepoint between two baked regions: a 12-tile curtain wall across the pass, central gate, end towers, keep behind. It holds the ROAD, taxing travel between regions until taken. Highest drama per unit.

**T4 Capital double ring.** Outer palisade R 13 with 2 gates; inner stone ring R 7 with 1 gate on a rotated face (never aligned with the outer); castle at centre; monastery in a corner; barracks/stable yard behind the inner wall; 8-12 towers; a mangonel and a trebuchet on the inner ring. Named commander in the castle at Hard and in capitals in the last third of the world.

**T5 Set pieces.** Black Prince fortress (a T3-A with commander and a sortie trigger), Mont-Saint-Michel (tidal causeway), Marienburg (T4 with a Teutonic garrison). Same JSON shape as the templates so one loader handles all.

Garrison split (all tiers): `men = round(roster(tier, age) x rank_mul x level.garMul x adaptive)` as today, divided into (1) tower/wall archers 25%, (2) gate guard infantry 35% within 3 tiles of the gate, (3) mobile reserve (cavalry + melee) 40% at the rally point. T3+: siege defender pair. T4+: commander. Easy drops siege and commander.

### 6.4 Defender behaviour (cheap AoE AI)

1. **Garrison**: archers in towers and on the curtain; a garrisoned tower fires extra arrows [U].
2. **Sortie**: the reserve holds until a player unit enters `sortieR` of the gate or a wall is breached, attacks, and returns when nothing is within the leash (`realmLeash` 9).
3. **Alarm bells (rally)**: when a garrison man is hit, the site rings (one toast "bells toll"); every site of the SAME realm within `alarmKm` (30 km) sends its reserve toward the alarm once. Cap: one relief wave per site per 10 game minutes, size <= 40% of that site's reserve. Spawns only if the player's chunk is awake; no far-site simulation.
4. **Reinforcement**: T3+ sites spawn one wave at 50% garrison lost (from the nearest friendly town that still has men), never again.
5. **Villagers** flee into the keep (T2+); no other villager AI.
6. **Alert state** (the awareness dial, cf. [V S5] aggro range): idle -> alert (player within sight radius: gate guard forms up) -> combat. A visible state makes cities readable.

### 6.5 Treasure guards (AoE3 pattern) as the camp tier

A T0 variant: a cache the player SEES (glint on the minimap) ringed by guards whose type and count set the difficulty of the reward: wolves/boars for a small purse, bandits for medium, a mercenary captain + crossbowmen for large. Placed by P7. Reward scales with guard strength and distance. Skipping it is free.

### 6.6 Difficulty knobs (added to the DIFFICULTY.md table)

| Knob | Easy | Medium | Hard |
|---|---|---|---|
| `towerGarrison` (archers per tower) | 1 | 2 | 3 |
| `sortie` | small | on | on, plus flank via side gate |
| `alarm` relief waves | off | one per site | two per site |
| `siegeDefenders` | none | T4, T5 | T3+ |
| `commander` | none | T4, T5 | T3+ |
| `wallHpMul` | x0.8 | x1 | x1.25 |
| `siteTierShift` | -1 above P3 | 0 | 0 (+1 on 30% of T2) |

Hidden rating: keep the adaptive multiplier ([0.7, 1.35]); add one signal, **siege success** (site taken without losing the army = +1, abandoned siege = -1). The multiplier changes garrison size and reserve, never wall HP (the puzzle must not shift mid-siege).

### 6.7 Reward economy

Reward is visible before commitment and sized to risk: camp 100-250 gold; hamlet 100-200 + food; T2 420+ and a tribute trickle (existing table); T3 1000-1500 plus a choice of free units (a captured barracks = 4-6 men) or a relic; T4 1750+ and the realm Subdued; T5 a unique reward (named unit, or a relic that pays a trickle at your home monastery). Keep the Plunder / Subjugate / Raze card. Total income stays under the existing ECON caps so conquest cannot snowball.

### 6.8 Variation seeds

`siteSeed = hash(worldSeed, siteId)` picks the template inside the tier (weights by terrain: coast = T3-B, high slope = T3-A or T3-D, abbey node = T3-C), rotates `facing`, jitters R by +-1, toggles optional parts (moat, one extra tower, a second siege defender), shuffles the building list, and picks the realm civ's building set and unit mix. Deterministic like raids (`hash(world seed, what, index)`).

### 6.9 Pacing by play time

| Game minute | What the player meets |
|---|---|
| 0-6 | peaceful; one T0 start camp at 25-50 km |
| 6-20 | first T1/T2 towns; first raid (existing); first treasure guard |
| 20-45 | first T3 fortress or pass fort; relic/monastery use; alarm bells appear |
| 45-90 | a T4 capital of a nearby realm; first named commander |
| 90+ | T5 set pieces; Hard's ahead-of-age garrisons |

Distance is the main dial; time only unlocks (Castle age and sighted camps, as the existing grace model).

### 6.10 Composition with existing systems

- Raids: a realm site you hit sends raids (existing); a surviving T3+ site adds a siege engine to realm raids at Hard (existing `siege` knob).
- Realms and tribute: capital falls -> realm Subdued; T3/T4 tribute = existing table x tier.
- Healing stations: monasteries stay neutral; T3-C is the hostile variant and becomes a station once taken.
- Mercenary camps: a captured T3 barracks may offer a unique merc list.
- Regrowth: untouched towns regrow (existing); a fortress regrows its garrison once, never its walls.

## 7. Minimum viable slice (build first)

1. **Template loader + 2 templates**: T2-A ring wall (2 gates, 4 corner towers) and T3-A hilltop castle with causeway, from `siteSeed`. Biggest "there is something to crack" gain.
2. **Defender split** (tower archers, gate guard, reserve) with the sortie rule; garrisoned towers fire.
3. **Tier table P3-P5** for walled towns, fortresses and capitals at baked ranks only (no new placement search).
4. **Alarm bells** relief wave (one per site per 10 min, 40% of reserve).
5. **Reward preview and tier pips** in Targets (pips exist).
6. **Phone budget cap and sleeping far sites.**
Validate with test_difficulty.py-style runs: a full army vs T2-A and T3-A at each level.

## 8. Later list

T2-B bailey, T3-B port with chain, T3-C monastery-fortress, T3-D pass fort (needs a slope tag in the bake), T4 double ring, T5 set pieces and named commanders, treasure guards (P7), siege-defender logic, reinforcement waves, siege-success adaptive signal, hostile-monastery relics, per-realm building themes, timed set-piece triggers.

## 9. Risks

- **Phone performance.** A T4 capital = up to 40 defenders + 12 towers + ~140 wall tiles + ~20 buildings + 2 siege engines. Budget [U rule of thumb] <= 60 live agents near the player; towers and gates count; sleep (no pathing) any site whose chunk is not awake (as camps do); merge wall tiles into one static collision strip, never one entity per tile.
- **Pathfinding around walls.** Closed rings make long detours and stuck units. Cache gate waypoints per site (known from the template); `attack-move` toward a target inside a ring routes to the nearest gate; siege and melee may attack wall pieces so a blocked path is never a hard fail; every template guarantees an open gate or breachable segment (like RMS connectivity).
- **Fog.** Reveal wall and tower silhouettes at discover radius, hide interiors until seen.
- **Difficulty cliff.** T3 with a trebuchet can wipe an unprepared army: ramp by tier x distance x `garMul` x adaptive; show tier pips and a "strong siege defence" note on the card; never spawn T3+ within 120 km of home.
- **Save and determinism.** Sites derive from (worldSeed, siteId); only damage state is saved. Version template ids (`T2A.v1`) so an update cannot reshape old worlds.
- **Snowball.** Keep the tribute trickle and caps.
- **Scope.** Templates as data (JSON), no new art for the MVP (reuse wall, gate, tower, castle sprites); functionality before polish.

## 10. Coordination with FORTIFIED_TOWNS.md

When it lands: map its tier names to T0-T5, keep its template ids, and prefer its numbers where they conflict with 6.1-6.2 (it owns the code; this doc supplies the pattern and the knobs).
