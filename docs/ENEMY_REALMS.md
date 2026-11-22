# Enemy realms: towns to find, fight and conquer (roam world, slice D4)

Why (owner, 2026-11-21): "I can't find any real enemies, only bandits. Somehow I have 13k gold, a massive cav army and no enemies." Bandit camps are the only thing the army can fight, so a rich player
has nothing to spend an army on. This slice gives the world REAL ENEMY REALMS: the towns of the other baked regions hold a garrison, can be declared war on with one tap, can be captured, and then pay tribute.

Design basis: `docs/OVERWORLD_DESIGN.md` (Pacing, Diplomacy, "Conquered cities pay tribute: gold AND soldiers", "Sieges leave ruins; AI towns rebuild", ECON loot caps, Raiding and defence details,
civ roster, Italy and Vikings plans), `docs/DIPLOMACY.md` (stances; a realm = a baked region), `docs/RAIDS.md` (Enemy realms already raid you), `docs/ENCOUNTERS_API.md` (camps are place records with live defenders).
Code: `ios/WebGame/realm.js` (`PE_REALM`, new, everything below). Tests: `tests/unit/realm.test.cjs` (pure rules), `tests/test_roam_realms.py` (the whole feature in the browser).

## The rules in one screen
1. **Enemy towns.** Every settlement of a realm other than your own home region, at least `realmMinKm` (60 km) from your home town, holds a GARRISON. Your own region's towns and any town closer than 60 km
   stay inert scenery (the home realm has nothing to attack). "Other Lands" (region 18) and ground with no region hold none. **Spain is one realm** (Castile + Aragon, region 13 folds into 12, see docs/DIPLOMACY.md): a Spanish player has no enemy towns in either, and every other civ finds one realm "Spain" (one stance, one Subdued flag, its capital the most populous town of both).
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
6. **Conquest.** When the garrison is dead (toast "Garrison of <Town> destroyed") and a soldier of yours (not a villager) stands within `realmCaptureR` (3.5 tiles) of the town centre for
   `realmCaptureSec` (20 s) while no garrison man lives, the town is CAPTURED. The timer pauses while you step out and RESETS if a hostile garrison man is alive again. Starting a capture is a hostile act (it flips the realm to Enemy if it was not).
   Capture pays a one-time purse (`realmPurse` by rank, +25% per tier above 1, at most `realmPurseCap`), reveals the surroundings (`realmRevealR`) and plays the horn cue once; toast "You captured <Town>:
   +N gold tribute every 5 min". Capturing the realm's CAPITAL marks the realm **Subdued**: it sends no more raids; its other towns stay hostile and attackable.
7. **Tribute.** A tributary town pays, every `realmTributeIntervalMin` (5) GAME minutes, gold by rank (`realmTribute` hamlet 30, village 45, town 70, city 160, capital 360, +15% per tier above 1) and
   a small trickle of conscripts (1 / 1 / 1 / 2 / 3 per payment, at most `realmConscriptCap` 8 waiting): the soldiers appear at the town the next time its chunk is awake (the civ's own men:
   a Spanish army can hold French pikemen), only when the population cap allows. Game time only, so a closed Map or app earns nothing here; the app closed is the away rule below.
