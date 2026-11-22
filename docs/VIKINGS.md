# Vikings (roam world, slice D3)

Design: `docs/OVERWORLD_DESIGN.md` "Vikings / Nordic realm (owner, 2026-11-21)", `docs/RAIDS.md` (the raid model they reuse), `docs/DIPLOMACY.md` (realms are baked regions; region 26 = Scandinavia).
Code: `ios/WebGame/viking.js` (`PE_VIKING`), small hooks in `raid.js` (`launchVk`, the landing, the minimap, the chip), `roam.js` (sidecar `vk`), `roamenc.js` (mercenary offers), `diplomacy.js` (the realm row),
`index.html` (script tag, the boat draw call, nothing else). Tests: `tests/unit/viking.test.cjs` (the pure parts, the baked world), `tests/test_roam_vikings.py` (the whole feature in the browser).

The feature in one line: in the late Feudal Age a village on the water gets a Viking THREAT ("pay N gold within 5 minutes or we raid you"); pay and they leave you alone for a while (and sell you mercenaries),
refuse or ignore and a LONGBOAT raid sails in at the deadline, small the first time, telegraphed on the minimap. Everything is tunable and deterministic; nothing is ever lost for good.

## Who: the Viking realm and who it can reach
- The realm is baked region 26 (Scandinavia: Denmark, Sweden, Norway, Finland). Default stance NEUTRAL. It is listed in the diplomacy panel only once a threat or a longboat has revealed it
  (the row says "Vikings", "Longboats" instead of a town count). The row works like every other: Enemy / Neutral / Ally (the realm refuses Ally, `FRIENDLY` has no entry for 26; the stance stays Neutral).
- EVERY village can be threatened (owner, 2026-11-21: "if there's no rivers or sea nearby, Vikings can just come on foot"). `PE_VIKING.eligibility()` answers a MODE:
  - **boat**: a Nordic-connected sea cell within `vikingReach` (14 cells = 56 km) or a reachable river within `vikingRiverReach` (6 cells). Computed from the baked world once (`PE_VIKING.geo.build`): sea cells (nav bit
    `sail`) that touch Scandinavian land are the seeds, a flood fill gives every connected sea cell with a BFS parent (the ROUTE), river cells that run out of that sea (up to `vikingRiverLen` 60 cells) are the river leg,
    chamfer distances in 4 km cells. The raid arrives by LONGBOAT (below).
  - **foot**: everything else. Same threat card, Pay / Refuse and countdown (the card says "warband" instead of "longboats", the chip "Vikings in m:ss"). The raid party is the same roster; it appears at the window edge in the
    direction of the Nordic lands (the centroid of region 26 seen from the home: north or north-east for every civ home) after `vikingFootMarchSec` (150 s, warning included, shown in the toast "Vikings approach on foot from the
    north, about 3 minutes"). The minimap shows a dashed line running over land from `vikingFootKm` (60 km) out and a small marching banner marker instead of the boat; no boat is drawn. The raid then plays as D2 (live
    fight, or the pure sim when the village sleeps).
- **The four civ homes (measured from the baked world, `tests/unit/viking.test.cjs`)**

| civ | home | distance to the Nordic-connected sea | river | mode |
|---|---|---|---|---|
| Scotland | Stirling | 9.7 cells (39 km) | 17.7 | boat (coast) |
| England | Winchester | 7.0 cells (28 km) | 26.1 | boat (coast) |
| France | Tours | 47 cells (188 km) | 23.4 | foot |
| Spain | Burgos | 32.8 cells (131 km) | 40.8 | foot |

  Everyone is threatened. `vikingReach` / `vikingRiverReach` move the boat/foot border.

## When
- Never in the grace (`PE_RAID.graceOn()`: the pacing model) and never in the early Feudal Age: the threat clock starts when the grace is over AND (`time >= vikingLateFeudalMin` (12 game minutes) OR the Castle Age
  is reached). A player who rushes to the Castle Age is therefore still threatened once, right after the grace. A village must exist.
- The first threat comes `vikingFirstDelayMin` (2 min x a seeded 0.85 to 1.15) after that; later ones `vikingRepeatMin` (3) after a truce ends, `vikingAfterRaidMin` (12) after a raid ends.
- At most one raid at a time: a threat waits while a bandit raid is on, a refused or ignored demand waits for it to end. Game time only. Seeded: every draw is `hash(world seed, what, index)`.

