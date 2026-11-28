# Imperial Age (IV): scoping document

Status: PHASE 0 BUILT 2026-11-21 (engine only, roam world, flag `IMPERIAL_ON`; see "PHASE 0 AS BUILT" in section 2); Phases 1-3 are scope only. The rest of the text below is the original scope (written before the build). No game code, no bakes and no Spark jobs
were run to write it. Numbers come from the code in `ios/WebGame/index.html`, the run logs on the Spark (`~/medieval/art/out/*/`,
`~/wt/condottiero`, `~/trellis2/*.log`, read 2026-11-21) and the sprite dirs. Starting stats below are proposals to tune, not decisions.

Related: [CASTLE_AGE.md](CASTLE_AGE.md) (older Imperial notes, section "Imperial Age (IV): maybe later"), [OVERWORLD_DESIGN.md](OVERWORLD_DESIGN.md)
("Italy civ plan", "Population and production"), [MONASTERY_RELICS.md](MONASTERY_RELICS.md).

## 0. Where the game stands today (what Imperial builds on)

- `AGE=[2,2]` (index.html:1008); Castle = 3. `civ(team,k)` reads `CIV[civ][k][AGE-2]` and clamps to the last value, so a third column
  (index 2) already works for any key. `CIV._all.swordsName/Atk/Cdr/Hp/Spd` already have a THIRD value (Two-Handed Swordsman, atk +4, HP +10,
  speed -0.2), unreachable today. `urng()` already adds `AGE-2` range, so age 4 gives +2 total on its own.
- One age-up exists: `DEFS.age` (800 f + 200 g, 100 s), a Town Center queue entry `{type:'age'}`; `ageStatus/tryAge/advanceAge/ageBanner`
  (2451-2480) are hard-wired to "Castle Age". The HUD pill `#pla` prints `III`/`II` (3479-3482). Hard `AGE>=3` / `<3` gates: 2462, 2679-2719 (AI),
  3385-3398 (build bar), 3479-3482 (HUD), 4215 (PELoad prefetch of the next age's sets), 5619 (queue completion), 6429 (campaign sets both to 3).
- `minAge` gating exists on DEFS (pike, hob, knight, stable, siege, castle, tc, ram...) and is enforced in `tryQueue`, `repQueue`, `startPlace`,
  `tryPlace` with the text "Needs the Castle Age" (hard-coded).
- Town Centers: buildable from Castle Age (275 w + 100 s). There is NO count limit today. Pop: `POP_MAX()` = 60 skirmish, 200 open world
  (`PE_OW.econ.tune.popMax`, may be 300). House +5, TC +5, Castle +10.
- There is NO research/tech system beyond the age queue entry, and NO Blacksmith, Monastery or University building in `DEFS`.
- `DEFS.treb` exists (`campOnly:true`, 150 HP, range 16, min 4, 8 s, bld x4, 200 w 150 g, 30 s), with `trebPose`, `siegeCombat`, `spawnStone`,
  `trebTarget`, AI behaviour and a canvas-drawn `drawTreb`; no baked sprites, no pack/unpack (TODO in the code), trained nowhere.
- Open-world villages reset `AGE[0]=AGE[1]=2` on entry (village.js:210, 303): check how the open world keeps the player's age (section 6).
- Art pipeline today (sets load lazily per unit type through `PELoad`; red is tinted at runtime from blue + masks, so only blue is shipped):
  bodies from TRELLIS.2 (NOT Hunyuan3D: `trellis_units_v1.sh`; the Hunyuan venv only runs the BiRefNet cut-outs, and `hy3d_body.py` is the older
  path with no timing logs), rigged and baked in Blender (`rig_body.py`, `rig_knight.py`, `rig_siege.py`, `bake_sprites.py`), 8 directions,
  clips idle 12 / walk 12 / attack 10 / death 12 frames. Buildings are 2D: one reference image each, matted and warped (`buildings_from_images.py`),
  no 3D model exists for any building.

## 1. PRIORITY AND SCHEDULING RULE

1. Imperial is the LOWEST priority work in the project. The open world (fun first) always wins, then Canopy ML research (absolute priority on
   the Spark), then everything else. If an open-world task and an Imperial task compete for the same agent, the Imperial one stops.
2. No Spark use by Imperial unless `spark-status` shows no research job, no FastH3 promo job and no open-world bake. Always: `~/bin/spark-claim`
   (as the Condottiero run did), `flock ~/fasth3_promo.lock`, `nice -n 10`, `~/bin/heavy` memory cap, own worktree under `~/wt/<unit>` (never
   `~/medieval`). Heavy builds stay off the Mac.
3. ONE unit at a time on the Spark (one GPU stage, one Blender bake). Image generation (agy/Codex) for the NEXT unit can run while the Spark
   is busy or idle; it uses no Spark.
4. Engine work (Phase 0) is behind a flag `IMPERIAL_ON` (default false in builds) so that nothing visible ships, nothing in the open-world
   path changes, and `index.html` merge conflicts stay small: all new code in ONE contiguous block ("Imperial Age") plus one-line hooks.
   Branch `feature/imperial-age` off the integration branch; rebase daily; never block an open-world merge on it.
5. Phases are independently shippable. Stop after any phase with a coherent game.

## 2. PHASE 0: engine-only Imperial Age (no new art)

Goal: AGE 4 is reachable and meaningful using ONLY existing sprites, so the whole rule set, UI and balance can be tested before any bake.

### Scope

| Item | Plan |
|---|---|
| Age ladder | `AGE` values 2..4. Replace `DEFS.age` by a table `AGEUP={3:{name:'Castle Age',t:100,cost:{f:800,g:200}},4:{name:'Imperial Age',t:120,cost:{f:1000,g:800}}}` (AoE II scale; 120 s instead of its 190 s). One generic `ageNext(team)`; `tryAge/ageStatus/advanceAge/ageBanner` take the target age. Queue entry stays `{type:'age'}`; the TC cannot train villagers while researching (existing rule). |
| Requirements to enter IV | a finished Castle, or a finished Stable AND Siege Workshop; button greyed with a tooltip listing what is missing (same `ageStatus` shape as Castle Age). |
| UI | HUD pill `IV` (new CSS class `iv`, gold-on-dark), progress fill while researching; banner "Imperial Age" + a sting (reuse `victory` sfx); TC button "Advance to Imperial Age 1000f 800g" shown at age 3, hidden at 4; texts "Needs the Imperial Age" in `tryQueue/repQueue/startPlace/tryPlace`. 6-8 new i18n strings (`lang_es.js`; es audit test). |
| Gating minAge 4 | `minAge:4` content: Condottiero, Trebuchet (Phase 3), the Imperial techs. Generic message by `minAge` value (replace the three hard-coded toasts). |
| TC count rule | OWNER CORRECTION 2026-11-21: Feudal 1 (the starting one; a second needs the Castle Age), NO limit from the Castle Age on (as many as 275 wood + 100 stone each afford; the 200 population limit is the practical cap). Supersedes the earlier 1/3/4 plan. |
| Pop limit | `POP_MAX()` unchanged: 200 in the open world (tunable to 300), 60 in skirmish. No engine change except a regression test; 200 needs about 4 TC (20) + Castle (10) + 34 houses, which the tests should check is reachable. Skirmish stays 60 (question 3). |
| Condottiero hook | Add `DEFS.condottiero` (starting stats: HP 130, atk 14, range 1.1, cd 1.2, speed 2.2, 80 f + 60 g, 13 s, `minAge:4`, `at:'castle'`, bonus x2 vs gunpowder: `hc`, `mhc`, `mhcf`, Portuguese arquebusier when it exists) and a per-age `CIV.unique` column, so `CIV.ita.unique=[null,null,'condottiero']` unlocks it at IV for Italy only (the Spanish `CIV.unique` hook, extended to three columns). The set `condottiero` is installed (2.1 MB) but its `<script>` tag is deliberately absent; Phase 0 adds the tag lazily and puts the unit on a dev/test roster until the Italy civ exists (like the Jinete). |
| Upgrades as stat-only | Add a minimal `TECH` table + research queue entries `{type:'tech:<id>'}` at EXISTING buildings (no Blacksmith exists). Starting list (all `minAge:4`, 60-100 s, one-time, per team): **Chevalier** (Stable; knight HP 180 -> 220, atk 14 -> 16), **Halberdier** (Barracks; pike HP 80 -> 95, atk 6 -> 8, keeps x3 vs knights), **Arbalester** (Barracks; crossbow atk +1, HP +5, range +0 (age already gives +1)), **Gendarmerie** (Castle; France/Italy/Spain: knight line atk +2, HP +30, name Gendarme), **Warwolf** and **Yeomen** (Castle; England; designed in CASTLE_AGE.md), **Imperial Castle** (automatic: Castle range 8 -> 9.5, i.e. `range:64 -> 90`). Automatic at the age (third `CIV._all` column, free): Two-Handed Swordsman (already coded), +1 archer range (already in `urng`). Optional: 3 economy techs (+15% gather rates). Costs 200-500 f/g each. |
| Placeholders for art | Chevalier/Gendarme = knight set with a small gold badge pip drawn under the health bar (and the Gendarme a lilies pip); Halberdier = pike set + badge; Arbalester = crossbow set + badge; plate man-at-arms = the existing `two_hander` set (sallet, brigandine; dirSet already returns it at IV); Trebuchet = the baked `trebuchet` set (`treb.js`; `drawTreb` is only the fallback while it loads). The badge is 10 lines in the unit draw path (`uname()` already differs, so key it on the upgrade name). |
| Roam enemies | In the roam world team 1 (camps, garrisons, raids) has the PLAYER's age (`AGE[1]` follows `AGE[0]` via `enemyage.js`: the civ's Long Swordsman / Crossbowman / Two-Handed rows apply to the enemy too), owns the Chevalier / Halberdier / Plate / Arbalester upgrades in the Imperial Age (`PE_IMP.grant` / `ungrant`) and a +10% / +20% stat layer on the lines without an age row (docs/ENEMY_REALMS.md "Age scaling"). Skirmish / campaign: unchanged. |
| AI | Levels 1-7: never advance (unchanged). Levels 8-10: `ageAt4` column (second age-up at 560/500/440 s, 1000f 800g discounted like `AIAGE`), builds a Castle, trains cavalier/halberd mix. Can be cut from Phase 0 if time is short (skirmish is not the priority). |
| Save / world | `save.js` already stores `age:[a,b]`; verify the load path accepts 4 and clamps garbage; village.js resets (210, 303) and the open-world player age persistence (section 6). |
| Not in Phase 0 | new sprites, Onager, Elite line (names only), campaign changes (campaign stays Castle Age), Blacksmith/Monastery/University. |

