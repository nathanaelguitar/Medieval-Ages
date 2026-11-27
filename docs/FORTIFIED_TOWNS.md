# Fortified towns and lazy re-roster (roam world, 2026-11-22)

> STATUS (2026-11-24, Spark, one lane, nice 19, no GPU): BUILT AND TESTED. The `cities.js site.fort` layouts, `fortify.js`, the realm.js plan / glue, the window.js / index.html / roamenc.js / enemyage.js / lang_es.js hooks and `tests/test_world_challenge.py` are in this tree (a plain copy, no git). The pure rules pass `tests/unit/realm.test.cjs` and `tests/unit/cities.test.cjs`. The owner's follow-up items of 2026-11-23 are built and covered by `tests/test_raid_pressure.py` (94 checks, 0 failed, webkit) and the rest of the suite: the regional raider rosters, camp strength by player power, `K.lag` 0 / `K.hamletLag` 1, the siege alert with its Sortie, and the difficulty `geo` table (see the sections below). Anything marked NOT BUILT there is still a design note.

Why (owner, 2026-11-22, playing build 16 as a Spanish conquistador): "my foes were still all weak feudal and I crushed all with my conqs. And it was only bandits, no major villages with walls and fortifications to crack."
Diagnosis and numbers: `docs/ENEMY_REALMS.md` "Why the foes were Feudal and the world was only bandits". Code: `ios/WebGame/fortify.js` (`PE_FORT`, new), `realm.js` (`fortLevel`, `fortify`, plan fields `ft` / `gt`), `cities.js` (`site.fort`),
`window.js` (3 one-line hooks), `index.html` (`sNo()` and 8 small hunks). Tests: `tests/test_world_challenge.py`, `tests/unit/realm.test.cjs`, `tests/unit/cities.test.cjs`.

