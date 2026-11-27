# Enemy realms: towns to find, fight and conquer (roam world, slice D4)

Why (owner, 2026-11-21): "I can't find any real enemies, only bandits. Somehow I have 13k gold, a massive cav army and no enemies." Bandit camps are the only thing the army can fight, so a rich player
has nothing to spend an army on. This slice gives the world REAL ENEMY REALMS: the towns of the other baked regions hold a garrison, can be declared war on with one tap, can be captured, and then pay tribute.

Design basis: `docs/OVERWORLD_DESIGN.md` (Pacing, Diplomacy, "Conquered cities pay tribute: gold AND soldiers", "Sieges leave ruins; AI towns rebuild", ECON loot caps, Raiding and defence details,
civ roster, Italy and Vikings plans), `docs/DIPLOMACY.md` (stances; a realm = a baked region), `docs/RAIDS.md` (Enemy realms already raid you), `docs/ENCOUNTERS_API.md` (camps are place records with live defenders).
Code: `ios/WebGame/realm.js` (`PE_REALM`, new, everything below). Tests: `tests/unit/realm.test.cjs` (pure rules), `tests/test_roam_realms.py` (the whole feature in the browser).

## The rules in one screen
1. **AI towns (owner, 2026-11-21: "you gotta fight for resources").** Every settlement of the baked world at least `realmMinKm` (18 km) from your home town holds a GARRISON and a STOCKPILE, in other realms AND in your own country. Towns of your own country are neutral AI city-states (default Neutral, attackable directly with the surprise rule, they never raid you while neutral, and attacking one declares war on that town only, never on your realm; the realm stays Neutral). Towns of another realm follow that realm's stance (the first hostile act flips the whole realm to Enemy). Your HOME site itself is unattackable. "Other Lands" (region 18) and ground with no region hold none. **Spain is one realm** (Castile + Aragon, region 13 folds into 12, see docs/DIPLOMACY.md).
2. **Garrison = live team-1 soldiers**, spawned when the town's chunk wakes (the army came within the active window, about 56 tiles, the same approach rule as bandit camps), defensive stance, a leash
   (`realmLeash` 9 tiles) around the town centre, back to their posts after a fight. The town's own walls, gates and towers are the scenery that the city generator already builds (never targeted,
   they block the way in, the gates are open arches).
3. **Roster** = pure function of (rank, tier, civ): the civ's bandit table for that tier (`PE_ENC.banditForce`, the same unit mix a realm of that civ fields) scaled by the settlement rank.
   Rank: hamlet, village, town, city, capital (the capital of a realm is its most populous town). Tier 1..4 grows with the distance from YOUR home: `tier = 1 + floor((km - realmMinKm) / realmTierKm)`
   (60 to 210 km is tier 1, then every 150 km), a capital is at least tier 2. Men = `round(tier roster size x rank multiplier)`, at most `realmMaxMen` (40), and **a tier 1 garrison never has more than 6** (`realmTier1Max`).
   So the first towns have 4 to 6 weak men.
4. **War and peace (owner correction, 2026-11-21: NO "Declare war?" prompt).** Realms stay Neutral by default, and a Neutral realm is neutral both ways: its garrison does not attack you on sight and your men do not
   auto-attack it. But you may ATTACK its towns at once, like Age of Empires, and take them BY SURPRISE. "Send group" on a Neutral town just marches the group to the edge of the town; give the attack order
   (or attack-move) as usual. The **first hostile act** (one of your units damages a garrison man, or you start capturing) flips the realm's stance to ENEMY through the existing stance code
   (`PE_DIPLO.set`), with the toast "War: <Realm>" once and the existing horn cue only; attacking an ALLY's town first breaks the alliance the same way (stance goes to Enemy). From then on all that realm's
   garrisons are hostile (attack on sight inside their leash) and the realm may raid you (`raid.js`) unless it is Subdued. **Surprise advantage**: the men of a town that is hit stay on hold (peaceful) for
   `realmSurpriseSec` (20 s), so the first strike is free; towns of that realm you have not hit are hostile at once. You can also set a realm to Enemy by hand in the diplomacy panel first.
   You can never attack your own tributaries (captured towns are yours, inert and unhittable).