## The threat (the Danegeld)
- A small card (236 px, not a modal) under the minimap: "Vikings of the North. Pay N gold within 4:52, or their longboats will raid your village." Buttons **Pay N gold** (or "Need N gold" when short; nothing happens
  if you tap it) and **Refuse**. A toast and the existing 'horn' cue (nothing new), and a chip under the minimap "Vikings: 4:52" (the raid chip's place). No modal ever.
- The demand `N = clamp(round5(raw), minGold, cap)`, `raw = (baseGold + goldPerPop x pop + goldPerTown x towns) x (1 + goldAgeMul x (age - 2)) x (1 + goldGrowth x timesPaid)`,
  `cap = max(minGold, min(maxGold, floor(stock x stockPct)))`. Defaults: 60, 3, 25, 0.35, 0.25, min 50, max 400, stock 75% (the cap is below the breach loss of the raid, 450).

| stage | N |
|---|---|
| late Feudal, pop 30, 1 town, 300 gold | 175 |
| late Feudal, pop 45, 1 town, 600 gold | 220 |
| Castle, pop 60, 1 town, 800 gold | 360 |
| Castle, pop 90, 2 towns, 2000 gold, paid once | 400 (cap) |
| Imperial, pop 150, 3 towns, 5000 gold, paid twice | 400 (cap) |
| late Feudal, pop 6, 250 gold (a tiny village) | 105 |
| late Feudal, 100 gold in stock | 75 (75% of the stock) |
| no gold at all | 50 (the floor: "Need 50 gold") |

- **Pay**: the gold goes (exactly N), `vikingTruce` is set (the truce flag), no Viking threat or raid for `vikingTruceMin` (30) game minutes; then they come back (3 min later) with a bigger demand (x1.25 per payment).
  Paying never makes them allies: the stance stays Neutral.
- **Refuse**: the card closes, the chip counts to the deadline ("Longboats in 3:10"), the truce flag is cleared. The longboats set out `vikingWarnSec` (90 s) before the deadline and arrive AT it.
- **Ignore**: at the deadline the longboats sail (the same raid, `vikingWarnSec` of warning).
- **Set to Enemy by hand** (diplomacy panel): no threat at all; the first raid comes `vikingEnemyFirstMin` (3) after the grace is over and the late Feudal clock has run, then every `vikingEnemyIntervalMin` (10), by boat or on foot as the home allows.
  The generic realm raid of `raid.js` skips region 26 (they only come by longboat).

## The longboat raid (docs/RAIDS.md model, plus the sea)
- **Roster** (`PE_VIKING.force(r)`, fitted by raid.js into the power budget `raidMaxStrength x max(defence, raidMinDef)`, weakest first): raid 1 = 3 Viking axemen + 2 archers, min 4 men, at most 6
  (`raidFirstMaxMen`), tier 1, NO berserker. Raid 2 = 4 axemen + 3 archers + 1 berserker (the elite). Raid r >= 3 = (3 + r) axemen, (2 + r/2) archers, min(6, 1 + r/2) berserkers, tier up to your age. All capped like every raid
  (never above 1.25 x your defence value). The first two raids spare your villagers and leave buildings at 20% (`raidSafeRaids`); the Town Center is never destroyed.
- **Route**: from the baked sea, the BFS path from the Scandinavian coast to the sea cell nearest the village (the landing cell). The last `vikingRouteKm` (60 km) of it is the telegraph.
- **Minimap**: a dashed red line along that route into the village and a pulsing longboat marker (hull and sail glyph) moving along it with the ETA (`PE_VIKING.mmDraw`, called by `PE_RAID.mmDraw`).
  Chip: "Longboats in 1:09", then "Raiders: 4". Toast with the direction and the ETA, the horn.
- **Landing, live (the village is awake)**: `PE_VIKING.landing(a, tc)` picks the shore tile nearest the Town Center that has Nordic-sea (or river) water beside it, inside the 56 tile window; the berth is the water tile
  there (one further out when it is water too). The longboat docks at the berth, the raiders step ashore beside it (the normal raid spawn code, spawn point = that shore) and attack-move to your economy buildings.
  The boat stays while the raid lasts and sails away for 9 s afterwards.
- **Boat home whose window has no coast (e.g. Stirling is 39 km from the sea)**: the boat lands out of sight; the raiders arrive at the window edge on the sea side after an extra
  `min(vikingMarchMaxS 150, (km from the landing - vikingLandKm 26) x vikingMarchSecPerKm 0.6)` seconds on top of the 90 s warning. The minimap still shows the boat reaching the coast.
- **Away (the village sleeps)**: the pure resolver `PE_HOME.raidResolve` at the arrival time, exactly as D2 (capped gold loss, buildings damaged, never deleted, one report on return).
- Raid end: `PE_VIKING.raidDone` records it, sets the next clock (`vikingAfterRaidMin`), clears the truce flag.

## The boat
No ship art or engine exists (`docs/SHIPS.md` is a design). `PE_VIKING.draw(ctx, w2s, time)` draws a **vector placeholder longboat** (clay-brown clinker hull, alternating red and yellow shields along the
gunwale, a dragon-head prow, a striped red and cream square sail, a soft wake), tagged `PE_VIKING.placeholder = true` and `SPRITE_KEY = 'longboat'`: when the art agent's set (`sprites/*longboat*`) lands, replace
`drawBoat` by the sprite draw (`ls ios/WebGame/sprites | grep -i longboat` found nothing on 2026-11-21). It is called from `render()` right after the units; fog applies (`fogSees`).

## Mercenaries
- **Owner design: Vikings remain Feudal-age raiders (the 1100s Norse-Gael tail); Varangians (Norse guard of the Byzantine emperors, from c.988) and Normans are the historical mercenary forms.**
- From the Castle Age (`vikingMercCastleAge` 3) the camps also hire the **Varangian Guard** `varangian` (elite Dane-axe men, hp 170, atk 17, cost 80 food + 130 gold, squad `vikingMercVarangian` 2, the berserker's set or the man-at-arms placeholder) and **Norman Knights** `normanknight` (heavy mounted mercenaries, hp 190, atk 15, the knight's set, squad `vikingMercNorman` 2, any camp). Same rules and price formula; hiring may exceed the population cap.
- Two Viking units in `DEFS` (registered lazily by `PE_VIKING.ensureDefs()`, they are not in the game script yet): **Viking Axeman** `vaxe` (hp 90, atk 11, spd 2.4, cost 60 food + 45 gold) and **Berserker**
  `berserker` (hp 140, atk 15, cdr 0.95, spd 2.8, cost 70 food + 100 gold: the Dane axe elite). Sprites: both use the man-at-arms set (`DIR_UNIT`); the berserker switches to his own baked set as soon as
  `POCKET_EMPIRES_SPRITES.berserker` is loaded (`sprites/manifest_berserker.js` is not wired in index.html yet; once it is, nothing else needs to change). The man-at-arms is NOT tinted yet.
- The mercenary camps' hire list (`roamenc.js` `X.acts`) gains "Hire 4 Viking Axemen" and "Hire 2 Berserkers" when `PE_VIKING.mercOn()`: the realm is known, its stance is not Enemy, and there is a truce (a paid
  threat; `vikingMercNeedsTruce` false also opens them while you have never been threatened nor raided). A refusal, a raid, or Enemy by hand takes them away.
