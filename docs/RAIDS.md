# Raids on the home village (roam world, slice D2)

Design: `docs/OVERWORLD_DESIGN.md` "Reference points" (Clash of Clans meta: the village is home and others can raid it), "Pacing" (peaceful start), "Raiding and defence details"
(defend with the walls, gates, towers and stakes you can already build), `docs/DIPLOMACY.md` (who is at war with you).
Code: `ios/WebGame/raid.js` (`PE_RAID`: the clock, the sources, the live raiders, the warning, the report card, save), `ios/WebGame/home.js` (`PE_HOME.raidResolve`, the pure resolver, and
the tuning defaults `PE_HOME.RAID_K`). Tests: `tests/unit/raid.test.cjs` (the resolver), `tests/test_roam_raids.py` (the whole feature in the browser).

The feature in one line: after the grace, a bandit camp you know of (or a realm that is at war with you) sends a small, telegraphed raid at your village; if you are there it is a real
fight, if you are away a pure function settles it and you get one calm report when you come back. Losses are small and capped, nothing is ever deleted, nobody is eliminated by a raid.

## Who raids
- **Bandit camps** that are not cleared and that either your units have SEEN (`PE_RENC.seen`, includes the pacing model's "first camp seen") or lie within `raidReach` cells of home
  (default 30 cells = about 120 km; one cell is 4 km). The camp's tier is the tier it has today (by distance from home).
- **Realms at war with you**: every realm whose stance you set to Enemy (`PE_DIPLO.atWar`). The raid comes from that realm's nearest discovered town; its tier is by distance
  (`1 + floor(cells / 65)`, 1 to 4). Neutral and Ally realms never raid. With the current rules no AI realm is Enemy unless you set it, so for most players the early raiders are bandit camps.
- Cleared camps do not raid (clearing a camp is also defence). A camp that regrows can raid again.

## When
- Never during the grace period. The grace is the pacing model's (`PE_RENC.grace()`: it ends at the earliest of the cap `PE_OW.tune.graceMin`, `graceAfterCastleMin` after the Castle Age,
  or the first camp seen). `raid.js` asks ONE function, `graceOn()`: `PE_ROAM.graceActive`, then `PE_OW.graceActive` (a shared helper, if one is ever added), then `PE_RENC.grace()`, and as the last
  fallback the plain clock `time < graceMin x 60`.
- While the grace lasts the next roll is pushed forward (`raidIntervalMin` from now), so the first roll comes `raidIntervalMin` (x a seeded jitter of 0.85 to 1.15) after the grace ends.
- A roll every `raidIntervalMin` game minutes (default 6). The roll succeeds with probability `P = clamp(raidPBase + raidPAge x (Age - 2) + raidPPop x pop, 0, raidPMax)` = 0.3 at the Feudal Age,
  +0.1 per Age, +0.0015 per population, at most 0.85. **The very first roll always succeeds** (`raidFirstP` = 1), so a new player meets exactly one raid early, on purpose.
- At most ONE raid is active. After a raid (live or sim) there is a cooldown of `raidCooldownMin` (8) minutes; the next roll is at the end of the cooldown.
- Game time only: the clock is the engine's `time`. Nothing is simulated while the app is closed or while the Map is open (the game is paused). A raid on its way is saved with times relative to the
  clock, so it resumes where it was.
- Seeded and deterministic: every random draw is `hash(world seed, what, index)` (`PE_OW.econ.tune.seed`), never `Math.random`; the same world and the same game timeline give the same raids.

## The telegraph (always, before anyone arrives)
- Warning phase `raidWarnSec` (75) plus 0 to 30 seeded seconds, so at least 75 s before arrival.
- A toast with the direction and the ETA: "Bandits approach from the east, about 1 minute" (realm raids: "Raiders from <realm> approach from the south, about 2 minutes").
- The existing **horn cue** (`sfx('horn')`), nothing new.
- A chip under the minimap, in the same strip as the Back to group / walk chip: "Raid in 1:39", then "Raiders: 3" while they fight. (The chip `#roamChip` shows a small `#roamRaid` span; the
  HUD loop in `roam.js` keeps it visible while a raid is active.)
- On the minimap: a dashed red line from where the raiders set out (`raidStartDist` = 48 tiles out, in their direction) to the village and a pulsing red dot that moves along it with the ETA
  (on the rim when out of the circle).