5. **Targets.** Enemy towns appear in the Map's Targets list (nearest first, together with the bandit camps) once SEEN (the group's chunk woke) or DISCOVERED (the fog is lifted there): tier pips,
   town + realm name, distance, garrison size, tribute value and "Send group". Captured towns are listed below as "Tributary". The big map draws a red banner and tower on every seen enemy
   town (a gold flag on a tributary), with the realm name when zoomed in; its card says the realm, rank, garrison and tribute.
6. **Victory: ONE small card with THREE big buttons.** When the garrison is dead (toast "Garrison of <Town> destroyed") and a soldier of yours (not a villager) holds within `realmCaptureR` (3.5 tiles) of the town centre for `realmCaptureSec` (20 s), the card appears. Walking away chooses nothing (the card goes after 8 s, nothing is paid, the garrison regrows after `realmRegrowMin`). Each fall of a garrison can be settled once (no double reward).
   - **Plunder**: take the stockpile now (gold, food, wood, stone; by rank: hamlet 100 gold + 100 food, village 200 + 170, town 420 + 350 + 140 wood + 70 stone, city 1000 + 700 + 350 + 200, capital 1750 + 1050 + 560 + 350; +20% per tier above 1). The town stays broken and regrows its garrison; a repeat plunder within `realmRegrowMin` yields 25% and the stockpile then recovers over `realmStockRecoverMin` (180 min).
   - **Subjugate**: the town survives as your TRIBUTARY (capital of a realm: that realm is Subdued): a small one-time purse (25% of the old capture purse), a trickle of tribute (rule 7), its fields (every scenery farm of the town) become yours.
   - **Raze**: starts a raze timer (`realmRazeSec` 45 s with `realmRazeMen` 8 soldiers within `realmRazeR` 8 tiles, halved with siege engines; fewer soldiers and it falls away at half speed; a hostile garrison man resets it; a red progress ring shows it). When it completes the town is RUINS: its houses, market, church and keep disappear (broken walls, towers and gates stay), you take the stockpile plus a small raze gold, there is NO tribute, its fields are yours, and its mines/woods stay as plain neutral resource nodes (nobody guards them any more: the real reward, which still needs villagers and camps). The AI re-founds a fresh weak settlement on the ruins after `realmRebuildMin` (90 game minutes): tier 1 hamlet garrison, neutral. Raze gold: each scenery part pays a flat 3 gold (a real building 4% of its cost), at most `realmRazeGoldCap` 120 per town.
   Choosing the card pays at once; each fall can be settled once. Plunder and raze make the town hostile (the first hostile act), subjugation too.