- Price = the economy's squad price (`PE_OW.econ.squadOf`, DEFS cost x 1.6) per man x the squad size (`vikingMercAxe` 4, `vikingMercBerserker` 2) x `vikingMercMul` 1.35: expensive, but ready at once (no training).
  The normal hire code applies: you must stand at the camp, the population cap holds.

## Tuning keys (`PE_OW.econ.tune.viking<Key>`, defaults `PE_VIKING.K_DEF`; a key of the wrong type is ignored)
`vikingEnabled` true, `LateFeudalMin` 12, `FirstDelayMin` 2, `RepeatMin` 3, `AfterRaidMin` 12, `ThreatMin` 5, `WarnSec` 90, `TruceMin` 30, `BaseGold` 60, `GoldPerPop` 3, `GoldPerTown` 25, `GoldAgeMul` 0.35, `GoldGrowth` 0.25,
`MinGold` 50, `MaxGold` 400, `StockPct` 0.75, `Reach` 14, `RiverReach` 6, `RiverLen` 60, `RouteKm` 60, `LandKm` 26, `MarchSecPerKm` 0.6, `MarchMaxS` 150, `FootMarchSec` 150, `FootKm` 60, `EnemyFirstMin` 3, `EnemyIntervalMin` 10, `FirstMinMen` 4,
`MercMul` 1.35, `MercAxe` 4, `MercBerserker` 2, `MercNeedsTruce` true. The raid keys of `docs/RAIDS.md` still bound the raid itself (`raidMaxStrength`, `raidFirstMaxMen`, the loot caps, `raidLiveMaxS`...).

## Storage
Roam sidecar `vk` (`PE_VIKING.exportState`): `{ v, n (threats), paid, ref (refusals and timeouts), raids, truce, disc, hist (last 8), next, truceIn, enemyIn, th: { n, amt, stage 'open'|'refused'|'sail', dueIn, total, sailIn } }`,
times relative to the game clock. An old save has no `vk`: a clean state. The longboat on its way is in the raid state `rd.act.vk` (`route`, `land`, `berth`, `extra`): the same save, the boat after a reload is
recomputed from it. Nothing about the boat is in a dormant record.

## Hooks in the shared files
`raid.js`: `plan(src, n, o)` (force, tier, minMen, first), `launchVk`, `act`, `hasVillage`, `armyKm`, the landing call in `spawnLive`, `PE_VIKING.tick()` in `tick`, `raidDone` in `finish` and `cancel`, region 26 skipped in `sources`,
`mmDraw` and `chipText` delegate (foot: 'Vikings in'), `vk` in export and restore. `roam.js`: `vk` in the sidecar, restore, reset. `roamenc.js`: `.concat(PE_VIKING.mercOffers(P))`. `diplomacy.js`: `PE_VIKING.realmRow(out)` and the row text.
`index.html`: the script tag, `PE_VIKING.draw(ctx, w2s, time)` after the units. `lang_es.js`: the Spanish lines (Vikingos, drakkars).

## Deferred (not in this slice)
- The Viking CIV (roster, tech, art, voices: Old Norse, `docs/OVERWORLD_DESIGN.md`), longboats as player units and ship movement (`docs/SHIPS.md`), Viking towns to conquer and enemy realm garrisons for region 26
  (`docs/ENEMY_REALMS.md`: the realm agent's slice), Viking landing parties at peace that sell mercenaries on the beach (only the camps' hire list for now), the real longboat sprite and a tinted berserker placeholder.
- River raids for inland homes (they come on foot for now; Tours on the Loire is out of reach with the baked river layer), a raid log screen, an extortion by several jarls, tribute demands on top of the loot.