## What raids bring
- **First raid: always tier 1, 3 to 6 weak men** of the camp's roster (the weakest first). Raid 2 is at most tier 2. Later raids: tier of the source, capped by your Age (Age II caps at 2, III at 3, IV at 4).
- **Power**: a unit's power is `sqrt(hp x atk / cdr)` from `DEFS` (man-at-arms 29, archer 14, pikeman 19, knight 46). The wanted strength is the full roster of that tier x `(1 + raidAgeMul x (Age - 2))`
  x `(1 + raidPopMul x pop)`, but **never more than `raidMaxStrength` (1.25) x max(your defence value, `raidMinDef` 30)**. The roster is filled with the weakest men first up to that budget, at least
  `raidMinMen` (3), at most 6 for the first raid and `raidMaxMen` (40) later. So a player with almost nothing at home gets a raid of 3 weak men, never a wave they cannot answer.
- A village with real defences gets a stronger raid (up to 1.25 x its defence), so the pressure grows with the player.

## Defence value
`D = (tc ? raidTcBase : raidTcBase / 2) + min(raidWallCap, walls x raidWallV + gates x raidGateV + stakes x raidStakeV) + towers x raidTowerV + castles x raidCastleV + garrisoned men x raidGarrisonV
+ the power of every soldier at home` (defaults: 30, 0.6 / 1 / 0.3 per piece capped at 24, 14, 50, 3). Only things within `raidDefR` (45) tiles of the home Town Center count (live in the window or
asleep in dormant chunks; scouts and marching parties elsewhere do not). Villagers add nothing; garrisoned villagers do through the garrison term.

## At home (the village is in the active window): a live fight
- At the arrival time the raiders spawn as real team-1 units at the window edge, on the side of the source (as far from the Town Center as the window allows, at least 14 tiles when it can),
  stance aggressive, attack-moving to the nearest of your economy buildings (farms, houses, camps, market; the outlying ones are met first), else the nearest building that is not a stake line.
  Standard fog and combat code: your soldiers, walls, gates, towers, the Town Center's arrows and garrisons all work as in any fight. Idle raiders are re-targeted every 3 s.
- **First two raids (`raidSafeRaids`)**: raiders never choose villagers as targets (`acquire` skips them), and no building of yours can drop below `raidHpFloor` (20%) of its hit points (the blow is cut in
  `damage`, `PE_RAID.floor`). **In every raid** the Town Center never drops below 25%: a raid never destroys it.
- Ends: all raiders dead = repelled, bounty `min(raidBountyMax 120, round(power x raidBountyPerPower 0.8))` gold (a floating "+N gold" and a toast). Or after `raidLiveMaxS` (150) live seconds the
  survivors withdraw with the capped loot of `raidResolve` for the survivors (no extra building damage: what they did live is already on the buildings).
- If you leave the village mid-fight (the window moves away), the live raiders are removed and the rest is settled by the sim with the survivors. A raider is never left asleep in a dormant chunk.

## Away (the village is off-screen): the sim, `PE_HOME.raidResolve(defence, raid, tune)`
A **pure function** (no engine state, no randomness; inputs sorted by id/key so list order never matters; only `DEFS` is read for unit power).
`defence = { tc, walls, gates, stakes, towers, castles, garrison, soldiers {type: n}, gold, buildings [{id, type, hp, maxhp, d}] }` (`PE_RAID.defence()` builds it from the live and the dormant village),
`raid = { n, roster {type: n} }`. `ratio = raid power / defence value`.

| ratio | outcome | what happens |
|---|---|---|
| `< raidRepelRatio` (0.9) | **repelled** | the raiders are destroyed, bounty `min(120, power x 0.8)` gold, nothing lost |
| `< raidBreachRatio` (1.6), or any ratio in raids 1 and 2 | **partial** | stolen gold `min(stock, floor(stock x pct), cap)` with `pct = raidLootCapPct x (0.3 + 0.7 f)` (up to 15%) and `cap = raidLootCapGold x (0.3 + 0.7 f)` (up to 250), `f = (ratio - 0.9) / 0.7`; 1 to 2 buildings damaged by 25% |
| `>= 1.6` from raid 3 on | **breached** | up to `raidBreachPct` 25% and `raidBreachGold` 450 as `ratio - 1.6` goes 0 to 1; 2 to 5 buildings damaged by 40% |

