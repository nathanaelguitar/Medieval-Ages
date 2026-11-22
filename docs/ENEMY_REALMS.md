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