7. **Tribute is a TRICKLE (snowball control).** Per `realmTributeIntervalMin` (5) GAME minutes: hamlet 6, village 9, town 15, city 30, capital 60 gold (+15% per tier above 1), about 20% of the first numbers. The n-th tributary (richest first) pays 1/(1+0.3 (n-1)) of its base; the total is capped at `realmTributeCapGold` 120 per 5 min and at 25% of your own recent income (the last 10 minutes of gold you gathered or looted, with a floor of 15) so a player on a roll cannot skip the economy. At most 1 conscript per 3 payments (the town's own man, only below the population cap, appears the next time its chunk is awake). A tributary nobody guards (no soldier of yours within `realmGuardKm` 40 tiles) stops paying after half of `realmRevoltAfterMin` (20 min) and REVOLTS by a seeded roll per payment (`realmRevoltChance` 0.25): toast "<Town> rises against you", it turns Neutral again with a fresh garrison and you can subjugate it again. Game time only.
8. **Away.** `PE_REALM.awayTribute` is a pure function like the other away earnings: seconds closed x `realmAwayScale` (0.2), whole payments, at most `realmAwayCapPeriods` (12) per town, with the same diminishing returns and the same hard cap per interval, never negative. Razed towns' rebuild clocks advance by the same scaled time. Revolt is not rolled while closed.
9. **Regrowth.** A town whose garrison you destroyed but did not subjugate or raze regrows it `realmRegrowMin` (120) wall-clock minutes later (never while your men are within 10 tiles). While you hold a tributary nothing rebuilds it.
10. **New-player safety.** The nearest AI town is 18 km or more from home, tier 1 with 4 to 6 weak men (a town 6), peaceful by default; defeat rules unchanged.

## Numbers
Nearest AI towns (own-country neutral city-states first; tier 1 for everyone near home; `Men = round(5 x mul)`, capped at 6):
| civ (home) | nearest AI town | then |
|---|---|---|
| Scotland (Stirling) | Glasgow, 34 km, town, 6 men | Perth 46, Edinburgh 50, Isle of Bute 76 |
| England (Winchester) | Portsmouth, 29 km, town, 6 men (Southampton at 17.9 km just misses the 18 km limit) | Salisbury 36, Farnborough 47, Oxford 76 |
| France (Tours) | Chinon, 40 km, hamlet, 4 men | Blois 54, Le Mans 79, Le Blanc 89 |
| Spain (Burgos) | Medina de Pomar, 68 km, hamlet, 4 men | Aranda de Duero 76, Reinosa 81, El Burgo de Osma 100 |
The baked Iberian map is sparse around Burgos: 68 km is the nearest town there (the other three civs have one inside 40 km). Foreign towns follow (Scotland: Berwick 126 km, England: Cardiff 140 km, France: Poitiers 92 km, Spain: Pamplona 178 km).

Garrison size by rank and tier (the mix of unit types follows the civ):
| rank | x | tier 1 | tier 2 | tier 3 | tier 4 |
|---|---|---|---|---|---|
| hamlet | 0.8 | 4 | 8 | 13 | 21 |
| village | 1.0 | 5 | 10 | 16 | 26 |
| town | 1.3 | 6 (cap) | 13 | 21 | 34 |
| city | 2.0 | 6 (cap) | 20 | 32 | 40 (cap) |
| capital | 3.0 | tier 2 min for real cities: 30 | 30 | 40 (cap) | 40 (cap) |
Tier by distance: 18 to 168 km is tier 1, then +1 every 150 km.

## Snowball control (owner balance rule)
"You shouldn't get too many resources from subjugating: a TRICKLE of gold, otherwise someone on a roll is unstoppable because they never have to focus on the economy; razing pays little too." So: tribute is about 20% of the first numbers, diminishing per tributary, hard-capped and tied to your own income (rule 7); raze gold is tiny and capped (the stockpile and the freed mines are the reward, rule 6); a repeat plunder yields a quarter; conscripts come 1 per 3 payments. All numbers are tunable `realm*` keys.

## The Attack sheet: one tap from the roam view to a marching army (owner, 2026-11-21)
Code: `ios/WebGame/attack.js` (`PE_ATTACK`). Tests: `tests/unit/attack.test.cjs` (pure), `tests/test_roam_realms.py` (the sheet and the march).
- **The button.** The round sword at the bottom left of the roam HUD (index.html `commandSelected`) keeps its old jobs (a building armed, only villagers selected = the hammer, a selected tower) and
  otherwise OPENS the sheet (tap again or outside, or Escape, closes it). No new HUD button. The Map's Targets panel has an "Attack" entry that closes the Map and opens the same sheet, and its "Send group"
  rows start the same march. 2 taps: sword, then Attack on a row.
- **Deploying = exactly the selection**: whatever is selected (soldiers, monks, scouts and villagers, box-selected or tapped; the ghost box-select / Idle button has already woken sleepers into the window with
  `PE_HOME.pull`). With nothing selected: every soldier (no villagers, no monks, no scouts). The sheet header shows "Deploying: N" and one chip per unit type with its count; tap a chip to leave that type out
  (tap again to bring it back). Villagers, monks and scouts are SUPPORT: they add 0 power.
- **Rows** (at most `attackRows` 5 shown, `attackMaxRows` 12 kept, scroll): realm towns that are SEEN/DISCOVERED and not yet captured, and bandit camps/forts the group has seen, sorted by distance from the
  deployed army (nearest first; a town and a camp are ranked together because the nearest fight is the useful one). Each row: name + realm, a difficulty chip, km, men standing, spoils (towns: capture purse +
  tribute per payment; camps: loot) and a big Attack button. A Neutral realm's row carries "(surprise attack)"; an Ally's "(breaks the alliance)".
- **Difficulty chip** (pure `PE_ATTACK.difficulty`): ratio = the deployed fighters' power over the defenders' power (`PE_HOME.raidUnitPower` = sqrt(hp x atk / cdr), the same helper the raid code uses; a garrison
  counts only the men still standing): Easy >= `attackEasy` 2.5, Fair >= `attackFair` 1.2, Hard >= `attackHard` 0.7, else Deadly. No defenders = Easy, no army = Deadly.
- **Quick attack** (top row, one tap): the nearest Fair target, else the nearest Easy, else "No good targets nearby: explore with your scout". With nothing discovered at all the sheet says "No targets discovered
  yet. Explore to find them." and offers "Send scout" (the Hobelar's explore).
- **The march.** Attack closes the sheet and the fighters START WALKING at once on the existing long-walk machinery (`PE_ROAM.go`) with `goal.am = true`: attack-move, so they engage whatever they meet on the way and
  at the town, neutral or not (a neutral town is otherwise never auto-attacked). Support walks as a second party to the HOLD POINT, `attackHold` (14) tiles from the town on the army's side, and stays there (the
  garrison's leash is 9), so villagers are never sent into the fight; they stand idle there and the Idle button finds them; nothing is built automatically. The usual walking chip and Stop apply.
- **One party, one speed.** The whole deployed set walks at its slowest unit's base speed (`u.spd` is set to the minimum while the march lasts and released when the walk ends), so knights do not outrun villagers.
- Tuning keys: `PE_OW.econ.tune.attackEasy / attackFair / attackHard / attackHold / attackRows / attackMaxRows / attackEnabled`.

## Age scaling: enemies grow with YOUR age (owner, 2026-11-22; `enemyage.js`, `PE_ENEMY`)
"All my enemies are too weak. Just Feudal armies and I'm in Castle Age." Every enemy force of the roam world (bandit camps, realm garrisons, D2 raids, the Attack sheet's difficulty chips) is built from `PE_ENC.banditForce(tier, civ)`, which was the Feudal table at every age. `enemyage.js` (loaded after `imperial.js`, one script tag) wraps it by the ENEMY AGE: `PE_ENEMY.age()` = your age (II / III / IV). `PE_ENEMY.K.lag` is **0** (owner 2026-11-23): a tier-1 **bandit camp fights at your age**; only a tier-1 **hamlet** is a backwater and lags one age (`K.hamletLag` 1); towns, villages, cities and every raid use the full age (the tier of a town is only its distance from your home: the nearest towns are tier 1, so tier alone must not freeze them). Skirmish, campaign and the tutorial are untouched (`PE_ENEMY.active()` needs the roam world itself, not a village / battle instance, whatever `IMPERIAL_ON` says). The gentle first-contact camp is never changed. Vikings and Saracens keep their own rosters (`viking.js`, `saracen.js`); they only get the team-1 age below (the Berserker already has its own per-age buff). A generic camp raid in their regions is themed too: `raid.js raidTheme()` renames the camp and plans Berserkers (Atlantic) or Jinetes (Iberia), never the generic bandit roster and never siege; the optional archer minority is behind `vikingArcherFrac` 0 by default. See `docs/RAIDS.md` "Themed raiders by region".

**Team 1 has an age.** While the world is active `AGE[1]` follows `PE_ENEMY.age()` (`sync()` every 0.5 s, and the age-up bumps the men already on the map and the sleeping ones in place). That is all the game needs to make an enemy man of that age exactly like yours: the civ's own rows (Long Swordsman, Two-Handed Swordsman, Crossbowman / Longbowman, their attack / HP / range / sprites), the light cavalry's +10 / +20 HP, the Scots' Border Reivers. `aiThink` (the only other reader) needs a team-1 Town Center, which the open world never has. The kill switch hands team 1 back to Age II.

**Roster by age** (added to the civ's Feudal table of that tier; `MS` = the civ's mounted shooter: England `mlong`, Spain `jn`, the others `mxbow`):

| Tier | Castle (III) adds | Imperial (IV) adds |
|---|---|---|
| 1 | 1 pikeman, 1 knight, 1 archer / crossbowman | 1 pikeman, 2 knights, 1 archer, 1 man-at-arms |
| 2 | 1 pikeman, 1 archer, 1 knight | 1 pikeman, 1 archer, 1 man-at-arms, 2 knights |
| 3 | 2 knights, 1 MS, 1 archer | 3 knights, 2 MS, 2 archers, 2 men-at-arms, 1 pikeman |
| 4 | 3 knights, 2 MS, 2 archers, 2 men-at-arms | 5 knights, 3 MS, 3 archers, 3 men-at-arms, 2 pikemen |

(A tier-1 hamlet is one age behind, so it shows the Castle column when YOU are Imperial; a tier-1 camp is the full age since `K.lag` 0.) Default civ, men per tier at Feudal / Castle / Imperial: T1 5 / 6 / 6, T2 10 / 12 / 14, T3 17 / 21 / 27, T4 26 / 35 / 42. Imperial, spa / por / hre / ita only: 2 (tier 3) or 4 (tier 4) archers become **arquebusiers** (their set loads lazily the first time the Imperial Age is reached; until it is loaded they stay crossbowmen, so no unit ever draws the fallback figure). France, England and Scotland have none. `enemy_strength_mul` multiplies every count (min 1 of each type present).

**Garrison size** = the realm's rank / tier size x 1.25 (Castle) / 1.5 (Imperial) (`PE_REALM.garrisonSize` is wrapped and knows the rank; at most 60 men); the roster then follows the civ's age table (largest remainder as before); the towns' planned `men` (the Attack sheet, `forcePower`) follow the age. A garrison that regrows (after a clear) is of the age you are then in; men that already stand keep their roster but take the age's HP in place.

**Camp strength by player power** (owner 2026-11-23; `PE_ENEMY.campMul`). A bandit camp answers the army in front of it: `campMul(power, age) = clamp(0.75 + power / 90, 0.8, 2.2) x (1 + 0.10 x (age - 2))`,
clamped again to 0.8 .. 2.2. `power` is `PE_ENEMY.playerPower()` = `PE_RAID.defenceValue()` (Town Center, walls, towers, castles, garrisons and soldiers at home). The multiplier is applied only when
`PE_ENEMY.ctx.camp` is set (`roamenc.js forceOf`), so the gentle first-contact camp keeps its pacing; the themed camp raids scale with the same power through their budget. Tested in
`tests/test_raid_pressure.py` section c.

**Geography by difficulty** (owner 2026-11-23; `PE_ENEMY.geo(level)`). `PE_ENEMY.LEVELS.<level>.geo` holds the distance table in km from home (Easy / Medium / Hard): the first fortified town at
120 / 80 / 50 km, the first hostile town at 70 / 45 / 30, the first camp at 41 / 30 / 25, tier factors 1 / 0.6 / 0.4, a capital by 0 / 350 / 250, no fort 3 closer than 120 / 100 / 60. Remote
`geo_<key>` values above 0 override. `fortFirstKm` and `fort3MinKm` (which feeds `fortNoT3Km`) apply at every level; the other placement rows are read through `PE_ENEMY.geoPlace()` at **Hard only**
(the baked map is the Easy / Medium world, owner 2026-11-27): a frontier outpost at `hostileFirstKm`, the first camp at `campFirstKm`, scaled tiers, a capital-grade fort inside `capitalKm`. `density`
was deleted (its only consumer would be a settlement generator that does not exist). Details and the one baked-map exception (Es-burgos on Hard, 68 km) in `docs/FORTIFIED_TOWNS.md`
"Enemy settlement distance by difficulty"; tests in `tests/unit/geoplace.test.cjs`, `tests/test_geo_place.py` (a live new Hard world) and `tests/test_raid_pressure.py` sections a and b.

**Stat layer (team 1)** (`imperial.js` `dHp` / `dAtk` hooks read `PE_ENEMY.hp / atk`; the same numbers as the Berserker, `PE_IMP.T.berserker`): for the lines WITHOUT an age row (the knight, pikeman, Conquistador, Viking axemen, siege engines; not villagers, monks or Berserkers) Castle **+10% HP +1 attack**, Imperial **+20% HP +2 attack**. The men-at-arms, archers and light cavalry get theirs from the age rows above (no double count). In the Imperial Age team 1 also owns the REAL upgrades (`PE_IMP.grant(1, [cavalier, halberdier, plate, arbalester])`: the Chevalier, Halberdier, Plate Man-at-Arms and Arbalester names and baked sets, the Halberdier's shock rules); the knight and pike lines then take the upgrade's stats instead of the generic layer. A loaded game re-owns the upgrades (they are not saved: no HP bump, the saved men have it).

**Raids** (docs/RAIDS.md "Age scaling"): a raid is of the full enemy age whatever the distance of its camp, and from the 3rd raid on its tier is at least 2 in the Castle Age and 3 in the Imperial one (`raidTier`); the strength budget `raidMaxStrength(age)` = `raidMaxStrength` x 1.0 / 1.1 / 1.2 x `enemy_strength_mul` (still x max(defence, minDef)); an away raid's power is multiplied by `PE_ENEMY.powerMul(age)` (1.00 / 1.11 / 1.22: the layer). A raid of a realm AT WAR (not bandits) with at least 6 men and tier >= 2 brings a **ram** from the Castle Age (2 at tier 4) and, from the Imperial Age at tier >= 3, a **mangonel** (2 at tier 4); a live one is tested walking in and damaging the village.

**Measured balance** (`tests/test_enemy_age.py`, WebKit on the Spark, 4 seeds each, an empty arena far from home, a tier-3 camp of the age against an army of the player's age (Imperial: with the four upgrades), both sides attack-moving; "win" = the larger share of its men standing): an equal-count army (1.0x) beats the Feudal camp 0/4 (it is a strong table), the Castle camp (21 men, power 553 against the old 431) 1/4, the Imperial camp (27 men, power 708) 3/4; at 1.5x the army wins 4/4 at every age, losing about 40% of its men at Castle (24 / 32 left) and about 10% at Imperial (35 / 40); at 2x about 10% and 5%. The OLD Feudal camp against the same Castle army (equal count) lost 4/4 with 9 to 14 of 17 men left, against the Imperial army 16 to 17 of 17: the Castle step is real, the Imperial one is still gentle for an army with all the upgrades (raise `enemy_strength_mul` or the Imperial rows of `ADD` if the owner wants more). A raid is still capped at 1.25 / 1.375 / 1.5 times what the village defends with.

**Remote config** (`remoteconfig.js`, the Worker's `/v1/config`, same defaults): `enemy_age_scale` 1 = on, **0 = every number above is the old Feudal behaviour** (rosters, garrison size, budgets, stat layer, siege, `AGE[1]` 2, no upgrades; flipped mid-session the upgrades and `AGE[1]` are handed back at the next tick, men already on the map keep their HP until they die); `enemy_strength_mul` 1.0 scales counts, garrisons and the raid budget (lower it if it feels too hard). No app update is needed. Tests: `tests/unit/enemyage.test.cjs` (rosters by age x tier x civ, ranks, raid tier, budgets, kill switch), `tests/test_enemy_age.py` (live camps, garrisons, the nearest town, unstubbed and realm raids with the ram, names by age, no fallback figure, kill switch, balance sim).

## Tuning keys (`PE_OW.econ.tune.realm<Key>`, defaults in `PE_REALM.K`)
`realmEnabled` true, `realmMinKm` 18, `realmTierKm` 150, `realmCapitalMinTier` 2, `realmTier1Max` 6, `realmMaxMen` 40, `realmMul<Rank>`, `realmLeash` 9, `realmSurpriseSec` 20, `realmCaptureSec` 20, `realmCaptureR` 3.5, `realmRevealR` 14,
`realmPurse<Rank>` / `realmPurseTierMul` / `realmPurseCap` (the old capture purse), `realmSubjugatePurseMul` 0.25, `realmStockpile` (table by rank: g f w s), `realmStockpileTierMul` 0.2, `realmRepeatFrac` 0.25, `realmStockRecoverMin` 180,
`realmTributeIntervalMin` 5, `realmTribute<Rank>` 6 / 9 / 15 / 30 / 60, `realmTributeTierMul` 0.15, `realmTributeDim` 0.3, `realmTributeCapGold` 120, `realmTributeIncomeShare` 0.25, `realmTributeIncomeFloor` 15, `realmConscript<Rank>` 1, `realmConscriptEvery` 3, `realmConscriptCap` 8,
`realmRevoltChance` 0.25, `realmRevoltAfterMin` 20, `realmGuardKm` 40, `realmRazeSec` 45, `realmRazeMen` 8, `realmRazeR` 8, `realmRazeFrac` 0.04, `realmRazePartGold` 3, `realmRazeGoldCap` 120, `realmRebuildMin` 90, `realmMineR` 28 (Mines value in the rows),
`realmAwayScale` 0.2, `realmAwayCapPeriods` 12, `realmRegrowMin` 120. The attack sheet has its own keys (above). A key of the wrong type is ignored. Everything is a pure function of the world, the home town and these keys: no `Math.random`.
Targets rows and the Attack sheet show "Plunder: 420 gold, 350 food, ...", "Tribute: 15 gold every 5 min" and (when its ground is awake) "Mines: 2 gold, 1 stone".

## Storage and hooks
- Roam sidecar `pe_roam_v1.rl` = `PE_REALM.exportState()`: `{v, rec: {townId: {sp, cl, cap, at, acc, pend}}, sub: {realm: 1}, st: {captured, destroyed, paid}}`. An old save has none: clean state. Garrison men are ordinary
  team-1 units (tag `u.gar = townId`) in the snapshot / dormant records. The away tribute is computed at restore from the sidecar's `savedAt`.
- New file `realm.js`. One-line hooks: `index.html` (script tag; `acquire` skips peaceful garrison men, `damage` calls `PE_REALM.provoked`), `window.js` (`spawnRes` calls `PE_REALM.wake` after the camps),
  `roam.js` (init / restore / save / tick / stop / draw), `roamenc.js` (the Targets list), `overworld.js` (banner on the big map, card line, the confirm before sending), `diplomacy.js` (a note per realm),
  `raid.js` (a Subdued realm never raids), `lang_es.js` (Spanish), `attack.js` (new: the sheet; hooks in `index.html` `commandSelected`, `roam.js` tick, `roamenc.js` Targets).

## Limits and deferred
- **No AI armies marching across the world yet**, no human players. A realm at war only raids as `raid.js` already does (raiders appear at the window edge).
- Scenery towns are never razed (a siege of walls is not in the engine); the "obliterated town rebuilds at a normal pace" rule is approximated by the garrison regrowing.
- A tributary town cannot be raided by other realms yet (it can revolt, see rule 7); you cannot station a garrison in it. Warring city-states (AI towns fighting each other, docs/OVERWORLD_DESIGN.md) are deferred.
- A re-founded town's buildings return at the next window shift (the scenery is rebuilt by the generator), its garrison at once. The mines count in the rows is known only while the town's ground is in the window.
- Garrison men of towns whose chunk is asleep are not simulated (they wait in their chunk record, like camp bandits); a half-fought garrison does not heal while asleep.
- Capture and garrison work inside the active window only; sailing to a port town works like any other walk.
- Conscripts appear at the town (not at your village); walk them home like any group.