- "Stockpile max": there is no stock ceiling in the engine, so the percentages are of the CURRENT gold; the absolute caps (`raidLootCapGold`, `raidBreachGold`) are what bound a rich player. Gold never goes negative.
- Damaged buildings are the outlying ones first (farthest from the Town Center); only economy buildings (farms, houses, wood yards, mills, mining camps, markets, barracks, stables, siege workshops)
  are hit, never the Town Center, walls, gates, stakes, towers or castles; hit points never go below `raidHpFloor` (20%) of the maximum. **The sim never deletes a building, kills a villager or a soldier.**
- Monotone: more defence never worsens ratio, outcome, gold stolen or buildings hit; a bigger raid never does better (`tests/unit/raid.test.cjs`).
- Breaches are rare by design: the raid is planned at no more than 1.25 x your defence, so only a defence that shrinks between the roll and the arrival (a marching army, a lost fight) can push the ratio over 1.6.
- The sim applies at the arrival time (`arriveAt`). The result is stored; when you come back (the Town Center is in the window again: the Home button, Back to group, walking in) you get ONE toast
  ("Raid on your village: repelled" / "103 gold lost, 1 buildings damaged") and one small report card (top left, 236 px, not a modal) with the outcome, the gold and the buildings and a **View** button that
  focuses the village (the card closes after 20 s or with the x). No sound beyond the horn of the warning. Raids at home (live) show only their toasts, no card.

## Storage
- The roam sidecar `pe_roam_v1` gets `rd` (`PE_RAID.exportState`): `{ v, n (raids launched), rolls, next, cd, hist (last 5: n, t, src, tier, men, out, gold, bounty, dmg, mode), rep (the report not shown yet), act (the raid on its way: n, src, tier, roster, men, power, dir, mode, total, warnIn, liveIn, ids) }`
  with all times relative to the game clock. An old save has no `rd`: a clean state. Raiders themselves are ordinary team-1 units in the SaveV1 snapshot; after a reload they are re-tagged from `act.ids`.
- The sidecar is the only place: dormant records never hold raiders (see above), so the dormant format is unchanged.

## Tuning keys (`PE_OW.econ.tune.raid<Key>`, defaults in `PE_HOME.RAID_K`)
`raidEnabled` true (false: no new raid, one on its way is cancelled), `raidIntervalMin` 6, `raidWarnSec` 75, `raidCooldownMin` 8, `raidReach` 30, `raidFirstP` 1, `raidPBase` 0.3, `raidPAge` 0.1, `raidPPop` 0.0015, `raidPMax` 0.85,
`raidMaxStrength` 1.25, `raidMinDef` 30, `raidMinMen` 3, `raidFirstMaxMen` 6, `raidMaxMen` 40, `raidAgeMul` 0.15, `raidPopMul` 0.005, `raidSafeRaids` 2, `raidTcBase` 30, `raidWallV` 0.6, `raidGateV` 1, `raidStakeV` 0.3, `raidWallCap` 24,
`raidTowerV` 14, `raidGarrisonV` 3, `raidCastleV` 50, `raidDefR` 45, `raidRepelRatio` 0.9, `raidBreachRatio` 1.6, `raidLootCapPct` 0.15, `raidLootCapGold` 250, `raidBreachPct` 0.25, `raidBreachGold` 450,
`raidBountyPerPower` 0.8, `raidBountyMax` 120, `raidHitPartial` 0.25, `raidHitBreach` 0.4, `raidHpFloor` 0.2, `raidLiveMaxS` 150, `raidStartDist` 48.
A key of the wrong type is ignored. There is no raid toggle in the pause card (not needed): `raidEnabled` is a table knob only.

## Hooks in the shared files (one line each)
`roam.js`: `PE_RAID.tick()` in `R.tick`, `rd` in the sidecar and its restore after hydrate, `PE_RAID.reset()` on a fresh start, the chip span. `endless.js`: `PE_RAID.mmDraw` at the end of the minimap draw.
`index.html`: `raid.js` script tag, `acquire` skips villagers for the first raids' raiders, `damage` cuts a blow to a building at its floor. `lang_es.js`: the Spanish lines.