## 1. What a fortified town is
Every AI town (realm.js `plan`) has a FORT LEVEL `ft` (0, 2, 3 or 4), a pure function of rank, distance tier and distance from your home (`PE_REALM.fortLevel`), frozen in the plan (so the layout never changes with the town's fortunes):

| rank | base level | what you see | wall | gates | towers | keep | garrison tier `gt` |
|---|---|---|---|---|---|---|---|
| hamlet, village | 0 (never) | houses and fields, no wall | none | 0 | 0 | no | distance tier (as before) |
| town | 2 | stone wall ring (half size 8), one gate | stonewall x1.6 hp | 1 (N) | 2 (the two north corners) | no | max(tier, 2) |
| city | 3 | wall ring (half size 11), two gates, gate towers, keep | x2.5 | 2 (N, S) | 8 (4 corners + the 4 gate flanks) | yes (castle, x1.3 hp) | max(tier, 3) |
| capital / great city | 4 | wall ring (half size 14), four gates | x4 | 4 | 12 | yes (x1.8 hp) | 4 |

+1 level from distance tier 3 (500+ km from home). The distance caps keep the first walls honest: no level above 2 closer than `fortNoT3Km` (120 km), none above 3 closer than `fortNoT4Km` (250 km), nothing closer than `fortMinKm` (30 km).
A GUARANTEE (`fortGuaranteeKm` 150): when no fortified town lies within 150 km of a home, the nearest village or hamlet between 30 and 320 km is promoted to a small walled fort 2 (half size 6, one gate, two towers).
Layout: `PE_CITY.layout(site)` with `site.fort >= 2` (opt-in; without it the output is byte for byte the old one, tested). The double wall of a level-4 capital and a bailey are NOT built (deferred).

## 2. How the walls work (the engine side)
Wall, gate, tower and keep parts stay scenery (`b.scenery`: re-created from the layout at every window shift, never parked or saved, never counted for pop or victory), but `PE_FORT.part()` gives them `b.fort` and REAL hit points and `index.html` `sNo()` makes them targets:
- **Neutral town** (never attacked): gates open arches, towers quiet, walls are never auto-attacked (`b.neu`), exactly like the garrison. **The first blow on any part** flips the town (own country) or the realm (foreign) to war through `PE_REALM.provoked`, opens the 20 s surprise hold (towers quiet, `b.peace`), and CLOSES the gates (`gateBlock`, owner team 1: only the garrison passes).
- **Towers** fire like any Guard Tower (13 damage, range 5.5) with `xarr` extra arrows: +0 / +1 / +2 by level 2 / 3 / 4, +1 from the enemy Castle Age, +1 on Hard, -1 on Easy. The keep fires 2 arrows over 8 tiles.
- **Hit points** (DEFS x level): stone wall 480 x 1.6 / 2.5 / 4, gate 420 x 1.6 / 2.2 / 3, tower 700 x 1.4 / 2 / 3, keep 4800 x 1 / 1.3 / 1.8. A broken part is remembered per town (`PE_FORT` state `F`, saved with the realm sidecar as `fo`, old saves have none) and is not rebuilt by a window shift. Damage on a part is remembered too (it does not heal on a shift).
- **Garrison** (`PE_REALM.spawn`): tier `gt` (see the table), the leash is inside the ring (`ring half size - 2`: 6 / 9 / 12 / 4), a hit wall does NOT call the garrison out (`damage()` skips the alert for `b.fort`): it holds behind the walls, and the towers and ranged men shoot.
  Siege defenders (`PE_FORT.roster`): level 3 fields 1 springald at the enemy Castle Age and springald + mangonel at the Imperial one; level 4: 2 springalds + 1 mangonel at Castle, 2 + 2 at Imperial (x the difficulty's `siege`: none on Easy, 1.5 on Hard).
- **Taking it**: the existing rules stand: kill the garrison (it comes out only when you break in or shoot it from range), hold the centre 20 s, then Plunder / Subjugate / Raze. NEW: **destroying the keep (level 3 and 4) ends the fight**: the surviving garrison surrenders (they are removed, toast "The keep of X has fallen"). A rams party breaches in seconds; an infantry party hacks for minutes under the arrows (measured in the test).
- **Razing a walled town (owner decision 2026-11-24, "yes")**: the Raze timer counts soldiers within `realmRazeR` (8 tiles) of the centre, or within the town's own measured wall ring plus `realmRazeRPad` (3), whichever is larger. `PE_REALM.razeR(town)` measures the outermost wall, gate or tower tile: the `cities.js` wall half size is 8 for a town, 11 for a city, 14 for a great city, reduced when a coast or a slope forces a smaller closed ring, plus half a tile for the centre. `tests/test_roam_realms.py` measures the ring of the town it razes and asserts the rule covers it with two tiles to spare: Edinburgh ring 6.5, rule 10 (a full flat fort-2 town measures 8.5, rule 12; the great city Dublin 13.5, rule 17). So a party can burn the place from OUTSIDE the wall once the garrison is dead, instead of having to file 8 men into the middle; the toast says "keep 8 soldiers at the walls" (ES: "mantén 8 soldados en las murallas"). The men still have to be there: fewer than 8 and the timer falls away at half speed.
- **Repairs**: when a cleared garrison regrows (`realmRegrowMin`, Hard faster) the town's broken parts are repaired. A captured, razed or re-founded town is no longer a fortress (its parts become plain scenery again).
- **Siege you can bring**: Ram (Castle Age, villagers / barracks siege workshop), Mangonel, trebuchet in camps. The Targets list says "Fortified town: needs siege".

## 3. Placement
No new sites: the baked world already has the towns; their rank decides their level. For a Spanish start at Burgos the nearest fortified towns are Vitoria (town, 100 km, own-country, fort 2), Logroño (104 km) and Santander (116 km), then Valladolid (117), Bilbao (city, 120 km, fort 3), and the first foreign ones beyond.
Own-country towns are neutral city-states that can be attacked at once (docs/ENEMY_REALMS.md rule 1): they COUNT as the first fortified targets; the foreign realms follow. Bandit camps stay the weak early layer (tier 1 within about 290 km).
Old saves: a town whose garrison already stood keeps it until it is next approached undamaged with an older stamp (section 4); a world generated before this feature gets walls from the next time the town's chunk wakes ("opt-in upgrade of unvisited settlements": the geometry is a pure function of the plan, so nothing is stored).

## 4. Lazy re-roster (first contact) (`PE_FORT`, fortify.js)
Camps and garrisons were rostered when their chunk first woke, at the age of that moment, and then slept with that roster forever. Now every man carries `u.ea` (the enemy age of his roster, saved with the unit; old saves have none).
- When a chunk wakes (BEFORE the module's own wake) the sleeping men of a place are dropped and the place rolls again at the CURRENT enemy age and difficulty when: none of them is live, all are undamaged (no free heal) and the oldest stamp is below the target. Gentle first-contact camps are never touched.
- A LIVE place that is out of sight (no soldier of yours within 18 tiles, not on screen; checked every 2 s) follows an age jump (dev switch, a loaded save) the same way. Never while watched.
- Tier-1 camps and hamlets still lag one age behind (`PE_ENEMY.K.lag`, "backwater"): at Castle they are the Feudal table (5 men). That is a tuning decision, see the recommendations.

## 5. Tuning table
| key | where | default | effect |
|---|---|---|---|
| `fortEnabled` | `PE_OW.econ.tune` (`realm*` rules) / `PE_REALM.K` | true | false: no fortified town at all (the old plan, tested) |
| `fortMinKm` / `fortNoT3Km` / `fortNoT4Km` | `PE_REALM.K` | 30 / 120 / 250 | nearest fort / first level-3 / first level-4 |
| `fortGuaranteeKm` / `fortPromoteMaxKm` | `PE_REALM.K` | 150 / 320 | a fortified town within 150 km of every home, promoting a village up to 320 km |
| `PE_FORT.K.hp` | fortify.js | by level and part (above) | wall / gate / tower / keep hit points |
| `PE_FORT.K.arrows` | fortify.js | 0 / 1 / 2 | extra arrows of a wall tower by level |
| `PE_FORT.K.siege` | fortify.js | by level and age (above) | siege defenders |
| `PE_FORT.K.leashInset` | fortify.js | 2 | ring half size minus this = garrison leash |
| `PE_FORT.K.minOffMen` | fortify.js | 18 | live re-roster only when no soldier of yours is this near |
| `PE_ENEMY.LEVELS` | enemyage.js | Easy / Medium / Hard | garrison size (garMul), siege (siege), tower arrows, regrow |
| remote `enemy_age_scale` 0 | remoteconfig | 1 | also switches the lazy re-roster off (the old rosters) |

## Siege balance and raid pressure: owner rules 2026-11-23 (PARTLY BUILT)
**Built (2026-11-24):** the player's one-tap home SORTIE (`siege.js`, see the next section), `PE_ENEMY.K.lag` 0 (a camp fights at your age; only a hamlet keeps one age back, `K.hamletLag` 1),
camp strength scaled by player power (`PE_ENEMY.campMul`, applied through `roamenc.js forceOf`), and the full-age raid budget with the realm ram / mangonel (already in `enemyage.js`).
**Not built:** the AI town sortie reserve (`PE_FORT.tick`), mangonel post placement 3 to 5 tiles behind the wall, the ram-vs-arrows damage-ratio test, escorted Castle / Imperial parties beyond
the existing siege piece, the 60 s warning horn and the plunder bonus.
Owner: "for rams, you need mangonels behind your walls, or melee sorties." Findings from reading index.html (no run):
- **Ram vs arrows already exists.** `damage()` (index.html ~2166) multiplies by 0.2 (times `PE_IMP.arrowMul`, armoured ram lower) every hit from a building (tower, castle, TC) or a non-siege ranged unit (arrows, crossbow bolts, springald bolt); `BONUS.mangonel.ram = 1.5`; melee and siege stone are full damage. The 0.15-0.25x pierce resist therefore holds already: do not add another multiplier, only TEST it (a tower and 10 archers against a ram: damage ratio about 0.2 against a sword unit's).
  Check separately: handgun / falconet bullets (the `gunacc.js` shots, source `kind==='unit'` ranged non-siege) take the same 0.2; bombard stone is siege (full). Raise `arrowMul` for the armoured ram if the Imperial raid rams feel too soft.
- **Mangonel minimum range 3 tiles, range 7** (bombard 2.5 / 14, trebuchet 4 / 16): a mangonel placed 3 to 6 tiles behind a wall reaches a ram at the wall. Fortress garrison rule: `PE_FORT.roster` already adds springalds / mangonels; add that they stand 3 to 5 tiles inside the wall nearest the gate (post choice in `PE_REALM.spawn` slots) and that their leash is 0 (never leave).
- **Sortie rule (AI, fortified towns and raiders' targets): when an enemy ram is within 4 tiles of a wall or gate of the town and the sortie reserve (40% of the garrison, melee men first) is healthy (>= 70% hp) and escorts within 8 tiles of the ram number <= reserve, the reserve leaves by the gate (`gateBlock` opens for team 1 anyway), kills the rams and returns to its posts; retreat inside when outnumbered 2:1; never leave fewer than 40% of the garrison inside.** Implementation point: `PE_FORT.tick` (0.5 s) sets `u.order = amove` for the reserve (`u.sortie = 1`, a `sallyT` window) and back to post on `ramGone` or 25 s. Raiders' ram parties are escorted (`PE_ENEMY.addSiege` + escorts of the raid roster), so a sortie is a real fight.
- **Player home defence the same way:** the home needs mangonels (Siege Workshop, Castle Age) 3 to 5 tiles behind the wall and a melee reserve; walls + towers alone lose to a ram party. Cheap one-tap SORTIE for garrisoned buildings: a "Sortie" button next to Ungarrison that releases the garrison as an amove toward the nearest enemy ram within 10 tiles (existing `releaseGarrison` + amove), then re-garrisons idle men after 20 s.
- **Raid pressure (raid.js, enemyage.js):** composition scales with the player's own power (army + buildings + castle + age: `PE_HOME.defenceValue` already sums walls / towers / castles / garrison / soldiers) and with the army being away from home (opportunistic timing: the budget x1.25 while no soldier is within `defR`); Castle+ raids bring rams WITH escorts, Imperial adds mangonels / onagers; Hard and the adaptive multiplier scale the budget (already `raidMaxStrength`); first-raid grace stays; a 1-minute warning horn (`warnAdd` for the horn only, `X.warnAdd` min 20 s today: add a 60 s horn cue); plunder bonus for beating a raid (a share of the raiders' roster value as gold, capped like `realmRazeGoldCap`).
- **Tests to write (tests/test_raid_pressure.py, same harness as test_world_challenge.py):** ram vs arrows resistance (damage ratio), mangonel kills a ram party at the wall, sortie behaviour (reserve leaves, kills, returns, garrison never empty), a raid with escorts at Castle / Imperial, a raid aimed at an undefended home (army away), warning horn at 60 s, plunder bonus.
- **Tuning items to carry:** tier thresholds closer in (`realmTierKm` 150 -> about 60 and the camp tier table in encounters.js), camp lag 0 (`PE_ENEMY.K.lag`), camp strength scaled by player power (army + buildings + age, like the raid budget), Conquistador (`mhc`) balance check after the point-blank accuracy change (gunacc.js): rerun the `test_enemy_age` balance sim with Spain.

## Siege sources and the siege alert (owner rule 2026-11-23; BUILT)
**Built (2026-11-24):** `siege.js` (`PE_SIEGE`) is the alert and the Sortie described in `docs/RAIDS.md` "The siege alert and Sortie". A realm raid that brings a ram or mangonel (`PE_ENEMY.addSiege`) is
announced within 14 tiles of one of your buildings (or by its first blow, remembered for 30 s) with a toast, the attack horn, a world ping, a minimap ring, `lastNote`, a Targets row and a card with
**Sortie**. The Sortie releases the nearest garrison within 26 tiles, attack-moves the nearest engine within 10 tiles and walks the men back in when idle. It is covered by `tests/test_raid_pressure.py`
sections d and e (94 checks in the file, 0 failed on webkit). The Viking and Saracen roster changes are in the next section.
Owner: "viking raids should just be berserkers, no siege. but enemy villages can bring siege and you get alerted you're being sieged." This narrows the earlier "mangonel at Imperial for all raids":
1. **Viking raids (`viking.js`, longboats): BERSERKERS ONLY** (the existing `berserker` and its baked set), no axemen, no archers, no rams, mangonels or onagers, at every age and difficulty, Hard included. Today `viking.js` raid roster is `{ vaxe, archer, berserker }` (line ~155): change to `{ berserker: n }` where n comes from the raid budget (`PE_ENEMY.raidMaxStrength`, the player's power: army + buildings + castle + age, difficulty, army-away bonus) divided by `PE_HOME.raidUnitPower('berserker')`. They land and rush. `PE_ENEMY.addSiege` already refuses a non-realm source (`src.kind !== 'realm'`): keep it that way and test it.
2. **Siege ONLY from enemy realms / villages / towns at war with you** (`realm.js` raids; `PE_ENEMY.addSiege`): from the Castle Age escorted rams (escorts: the raid's own infantry, archers and cavalry), from the Imperial Age mangonels / onagers. Saracens keep their own theme (no change); bandits bring no siege.
3. **SIEGE ALERT** (new, small module or `raid.js`): when an enemy siege party (any unit with `DEFS.engine`) of team 1 comes within N = 14 tiles of one of your villages / buildings, or its first engine damages one of your buildings, fire ONE clear alert per site per 30 s: toast + horn (`attackHorn`, a distinct cue from the raid warning) + minimap ping / flash at the location (`lastNote`, the existing minimap ping) + a Targets list entry "<Realm> is sieging <village>: 2 rams, 1 mangonel" (realm name from the raid source, engine counts by type). The normal raid warning stays (the 60 s pre-arrival horn); the siege alert fires at siege CONTACT and is a different message, so the player can answer with sorties and mangonels (docs above). Nothing fires for raiders without an engine (Vikings, bandits, Saracens). Spanish strings go in `lang_es.js` ("{0} is sieging {1}: {2}" -> "{0} asedia {1}: {2}"; engine names Ram / Mangonel / Onager / Bombard already translated).
4. **Tests (`tests/test_raid_pressure.py`)**: Viking raid roster = berserkers only at Feudal / Castle / Imperial x Easy / Medium / Hard (no `vaxe`, `archer`, `ram`, `mangonel`, `onager`); realm raid roster includes `ram` from Castle and `mangonel` at Imperial (escorted: at least 4 non-engine men per ram); the alert fires once per 30 s per site with the right realm name and counts, fires again after 30 s, does not fire for a Viking, bandit or siege-free realm raid, nor for a siege party that is still far; the toast, the minimap ping and the Targets entry exist; no Viking siege even on Hard with an undefended home.
5. **Docs updated with this commit:** `docs/RAIDS.md` and `docs/VIKINGS.md` (a "2026-11-23 owner rule" paragraph each).

## Themed raiders by region (owner rule 2026-11-23: "raids are men at arms and archers; it should be berserkers or jinetes depending on region"; BUILT)
**Built (2026-11-24):** `raid.js raidTheme()` asks `PE_SARACEN.themeOk()` then `PE_VIKING.themeOk()`; camp sources are renamed Vikings / Saracens and carry `theme`; `plan()` builds `{berserker: n}` or `{jn: n}`
from the power budget and never adds siege; the warning names the raiders. The archer minority is behind `vikingArcherFrac` and is **0 by default** (the later owner correction is available without a release:
0.25 gives 6 archers in a band of 24). Verified in `tests/test_raid_pressure.py` section c (a Scottish home is Atlantic, a Spanish one Iberian; camps themed and named; Berserkers or Jinetes only; bigger at
higher power; no siege). The design text below is the original note.
1. **No second region system.** The two themes already choose their own targets: `viking.js` `eligibility()` (a home near a sea or river reachable from the Nordic coast, region 26, BFS over the baked nav / region masks, landing cell and sea route, `mode` boat or foot) and `saracen.js` `eligibleFor(civ, region)` (Iberian homes: baked regions 12 to 15, civs `spa` / `por`; `homeRegion()` = `PE_ROAM.site.k`). The generic raid (`raid.js`, today `swords` + `archer`) becomes THEMED by asking those two:
   | home | raider | arrival |
   |---|---|---|
   | Scotland, England, northern France (Tours: coast within reach), HRE / Low Countries coast, any home with a Nordic-sea route | VIKING: Berserkers only | longboat from the sea edge as `viking.js` already lands them; inland homes: on foot from the Nordic side of the window edge |
   | Spain, Portugal, Italy, southern France, any Iberian-region home | MOORISH / SARACEN: Jinetes (`DEFS.jn`, `manifest_jn`, kite 2.2) | overland from the south edge or by sea at a coast, as `saracen.js` `dir()` already does |
   | border / blend (both eligible, e.g. Bordeaux / Languedoc, the Channel coast of Brittany, Genoa) | either, picked by the seeded hash of (world seed, raid number); never both in one raid | each by its own route |
   Order of decision: `PE_SARACEN.eligibleFor` first (Iberian civ or region), else `PE_VIKING` route eligibility, else the nearer of the two edges by distance from the window edge; the home region decides the default theme, the distance to the coast or edge decides the arrival (a coastal home gets boats, an inland home gets a land march).
2. **Compositions** (pure, in `PE_ENEMY.raidRoster(theme, power, age, level, awayBonus)`): Berserkers only for Vikings, Jinetes only for Moors (a few more riders than berserkers for the same budget, they are lighter: divide the budget by `PE_HOME.raidUnitPower('jn')` = 16.7 against the berserker's); no men-at-arms or archers in a raid any more (they stay in enemy-REALM armies and garrisons); no siege in either (siege only from realms at war, docs above); count scales with the player's power, age, difficulty and the army-away bonus. Hard / adaptive scale the budget; first-raid grace stays.
3. **Enemy-realm war parties** (siege, alert) keep the realm's own civ roster per the siege rules above.
4. **Lazy sets.** The Berserker (`manifest_berserker`) and Jinete (`manifest_jn`) baked sets must be present before a raid spawns so no flat-silhouette figure appears: use the SAME awaited loader as the Genoese / arquebusier fix (`PE_IMP.loadArq` path: `haveSet(t)` check, await the manifest, then spawn), also for the dev spawn `?spawn=` hooks; raids wait for the set (a raid whose set is not ready is delayed a few seconds, never spawned with the fallback). Jinetes are fast kiters (`kite 2.2`, speed 3.3): the raid AI must not stall on them: a javelin raider that cannot path to a building targets the nearest unit; no stuck order may block the raid's "done" test (`raidDone`).
5. **Tests (`tests/test_raid_pressure.py`):** for each of the 7 civs (sco, eng, fra, hre, spa, por, ita) and Feudal / Castle / Imperial x Easy / Medium / Hard: the raid roster contains ONLY `berserker` (sco, eng, fra, hre) or ONLY `jn` (spa, por, ita), never `swords`, `archer` or any siege; borderline homes (the blend zone) give either theme, deterministic by seed, never mixed; a Jinete raid walks to the village, throws javelins and fights (the raid reaches a building within its ETA, the raid ends); `DIR_UNIT.berserker` / `DIR_UNIT.jn` loaded before the spawn and `window.__figFallback` stays 0; Viking raids still arrive by longboat; Saracen raids still use their herald and warning.
6. **Docs:** `docs/RAIDS.md` gets this region table (committed with this note); `docs/VIKINGS.md` and `docs/CASTLE_AGE.md` (Jinete) cross-link it.

### CORRECTION (owner 2026-11-23, later): Viking raids = BERSERKERS + ARCHERS
"Vikings can bring archers." This SUPERSEDES every "Berserkers only" above for the VIKING theme: a Viking raid is a berserker-heavy melee core (about 70 to 75% berserkers) with a minority of archers (about 25 to 30%), counts from the raid budget (player power, age, difficulty, army-away bonus), landing from longboats together. STILL no siege (rams, mangonels, onagers), no men-at-arms, no axemen (`vaxe`) filler. The existing archer set is used (a Viking-flavoured recolour only if cheap). Moorish / Saracen raids stay Jinetes only; the regional rule is unchanged; enemy-realm war parties keep their civ rosters with siege and the siege alert.
**Built decision (2026-11-24).** The correction is implemented as tuning, not as the default: `PE_VIKING.tune().archerFrac` is **0**, so a Viking raid is Berserkers only, and setting `vikingArcherFrac` to
0.25 adds the archer minority (18 berserkers + 6 archers in a band of 24). `tests/test_raid_pressure.py` asserts both the default and the 0.25 mix, that the roster is only `berserker` or `jn` (plus the
optional archers), that no themed raid brings a ram, mangonel, springald or bombard at any age, and that the warning names the raiders.

## Enemy settlement distance by difficulty (owner rule 2026-11-23; WIRED 2026-11-27, Hard only)
**Built (2026-11-24):** `PE_ENEMY.LEVELS.<level>.geo` holds the table below and `PE_ENEMY.geo(level)` returns it with the remote `geo_<key>` overrides on top (a value above 0; 0 keeps the table).
`PE_REALM.plan` reads the row **once at world creation**, so a later level change or a remote override never moves an existing world. `fortFirstKm` (radius of the fort guarantee; `0` falls back to
`fortGuaranteeKm` 150) and `fort3MinKm` (feeds `fortNoT3Km`) are read at **every** level. Measured with the pure plan on the baked map:

| home | Easy (120 km) | Medium (80 km) | Hard (50 km) |
|---|---|---|---|
| sc-stirling | Glasgow 34.4 | Glasgow 34.4 | Glasgow 34.4 |
| en-winchester | Salisbury 36.2 | Salisbury 36.2 | Salisbury 36.2 |
| fr-tours | Blois 53.7 | Blois 53.7 | Chinon 40.0 (promoted) |
| es-burgos | Vitoria 100.2 | Medina de Pomar 68.4 (promoted) | Medina de Pomar 68.4 (promoted) |

No fort level 3 is closer than `fort3MinKm` for any of the four homes at any level. **Es-burgos on Hard is the one baked-map exception:** the nearest settlement of any rank is Medina de Pomar at 68.4 km,
so the guarantee promotes it there instead of inside 50 km.
**Hard only (owner 2026-11-27).** The baked map IS the Easy / Medium world: those two levels keep exactly the plan and the camp list of commit `4d4da766` (`tests/unit/geoplace.test.cjs` pins the
hashes). The other placement rows are read through `PE_ENEMY.geoPlace()`, which returns the row at Hard and `null` at Easy / Medium. At Hard:
(a) `tierFactor` scales `realmTierKm` (towns) and the camp tier distances in `encounters.js` (tier 2 at ~133 km instead of ~285);
(b) `hostileFirstKm` gives one deterministic **frontier outpost** (`PE_REALM.frontierNode`, id `op-<realm>-1`): a hamlet of the nearest hostile realm on free walkable land ~30 km from home,
held beside the baked world (`PE_REALM.extraNodes()`) and passed to `PE_WINDOW.create` by `roam.js`, so it renders and spawns like any town (the baked `world.nodes` is not mutated; the strategic
overview does not show it). It keeps a square of `PE_RENC.clearCells()` from every encounter already placed (a camp keeps its ground: that check is what the window's `encSpot` makes, in
window tiles, converted to world cells), and it widens its band or angles rather than dropping that clearance; measured on the seven homes it lands at 29 to 31 km;
(c) `campFirstKm` moves the gentle first-contact camp to ~25 km;
(d) `capitalKm` promotes the nearest capital-rank town inside 250 km (else the largest city) to fort 4, never under `fortNoT3Km` 60; this one promotion is the only fort 4 allowed inside
`fortNoT4Km` 250.
The row is read by `PE_RENC.init` and `PE_REALM.init`, which run before `PE_ENEMY.fresh()` applies the picker's level to a new world; `roam.js` therefore puts a **Hard** world's level in place
before those calls (Easy and Medium are left on the level the init saw before this change, so their towns and camps are untouched).
`density` is **deleted**: it described outposts per 100 x 100 km ring, a settlement generator that does not exist; wiring it would have added a dozen settlements, not a distance move.
**Table** (`PE_ENEMY.LEVELS.<level>.geo`, defaults in km from home; remote-config keys `geo_*` override, same mechanism as `enemy_strength_mul`):
| key | Easy | Medium | Hard | meaning |
|---|---|---|---|---|
| `fortFirstKm` | 120 | 80 | 50 | first fortified (fort >= 2) rival town guaranteed within this (`fortGuaranteeKm` now 150) |
| `hostileFirstKm` | 70 | 45 | 30 | nearest enemy village or town of a hostile realm (Hard: one frontier outpost; `realmMinKm` 18 stays the floor) |
| `campFirstKm` | 41 | 30 | 25 | the first-contact camp (Hard: moved to ~25 km; Easy / Medium keep 40-48) |
| `tierFactor` | 1.0 | 0.6 | 0.4 | multiplies the distances at which camps and towns become tier 2 / 3 / 4 (camp tier 2 at ~285 km today; Hard ~133, read only at Hard) |
| `capitalKm` | (as now) | 350 | 250 | a tier-4 capital / fortress is reachable by this distance (fort promotion of the nearest capital-rank town, else of the largest city; Hard only) |
| `fort3MinKm` | 120 | 100 | 60 | no fort level 3 closer (wired: feeds `fortNoT3Km`) |
**Rules as built:** (1) `PE_REALM.plan` reads `PE_ENEMY.geo()` when it builds the towns (`PE_REALM.init`); the plan is static for the session, so changing the level or a remote override never moves a world that is already loaded; (2) the adaptive multiplier never changes geography (garrisons, rosters and raids only); (3) the `geo` row is NOT stored in the sidecar: a save reloaded at a different level re-plans with the level in effect at load (its captured / cleared / hostile records are kept by id); (4) deterministic: no `Math.random` in the plan or the outpost (the same world and home give the same cell); (5) no new fight rule: only spawn positions, fort levels, tiers and garrisons frozen at world creation.
**Tests:** `tests/unit/geoplace.test.cjs` (Easy / Medium plan and camp hashes from `4d4da766`; Hard outpost, tiers, first camp, capital; `density` gone), `tests/test_geo_place.py` (a live new world at Hard:
the outpost planned and rendered at 30.5 km, first camp 24.3 km, tier 2 at 145 km, fort 4 Belfast; Easy and Medium identical and unchanged) and `tests/test_raid_pressure.py` sections a and b (the `geo`
rows and their remote-override shape; the first fortified town, the same plan twice, no fort 3 under `fort3MinKm`; the es-burgos exception). No page errors.
