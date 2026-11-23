# Difficulty levels and the adaptive multiplier (roam world; owner, 2026-11-22)

The owner (a 1000-Elo AoE2 player) found the world too easy; newcomers should enjoy the same pace. So: **Easy / Medium / Hard**, chosen before the world starts and changeable in Settings, plus a hidden **adaptive** multiplier that drifts with the player's skill. Everything is in `ios/WebGame/enemyage.js` (`PE_ENEMY`, one table `LEVELS`); the control is `ios/WebGame/difficulty.js` (`PE_DIFF`).

## The table (`PE_ENEMY.LEVELS`)
| Key | Easy | Medium (the default, = docs/ENEMY_REALMS.md "Age scaling") | Hard |
|---|---|---|---|
| `strength` (counts of a force, the raid budget) | x0.6 | x1 | x1.5 |
| `ageOff` (enemy age against yours, min Feudal; hamlets and tier-1 camps keep their one-age backwater lag on top) | -1 | 0 | 0 |
| `ahead` (towns and camps of tier 3+ field the NEXT age when you are Castle+) | no | no | yes |
| `garMul` (garrison size) | x0.7 | x1 | x1.3 |
| `stat` (the per-age stat layer: HP / attack of knights, pikes ...) | none | +10% / +20% HP, +1 / +2 attack | x1.5 of that |
| `raidFreq` (raid probability per roll) | x0.6 | x1 | x1.35 |
| `firstRaidMin` (the first raid roll is this much later) | +6 min | 0 | 0 |
| `warnAdd` (seconds on every raid warning: D2 raids, Vikings, Saracens; never under 20 s) | +30 | 0 | -20 |
| `siege` (ram / mangonel count of the big realm raids) | none | x1 | x1.5 |
| `regrow` (garrison regrow time: Hard reinforces faster) | x1.3 | x1 | x0.7 |

Remote config stays a global multiplier on top: `enemy_age_scale` (0 = the old Feudal behaviour, everything off) and `enemy_strength_mul`. A level never changes the Vikings' or Saracens' themes, only their warning times. **Not implemented:** "slower / faster AI reaction": the open world has no AI base (the camps are neutral units on a defensive stance, the raids are scheduled), so there is nothing to slow down; reinforcement speed is the garrison `regrow` row. Camps' own regrow (roamenc.js) is not scaled yet.

How a level reaches the game: `X.mul()` = remote `enemy_strength_mul` x adaptive x `strength` (counts, raid budget); `X.mulG()` = remote x adaptive (garrison size, with `garMul`); `X.age()` = your age + `ageOff` (also drives `AGE[1]`, so Easy enemy men are Feudal men); `X.effAge` adds `ahead`; `raidFreq`, `firstRaidSec`, `warnAdd` are read by `raid.js`; `hpAt` / `atk` multiply by `stat`; `addSiege` by `siege`; `PE_REALM.regrowDue` by `regrow`.

**A change takes effect for the NEXT raids, garrison / camp spawns and age rosters.** Nothing on the map is reset: men already standing keep their roster and HP (the sync does not bump HP when only the level changed).

## Adaptive (`PE_ENEMY.adaptive()`, `DF.mul` in [0.7, 1.35])
A hidden multiplier on top of the level (strength, garrison size, raid frequency). Every 5 game minutes `adaptNext` takes the player's skill signals (`X.signals()`, each in [-1, 1] or none) and moves the multiplier:
- **raid**: outcomes of the raids since the last update (repelled +1, partial 0, breached -1; `PE_RAID.history()`),
- **eco**: villagers against a par for the minute (6 + 1.5 per minute, at most 70),
- **age**: your age against a par (Castle by minute 14, Imperial by 30; 0.6 per age of difference),
- **idle**: idle villagers as a share of all (more than a quarter idle is negative).
Weights raid .35, eco .3, age .2, idle .15 over the signals that exist. skill = weighted mean; score = 0.7 x score + 0.3 x skill (smooth); target = 1 + 0.35 x score clamped to [0.7, 1.35]; the multiplier moves **at most 5% per update** toward it; when the skill is about neutral (or there is no data) it **decays 0.02 toward 1.0**. A skilled player drifts up to 1.35, a struggling one down to 0.7. Not used (no counter exists in the game): kills against losses in the last fights.

**Default:** adaptive ON for Easy and Medium, OFF for Hard unless the player switches it on (`DF.ad` null = the level's default, true / false = chosen by hand).

## UI
`PE_DIFF` draws three chips (Easy / Medium / Hard; "Relaxed: smaller, slower enemies", "Balanced", "For veterans: elite, fast enemies") and an "Adaptive: On / Off" toggle: on the **kingdom picker before the world starts** (`civpicker.js` mounts it; default Medium + Adaptive; the last choice is remembered in `localStorage pe_diff`) and in the **Settings (gear) card** (`#pmDiff`, roam world only, with a small badge such as "Hard · Adaptive"). Spanish: Fácil / Normal / Difícil, Adaptativa (`lang_es.js`). Remote-config kill switch `difficulty_ui` (default on): off = no chips, Medium, no adaptive.

## Saved
Roam sidecar key `df` = `{v, level, ad, mul, score, t (seconds since the last update), rn (last raid number seen), hist}`; an old save has none: Medium, adaptive, multiplier 1. A new world starts from the remembered choice. Telemetry: no hook for v2 aggregates was added (no new raw events); the level and the multiplier are readable from the sidecar for a later aggregate.

## Measured (tests/test_difficulty.py, WebKit on the Spark, 3 seeds, empty arena far from home)
An age-matched player army (Imperial: with the four upgrades) of 1.0x and 1.5x the Medium camp's men, against the tier-3 French camp of each level, both sides attack-moving; a win = the larger share of its men standing:

| Player age | Level | camp men | army 1.0x | army 1.5x |
|---|---|---|---|---|
| Castle | Easy | 10 | 3/3 (8, 8, 5 of 10 left) | 3/3 (12-13 of 15) |
| Castle | Medium | 21 | 0/3 | 3/3 (3-22 of 32) |
| Castle | Hard | 41 | 0/3 | 0/3 (25-33 of 41 left) |
| Imperial | Easy | 13 | 3/3 | 3/3 (19-20 of 20) |
| Imperial | Medium | 27 | 2/3 | 3/3 (31-32 of 40) |
| Imperial | Hard | 41 | 0/3 | 2/3 |

Easy is a walkover for an equal army, Medium needs a bigger army or better play, Hard (a tier-3 camp is 41 men, one age ahead, x1.5 stats) is deliberately brutal at Castle. The Hard row is the one to tune first (`strength`, `ahead`, `garMul`) if veterans find it too much.

## Hidden local rating (Phase 0 of docs/RATING_SYSTEM.md; `ratinglocal.js`, offline only)
A Glicko-2 rating of the player against the world's enemies feeds the adaptive multiplier in two ways, both only once it is confident (8 rated events, RD <= 180): a NEW world starts at 1 + 0.35 x clamp(signal, -0.6, 0.6) instead of 1.0, and during the world the signal is a fifth input of `adaptNext` (`ADAPT.w.mmr` 0.2; `PE_ENEMY.mmrSignal()`). The Easy / Medium / Hard tables are untouched. The same rating drives ONE small suggestion line under the chips ("You have been winning easily: try Hard?", Switch / Not now) on the kingdom picker and in Settings, and a rank line in Settings. Remote key `rating_local` (default on): off = none of it, the old behaviour exactly. Details, constants and the opponent-strength table: docs/RATING_SYSTEM.md "Phase 0 status".