8. **Away.** `PE_REALM.awayTribute` is a pure function like the other away earnings: seconds closed x `realmAwayScale` (0.2, the home village's offline scale), turned into whole payments, at most
   `realmAwayCapPeriods` (12) payments per town, never negative. The gold goes into the treasury and one toast tells you.
9. **Regrowth.** A town you attacked but did not capture regrows its garrison `realmRegrowMin` (120) wall-clock minutes after it was destroyed (like camps, never while your men are within 10 tiles).
   While you HOLD a town nothing rebuilds it. AI rebuilding of a razed town is not simulated (the scenery town is never razed, see Limits).
10. **New-player safety.** The nearest enemy town is 60 km or more from home (in practice 92 to 178 km, see below), tier 1 with 4 to 6 weak men; the default stays peaceful; defeat rules are unchanged.

## Numbers
Nearest enemy town (>= 60 km, another region than home), garrison at tier 1 (`Men = round(5 x mul)`, capped at 6):
| civ (home) | nearest town | km | rank | tier | men |
|---|---|---|---|---|---|
| Scotland (Stirling) | Berwick (England) | 126 | hamlet | 1 | 4 |
| England (Winchester) | Cardiff (Wales) | 140 | hamlet | 1 | 4 |
| France (Tours) | Poitiers (Aquitaine) | 92 | town | 1 | 6 |
| Spain (Burgos) | Pamplona (Navarre) | 178 | town | 1 | 6 |

Garrison size by rank and tier (Scottish table; the mix of unit types follows the civ):
| rank | x | tier 1 | tier 2 | tier 3 | tier 4 |
|---|---|---|---|---|---|
| hamlet | 0.8 | 4 | 8 | 13 | 21 |
| village | 1.0 | 5 | 10 | 16 | 26 |
| town | 1.3 | 6 (cap) | 13 | 21 | 34 |
| city | 2.0 | 6 (cap) | 20 | 32 | 40 (cap) |
| capital | 3.0 | tier 2 min: 30 | 30 | 40 (cap) | 40 (cap) |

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
`realmEnabled` true, `realmMinKm` 60, `realmTierKm` 150, `realmCapitalMinTier` 2, `realmTier1Max` 6, `realmMaxMen` 40, `realmMulHamlet/Village/Town/City/Capital` 0.8 / 1 / 1.3 / 2 / 3, `realmLeash` 9, `realmSurpriseSec` 20,
`realmCaptureSec` 20, `realmCaptureR` 3.5, `realmPurseHamlet/Village/Town/City/Capital` 60 / 90 / 140 / 320 / 650, `realmPurseTierMul` 0.25, `realmPurseCap` 900, `realmRevealR` 14,
`realmTributeIntervalMin` 5, `realmTributeHamlet/Village/Town/City/Capital` 30 / 45 / 70 / 160 / 360, `realmTributeTierMul` 0.15, `realmConscriptHamlet/Village/Town/City/Capital` 1 / 1 / 1 / 2 / 3, `realmConscriptCap` 8,
`realmAwayScale` 0.2, `realmAwayCapPeriods` 12, `realmRegrowMin` 120. The attack sheet has its own keys (above). A key of the wrong type is ignored. Everything is a pure function of the world, the home town and these keys: no `Math.random`, the
same world gives the same garrisons on every device.

## Storage and hooks
- Roam sidecar `pe_roam_v1.rl` = `PE_REALM.exportState()`: `{v, rec: {townId: {sp, cl, cap, at, acc, pend}}, sub: {realm: 1}, st: {captured, destroyed, paid}}`. An old save has none: clean state. Garrison men are ordinary
  team-1 units (tag `u.gar = townId`) in the snapshot / dormant records. The away tribute is computed at restore from the sidecar's `savedAt`.
- New file `realm.js`. One-line hooks: `index.html` (script tag; `acquire` skips peaceful garrison men, `damage` calls `PE_REALM.provoked`), `window.js` (`spawnRes` calls `PE_REALM.wake` after the camps),
  `roam.js` (init / restore / save / tick / stop / draw), `roamenc.js` (the Targets list), `overworld.js` (banner on the big map, card line, the confirm before sending), `diplomacy.js` (a note per realm),
  `raid.js` (a Subdued realm never raids), `lang_es.js` (Spanish), `attack.js` (new: the sheet; hooks in `index.html` `commandSelected`, `roam.js` tick, `roamenc.js` Targets).

## Limits and deferred
- **No AI armies marching across the world yet**, no human players. A realm at war only raids as `raid.js` already does (raiders appear at the window edge).
- Scenery towns are never razed (a siege of walls is not in the engine); the "obliterated town rebuilds at a normal pace" rule is approximated by the garrison regrowing.
- A tributary town cannot be raided by other realms yet; it cannot be lost; no revolt, no garrison to station.
- Garrison men of towns whose chunk is asleep are not simulated (they wait in their chunk record, like camp bandits); a half-fought garrison does not heal while asleep.
- Capture and garrison work inside the active window only; sailing to a port town works like any other walk.
- Conscripts appear at the town (not at your village); walk them home like any group.