## Spain: Saracen raiders (`saracen.js`, `PE_SARACEN`)
Iberian villages (Spain, Portugal; regions 12-15) also meet SARACEN RIDERS from the south: late Feudal (`saracenLateFeudalMin` 12 min or the Castle Age) to the Castle Age, the first raid always (the first raid of an Iberian village waits for it), later `saracenShare` 0.6 of the rolls, the rest the camps.
The hooks in `raid.js` (one line each, like the Vikings'): `PE_SARACEN.tick()`, the roll (`PE_SARACEN.mode(i)`: hold / sx / camp), `launchSx` (the same `plan()`, arrival, fight and resolver), a shorter live window (`a.sx.live`, 90 s) and a ride away before the withdrawal (`PE_SARACEN.flee`), the raiders leave villagers alone no more (`spare`), `PE_SARACEN.liveTick` (keep out of a tower's reach) and `covered` in `target()`, the chip ('Saracens in'), the minimap marker, the report card (herald, 'Repelled by towers / archers'), `sx` in the raid export. `index.html`: the script tag, `damage` (the first raid wounds villagers, never kills: `PE_SARACEN.floorU`), `drawStandards` (the Almoravid herald for the live raiders). `roam.js`: sidecar `sx`, the chip class. `diplomacy.js`: the pseudo-realm row.
Tuning `PE_OW.econ.tune.saracen<Key>`: `Enabled` true, `Share` 0.6 (or `raidSaracenShare`), `LateFeudalMin` 12, `MaxAge` 3, `FirstRaidLethal` false, `WarnSec` 75, `WarnJitterSec` 15, `LiveSec` 90, `FleeSec` 6, `FirstMinMen` 3, `StartKm` 60, `EnemyFirstMin` 3, `EnemyIntervalMin` 8.
Counterplay: archers (range 5.5 against 4), towers (the riders keep out of their reach), stakes, garrisons and walls; melee alone cannot catch the riders and the raid ends by the withdraw timeout. Full rules in `docs/OVERWORLD_DESIGN.md` "Spain: Saracen raiders".

## Age scaling (owner, 2026-11-22; `enemyage.js`, docs/ENEMY_REALMS.md "Age scaling")
A raid is of the FULL enemy age (the tier of its camp is only a distance): from the 3rd raid on its tier is at least 2 in the Castle Age and at least 3 in the Imperial one (still `min(.., Age)`; the first two raids are as before), its roster is the table of that age (Castle: knights, mounted archers, more pikemen; Imperial: more of them, plate men-at-arms, arquebusiers for spa / por / hre / ita), the raiders are men of that age (`AGE[1]`: Long Swordsmen, Crossbowmen, the +10% / +20% HP of the light cavalry, the team-1 stat layer for knights and pikes, the Chevalier / Halberdier / Plate / Arbalester upgrades in the Imperial Age), and the budget is `raidMaxStrength` x 1.0 / 1.1 / 1.2 x `enemy_strength_mul` (still x max(defence, minDef), so a raid is never stronger than 1.25 / 1.375 / 1.5 x what you defend with). The away resolver multiplies the raid's power by `pm` = 1.00 / 1.11 / 1.22. A raid of a realm at war with at least 6 men brings a ram (Castle, tier >= 2) and from the Imperial Age a mangonel (tier >= 3). Vikings and Saracens keep their rosters (Viking raids stay axemen + the Berserker's own buff; the Saracens stop after the Castle Age as designed) and only meet the same team-1 age. Remote config `enemy_age_scale` 0 restores the old behaviour. Hooks in `raid.js`: `plan()` (tier floor, roster, budget, siege, `pm`), the two `raidResolve` calls and the save (`pm`); `home.js raidResolve` reads `raid.pm`.

## Deferred (not in this slice)
- AI armies marching across the world map to YOUR village: raiders appear from the edge of the window for the time being (their travel is the telegraph's ETA).
- Realm towns that you can raid back (the realm source has no town of its own to destroy; Enemy realms only send raids), tribute and soldiers from conquered towns, human players raiding asynchronously.
- Building destruction and villager losses in later raids (the sim only damages; a live raid after the first two can destroy normal buildings but never the Town Center), repairing buildings (villagers repair as
  they do today), unit losses in the sim.
- A raid toggle in the pause card, raiders that bring siege, naval (Viking) raids (`docs/OVERWORLD_DESIGN.md` Viking notes), a raid log screen (the history of the last 5 is kept in the state).