### Estimate: 22-28 agent-hours (3-4 working days of one agent), 0 Spark hours

| Work | h |
|---|---|
| AGEUP table + generic age-up, requirements, queue completion, banner | 3 |
| HUD pill/CSS/progress, build bar, toasts, i18n (6-8 strings) | 2.5 |
| `minAge` gating cleanup + Imperial roster/techs data | 2 |
| TC cap (place, button, AI, open world) | 2 |
| CIV third columns, `uname`/`dirSet` placeholder routing, badge pip, PELoad prefetch for knight/pike/crossbow | 3 |
| Condottiero hook (DEFS, `CIV.unique` column, dev roster, lazy script tag) | 2 |
| Tech system (queue entries, 7 techs, buttons, tooltips, save of researched set) | 5 |
| AI second age-up (optional) | 2 |
| Save/village/open-world age handling | 1.5 |
| Tests (below) | 4 |
| Balance pass with the headless sims | 2 |

### Files and tests to touch

- `ios/WebGame/index.html` (all above), `ios/WebGame/lang_es.js`, `ios/WebGame/save.js`, `ios/WebGame/village.js` (age reset), `ios/WebGame/overworld.js`
  and `roam.js`/`window.js` only if the open-world age is not persisted, `docs/CASTLE_AGE.md` + `docs/ROADMAP.md` (point at this file).
- New `tests/test_imperial_age.py` (age 3 -> 4 gating, cost, requirements, HUD `IV`, techs apply, Condottiero only for Italy at IV, castle range 9.5,
  save/load at age 4). Extend `tests/test_town_center.py` and `tests/test_tc_place.py` (cap 1/3/4), `tests/test_roam_popcap.py` (200/300 reachable),
  `tests/test_save.py` (age 4 round-trip), `tests/i18n/es_audit.cjs`, `tests/test_repeat_production.py` (repeat respects `minAge:4`),
  `tests/test_spain.py` (no regression in CIV rows). Per the repo rule: `canopy-ci run pre-merge` + a Terra review before any merge.

DONE when: a player can reach IV in a skirmish and in the open world; the pill, banner, build bar and toasts are right in EN and ES;
no TC limit from the Castle Age; Italy gets the Condottiero at IV and nobody else does; all 7 techs change stats and survive save/load;
all listed tests pass; `IMPERIAL_ON=false` leaves every existing test byte-for-byte unchanged.

### PHASE 0 AS BUILT (2026-11-21): `ios/WebGame/imperial.js` + one-line hooks

Built behind `PE_IMP.on()` (the flag `IMPERIAL_ON`): ON in the roam world and its village / battle instances, OFF in skirmish, campaign and the tutorial
(`window.IMPERIAL_ON = true | false` overrides it; a campaign mission is never Imperial). With the flag off every hook returns the old value.
All code is in `imperial.js` (loaded after the main script); index.html has only guarded hooks (`window.PE_IMP&&...`): `AGE` helpers (`ageR/ageN/ageMax/ageAdv`),
`tryAge`, `advanceAge` (`AGE[team]=PE_IMP.nextAge(team)`), `ageBanner`, the HUD pill, the build-bar `acts`, `tryQueue/repQueue/startPlace/tryPlace`
(generic Needs-the-Imperial-Age text, the Town Center cap, `unitOk`), the queue completion (`research:true` entries), `uatk / urng / mkUnit hp / shootR2 / uname`,
`dirSet` (now keyed on the civ's base names, so a renamed unit still picks its set) and the badge call in `drawUnit`. Also `save.js` (accepts age 2..4, `imp` in the
meta), `roam.js` (sidecar `imp`, merge on restore, reset on Start again) and `home.js` (a research finishing while the village sleeps).

| Item | As built |
|---|---|
| Age 4 | Castle -> Imperial: queue entry `{type:'age', total:120, to:4}` at a finished Town Center or Castle (the Feudal -> Castle pattern: HUD progress, villagers wait). Cost **1000 food + 800 gold**. Needs a finished **Castle, or a Stable AND a Siege Workshop** (live and dormant chunks). Pill `IV` (class `iv`), title Imperial Age, banner + `victory` sting, window event `pe:age` (`PE_IMP.onAge(fn)`), ES "Edad IV". Hotkey T. |
| Automatic at IV | The existing civ columns: Two-Handed Swordsman (`CIV._all.swords*` third value) and +1 range per age (`urng`). |
| minAge 4 gating | Generic text by `minAge` ("Needs the Imperial Age"); the upgrades, techs and `DEFS.condottiero` carry `minAge:4`. |
| TC cap | `PE_IMP.T.tcCap = {2:1, 3:Infinity, 4:Infinity}` (owner correction): no limit from the Castle Age; the Feudal Town Center is still gated by the Castle Age (`Needs the Castle Age`). The `Town Center limit: N` toast code stays but never fires with these values. |
| Upgrades (research at existing buildings) | **Chevalier** (Stable, 300 f + 200 g, 60 s, knight +40 HP +2 atk), **Gendarme** (Stable, 1300 f + 700 g, 90 s, after the Chevalier, civs with `CIV.<civ>.gendarme` = France, the Holy Roman Empire (Gothic Gendarme), Spain and Italy (owner 2026-11-22); England, Scotland and Portugal do not get it. +3 atk and +80 HP for France only (`UPG.gendarme.hpFr`, `hpOf`: every other civ gets the standard +50; the tooltip says French Gendarmes are tougher); France keeps its knight bonus against archers), **Plate Man-at-Arms** (Barracks, 400 f + 300 g, men-at-arms +25 HP +2 atk, name only, art = the Two-Handed set), **Arbalester** (Barracks, 250 f + 250 g, crossbowmen +5 HP +1 atk, not England). |
| Techs (7, stat-only) | Imperial Castle (Castle, castle range 64 -> 90), Yeomen (Castle, England, +1 archer range), Warwolf (Castle, England, +12 trebuchet atk), Bodkin Point (Barracks, archers +1 atk), Tempered Steel (Barracks, men-at-arms +2, pikes +1), Plate Barding (Stable, knights +25 HP, hobelars +20), Couched Lances (Stable, knights +2, hobelars +1). Costs 200-350 f/g, 50-80 s. |
| How stats change | A per-team layer `PE_IMP.eff[team][type] = {hp, atk, rng}`, never `DEFS` itself (the foe's and the AI's units keep their stats). Existing units (also the sleeping ones) get the HP at once, new units get it in `mkUnit`, attack and range are read by the hooks. Unit TYPES do not change (a Chevalier is still `knight`); `uname` gives the name. |
| Looks (owner 2026-11-21) | **Gendarme** = FULL STEEL plate harness (rider and horse barding) with a helmet PLUME in team colour; **Chevalier** = the intermediate (plate limb harness, helmet crest). Until the baked sets land (Phase 1, key names `cavalier` and `gendarme`) the engine draws a cached team-coloured plume (Gendarme, 14 px) or small crest (Chevalier, 9 px) at the rider's head over the knight sprite; `PE_IMP.knightSet(u)` picks the baked set by upgrade state as soon as `POCKET_EMPIRES_SPRITES.cavalier/gendarme` exist (wired in `dirSet`) and the overlay then stops. |
| Names | Knight -> Chevalier -> Gendarme follow the research everywhere: `uname` (panel header, queue, repeat), the Stable and Barracks buttons, and `DEFS[type].name` itself is a getter for knight / pike / swords / archer that returns the player's upgraded name (roster chips, the Attack sheet's Deploying header, tooltips); existing units are renamed in place, the foe's units keep theirs. ES: Caballero pesado, Gendarme. |
| Badge | One gold pip beside the health bar for an upgraded unit, a second blue pip for the Gendarme (`PE_IMP.badge`, drawn after the sprite). |
| Condottiero | `DEFS.condottiero` (HP 130, atk 14, 1.2 s, speed 2.2, 80 f + 60 g, 13 s, `minAge:4`, at the Castle), `BONUS.condottiero = x2 vs mhc / mhcf / cannon`, manifest tag `sprites/manifest_condottiero.js` added (86 KB; frames load lazily), `DIR_UNIT.condottiero`. It trains only for a civ listed in `PE_IMP.UNIQUE4` (`ita`, which does not exist yet): `unitOk` in `tryQueue` / `repQueue`, the Castle button the same. |
| Light cavalry by age (owner 2026-11-21) | Automatic, no research: `PE_IMP.T.lightCav = {3:{hp:10}, 4:{hp:20}}` (cumulative): the Hobelar (the starting scout included), Mounted Crossbowman, Mounted Longbowman and Jinete get +10 HP in the Castle Age and +20 in all in the Imperial Age, per team by its own age, existing units in place (`ageBump` from `aged`, sleeping ones too) and new units through `dHp` in `mkUnit`. Roam world only (flag). The panel reads the usual max HP. No per-civ numbers yet (Scotland's Border Reivers use the Hobelar line). |
| Scottish light cavalry (owner 2026-11-21) | `CIV.sco.lightCavAtk = [1, 2, 3]` (attack bonus by age 2 / 3 / 4) for the Hobelar and the other light cavalry, only for Scotland, existing and new units and the starting scout, through `dAtk` (so `uatk`, the panel and the tooltips show it). Roam world only (flag). |
| Siege upgrades (owner 2026-11-21, Siege Workshop, age 4) | **Onager** (700 f + 500 g, 60 s): the Mangonel throws SIX stones a shot (`UPG.onager.stones` 6, `.spread` 1.6 tiles, `.stoneDmg` 0.45 of the mangonel's damage each = about 2.7x one stone, the mangonel's splash 1.0, the same `spawnStone` projectile), +15 HP, +1 range, same cooldown; drawn 1.2x (`.scale`, baked sets) with steel-grey wheel rims and a rock pile as placeholder marks. **Elite Springald** (500 f + 400 g, 50 s): +15 HP, +4 attack, pierce 0.4 -> 0.5, +1 range. **Armoured Ram** (1000 food only, 60 s): +160 HP (380), arrow / bolt damage taken x0.4 on top of the ram's x0.2 (60% less), melee unchanged, speed -10%. All per team through the stat layer (`eff[team][type]`: `pierce`, `arrow`, `spd` keys; hooks in `urng`, `updBolt`, `damage`, `uspd`, the stone release in `updUnit`), existing units in place, names Onager / Elite Springald / Armoured Ram (Spanish Onagro, Springald de élite, Ariete blindado) in every label. Placeholder marks: a steel plate on the ram, a rock pile on the onager, a gold pip on the elite springald. |
| Halberdier (owner 2026-11-22) | An OPTIONAL Barracks research (300 f + 200 g, 60 s): converts existing pikemen to Halberdiers and trains new ones as Halberdiers, tuned as SHOCK infantry: +30 HP, +5 attack (80/6 -> 110/11), the pikeman's anti-knight bonus HALVED (x3 -> x1.5, `PE_IMP.bonusMul`), x1.5 against the other cavalry (Hobelar, Jinete, mounted shooters, Conquistador) and the archer classes (archers, Arquebusier), and the man-at-arms line (swords: long, two-handed, plate) deals x1.4 more to him. A player who skips the research keeps true pikemen. ALTERNATIVE for the owner to pick (one line): make the Halberdier a SEPARATE Barracks unit (65 f + 40 g, `minAge 4`, pikemen untouched, same bonus table), as built and then reverted in the history of this file. The Highlander and the HRE Doppelsoldner are different units (hooks only). |
| Berserker age scaling (owner 2026-11-22) | Viking Berserkers (mercenaries and raiders alike) grow with the WORLD's age (the player's): `PE_IMP.T.berserker = {3:{pct:10, atk:1}, 4:{pct:20, atk:2}}`: +10% HP and +1 attack in the Castle Age, +20% and +2 in the Imperial, no research, the hire price unchanged. Existing ones gain the HP in place on age-up (`bzBump`), new ones through `dHp` / `dAtk`. |
| Genoese Crossbowman (owner 2026-11-22) | Italy's Castle-trained unique unit, Castle Age (the Condottiero joins it at the Imperial Age): `DEFS.gcb`, set `genoese_cb` (manifest loaded lazily once the Italian civ has a Castle, `loadGcb`), table `PE_IMP.T.gcb`: 45 HP, attack 9, range 7.5 (+1 per age, `urng`), 2.6 s, speed 1.8, 60 food + 75 gold, 13 s; bolt x1.3 vs the armoured / cavalry classes (knight, Hobelar, Jinete, mounted shooters, Conquistador, men-at-arms); PAVISE: arrows and bolts (units and buildings) from the FRONT do x0.6 while he is braced (not moving); none while moving, from behind, against guns, artillery or melee (`PE_IMP.paviseMul` in `damage`, facing from `u.hd`). Hotkey Q at the Castle (Condottiero E). Unlock rule `PE_IMP.UNIQUE3 = {ita:'gcb'}`: Italy is not in the game yet, so it works the moment the civ lands (tests force `TEAM_CIV[0]='ita'`). Spanish Ballestero genovés. |
| Highlander (owner 2026-11-22) | Scotland's trained Berserker: the Lochaber-axe shock infantry. `DEFS.highlander` from `PE_IMP.T.highlander` = the Viking Berserker's 140 HP / 15 attack / 0.95 s / speed 2.8, 70 food + 60 gold, 12 s, trained at the BARRACKS from the CASTLE Age (the Scots are the infantry civ; `UNIQUE_BARRACKS = {sco:'highlander'}`, hotkey R). The same per-age buff as the Berserker (+10% HP / +1 attack in the Castle Age, +20% / +2 in the Imperial). Set `highlander` (being built); until it exists he wears the berserker set, else the man-at-arms set. Everyone else HIRES Berserkers as mercenaries (viking.js, unchanged); raiders keep them. Spanish 'Montañés de las Highlands'. |
| Arquebus research (Spain, owner 2026-11-21) | Castle, Imperial Age, Spain only, 450 food + 300 gold, 50 s (`TECH.arq`). Switches the Conquistador (`mhc`, and its dismounted form `mhcf`) to arquebus stats: cdr 3.4 -> 3.0 (`dCdr` hook in `ucdr`), ignite-to-shot lag 0.20 s (`PE_IMP.gunLag(u)` in the gun fire path), better aim through the per-team flag `PE_IMP.has(team, 'arq')` for gunacc.js (its arq tier, spa 0.82 against the hand cannon's 0.58; gunacc.js untouched). The Castle Age Conquistador is unchanged; he still dismounts to shoot. |
| Arquebusier (owner rule 2026-11-21) | An Imperial (IV) foot gunner trained at the **Barracks** (hotkey R) by the continental civs: `PE_IMP.ARQ.civs = spa, por, hre, ita` plus `CIV.<id>.arquebus = true` (set for Spain today; Portugal, HRE and Italy when they exist); NOT France (gendarmes and hand cannoneers), England or Scotland. `DEFS.arquebusier` derives from the hand cannoneer (`mhc` / `mhcf`, devspawn.js's dev copy): hp / atk from it, cdr 3.0 (Conquistador 3.4), `gunLag` 0.20 s, speed 2.2, 60 wood + 85 gold, 14 s, `minAge 4`; same gun code path and bonus row as the hand cannoneer. Set key `arquebusier`: `sprites/manifest_arquebusier.js` is added lazily the first time a civ that can train him is in the Imperial Age. Spanish label Arcabucero. Accuracy belongs to gunacc.js's per-civ table (not touched). `unitOk` blocks every other civ and any age below IV, also for script calls. |
| Save | SaveV1 meta `imp` as `[team 0, team 1]` (a flat list is an old save and lands on team 0; age 2..4 accepted by the validator) and the roam sidecar `imp`; an old save has none and loads with nothing researched. A village / battle instance reads the sidecar and writes back what it researches. |
| Trebuchet | Trainable at the Imperial Castle (`DEFS.treb.at='castle'`, `minAge 4`, `campOnly` dropped, 200 w + 150 g, 30 s): the existing canvas-drawn engine (`drawTreb`) and its siege code; no pack / unpack yet (Phase 3). `spawnStone` adds the Warwolf bonus. |
| Hotkeys | `T` advances (TC and Castle), `W` Trebuchet, `Q` Condottiero; every research has its own key per building (A S D F Z X). |
| AI | No change (levels 1-10 never reach IV). |
| Spanish | `ES` entries are in `imperial.js` itself (merged into `window.ES` at load); names, tooltips, toasts, the pill. |

Tuning keys: `PE_IMP.T.age` (cost, t), `PE_IMP.T.tcCap`, `PE_IMP.T.condottiero`, `PE_IMP.UPG.<id>` and `PE_IMP.TECH.<id>` (`cost`, `t`, `eff` by unit type with `hp / atk / rng`, `req`, `civ`).

Not built yet (stays as planned): sprites for the Chevalier / Gendarme / Halberdier / Plate / Arbalester (Phase 1: placeholders are the knight / pike / two-hander / crossbow
sets with the pips), stone buildings (Phase 2: `buildingSprite` swap), a baked trebuchet with pack / unpack (Phase 3; the canvas figure is trainable now),
AI ageing for levels 8-10, the Italy civ itself (the Condottiero hook waits for it), the PELoad age-up prefetch of the knight / pike / crossbow sets, Imperial in skirmish and
campaign (flag off), the 3 optional economy techs. Tests: `tests/test_imperial.py` (plus test_town_center, test_tc_place, test_repeat_production, test_roam_world, test_roam_age,
test_continue, test_errors, `node tests/unit/run_all.cjs` rerun).

## 3. PHASE 1: Imperial units (the baking cost)

### Real pipeline timings (from the Spark logs)

| Stage | Observed | Notes |
|---|---|---|
| View cut-outs (BiRefNet) | 57-107 s | per unit |
| TRELLIS.2 shape | 251-271 s (infantry, rider, hobelar); 301-625 s (siege engines) | 40k faces |
| TRELLIS.2 texture+merge | 202-228 s PER TEAM; 306-434 s for engines | blue + red = about 7 min for infantry; blue only about 3.6 min |
| Skin recolor | 7-21 s | |
| Rig (Blender) | 312 s (longsword), 687 s (maa v5), 2079 s (two_hander, with probing) | typical 5-12 min, long when tuning props/clips |
| Bake (Blender, 8 dirs x ~46 frames) | Condottiero 336 s; crossbow 363 s; pike 432 s; hobelar 589 s; knight 675-680 s; longsword 1462 s and maa v5 1595 s (lock contention) | 5.6 min is the clean case; plan 6-12 min, 2 bakes per unit |
| Previews | 6-70 s (maa v5 952 s) | |
| Image generation | not on the Spark | agy quota is the real limiter (Condottiero refs sat waiting for quota) |

A unit with a NEW body: about 10-13 min GPU (TRELLIS) + 10-30 min rig + 2 x 6-12 min bake = 0.7-1.2 h of Spark. A unit that REUSES a body
(Condottiero style): rig + bake only, 20-40 min. Wall-clock with agent iteration is 2-4 times that.

### Unit table

| Unit | Base reused | What changes | New animations | Body gen needed? | Spark h (incl. 2 bakes) | Set size (blue + masks) |
|---|---|---|---|---|---|---|
| **Plate man-at-arms** (Imperial MAA = Two-Handed Swordsman line; look from `art/source/concepts/imperial/inspiration_plate_man_at_arms.jpeg`) | man-at-arms v4/v5 rig and clips | NEW body: closed sallet/armet with a horizontal visor slit, full white harness with fluted plates (breastplate, pauldrons with lames, couters, gauntlets, cuisses, poleyns), mail skirt, NO shield, NO tabard. Team colour moved to a sash + plume (mask) because plate has no cloth (question 2). Prop: two-handed sword (`greatsword` kind exists) | half-sword grip: idle with the blade point-down/forward held in both hands, walk carry, attack = a thrust and a pommel/cut combo (derive from the Condottiero two-handed chop clips: `derive_clip.py` curves, 10 frames 1.2 s), death = the v4 death. Left hand grips the blade (new hand-pitch curves) | YES (TRELLIS.2 `trellis_units_v1.sh`; 4 A-pose views from agy/Codex, 3-4 variants to pick) | 1.2-1.6 | 2.3 MB (368 frames, same as Condottiero/two_hander) |
| **Chevalier** (Knight -> Chevalier) | knight horse + rider seat rig + `rig_knight.py` combine + knight clips | NEW rider body: the 13th-century panel (flat-topped great helm, full mail, plate couters/poleyns, surcoat with team cloth); horse reused unchanged (team caparison already in the mask) or a cloth-only trapper | none (seated clips reused: gallop, rear attack, death) | rider only (TRELLIS 4 views, about 10 min); horse is NOT regenerated | 1.1-1.5 | 5.1 MB |
| **Gendarme** (France, and France-like civs; top tier after Chevalier) | same horse + same clips, shares the Chevalier rig/bake script (one run script, `RIDER=` switch) | NEW rider body: 14th-15th-century transitional plate over mail, visored bascinet, full plate arms, lance with lilies pennon; horse gets a plate chamfron + steel-trimmed caparison (texture/prop swap only, 10 min) | none | rider only (TRELLIS) | 0.9-1.2 (cheaper once Chevalier's scripts are tuned) | 5.1 MB |
| **Halberdier** (Pikeman -> Halberdier) | pike body and rig | Option A (recommended): same body, new prop `halberd` in `rig_body.py` (2.0 m ash shaft, axe blade, back spike, top spike, hook) + head swap by `recolor_glb.py`; Option B: new body in a sallet and brigandine (+0.3 h) | attack = a chop/thrust (derive from the two_hander overhead cut), brace/idle as the pike | A: no; B: yes | A: 0.5-0.7; B: +0.3 | 3-5.7 MB (pike is 5.7 MB because of the pike's long cell; a halberd is shorter, so smaller cell) |
| **Arbalester** (Crossbowman -> Arbalester; "small visual change") | crossbow body, rig and clips | prop swap only: bigger steel prod, windlass/cranequin at the stock, a team-coloured quiver sash; optional helm swap (barbute) by recolor. No new body | none (shoot + span clip reused) | no | 0.4-0.6 | 5.1 MB, or 0 MB if shipped as badge + tint only (recommended minimum) |
| **Condottiero** (Italy, IV) | DONE (commit 740bfd25): steel body, bastard sword on the shoulder, 368 frames | wiring only (Phase 0) | done | done | 0 (done in 336 s of bake) | 2.1 MB already in the bundle |
| Trebuchet | see Phase 3 | | | | | |

Not asked for, parked: Onager (re-skin of the mangonel, about 0.5 Spark h, +7 MB), Elite versions (stat-only), Doppelsoldner name.

### Order and sharing

1. **Plate man-at-arms** first: longest lead (image generation + the owner's own inspiration image), and it needs the new `greatsword`
   half-sword animation work that nothing else shares. Start image generation as soon as the owner approves; Spark use only after.
2. **Chevalier**, then **Gendarme** straight after on the same rig/combine/bake script (they share horse, clips, and scripts; only the rider
   body and the horse trapper differ). The Gendarme needs: the 14th-century rider body, the lilies pennon, the plate chamfron on the horse, and
   `CIV.fra` (and `ita`, `spa`) pointing at the Gendarme name/set (a `dirSet` branch like the sword line).
3. **Halberdier** (Option A) next: cheapest, exercises the new prop, no GPU body stage.
4. **Arbalester** last (optional; ship badge-only if time or quota is short).

### Estimate
Spark: about 4.1-5.6 h for the five new looks (best case 3 h, worst case 8 h with 3 bakes each and contention). Agent hours: about 18 (art direction,
image generation, picking variants, rig/prop code) + 5 (engine wiring of each set: `<script>` tags, `dirSet`, masks via `make_team_masks.py`,
`install_unit_sprites.py`, `quantize_sprites.py`, QA page) = 23 h.

DONE when: each set is installed with masks, loads lazily, the red team tints correctly, WebKit QA page (like `qa_sprites.py`) shows idle/walk/attack/death
in 8 directions, Chevalier and Gendarme look distinct from the Knight at game zoom, the plate man-at-arms reads as the inspiration image at 72 px, the
placeholder badges are removed for each unit whose set landed.

### Phase 1 art list additions (owner 2026-11-21)
Beyond the unit table above: **Onager** (a larger baked engine: steel-rimmed wheels, a big basket of rocks, a longer arm), **Elite Springald** (a small visual change to the springald set), **Armoured Ram** (a new ram set: a steel-plated roof and body), and the **Trebuchet** already planned in Phase 3. Keys for the sets: `onager`, `elite_springald`, `armoured_ram`; until they land the engine marks (above) stand in.

## 4. PHASE 2: stone buildings

### Which sets

Existing building sprites (14 manifest entries, all 2D, 0.1-0.8 MB each, 4.8 MB total): tc, barracks, stable, siege, castle, house a/b/(c unused), mill (+sails),
woodyard, mine, market, farm, tower, stonewall, gate, palisade (stakes).

| Building | Imperial variant? | Priority |
|---|---|---|
| Town Center | YES (the most seen: up to 4 of them) | 1 |
| House a, house b | YES (most numerous; the village reads as "Imperial" from the houses) | 2 |
| Barracks | YES | 3 |
| Stable, Siege Workshop | YES | 4 |
| Market | YES | 5 |
| Mill, Wood Yard, Mining Camp | optional (low visibility; Mill needs its sails overlay re-fitted) | 6 |
| Castle | NO for the first release (already stone); optional extra banners/barbican later | - |
| Tower, Stone Wall, Gate | NO (already stone) | - |
| Farm, Archer Stakes | NO | - |

Selection rule in code: `buildingSprite(b)` returns `<key>_imp` when `AGE[b.team]>=4` and `SPRM[key+'_imp']` exists, so every existing building of that
team changes look on age-up (AoE style), with fallback to the current sprite. Team colour through the existing building masks (`bldTinted`). About 2 h of
engine work, in Phase 0 if wanted (inert until sprites exist).

### How to produce them (decision)

The buildings are 2D images, not 3D models, so "retexturing existing 3D" is not available. Two options:
- (A, recommended) **image edit of the existing reference + `buildings_from_images.py`**. Feed each existing `art/source/buildings/gen/bld_*.png`
  (and the TC/mill sheets in `art/source/buildings/`) to the image model with the instruction "same building, same footprint patch, same camera and
  framing, rebuilt in cut stone: ashlar walls, arched windows, slate roof, stone chimney; 15th-century imperial Europe". The script then mattes (BiRefNet),
  finds the footprint corners (RANSAC), segments (SAM), warps and writes sprites + manifest. Spark cost per building: minutes at nice (matte and SAM are
  seconds each); the whole set under 10-15 min. Real cost = image-gen iterations to keep the footprint patch flat and the framing identical (corner
  detection fails on mismatched framing; `manual` overrides exist in `corners.json`), about 3-4 generations per building.
- (B) new 3D models + bake: weeks, no building has a 3D model; rejected.
- (C) 2D recolor of the current sprites to grey: cheap but reads as "same building, grey", not "more sophisticated"; only as a stopgap for Mill/Wood Yard/Mine.

### Estimate

| Subset | Buildings | Agent h | Spark h | Size |
|---|---|---|---|---|
| Minimal first release | TC, house a, house b, barracks (4 sprites) | 3-4 | under 0.3 | about 2.2 MB |
| Core | + stable, siege, market (7 sprites) | 5-6 | under 0.5 | about 3.4 MB |
| Full | + mill (+sails), woodyard, mine (11-12 sprites) | 8-10 | under 1 | 5-6 MB |

DONE when: age-up flips existing buildings of that team to stone in one frame without layout shifts (footprint anchors identical: `fp_cx/fp_cy/fp_w`
within 2 px of the Feudal sprite), tint works for both teams, no sprite is bigger than 0.9 MB, fog/selection/damage overlays line up, a screenshot comparison
of a Feudal and an Imperial village is attached to the PR.

## 5. PHASE 3: Trebuchet

### Art
**Done 2026-11-22:** the baked trebuchet set exists (art/source/trebuchet/README.md: owner's reference -> Codex frame views -> TRELLIS frame -> procedural arm / box / sling + the siege crew -> bake; clips idle / fire (impact at the stone's release) / wind / move / death) and `treb.js` draws it. Original plan: No baked siege art for a trebuchet exists. Existing siege sets: ram 192 frames (6.2 MB), mangonel 192 (7.3 MB), springald 192 (5.6 MB), bombard 384
(26.6 MB; big cells). They are engine + crew baked together from `run_siege_v1.sh` / `rig_siege.py` (engine from one TRELLIS shape 300-625 s + one texture
pass 300-430 s; ONE crew body shared by all engines, so crew is already available). Trebuchet adds: a new engine shape (A-frame, long arm, counterweight
box, sling), a hinged arm and sling in `rig_siege.py`, and crew clips for hauling/winding (crew reuse, new curves).
- Option A, full unit set: clips idle (set up), walk (packed, towed), attack (release: arm swing 190 deg, 0.9 s), PACK and UNPACK (2 new clips about 12
  frames each), death (collapse). 8 directions. Estimated Spark 2.5-3.5 h (shape+texture 15 min, rig 30-60 min, bake 20-40 min because of the large
  cell and 6 clips, 2 bakes), size about 10-14 MB (between the mangonel 7.3 and bombard 26.6).
- Option B (cheap, ship first): keep `drawTreb` (canvas, already shipped in code, arm animation, team pennon) for release 1 and bake later. 0 MB, 0 Spark.
Recommendation: B in Phase 3a (engine, 18 h), A in Phase 3b only if the owner still wants it after the open world ships.

### Mechanics (fits the existing siege code)
- `DEFS.treb`: set `at:'castle'`, `minAge:4`, drop `campOnly`; cost 200 w + 150 g, 30 s (as coded). It already rides `siegeCombat/trebTarget/spawnStone`,
  FULL damage to its own side (see "Trebuchet accuracy"), bld x4, range 16 (the one engine that outranges the Castle: Castle 9.5 at IV), min range 4, the AI behaviour in the CASTLE_AGE notes
  (holds position, picks the biggest clump, retreats from foes inside 4, held troops sally).
- NEW: pack/unpack state (`u.packed`, setup 2.0 s, pack 1.5 s; cannot fire while packed or move while set up; auto-unpack when ordered to attack in range;
  a pack/unpack order button). Engine hooks go in `siegeCombat` (the `d<=urng+0.12` branch) and `stepMove`. The AI treats unpack as part of its hold.
- Castle panel: the training button plus England's Warwolf research (scatter 1.5/0.5 tiles removed, target lead) from CASTLE_AGE.md.
### Trebuchet accuracy and friendly fire (owner, 2026-11-22)
Owner: "trebs should be pretty inaccurate but have splash damage. So they hit the radius of what you want, and if it's a building it'll hit, but if it's a unit it might miss or hit a different unit nearby", and "why is my treb not doing friendly damage?". Code: `ios/WebGame/trebacc.js` (pure model, `TREB_ACC` table, `TREB_RNG` seedable like `GUN_RNG`), hooked from `spawnStone()` and `stoneLands()` in index.html. The trebuchet is NOT a gun: gunacc.js (`GUNACC`, `artAdd/artMul`, the bombard's miss deviation) is not involved.
- **Scatter.** When the stone leaves the sling it is moved to a random point of a disc around the aim point (uniform over the disc, `r = S sqrt(u)`). `S` grows linearly with the distance of the aim point: `scatterMin 1.2` tiles at the minimum range (4) to `scatterMax 3.0` tiles at the maximum range (16); 2.1 at mid range (10). Only `DEFS.treb`: the Mangonel and the Onager's volley (`PE_IMP.volley`) still land exactly where they are aimed, and the bombard keeps its own model.
- **Splash** is unchanged: radius `DEFS.treb.splash` 1.3, damage `dmg x (1 - 0.4 d / R)`, buildings `dmg x bld` (4); it falls where the stone really lands, so the intended unit may take little or nothing and a different unit (enemy or friendly) nearby may take the hit. The ring / dust / shake at the landing point (`stoneLands`) already drew at `tx,ty`, which are now the scattered point.
- **Buildings.** A stone aimed at a building (`u.tp.b`, set in `siegeCombat`) is clamped: if the scattered point would leave the footprint more than `splash - 0.15` tiles away, it is pulled to the nearest footprint point, so every stone damages the building. A stone that falls a little off the wall still splashes whatever stands beside it.
- **Friendly fire.** `TREB_ACC.friendly = 1.0`: the trebuchet's own units and buildings in the splash take the same damage as an enemy would (it was 0.5 for every stone engine). The Mangonel, Onager and bombard keep 0.5 (`TREB_ACC.friendlyOther`). The first friendly hit of a fight shows a toast "Friendly fire!" ("¡Fuego amigo!"), again only after 25 s without one. A trebuchet still never picks a friendly target (`trebTarget` looks at enemies only); attack-ground at a friendly spot is the player's own choice.
- **Why the owner saw no friendly damage before.** The stone landed exactly on the aim point and only hurt things within 1.3 tiles of THAT point; the AI/auto targeting refuses a clump with friends within 2.65 tiles and a manual order aims at the enemy, so a friend almost never stood in the circle, and when one did it took half. Scatter now throws the stone up to 3 tiles off the aim, and a friend takes full damage.
- **Warwolf** (England) is unchanged in code: +12 trebuchet attack. The older plan below ("removes the scatter, leads moving targets") is not implemented; a per-team scatter multiplier would go on `TREB_ACC.scatterMin / scatterMax` in `trebacc.js` if the owner wants it.
- **Measured** (tests/test_trebuchet_accuracy.py, 200 stones, seeded, aim at a lone enemy swordsman 10 tiles away): the landing points fill the 2.10-tile disc (mean 1.40 = 2/3 of it); the target takes any damage in 36% of shots, a direct hit (at least 90% of a stone) in 4%, and on average 27% of one stone; with three enemies and three friends within about 1.3 tiles of it, a different unit than the target is hurt in 98% of shots, and friends take exactly the damage an enemy at the same spot would. Against a barracks 200 of 200 stones hurt it (94 of them were pulled back onto the footprint; none ended more than 1.14 tiles from it); a friend standing at the wall is hurt in 87 of 200 shots, one on the footprint in 47, one 5 tiles away in 0.
- **Siege ranges (owner, 2026-11-22: "trebs should outrange bombards by 2 tiles").** `DEFS.treb.rng` 16 (minRng 4) and `DEFS.cannon.rng` (Bombard) 14 (was 11; minRng 2.5), a gap of 2. Enforced in `urng()` (the only range read: attack reach, the Range line of the unit card, the Bombard's shot accuracy and sight all go through it): the Bombard's effective range is `min(base + PE_IMP.dRng + GUNACC.artAdd, trebReach(team) - TREB_OUTRANGE)`, with `trebReach(team) = DEFS.treb.rng + the team's PE_IMP treb range tech` and `TREB_OUTRANGE = 2`. The siege branch of `urng` gets no per-age +1 (that is for archers), so the only things that can lift a Bombard are France's artillery bonus (`T.ART_BONUS.fra.rng +1` in gunacc.js) and a future PE_IMP `cannon` range tech; nothing lowers a trebuchet (Warwolf is +12 attack, the Onager's +1 range is the Mangonel's, trebacc's scatter moves the landing point, not the reach). **Only France hits the cap**: its Bombard would be 15 and stays at 14 (its reload x0.90 and splash x1.10 stay); every other civ is at 14 uncapped. The campaign's French bombards (Formigny) now outrange the English line less (14 against a longbow's 7.5) but still far.
- Tests: `tests/unit/trebacc.test.cjs` (pure model), `tests/test_trebuchet_accuracy.py` (flight, splash, building clamp, friendly fire, toast, mangonel untouched, pipeline).

- Counter: arrows full damage, no melee defence, so men-at-arms and cavalry remain the answer; `isEngine` rules (no blood, never garrisoned) apply.
- Estimate (3a): pack/unpack 5 h, Castle button + training 1.5 h, AI use of the Castle-trained treb 2 h, Warwolf 3 h, sprite wiring (`DIR_UNIT.treb`
  loop like the other engines) 2 h, tests (`test_trebuchet.py`: range 16 vs Castle 9.5, pack rules, scatter, Warwolf) 3 h, balance 2 h = 18 h.

DONE when: a trebuchet trains at an Imperial Castle, sets up, outranges and razes a Castle, cannot fire packed, is outranged by nothing but is killed by cavalry,
the AI uses one, the Warwolf research removes the scatter, and (3b) the baked set replaces `drawTreb` with no frame hitch on a mid-range phone.

## 6. RISKS AND DEPENDENCIES

| Risk | Detail | Mitigation |
|---|---|---|
| Image-gen quota (agy / Codex) | Condottiero reference images were stuck "pending: agy image quota"; plate MAA, 2 riders and about 40 building images are needed (about 60-80 generations) | start with plate MAA + TC/houses; run image gen on idle days; Codex as a fallback; badge placeholders keep the game playable meanwhile |
| TRELLIS.2 time and flakiness | 4.3 min shape + 3.6 min texture per team is fine, but a bad A-pose view costs a full re-run; rider shapes are the fragile ones (the knight needed 6 rig passes) | only blue needs generating (red tinted at runtime); pick views by variant sheet before the GPU run; reuse horse + clips |
| Spark contention | research has absolute priority; the Spark was hung once by an OOM (11-19); rig and bake times doubled under lock contention (maa v5 bake 1595 s vs 336 s clean) | rules in section 1; one unit at a time; `spark-status` before each stage |
| Spark disk | `df -h /`: 3.7 TB, 3.4 TB used, 106 GB free, 98% full. Existing art: models 4.9 GB, out 4.0 GB, `~/wt` 6.3 GB (siege_v1 alone 1.8 GB). Imperial needs about 5-7 GB (about 0.6 GB per rider/infantry unit, about 1.8 GB for a trebuchet) | fits, but prune `~/wt/*` and old `art/out` bake dirs first; hourly `prune-build-junk` timer; never delete abliterated models |
| App size | see below | lazy loading does NOT shrink the download |
| Open-world age | village.js resets `AGE=2` on entering a village; the open world must keep the player's age (and the TC cap) across village entries and saves | decide in Phase 0 with `test_roam_*` coverage; owner open-world agent to confirm |
| `index.html` conflicts | one 7168-line file shared with open-world work | one contiguous Imperial block + `IMPERIAL_ON` flag + daily rebase |
| Balance | Chevalier/Gendarme/Two-Handed/Halberdier at age 4 against the AI levels 8-10 and the open-world raids, which never age up | AI keeps Castle Age except an optional ageAt4; headless sims after Phase 0 |
| Plate MAA vs Condottiero look overlap | both are full steel harness; the Condottiero has a parti-coloured tabard and a shouldered bastard sword | keep the plate MAA bare white harness, no tabard, half-sword grip; compare lineups at 72 px |
| Docs drift | CASTLE_AGE.md says "Chevalier" and "Imperial man-at-arms = Doppelsoldner/Two-Handed"; the owner now says Chevalier and a plate MAA with no shield | update CASTLE_AGE.md after owner OK (question 1) |

### App size growth (iOS build, and Android which copies the same dir)
Current web root `ios/WebGame` = 233 MB (sprites 162 MB, audio 66 MB, rest under 5 MB). Sets are blue + masks only (red is tinted at runtime).
Measured: infantry set 2.1-2.3 MB (368 frames); knight 5.1, pike 5.7, crossbow 5.1, hobelar 4.0, mxbow 4.3, jinete 10.2; engines 5.6-7.3 (bombard 26.6);
villagers 11.6 each; buildings 0.1-0.8 each.

| Addition | MB |
|---|---|
| Plate man-at-arms | 2.3 |
| Chevalier | 5.1 |
| Gendarme | 5.1 |
| Halberdier | 3-5.7 |
| Arbalester (or 0 if badge-only) | 0-5.1 |
| Trebuchet baked (Option A) | 10-14 |
| Stone buildings: minimal / core / full | 2.2 / 3.4 / 5-6 |
| **Minimal Imperial** (plate MAA, Chevalier, 4 stone buildings, vector trebuchet) | **about 10 MB (+4%)** |
| **Everything** (all units incl. Arbalester + Gendarme + baked trebuchet + full buildings) | **about 36-46 MB (+15-20% of the web root; +22-28% of sprites)** |

Flags: (1) Android: the game dir is copied into the APK/AAB assets; Google Play's base module limit is 200 MB download, and 233 MB of assets is already
past it if they are in the base module, so check how the current build ships it (Play Asset Delivery install-time or on-demand pack) before adding 40 MB.
(2) iOS has no hard limit at this size, but the store listing shows the install size; On-Demand Resources could hold an "imperial" tag. (3) The existing lazy
loading (`PELoad`: a set's frames are fetched as image objects the first time a unit of that type is trained or about to be, with an age-up prefetch of the next
age's sword/archer sets, and villager frames only when villagers exist) saves startup time and memory, NOT download size: files are in the bundle either way.
Add knight/pike/crossbow to that age-up prefetch list so the first Chevalier does not wait on the 6 s `typeReady` gate. (4) Prefer `quantize_sprites.py` on every
new set (the shipped sets are quantized) and keep cells tight (the pike/jinete sets are big because of oversized cells).

## 7. RECOMMENDED ORDER AND DEFINITION OF DONE

Total effort: about 86 agent-hours (Phase 0 26, Phase 1 23, Phase 2 11, Phase 3a 18 + 3b 8), about 8 Spark hours for units + 3 for the baked trebuchet,
about 1 Spark hour for buildings. Spread across idle slots that is 2-3 weeks of background work, with the first playable (Phase 0) in about 4 days.

| Step | Work | Gate before the next |
|---|---|---|
| 1 | Phase 0 engine (flag off by default) | tests green, sims sane, no diff with `IMPERIAL_ON=false` |
| 2 | Start image generation for the plate MAA and TC/houses in parallel (no Spark) | owner picks the plate MAA variant (a one-page picker) |
| 3 | Phase 1a plate MAA bake, Phase 2 minimal buildings (TC, houses, barracks) | each installed with masks and QA page |
| 4 | Phase 1b Chevalier, Gendarme | same |
| 5 | Phase 3a trebuchet mechanics with the vector figure | Phase 0 tests plus `test_trebuchet.py` |
| 6 | Phase 1c Halberdier, Arbalester; Phase 2 core/full buildings | optional |
| 7 | Phase 3b baked trebuchet | only if the owner still wants it |
| 8 | Flip `IMPERIAL_ON` for the open world, then skirmish; ES voices/strings check | `canopy-ci run pre-merge` + Terra review, owner on-device QA (no phone automation) |

Release rule: a "minimal Imperial" (Phase 0 + plate MAA + Chevalier + TC/houses/barracks + vector trebuchet, about 10 MB) is a complete, honest Imperial Age;
everything after it is a polish pass.

## 8. QUESTIONS FOR THE OWNER (only these; defaults apply if unanswered)

1. Gendarme: does it REPLACE the Chevalier for France/Italy/Spain at Imperial (free, automatic), or is it a further paid research after the Chevalier? Default:
   a Castle research after Chevalier, French-line civs only. Also OK to rename the docs' "Chevalier" to "Chevalier"? Default yes.
2. Team colour on the all-plate man-at-arms (there is no cloth): default a team-coloured sash + helm plume. OK?
3. Skirmish pop limit stays 60 (the 200/300 limit is the open world only)? Default yes.
4. Imperial in the campaign and in AI levels 1-7: stay Castle Age (default). Levels 8-10 optionally age up (default: yes, after Phase 0 sims).

## Owner answers (2026-11-21)
- Q1 (Gendarme): the CAVALIER upgrade comes FIRST (Knight -> Chevalier), and the GENDARME is a SEPARATE further purchase after it: research cost **1300 food + 700 gold** (French-line civs). DISPLAY NAME DECIDED LATER: 'Chevalier' (owner, 2026-11-21); 'Chevalier' survives only as the internal key / sprite set name `cavalier`.
- Q2-Q4: defaults stand until the owner says otherwise (plate man-at-arms team colour = sash + helm plume; skirmish pop limit 60 with 200/300 in the open world only; Imperial stays out of campaign/AI levels 1-7).
- Q1 extended (owner, 2026-11-22: 'Spain should [get the Gendarme], and historically maybe Italy too since they made the Italian armour'): the Gendarme research is now offered to France, the Holy Roman Empire, **Spain** (`CIV.spa.gendarme = 1` in index.html) and **Italy** (`CIV.ita.gendarme`). All keep the name Gendarme in English and Spanish (the repo has no civ-specific name for Spain or Italy; only the Empire is renamed 'Gothic Gendarme'), 1300 f + 700 g, +3 atk, standard +50 HP (France +80). The one baked `gendarme` set is varied per civ at runtime (knight_variants.js `CIV`, cache key = frame | civ | team colour): France bright steel + team-colour velvet + blue/white plume; **Spain** blued steel, crimson cloth with gold semy, short red and gold plume; **Italy** (owner reference art/source/gendarme_civs/italy_reference.png, internal) the brightest slightly warm grade `milan` (Milanese plate), only restrained deep-red cloth, no plume; HRE polished steel, black and yellow plume. The AI side: enemy realms and raids never own the Gendarme (enemyage.js grants only cavalier / halberdier / plate / arbalester to team 1), so a Spanish or Italian foe's knights are Chevaliers at most, same names and sets as every civ.
- Chevalier upgrade (Knight -> Chevalier) costs **300 food + 200 gold** (owner, 2026-11-21). Gendarme (after it) 1300 food + 700 gold. Display name: **Chevalier** (owner decision, 2026-11-21).
- Image generation for Imperial (owner, 2026-11-21): use CODEX image generation first (on the Spark); if Codex runs out, use the LOCAL image engine on the Spark (Qwen Image, canopy-image :42000); agy (Gemini subscription) is a third option, never the Gemini API key. The 60-80 generations therefore do not depend on the agy quota.

## Siege engine art status (2026-11-22): Onager, Armoured Ram, Elite Springald are baked sets
The three Siege Workshop upgrades (`PE_IMP` research `onager`, `armoured_ram`, `elite_springald`) now draw their own baked sets instead of the old mangonel / ram / springald
sprites with the placeholder marks. Process = the units' (art/source/imperial_siege/README in each set's dir: `art/source/onager`, `ram_armoured`, `springald_elite`):
Codex concept (the owner's trebuchet bar: photoreal museum reconstruction, game camera) -> Codex magenta views of the engine alone -> TRELLIS.2 body ->
`rig_siege.py` (keys `onager` / `ram_armoured` / `springald_elite`, the Siege Workshop crewman) -> `bake_sprites.py` (units' camera, 14.34 px/unit, CPU Cycles) ->
quantize -> `make_team_masks.py --prune` -> `install_unit_sprites.py`. Keys and clips match the old engines: `<set>_<team>_<idle|walk|attack|death>_d<0-7>_<0-5>`.
| Set (type it replaces) | Look | Crew | Size vs old | Attack clip |
|---|---|---|---|---|
| `onager` (mangonel) | heavy torsion catapult: iron-rimmed wheels, thick sinew skein in an iron-bound frame, one throwing arm with a riveted bucket | 4 | rig length 10.8 vs 9.0 = 1.2x (so `engineScale` returns 1 for it: not scaled twice) | arm throws up and forward; stones leave at `DEFS.mangonel.release` 0.4 s = within 1 frame of impact frame 0; 6 stones at once (`volley`) |
| `ram_armoured` (ram) | roofed shed on four iron wheels, sloped roof of riveted iron plates, open lower sides (legs visible), a procedural log slung on chains with an iron cap and cast ram's head | 4 | 10.5 vs 9.5 = 1.1x | the log swings and drives forward; blow = impact frame 0 = `u.fire` |
| `springald_elite` (springald) | twin-arm torsion bolt-thrower on a wheeled carriage, iron strapwork, mounted shield plate in front | 2 | 9.2 vs 8.0 = 1.15x | bow recoils on the shot; bolt leaves at `u.fire` = impact frame 0 |
Wiring: `imperial.js siegeSet(u)` (researched upgrade AND the manifest loaded; a foe without the research keeps the old set), the one-line hook in `index.html dirSet`, one script tag
per manifest next to the siege manifests; the vector marks (`engineMark`) stand down over a baked set. Tests: `tests/test_imperial_siege_sprites.py`, `test_mask_alignment --sets onager,ram_armoured,springald_elite`.
Eye-check: the new bodies bake darker and less saturated than the old rawhide / oak engines (TRELLIS texture), the Armoured Ram's plates read as dark slate, its ram's head is small at game scale.

## Ram crew (owner, 2026-11-22: "why can i not garrison my rams? i should be able to with infantry units to increase speed and attack of ram")
The Ram has carried foot soldiers since the Siege Workshop (docs/CASTLE_AGE.md "Ram garrison", the building garrison code with the ram as holder). This pass narrows who rides and retunes the effect. The numbers live in one table, `RAMX` in `index.html`.

| | Ram | Armoured Ram (`armoured_ram` researched) |
|---|---|---|
| Capacity (`ramCap`) | 4 | 5 |
| Attack per man (`atkPer`) / cap (`atkMax`) | +15% / +60% | +15% / +60% (the 5th man adds nothing) |
| Speed per man (`spdPer`) / cap (`spdMax`) | +6% / +25% | +6% / +25% |
| Full crew | 1.2 -> 1.49 tiles/s (+24%), 40 -> 64 a blow vs a building | 1.08 -> 1.35 tiles/s (the upgrade's own x0.9 stays), 64 a blow |

- **Who:** infantry only (`canRam`, `RAMX.crew`): men-at-arms and the long / two-handed swordsmen (`swords`), pikemen and halberdiers (`pike`), Highlanders, Doppelsoldner, Condottieri, Viking axemen, Berserkers, Varangians. Not archers or crossbowmen (this changed: archers used to ride), gunners, cavalry, monks, villagers or engines.
- **Effect:** +15% attack and +6% speed per man inside, capped (`ramCrew`); base stats are never edited. `damage()` multiplies the ram's blow by `1 + atk`, `uspd()` its speed by `1 + spd`. This replaces the old +20% / +8% a man (a full ram was +80% / +32%); a full Ram now takes a Castle (4800 HP) in about 225 s against 360 s empty (1.6x, not 1.8x), so the Castle stays a real fight (its arrows do x0.2, x0.08 to an Armoured Ram, so it must sally out with melee).
- **Panel:** `Crew 3/4: +45% attack, +18% speed`. A small `3/4` pip sits under the health bar of a crewed ram (`crewPip`).
- **Keys:** infantry selected -> right-click the ram (desktop), tap the ram (touch) or **Garrison** (`T`) then the ram. A ram selected -> **Crew** (`C`, the card button on touch): the nearest idle infantry within 14 tiles (`RAMX.seek`) of yours board, up to the free slots. **Unload** (`G`) puts the crew out beside the ram. `T` is Attack Ground for the mangonel / springald and Garrison for infantry, so Crew sits on `C`. On touch, tapping your ram with infantry selected sends them straight in (to select the ram itself, clear the selection first); the Garrison button then the ram still works too.
- **Rules:** men inside are not targetable and do not fight; they move with the ram (cargo) and count in the population as before. A ram that breaks lets the crew out around the wreck at 80% of their health at most (`RAMX.ejectHp`). An AI ram that men hack at still lets its soldiers out; the AI loads its rams (`LV.ramLoad`) with swordsmen and pikemen only, up to the ram's capacity. Raiders' rams do not carry crews (skipped: not needed).
- **Saves and the open-world window:** crew persist through the generic `garrisoned` / `garrison` / `gcap` entity fields (save.js), old saves load empty rams. `window.js` moves the crew with their ram when the roam window shifts (live, parked in the ram's chunk, and in the exported dormant JSON through `abd` / `cargo`, as ship cargo does); a man walking to a ram that was left behind drops the order. No positional field was added.
- **Tests:** `tests/test_ram_garrison.py` (capacity, refusals, measured bonuses, unload, ejection, save round trip, window shift, Spanish strings).
