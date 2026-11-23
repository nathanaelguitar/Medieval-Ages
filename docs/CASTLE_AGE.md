# Castle Age (III): design plan

Status: phase 1 design (2026-10-16). **Build step 1 (age-up, Castle, Longbowmen, `CIV` table) is in `ios/WebGame/index.html` as of 2026-10-17**, and so is **step 3 (the pikeman)**, built ahead of step 2 (runtime tinting) as baked blue + red sets; steps 2 and 4-6 are not. **The campaign moved to the Castle Age on 2026-10-17** (all three missions, real Stirling Castle; see "Levels and campaign").
Concept art: `art/source/castle_age/`. Review board: `art/out/castle_age/overview.png` (gitignored, so rebuild it with
`art/source/castle_age/tools/overview.py`).

## Ages

The game has two ages today. There is no Age I or Dark Age. An Imperial Age (IV) may come later; the only thing decided for it so far is that the Castle then trains trebuchets (see the Siege Workshop section).

| Age | Era and look | What you have |
|---|---|---|
| **Feudal Age (II)**: every game starts here | mail, surcoats, kettle hats (c. 1250-1300) | everything in the game today |
| **Castle Age (III)** | the transition to plate (c. 1300-1350), knights and stone castles | Castle, Mounted Knight, Pikeman, England's Longbowmen, Siege Workshop (ram, mangonel, springald) |
| *Imperial Age (IV), maybe later* | *full plate* | *trebuchets from the Castle; nothing else decided* |

**Advancing to Castle Age (III).** You research it at the Town Center as a queue entry, the same way you train a unit (`b.queue`).

- **Cost:** 800 food and 200 gold, the same as AoE II (user, 2026-10-17). For scale: the starting stock is 600 food and 250 gold, and a man-at-arms costs 60 food and 20 gold.
- **Time:** 100 s. The Town Center cannot train villagers during the research. That is the AoE trade-off of army versus age.
- **Requirements:** a Barracks plus any two of Mill, Wood Yard, Mining Camp and Market, all finished. The button stays visible but greyed out, and its tooltip lists what is missing.
- **On completion:** a banner and a "Castle Age" sting play, and the HUD age badge changes from II to III. Every new item listed below unlocks. England's archers become Longbowmen on the spot. Existing units keep their sprites.

**How the AI ages up.** Add an `ageAt` column to the levels table (`LV`, around line 602).

- Levels 1-4: `null`. The AI never ages up, so early levels stay in the Feudal Age.
- Levels 5-7: 600, 540 and 480 s. Levels 8-10: 420, 360 and 300 s.
- Once the AI is in Castle Age, it builds **one** Castle when it has 650 stone (its trickle income gets it there), then mixes knights into its waves (a new `knight` share column, like the existing `archer`).
- If the player fields three or more knights, the AI raises its pikeman share (one line of counter-picking).

**Levels and campaign.**

- **A second campaign, the Hundred Years' War (2026-10-20):** Crécy, Poitiers and Agincourt, playable as England or France, in `ios/WebGame/campaign_hyw.js` on the same controller. It adds morale, fatigue, limited arrows, mud and deployable stakes, all opt-in per mission so these three missions are unchanged. See [HUNDRED_YEARS_WAR.md](HUNDRED_YEARS_WAR.md).
- **Skirmish:** levels 1-7 start in the Feudal Age. Levels 8-10 could offer "Start in Castle Age (III)" for both sides.
- **Campaign (decided 2026-10-17, in the game):** every mission is fought in the **Castle Age (III) for both sides**, because the missions have castles. `campSetup` sets `AGE[0]=AGE[1]=3` before the armies are built, so England's archers are Longbowmen (7.5 range, 55 HP) from the first second and the HUD pill reads III (it sits beside the mission name). There is no age-up in a mission, and no building (the `!CAMP` gates stay).
  - **Stirling Castle is a real `castle` building** (5x5, 4800 HP, 8-tile arrows, the med_castle sprite, red flags for England) instead of a renamed Town Center. In Stirling Bridge it stands at (28,4) and in Bannockburn at (5,2): one tile north-west of the old 3x3, so its centre, the objective zone and the road are unchanged. England owns it in both missions and in both sides' games, so it shoots at Scots who come within 8 tiles.
  - **No trebuchet in the campaign** (user, 2026-10-17). One was added and removed the same day: Warwolf was at the 1304 siege of Stirling Castle, not at any of these three battles. The trebuchet code stays in the game, unused, for the Imperial Age.
  - Scripted armies include real knights and pikemen since 2026-10-17 (steps 3 and 4); the men-at-arms stand-ins are gone. Knight counts were cut because knights are far stronger than the stand-ins: Falkirk's English horse 20 + 8 → 12 + 5, Bannockburn's vanguard 10 → 6. With the old counts every mission stayed winnable for the headless test player, but a passive Scots player fell at Falkirk in 42 s and Bannockburn (Scotland) ended with 9-14 men left.

**Campaign difficulty 1-10 (user, 2026-10-18: "depending on the player's level, it'll be that difficulty, 1-10").**

- **Default:** the player's highest unlocked skirmish level (`unlocked`). The briefing shows "Difficulty N" with − and +, never above what is unlocked; the choice is kept in `pe_camp_diff` as choice/unlocked-at-the-time, so a choice made at the top keeps following the top as levels unlock. A change reloads the mission into its briefing, because the armies are built for the difficulty.
- **Only the AI side scales**, so the battles keep their shape (`campDiffK`, `x = difficulty − 3`; the campaign as it was is difficulty 3, every factor 1):

  | Knob | at 1 | at 5 | at 10 | where |
  |---|---|---|---|---|
  | AI army size (every group, ring and wave) | ×0.74 | ×1.2 | ×1.7 | `campGroup`, `campRing` |
  | AI unit HP | ×0.8 | ×1.13 | ×1.46 | `campUnit` |
  | AI attack | ×0.84 | ×1.1 | ×1.35 | `campUnit` |
  | AI commander HP | the unit factor, on top of the AI's ×1.43 | | | `campSetup` |
  | AI scripted timers (vanguard, charges, releases, the king's march) | ×1.12 | ×0.88 | ×0.58 | `aiT()` |
  | the player's deadlines (Falkirk's supplies, Bannockburn's midsummer, Stirling Bridge's new nightfall) | ×1.07 | ×0.93 | ×0.76 | `deadline()`; hold times divide by it (`holdFor()`) |
  | "30 must fall" (Falkirk as England, Bannockburn as Scotland) | grows with the AI army | | | `killGoal()` |

  Above 3, each mission and side climbs at its own rate (`DIFF_W`): Stirling Bridge as England ×0.55 (one narrow bridge tips early), Falkirk ×1.35 (Scotland) and ×1.7 (England) (held schiltrons barely threaten a careful player), Bannockburn as Scotland ×0.85. Stirling Bridge as England gained a 15-minute nightfall limit (×the clock), so a waiting England loses instead of stalling. The briefing's timed objectives and kill counts show the scaled numbers.
- **Calibration** (headless sims on fast-forward against e1a5ddaf, with its castle walls and gates; the simple test player attack-moves everything at the nearest enemy; 2 runs each; own soldiers left in brackets):

  | Mission, side | 1 | 3 | 5 | 7 | 10 | passive player |
  |---|---|---|---|---|---|---|
  | Stirling Bridge, England | 2/2 (23) | 2/2 (7) | 0/2 | 0/2 | 0/2 | lost at every level |
  | Stirling Bridge, Scotland | 2/2 (23) | 2/2 (18) | 2/2 (5-7) | 0/2 | 0/2 | lost |
  | Falkirk, England | 2/2 (19) | 2/2 (14) | 2/2 (11-12) | 2/2 (9) | 0/2 | lost |
  | Falkirk, Scotland | 2/2 (41) | 2/2 (38) | 2/2 (31-33) | 2/2 (10) | 0/2 | lost |
  | Bannockburn, England | 2/2 (30-32) | 2/2 (24-27) | 2/2 (11-14) | 0/2 | 0/2 | lost |
  | Bannockburn, Scotland | 2/2 (29-30) | 2/2 (12) | 0/2 | 0/2 | 0/2 | lost |

  Stirling Bridge as England and Bannockburn as Scotland are knife-edge for the test player already at 3 (7 and 12 left) and tip at 4; a human who protects the commander and crosses with care does better than that player.

**Fog of war in the campaign (user, 2026-10-18: "add a fog of war to campaigns to make them harder"); skirmish is unchanged.**

- **Sight:** villager 4, foot 5, archers (longbow and crossbow alike) 6, knight 6, hobelar 9, trebuchet 5; buildings 6 plus half their size, tower 8, castle 9, garrisoned +1 (`SIGHT`, `BSIGHT`).
- **Three states** on a 4-cells-per-tile grid (224 × 224), recomputed every 0.25 s (about 1.6 ms): unexplored is black, explored but out of sight is dimmed, in sight is clear. It is drawn as one small canvas over the world through the tile transform with smoothing, so the edges are soft (`putImageData` on our own canvas; no `getImageData`). It adds about 4 ms to a 115 ms headless render, roughly 3%.
- **Hidden outside sight:** enemy units with their standards, health bars, names, minimap dots and damage numbers. They cannot be tapped or picked, and an enemy that leaves sight drops out of the selection. Their arrows still land. Enemy buildings stay as last seen once seen; trees show once explored, game animals only in sight. The objectives' ♔ row never centres on an enemy commander out of sight.
- **Revealed at the start:** the player's own area, plus each mission's key places (`M.keys()`): the bridge at Stirling Bridge, and Stirling Castle at Bannockburn.
- The AI keeps its scripted knowledge; the fog is the player's information only.
- **Balance:** the sims' player sees everything, so they cannot show what the fog costs a human. Together with the hobelars and the AI sallies (2ecb14bc), the AI is eased by 0.6 of a difficulty level everywhere (`FOG_EASE`), and the Falkirk and Bannockburn climb rates were re-fitted. New table (2 runs each, own soldiers left in brackets):

  | Mission, side | 1 | 3 | 5 | 7 | 10 | passive |
  |---|---|---|---|---|---|---|
  | Stirling Bridge, England | 2/2 (25-26) | 2/2 (8-12) | 0/2 | 0/2 | 0/2 | lost at every level |
  | Stirling Bridge, Scotland | 2/2 (23-26) | 2/2 (7-23) | 1/2 (10) | 0/2 | 0/2 | lost |
  | Falkirk, England | 2/2 (23-24) | 2/2 (18-20) | 2/2 (7-13) | 0/2 | 0/2 | lost |
  | Falkirk, Scotland | 2/2 (38) | 2/2 (33-35) | 2/2 (22-23) | 0/2 | 0/2 | lost |
  | Bannockburn, England | 2/2 (36-38) | 2/2 (30-32) | 2/2 (23-26) | 1/2 (17) | 0/2 | lost |
  | Bannockburn, Scotland | 2/2 (33-35) | 2/2 (24-25) | 0/2 | 0/2 | 0/2 | lost |

## The Castle

A stone fortress. It is the Castle Age's only new building, and it does three jobs: it trains the knight, it is the strongest defensive point, and it gives stone a real use.

| | Castle | for scale |
|---|---|---|
| Footprint | **5×5 tiles** | Town Center 3×3, Guard Tower 2×2 |
| Cost | 650 stone, 200 wood | Guard Tower 80 wood, 100 stone |
| HP | 4800 | Town Center 1400, Guard Tower 700 |
| Build time | 75 s for one villager (more villagers build faster) | Guard Tower 18 s |
| Garrison | 15 (heals the garrison, like the TC) | Town Center 8, Guard Tower 5 |
| Arrows | atk 11, 2 arrows plus 1 per garrisoned unit, range 8 tiles (`range: 64`, squared) | Guard Tower about 5.5 tiles, Town Center 6 |
| Population | +10 | House +5 |
| Trains | *(nothing since 2026-10-18: the Mounted Knight moved to the Stable)* | |
| Limit | none; the cost is the limit | |

- **Range** is 8 tiles, above the Longbowman's 7.5, so English longbows cannot outrange a castle. The answer is the Siege Workshop's ram (below). Mangonels and springalds (range 7) are outranged by the castle too; only an Imperial Age trebuchet outranges it.
- **5×5, not 4×4:** the mockup shows why. At 4×4 the castle reads smaller than the 2×2 Guard Tower next to it, because the tower is tall and the castle is wide. At 5×5 it reads as the biggest thing on the map.
- **No Stable** *(superseded 2026-10-18: a Castle Age Stable now trains every horseman, the knight included; see Light cavalry)*: knights came from the Castle. Pikemen come from the Barracks.

**Sprite.** `art/source/castle_age/med_castle.png` is ready to drop in. Its manifest entry is `med_castle.json`: `fp_w` 768 at @2x, so the game scales it to any footprint. Install it like the other buildings: manifest entry `med_castle`, `BLDSPR.castle`, `DEFS.castle`, and `BLD.castle` (vector fallback colours).

How it was made:

1. The user's 16-view turntable gave the design. Codex re-rendered it as one 1024 px corner-on view on an earth patch, in the same framing as `bld_tc.png` (`castle_source_codex.png`).
2. Matte with a grey-key matte (`tools/matte.py`). It ran locally, not BiRefNet on the Spark.
3. Warp onto a 2:1 diamond with the vertical-preserving affine from `buildings_from_images.py` (`tools/warp.py`). The source elevation is about 40°, so the blend warp was used (vertical factor 0.84).

The mockups `castle_mockup_blue.jpg` and `castle_mockup_red.jpg` are real game renders: the page from a scratch copy, with the castle injected at capture time (`tools/mock.py`).

**Team colour.** The flags are blue. `med_castle_mask.png` is a flag mask of about 6000 px, and `med_castle_red.png` shows the red result for England. The castle is the smallest possible test of runtime mask tinting (see the sprite budget), so it should be the first thing tinted at runtime.

## Units

The roster stays small for mobile: **two new trainable units and one upgrade**.

| Unit | From | Cost | HP | Atk | Range | Cooldown | Speed | Train time | Role |
|---|---|---|---|---|---|---|---|---|---|
| Man-at-Arms *(existing)* | Barracks | 60 food, 20 gold | 95 | 9 | 1.1 | 1.0 | 2.1 | 9 | beats pikemen (**×1.5**), shot down by archers |
| Archer *(existing)* | Barracks | 40 wood, 30 gold | 50 | 6 | 5.5 | 1.5 | 2.25 | 9 | beats infantry: **×3 vs men-at-arms, ×1.5 vs pikemen**; run down by knights |
| **Pikeman** | Barracks (III) | 45 food, 25 wood | 80 | 6 | 1.6 (reach) | 1.3 | 2.0 | 8 | cheap, no gold; **×3 vs knights**; braces against horsemen; beaten by men-at-arms and archers |
| **Mounted Knight** | Castle | 70 food, 80 gold | 180 | 14 | 1.2 | 1.2 | 3.4 | 14 | fastest unit; beats archers on speed and HP (no bonus); charge; stopped by braced pikes |
| **Longbowman** | England's archers, automatic at III | as Archer | 55 | 6 | **7.5** (5.5 +2) | 1.5 | 2.25 | 9 | England's unique upgrade of the archer: **range and rate** |
| **Crossbowman** | every other civ's archers, automatic at III (in the game: Scotland and the Franceis) | as Archer | 55 | **9** | 5.5 | **2.0** | 2.25 | 9 | **punch**: hits harder, reloads slower, shorter range than the longbow; archer bonuses apply. Either side can win the 5v5 duel; it comes down to micro (user, 2026-10-19: "it's all about the player's micro. a smart player will hit and run or have a meat shield"), so the reloads stay 1.5 s / 2.0 s |
| **Long Swordsman** | every civ's men-at-arms, automatic at III (owner, 2026-10-20) | as Man-at-Arms | **100** | **11** | 1.1 | 1.0 | 2.1 | 9 | the man-at-arms with a longer sword and Castle Age armour (a step up from the Feudal look, not full Imperial plate); same rig and clips with a longsword prop. Art: TODO, shows the man-at-arms sprite until then. The **Two-Handed Swordsman** (105 HP, 13 atk, 1.3 s, 1.9; art done) moves to the Imperial Age |

**Counter loop (user, 2026-10-17):** a clean four-way cycle, **archer > men-at-arms > pikeman > knight > archer**. Archers (and England's Longbowmen) counter infantry in general, men-at-arms counter pikemen, pikemen counter knights, and knights clean up archers on speed and HP alone. Villagers are not infantry. The knight's ×1.5 vs archers is the **Franceis'** civ bonus (in the game since 2026-10-18; below).

**Engine notes:**

- **Idle units look as far as they shoot** (2026-10-19): `seek()` makes every search radius (idle, attack-move, next target) at least the unit's range, so an idle Longbowman (7.5) fires at anything it can reach instead of waiting to be hit. Before this, idle player units only saw 4.2 tiles.
- **Bonus damage** (in the game): one table, `BONUS[src.type][t.type]`, applied in `damage()` before the brace check, no armour classes: **archer→men-at-arms ×3, archer→pike ×1.5, men-at-arms→pike ×1.5, pike→knight ×3**, and no knight→archer entry.
  - archer→men-at-arms was set at ×1.5 and raised to ×3 on the 5v5 tests (2026-10-17): men-at-arms still beat archers at ×1.5 and ×2 (archers win at equal cost from ×2) and it is even at ×2.5. archer→pike ×1.5 already wins 5v5.
  - Per-civ bonus damage (in the game): a civ's `bonus` row in `CIV`, one value per age like every other key (`CIV.fra.bonus`: `{knight:{archer:1.5}}` in II and III), merged over `BONUS` in `damage()` and keyed on the **attacker's** civ, so the Franceis' knights get ×1.5 against archers whichever team they are on, and nobody else's do.
- **Brace** (in the game): three or more friends within 3 tiles, holding their ground, take **×0.35 from mounted units only** (knights, and anything flagged `mounted`); never against foot or arrows, so men-at-arms really do beat a schiltron. Pikemen brace by trade; campaign units flagged `brace:true` (Wallace in Falkirk's rings) brace too.
  - Stays true to history: Falkirk's schiltrons stopped the English horse and were broken by archers, then by infantry.
- **Knight charge** (in the game): the first blow after riding 2 or more tiles adds the knight's attack once (+14, added after the bonus table, so the Franceis' ×1.5 vs archers does not multiply it), then the charge takes **20 s** to come back (`CHARGE_CD`, `chargeReady()`; user, 2026-10-19: it was ×2 on every new target and too deadly). The run-up is `u.runD`, kept in the unit update and lost after 1.5 s standing. While the charge is ready the stats line shows the attack as `14+14`, the bonus in gold, and the bonus goes away when the blow lands; a "Charge! +14" text marks it in fights the player is part of.
- **Pikeman reach** of 1.6 lets the second rank strike over the first. That works with the existing `rng`, and no formation code is needed.

**Civ bonuses** (one line each, per age). They live in the per-civ, per-age `CIV` table (`civ(team,key,def)` picks the team's civ row and its age's value, falling back to `CIV._all`), read by `urng()`, `uspd()`, `uatk()`, `ucdr()`, `uname()`, `voice()` and `damage()`. For example: `CIV.eng={archerRng:[1,2],...}`, `CIV.sco={infSpd:[1.10,1.10], infTypes:[['swords'],['swords','pike']]}`, `CIV.fra={bonus:[...],voice:['fr','fr']}`.

**Civs and colours (in the game since 2026-10-18).** Each team has a civ key, `TEAM_CIV[team]` (`sco`, `eng` or `fra`), separate from its colour, `TEAM_COL[team]`. `CIV` rows, arms (`CIV_ARMS`) and voices key off the civ; the colour only picks the sprite set, rings, pings and the standard's cloth.
- `setCivs(player, foe)` sets both teams' civ, colour set and arms. Team 0 is still always the player and team 1 the AI.
- `teamColour(civ, foe)` is the one place the colour is chosen. Only blue and red sprite sets are baked today, so: **England is always red, Scotland always blue, and the Franceis take the colour the foe leaves free: blue against England, red against Scotland.** Once runtime tinting lands (any colour), this becomes a one-line change: the Franceis in their own blue, alternates when two civs share one.
- The skirmish title screen picks the player's civ (three banners: Scotland, England, Franceis) and the foe (an "Against" row with the other two). Picking the civ you were fighting swaps in its usual foe (Scotland ↔ England, the Franceis → England). Saved as `pe_civ`/`pe_foe`; the old `pe_side` (0/1) still loads if those are missing.
- The campaign is unchanged: `campSetup` calls `setSide(0|1)`, now a wrapper for `setCivs('sco','eng')` / `setCivs('eng','sco')`, and the six `#camp=` hashes load as before.
- France against Scotland is allowed even though they were allies (the Auld Alliance, 1295): it is a skirmish.

| Civ | Feudal Age (II) | Castle Age (III) | Imperial Age (IV), future |
|---|---|---|---|
| England (red) | archers +1 range *(in the game, `urng()`)* | archers become **Longbowmen**: +2 range in total (7.5) | **Warwolf**, a paid upgrade at the Castle: accurate trebuchets (below) |
| Scotland (blue) | men-at-arms move 10% faster *(in the game, `uspd()`)* | the bonus extends to **pikemen**: fast schiltrons, which close on archers before they can thin the ranks | not decided |
| Franceis (blue vs England, red vs Scotland) | none yet: **open question** | **knights ×1.5 vs archers** *(in the game, `damage()`; the row covers II too, but there are no knights before III)*; archers become **Crossbowmen** (the `CIV._all` default) | the **Gendarme**, their top cavalry tier (Knight → Chevalier → Gendarme), future |

- **Warwolf, England's Imperial upgrade (user, 2026-10-18).** A unique technology England buys at the Castle in the Imperial Age, shown with a crown icon like AoE II's unique techs. Named after *Warwolf*, the great trebuchet Edward I built at the siege of Stirling Castle in 1304 (the reason the user first wanted a trebuchet). AoE II gives the Britons a tech of the same name.
  - **Effect:** trebuchets become accurate. Without it, a trebuchet stone lands up to 1.5 tiles off its aim point (random scatter, smaller against buildings: up to 0.5). With Warwolf there is no scatter, and against units the trebuchet aims where the target will be when the stone lands (it leads a walking unit), so the stone hits what it was aimed at.
  - **Cost:** about 600 wood + 400 gold, 40 s at the Castle, England only, Imperial Age only. Starting numbers to tune.
  - **Engine:** the scatter is one random offset on `tx`/`ty` in `spawnStone()`; Warwolf skips it and adds the lead (target velocity × flight time). A per-civ tech flag goes in the `CIV` table beside `archerName`. The Castle panel gets one research button, hidden for other civs and before Imperial.
- **Franceis, the third civ (in the game since 2026-10-18):** all their plans in one place. *Franceis* is the Old French name in the Chanson de Roland spelling; the user chose it on 2026-10-18 over "François" and "Franks" (the Roman name). The internal key is `fra`. The user: "all we need is their fleur-de-lis banner and that's it, really... since we don't have imperial age in the game yet anyways", so it is a banner swap plus the bonus, with no new unit art.
  - **In the game:**
    - A `CIV.fra` row, the side picker, and the colour rule (see Civs and colours above).
    - **Knights ×1.5 vs archers** (user, 2026-10-17), their civ bonus, keyed on the attacker's civ in `damage()`. It was in the base `BONUS` table until the user moved it out.
    - **Crossbowmen** at Castle Age from the `CIV._all` default (no override).
    - **Banner: three gold lis, two over one, on blue (the user's own banner, 2026-10-18).** Heraldically this is *France moderne* (azure, three fleurs-de-lis or), adopted about 1376; the strewn *France ancien* came before it. The user chose three lis. `img/herald_france.png` (163×256, the same tall cut as `herald_scotland.png`) is the first Codex render (`art/source/heraldry/france_ancient_banner.png`, prompt in `art/source/heraldry/prompts/`) with the strewn lis painted out and three large lis set two over one, to match the user's flag. The in-game standards draw the same three lis on the team-colour cloth (35bc6be2).
    - **Voices: Old French** (`voice:['fr','fr']`, bank `audio/voice_fr_bank.js`, about 4.9 MB, loaded only when the player leads the Franceis). `voice()` tries `<base>_fr_<set>` and falls back to the English clips. Today the bank is the Chatterbox Multilingual takes (`make_voices.py`); the soldier's attack cries are being redone with Gemini TTS on the Spark (`gemini_battlecries.py`). That run stopped on the free tier's 429 at line 4 of 16, so the attack set is repacked after the quota resets.
  - **Still future:**
    - **A Feudal Age bonus: open question.** Nothing is decided, and the `CIV.fra` row has none on purpose.
    - Not in the campaign (it is the Wars of Scottish Independence).
  - **A unique final cavalry upgrade (future, Imperial):** Knight (Castle) → Chevalier (Imperial) → **Gendarme**, the French civ's top tier (user, 2026-10-17: "for the french their 'paladin' upgrade after chevalier can be to 'gendarme'"), in the 14th-century panel's transitional plate and visored bascinet (see the Imperial Age table).
- **Proposal (not decided):** a Castle Age escalation for Scotland, so it keeps pace with England's second range step. **Either** Scottish infantry go from +10% to +15% speed in Castle Age (one number, same flavour), **or** "schiltron drill": Scottish pikemen brace with two neighbours instead of three. I lean to the speed step because it is the same idea at a larger number.
- **Crossbowman, decided (user, 2026-10-17: "non english archers in castle age can upgrade to crosbows"):** the default for any civ that does not override it (`CIV._all`: `archerName`, `archerAtk` +3, `archerCdr` +0.5, `archerHp` +5), so future civs get crossbows automatically; England overrides it with the Longbowman. Automatic at the age-up, no research button; existing archers get the HP on the spot, and the age banner says "Your archers now carry crossbows". `uatk()`/`ucdr()` fold the civ's archer line into attack and reload. **Art, a later job:** "Crossbowman (all civs except England, automatic at Castle Age): needs its own sprite (archer rig with a crossbow prop and a span/reload clip), queued after the knight and the man-at-arms age looks." Until then they show the bow sprite.
- **Longbowman, decided:** the upgrade is automatic at Castle Age, with no research button. That means zero UI and fits "England's archers *are* longbowmen".
  - Alternative: a 150 wood / 150 gold research at the Castle, which would give the Castle a second job.
- **Cavalry archer, backlog:** the user called it "for down the line, totally irrelevant for western Europe", so it moved to the "later / other civs" list below. Hobelars were mounted *infantry*, not horse archers. A horse archer belongs to a future eastern civ (Mongols, Saracens, Magyars, Byzantines). No concept sheet was made.

## Light cavalry: Hobelars, Mounted Crossbowmen and Mounted Longbowmen (user, 2026-10-18)

**Hobelar cost and speed (user, 2026-10-19):** food only (80 food), and clearly faster than the knight (speed 4.3 vs 3.4).

The user's notes: England learned light cavalry from the Scots. Douglas and Randolph's raiders on hardy native ponies (garrons) ran rings round English knights in the 1310s-1320s, and in the Weardale campaign of 1327 the young Edward III could not catch them. England then raised its own **hobelars**: lightly armed riders on cheap ponies (hobbies), used for scouting, foraging and raiding. From the mid-1300s England replaced them with the **mounted archer**: a longbowman who rides to the fight and dismounts to shoot.

| Unit | Age | Who | Look | Role (proposal) |
|---|---|---|---|---|
| **Hobelar** | Castle (III) | every civ | a small pony; kettle hat or bascinet, padded aketon (sometimes with mail), light spear, sword | cheap, fast, little gold: scouting, raiding villagers, killing archers caught in the open and siege engines; loses to pikemen, men-at-arms and knights |
| **Mounted Longbowman** (the user's name, 2026-10-19; first noted as the "Mounted Archer") | Castle (III) | England | a longbowman in the Longbowman look (red surcoat, three lions) on a hackney | rides fast, **dismounts to shoot** (as English mounted archers really did), remounts to move: strong vs infantry and pikes, caught by hobelars and knights while dismounted |
| **Mounted Crossbowman** | Castle (III) | every other civ (automatic, like the Crossbowman) | a crossbowman on a hackney | the same mobility with the crossbow's harder, slower shot; shoots from the saddle (Castilian, Italian and French practice), which makes him weaker per shot but able to kite |

Reference (user, 2026-10-18): `art/source/castle_age/ref/mounted_crossbowman_ref.mp4` (made in Gemini, 10 s). A rider in a kettle hat, mail coif and dark padded jack on a bay hackney shoots from the saddle at a walk or trot, then spans the crossbow against the saddle and reloads on the move, with a bolt case at the thigh and a sword at the hip. Use it for the look and for the shoot and reload clips.

**No cavalry before the Castle Age (user, 2026-10-18).** The Feudal Age is foot only; every horseman, the hobelar included, unlocks with the Castle Age and the Stable.

**Fit with the counter loop** (archer > men-at-arms > pikeman > knight > archer): the hobelar is the cheap answer to archers and siege that doesn't cost a knight's gold, and pikes stop him as they stop all horsemen (brace applies). Mounted Longbowmen and Mounted Crossbowmen are archers on horses: they beat infantry, and both kinds of cavalry run them down.

**Scotland's angle (proposal):** the Scots invented the trick, so Scottish hobelars could be cheaper or faster (e.g. -25% cost, or +10% speed folded into the existing Scottish speed bonus). The campaign has a place for them too: Douglas's raiders.

**Built 2026-10-18 (the user: "what happened to the stable?"):** the **Stable** is in the game: Castle Age (III) only, 175 wood, 3×3, 700 HP, 22 s (the Barracks is 125 wood, 550 HP, 16 s), build hotkey `E` on the military page, AoE2's place; it has the rally flag of the other production buildings. It trains the **Hobelar** (`Q`, 60 food 20 gold, 10 s; now trainable in skirmish) and the **Mounted Knight** (`W`; no longer at the Castle). Mounted archers and mounted crossbowmen wait for their art (a comment in `DEFS.stable`, no button) *(superseded 2026-10-19: both are in the game, "Built 2026-10-19" below)*. **Art:** `med_stable` is a real sprite made the castle's way: a Codex corner-on view (`art/source/stable/prompts/stable_view.txt`, the Barracks attached for style and camera: a timber-framed stable with thatch, a horse looking out of a stall, a saddled horse at the hitching rail, trough and hay, a blue pennon), `matte.py`, `warp_stable.py` onto a 3-tile footprint, and a team mask (`make_team_masks.py med_stable`: the pennon is tinted at runtime). **Skirmish AI:** levels 5-10 advance to the Castle Age at `ageAt` (600, 540, 480, 420, 360, 300 s; the AI's age costs 500 food 150 gold and it saves for it from 90 s before), then lay one Stable, keep two hobelars scouting toward the player (`aiScouts`; they break off from fights) and a `knight` share of their army as knights (15% at level 5 to 36% at 10), and mix pikemen into the barracks output. In headless runs the AI aged at 711 / 580 / 400 s (levels 5 / 7 / 10) and had its Stable, two scouts and its first knights within about 2 minutes of that.

**Decided (user, 2026-10-18):**
1. **A new Stable** (Castle Age; user, 2026-10-18: "you don't get cav until castle age") trains every horseman: hobelars, Mounted Longbowmen / Mounted Crossbowmen, and the knight, which **moves from the Castle to the Stable** (this replaces the 2026-10-17 "No Stable" call). The Castle keeps the unique things: trebuchets and Warwolf in Imperial.
2. **Separate units:** hobelars stay the cheap raiders all game, and Mounted Longbowmen / Mounted Crossbowmen are trained alongside them (not an upgrade).

**In the campaign now (2026-10-18):** `DEFS.hob` = **Hobelar**: HP 75, atk 5, range 1.1, cooldown 1.1, speed 3.8 (the fastest unit), sight 9, mounted (braced pikes stop him), campaign only until the Stable exists. Every mission gives each side 2-3 (`campHobs`). The player's are theirs to scout with; the AI's ride out ahead toward the enemy and fall back to their army from any fight with two or more foes near, or when hurt (`campScouts`). Bannockburn as Scotland has a hint: they are Sir Robert Keith's light horse, who rode down the English archers. They do not count as the army for "20 across the Forth" or "10 at the castle". **Art (2026-10-18):** its own set, `hobelar` (`run_hobelar_v1.sh`, the knight's Codex → TRELLIS.2 → rig pipeline): a shaggy dun garron (Codex side profile + views on magenta, `prep_magenta.py`; one TRELLIS.2 shape, blue/red texture passes) rigged by `rig_quadruped.py --knight` at height 3.7 (the destrier is 4.95) with `--rear 0.35` (a small toss under the jab instead of the knight's half-rear); a plain team saddle cloth, no caparison. The rider (`trellis_units_v1.sh hobrider`): kettle hat over a mail collar, quilted aketon, short team tabard, sword at the hip, a light spear (`lance`, `pennon=0`) held upright at idle and on the gallop; the attack is an overhand jab from the saddle (impact frame 6 of 12, the whole clip plays every blow at the 1.1 s cooldown); in death the pony goes down and he is thrown. 8 directions x 12 frames x idle/walk/attack/death, 256-colour quantized (19.8 -> 8.0 MB for both colours), red pruned to runtime-tint masks (0.16 MB). Health bar `HP_HOB` 40. Pointing `DIR_UNIT.hob` at it turned `HOB_ON` back on.

**Sprites:** a second horse body, a small shaggy pony rather than the knight's destrier (Codex horse sheet → TRELLIS → `rig_quadruped.py` with the knight's trot/gallop), plus two light riders on the knight's seat rig. The Mounted Longbowman also needs a dismount/remount clip, or a cheat: the rider swaps to the foot Longbowman sprite with the pony standing beside him. About 8-10 MB per unit as blue + red sets, much less once runtime tinting lands.

**Built 2026-10-19: the Mounted Crossbowman and England's Mounted Longbowman** (branch `feature/mounted-shooters`). The Stable trains each civ's own one, `E` (AoE2's third Stable cell; the Hobelar is `Q`, the Knight `W`): the `mshoot` key in `CIV` (`CIV.eng.mshoot` = `mlong`, `CIV._all.mshoot` = `mxbow`), so England sees only the Mounted Longbowman and Scotland and the Franceis only the Mounted Crossbowman. Neither is in the campaign.

| Unit | Key | Cost | HP | Atk | Range | Cooldown | Speed | Train | Sight |
|---|---|---|---|---|---|---|---|---|---|
| **Mounted Crossbowman** (every civ but England) | `mxbow` | 60 wood, 60 gold | 70 | 9 (6 + the civ's crossbow +3) | 5 (base 4, +1 for the Castle Age in `urng()`) | 2.0 (1.5 + the crossbow's +0.5) | 3.2 | 12 | 7 |
| **Mounted Longbowman** (England) | `mlong` | 60 wood, 60 gold | 60 | 6 | 7.5 (the Longbowman's: 5.5 + England's +1 + 1 for the Castle Age) | 1.5 | 3.2 | 12 | 7 |

- Both are in the archer line (`ARCH` in index.html): `uatk()`, `ucdr()` and `urng()` give them their civ's archer attack, reload and range bonuses, as for the foot archer, so a change to the `CIV` archer rows carries over. Neither outranges the Castle (8).
- **Mounted Crossbowman: shoots from the saddle.** No delay before the first bolt. While he spans (the 2.0 s cooldown), foot soldiers that close within 2.2 tiles are ridden away from (`DEFS.mxbow.kite`, in `combat()`; not against horsemen, nor on a held campaign post), and he turns to shoot again once the bolt is laid: he kites infantry on his own.
- **Mounted Longbowman: dismounts to shoot.** In range he gets down (`u.dism`; 0.8 s before the first arrow, `DEFS.mlong.dismount`), then shoots with the longbow's range and rate. Any move waits 0.6 s while he gets back up (`remount()`, in `stepMove` and the stick). That pause, and the time on foot, is when hobelars and knights catch him. Dismounted he is drawn as his civ's foot archer (`rideSet()`; England's archer set, so the Longbowman's own art takes over when it lands), with his riderless pony standing beside him (`drawPony`, the `pony` set), facing the way he rode in.
- **Counter loop:** both are archers on horses, so they carry the archer's bonuses (×3 vs men-at-arms, ×1.5 vs pikemen) and beat infantry. Both kinds of cavalry run them down: the hobelar (4.3, `BONUS.hob` ×2 vs both) and the knight (3.4, 180 HP; the Franceis' ×1.5 vs archers covers both). Braced pikes take the Mounted Crossbowman's saddle shots at ×0.35, like any mounted blow (`DEFS.mxbow.mounted`). The dismounted Mounted Longbowman shoots as a man on foot, so brace does not apply to his arrows (`!src.dism` in `damage()`).
- **AI:** levels 6-10 keep a share of their army as their civ's mounted shooter (`LV.ms`, 10% at level 6 to 18% at 10), trained at their Stable after the knight share. `MS_ON` gates the button and the AI on the sets being loaded.
- **Art** (`run_mounted_v1.sh`, the hobelar's pipeline): the hobelar's TRELLIS.2 garron, re-rigged with `--rear 0` so it stands still under the shot, and two new riders from Codex A-pose views (`art/source/mounted`). The crossbowman rider wears a kettle hat, mail coif, a dark padded jack with mail sleeves, a short team tabard, a bolt case and a sword. The longbowman rider wears the Longbowman look: a kettle hat, mail coif and sleeves, a team surcoat with three gold lions, an arrow bag and a sword. The red views are the blue ones recoloured (`red_views.py`), so the red bake differs only in the cloth and the masks come out clean.
  - **Mounted Crossbowman clips:** idle and walk seated with the crossbow carried across the body. The attack is the foot Crossbowman's tracked shoot-and-span clip (from the user's Gemini video, `crossbow_v1/motion/attack_clip.json`: aim, loose at 0.125, lower, span, lay a bolt, raise) on the saddle, with the legs keyed to the seat and the span's stoop cut to a lean over the pommel (spanned against the saddle, as in `ref/mounted_crossbowman_ref.mp4`). In death he is thrown and the crossbow falls.
  - **Mounted Longbowman clips:** idle and walk with the longbow held upright in his left hand, and death; no attack clip.
  - **The `pony` set:** the riderless garron's idle.
  - All three sets are 256-colour quantized and ship as blue plus runtime-tint masks: `mxbow` 4.27 MB + 0.13 MB of masks (the blue + red bake was 20.7 MB), `mlong` 3.03 + 0.11 MB, `pony` 0.51 + 0.01 MB. `ios/WebGame` grew by 8.3 MB, from 152.3 to 160.6 MB.
  - **Textured from all four Codex A-pose views** (front, back, left, right; 2026-10-20). The first bake used the fronts only, while Codex hung on the Spark; both riders were re-done from the full set.
- **Tests:** `tests/test_mounted_shooters.py` (Playwright WebKit against file://; screenshots to `art/out/castle_age/mounted/`).

## The Siege Workshop (user, 2026-10-17)

A Castle Age (III) building that trains **rams, mangonels and springalds**. It gives a Castle Age army a way to crack castles, towers and walls, and a way to punish packed formations (schiltrons, archer blobs).

| | Value |
|---|---|
| Unlocked by | Castle Age (III) |
| Cost and time | 200 wood, 30 s |
| HP and footprint | 900 HP, 3×3 (the Barracks size) |
| Trains | Ram, Mangonel, Springald |

| Unit | Cost | HP | Atk | Range | Cooldown | Speed | Train | Role |
|---|---|---|---|---|---|---|---|---|
| **Ram** | 160 wood, 75 gold | 220 | 4 (×10 vs buildings) | 1.2 | 3.0 | 1.2 | 18 | attacks **buildings only**; takes ×0.2 from arrows (unit, tower or castle); dies to melee |
| **Mangonel** | 160 wood, 135 gold | 70 | 30, splash radius 1.0 | 7, minimum 3 | 6.0 | 1.0 | 20 | area damage vs packed units; hurts its own side in the splash at half damage; slow shot that can be walked out of |

**Mangonel vs buildings and rams (user, 2026-10-19: "mangos should be good vs buildings and rams"):** ×2.5 vs buildings (75 a stone) and ×1.5 vs rams (45, full damage, not counted as an arrow). A ram in range is its first target, moving or not.
| **Springald** | 75 wood, 75 gold | 50 | 10, the bolt passes through every unit on its line | 7 | 3.6 | 1.0 | 14 | anti-infantry lines; ×0.2 vs buildings |

**How they fit the counter loop.**

- **Ram beats Castle and towers:** arrows barely scratch it, so defenders must sally out with melee. Knights and men-at-arms kill rams fast.
- **Mangonel beats braced pikes and massed archers:** Bannockburn's schiltrons and England's longbow lines are exactly the packed targets it wants. Knights run it down inside its 3-tile minimum range.
- **Springald beats infantry lines** at range, and loses to knights and to anything that closes the gap.
- None of the three outranges the Castle (8). Only rams survive walking up to it.

**Engine notes.**

- The ram's buildings-only targeting is one check in target selection; the ×10 vs buildings and the springald's ×0.2 go into the same `BONUS` table as pike→knight (keyed on `t.kind==='bld'`).
- The ram's ×0.2 from arrows goes in `damage()`, beside the brace check, for any ranged source (units, towers and the castle).
- **Mangonel:** a new projectile kind in `arrows[]`: lobbed to a ground point (not homing), splash on landing, minimum-range check in `combat()`.
- **Springald:** a bolt that keeps flying to full range and damages each enemy unit it passes within 0.4 tiles of, once each. Both are small additions to the existing arrow code (`spawnArrow`, about line 1055).
- Siege units are not villagers or soldiers: they don't garrison in buildings, don't brace, and don't count toward the "return fire" logic as melee.
- **Rams can be garrisoned (user, 2026-10-18).** As in AoE II, a ram carries up to 4 foot soldiers (men-at-arms, pikemen, archers; not cavalry, not villagers). The soldiers inside are safe from arrows, walk up to the wall with the ram, and step out when it is destroyed or ungarrisoned. Reuses the building garrison code (`garrisoned`, the Garrison/Ungarrison buttons) with the ram as the holder. **Every soldier inside makes it faster and hit harder (user, 2026-10-18).** The soldiers push and swing alongside the 4-man crew:

| Soldiers inside | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| Speed (base 1.2) | 1.2 | 1.30 | 1.39 | 1.49 | 1.58 |
| Attack vs buildings (base 4 ×10) | 40 | 48 | 56 | 64 | 72 |

That is +8% speed and +20% attack per soldier, so a full ram moves about a third faster and hits 1.8× as hard. **Superseded 2026-11-22 (owner: infantry only, speed and attack):** only infantry ride now (no archers), +15% attack and +6% speed a man, capped at +60% / +25%, 4 men in a Ram and 5 in an Armoured Ram, a Crew button (`C`); see docs/IMPERIAL_AGE.md "Ram crew". An empty ram still works, but slowly. These are starting numbers to tune in play. The bonus goes into `uspd()` and the ram's line in `damage()`, read from the ram's garrison count. The ram's panel shows the count, for example "Ram · 3/4 inside".
- **Every siege engine comes with a crew (user, 2026-10-18): 4 or 5 men who push it.** The crew is part of the unit and its sprite, not separate units: they die with it and can't be targeted on their own. Mangonel crew, from the user's reference sheet: two men at the windlass, one loading a stone into the sling, one or two hauling on ropes or pushing at the back. **Moving:** the crew pushes from behind and hauls on ropes in front. **Firing:** they crank the windlass, load the sling and step back as the arm throws. The crew wears team-colour tunics over gambesons with kettle hats or arming caps, so the team-colour mask covers the tunics.
- **AI:** in Castle Age, the AI builds one Siege Workshop when the player has a Castle or two or more towers, and sends 2 rams with its next wave. Mangonels come at levels 8-10 only.

**Sprites.** The engine itself is a rigid prop: a Codex turntable, then a TRELLIS mesh with no skeleton. Animation is keyed in Blender: wheels roll for walk, the ram's log swings, the mangonel's arm throws, the springald recoils; death is a collapse into planks. **The crew changes the cost:** 4-5 rigged bipeds per engine, built from one crewman body (Codex A-pose pair → TRELLIS → `rig_body.py`) with keyed push, haul, crank and load clips, each crewman posed and placed around the engine in Blender before the bake. Generate the engine and the crewman **separately**, as with the knight's horse and rider. About 6 frames per clip instead of 12 is still enough. The team colour is the crew's tunics plus a pennon. Roughly 5-6 MB each, base + mask. Reference (user, 2026-10-18): `art/source/castle_age/ref/mangonel_crew_16view.png` (16 views, 4 crew; frames 1-8 crank and load, 9-16 push and haul) and `mangonel_crew_scene.png` (the engine in use before a castle). **Ram** (user, 2026-10-18): `ram_crew_16view.png`. A covered ram: a timber frame on four iron-rimmed wheels with a gabled roof of hides, and a log with an iron cone head hung on chains from the ridge beam. Four crew inside, two on each side, swing the log by hand and push the frame. The crew is only partly visible under the roof, which also suits the garrison rule: the soldiers inside are protected. **Springald** (user, 2026-10-18): `springald_crew_16view.png`. A two-arm torsion bolt thrower (two twisted-rope springs, a heavy bolt with an iron head) on a turntable mount, on a four-wheeled cart. Three crew: in panels 1-8 one aims the bolt, one cranks the windlass at the back and one loads; in panels 9-16 two haul on ropes in front and one pushes. The turntable suits the game: the bow can swivel to the target while the cart stays put.

**Built 2026-10-18, stage 1: rules, ram garrison, AI, and the building's art.** The engines are canvas placeholders until their sprites are baked (stages 2-4 below).

- **Siege Workshop** (`DEFS.siege`): Castle Age only, 200 wood, 30 s, 900 HP, 3×3, build hotkey `R` on the military page, rally flag like the Barracks. It trains the Ram (`Q`), the Mangonel (`W`) and the Springald (`E`) at the table's costs, HP, speeds and train times. **Art is real:** `med_siege`, made the Stable's way: a Codex corner-on view with the Barracks and Stable attached for style (`art/source/siege/prompts/workshop_view.txt`: an open-fronted timber shed with a shingle roof, a half-built mangonel frame in the yard with its arm on trestles, spare wheels, stone shot, beams, a blue pennon), `matte.py`, `warp_workshop.py` onto a 3-tile footprint, and a pennon mask (`make_team_masks.py med_siege --prune`).
- **Ram** (`DEFS.ram`): attacks buildings only (`ramTarget()` in `acquire()`, and a guard in `combat()` drops an ordered attack on a unit; an attack-move keeps marching), fields excepted. `BONUS.ram.bld` ×10. It takes ×0.2 from any arrow-shooting unit, from the springald's bolt and from every tower, castle and Town Center volley; the mangonel's stone and melee do full damage. It never turns on a unit that hits it and stays out of the AI's sallies and alarms.
- **Ram garrison** (the building code, with the ram as the holder: `enterGarrison`, `releaseGarrison`, `spotNear`): up to 4 men-at-arms, pikemen or archers (`canRam`; never cavalry or villagers). Select them, tap **Garrison**, then the ram (or right-click the ram on desktop). Men beside it step in at once; the others walk to it (order `board`). Inside, they ride at the ram's position and can't be hit. They step out on **Unload** or when the ram breaks. The panel reads "Ram · N/4 inside". Measured speed 1.2/1.296/1.392/1.488/1.584 and attack vs a building 40/48/56/64/72 with 0-4 inside, exactly the table.
- **Mangonel** (`DEFS.mangonel`, `siege:true`): rides the trebuchet's `siegeCombat`/`trebTarget`/`spawnStone` path. The stone is lobbed to a ground point and does not home; it leaves 0.4 s into the throw and flies at 4.6 tiles/s, so 7 tiles takes about 1.5 s and a walking unit gets out of the ring. Splash 1.0: 30 at the centre and 60% at the rim, half to its own side, ×1 vs buildings. Inside 3 tiles it backs off and does not fire. An AI or idle mangonel picks the best clump and never one near its own men.
- **Springald** (`DEFS.springald`): `spawnBolt` flies a bolt at 13 tiles/s to full range (7.5) along the line of the shot. It hits every enemy unit it passes within 0.4 tiles, once each, and the first enemy building in its path stops it at ×0.2 (`BONUS.springald.bld`). No friendly fire.
- **Every engine** (`engine:true`, `isEngine()`): no blood, no brace (and it doesn't count toward a friend's brace), never garrisoned in a building. It splinters on death (a corpse plays the death clip once there is a sprite). Sight 4/6/6.
- **Skirmish AI** (`aiSiege`): in the Castle Age, once the player has a finished Castle or two Guard Towers, the AI lays one Siege Workshop and from then on keeps 2 rams. A lost ram is replaced. Levels 8/9/10 also keep 1/1/2 mangonels (`LV.mang`). When a wave marches, each ram takes `LV.ramLoad` foot soldiers out of it (levels 5-10: 1, 2, 2, 3, 4, 4), and the engines attack-move with the wave. Engines are outside `milCap` and the knight share, so barracks output is unchanged. An AI ram that men hack at lets its soldiers out to fight; an AI ram that breaks a building on the way goes on to the Town Center. Headless, level 10 against a player Castle: the workshop and both rams in about 60 s, 2 mangonels a minute later, both rams marched with 4 inside, and they broke a Wood Yard, the player's workshop and then houses.
- **Campaign:** unchanged (no workshop button under `CAMP`, and `aiThink` doesn't run there).
- **Tests** (headless Chromium, file://): age-up through the real research, the build button, a villager-built workshop, all three trained, the garrison numbers above, ride-along, unload, step-out on death, a knight and a villager refused, ×0.2 from an archer and a tower, an ordered attack on a unit dropped, mangonel splash on a 4-man clump (23-29 each, own man 9-10), no stone inside 3 tiles (it backs off to 3, then fires), a bolt through three men in a line (10 each, a man 1.5 tiles off the line untouched, flight 7.4 of 7.5 tiles), springald ×0.2 vs a house (2), AI rams at level 10, no page errors, and the campaign loads. Playwright WebKit on the Spark against file://: no errors besides the known AAC decode. Screenshots: `art/out/castle_age/siege/` (gitignored).
- **Open points:** the mangonel ×1 vs buildings, and whether the stone should count as an "arrow" against the ram (today it does full damage), are calls for play-testing. A player's ram and a springald get no standard unless they walk with soldiers.

**Stage 2, 2026-10-18: the Ram's sprite with its crew (real art).** `art/pipeline/run_siege_v1.sh` + `rig_siege.py` on the Spark:
- The engine: Codex views of the ram alone on magenta (`art/source/siege/prompts/_engine.txt`, `ram_*.txt`, the user's 16-view crew sheet attached), keyed with `prep_magenta.py`, one TRELLIS.2 shape from the side profile, and a texture pass from 4 views. `rig_siege.py` lays the long axis on Y, finds the front from the head's overhang, and scales it to 9.5 units (a man is 4.2). It cuts the moving parts out of the mesh by region: 4 wheels (the low outer vertices, clustered per axle), the log (the slice band of the middle column that spans the whole length), and the hide roof. Each part is weighted to one bone. Clips: wheels roll on the march; the log is driven home at the blow (impact frame 0), swings back, is hauled back and swung again; in the death the frame slumps and tilts, two wheels fall away, the roof slides off, 12 planks fly out, and the crew fall. A procedural team pennon flies on the roof.
- The crew: one crewman, Codex A-pose views (`_crew_front.txt`/`_crew_views.txt`: kettle hat, brown quilted jack over a royal-blue tunic). The red views are the blue ones with the tunic turned red (`red_views.py`). TRELLIS.2, the skin pass, and `rig_body.py` with derived clips per role (`ram`: hold, push, swing the log, die; `crank` and `load` for the other engines). Four of them stand inside the frame at the log, two a side, partly hidden by the roof.
- Baked at the units' camera and scale, 8 directions × 6 frames × idle/walk/attack/death, cells 176-184 px @1x, blue + red, then 256 colours (32.4 → 12.3 MB for both colours) and `make_team_masks.py ram --prune`: the blue set and masks ship, **6.5 MB**. The game switches from the canvas placeholder as soon as `manifest_ram.js` loads (`DIR_UNIT.ram`). Engines no longer carry a company standard (it covered the ram); their pennon and crew show the side.

**Stage 4, 2026-10-18: the Springald's sprite with its crew of three (real art).** The same route as the ram. TRELLIS.2 from 3 Codex views; the left view drew its springs turned, so it is left out of the texture pass. Length 8 units. `rig_siege.py` cuts everything above the turntable (the narrowest slice between the cart and the bow) onto an `upper` bone: it swings ±7° on the turntable while it waits, and recoils 0.55 units on the shot (impact frame 0). Crew: one cranks the windlass at the back, one loads at the side, and one aims at the rear quarter (the `crank` and `load` clips). On the march two haul in front and one pushes. Faces that straddle a part seam are deleted so the moving parts come away cleanly. Cells 224 px, 30.2 → 11.2 MB for both colours after 256 colours; blue + masks ship, **6.2 MB**.

**Stage 3, 2026-10-18: the Mangonel's sprite with its crew of four (real art).** TRELLIS.2 from 4 Codex views, length 9 units. TRELLIS put the arm's root low by the front posts and its cup high at the back over the windlass, so `rig_siege.py` traces the arm as the smooth top edge of the middle column behind the posts (the longest run of slices without a jump), takes a deeper cut near the tip to bring the sling cup along, and pivots it at its front end. The attack: the arm thrown 98° up against the crossbar at the release (frame 0), then winched back down over the cooldown. Crew: two at the windlass (`crank`) and two loaders, one each side (`load`: stoop for a stone, lift it into the cup). On the march the windlass men push at the back and the loaders haul in front. Cells 224 px, 42.6 → 14.7 MB for both colours after 256 colours; blue + masks ship, **7.7 MB**. The ram was re-baked the same day with the seam fix (its log no longer drags a sliver of the frame along).

**What shipped (end of 2026-10-18).**
- **Real art:** the Siege Workshop building, and all three engines with their crews (baked blue sets plus team masks; red is tinted at runtime). The canvas drawings (`drawEngine`) remain as a fallback, used only if a set's manifest is missing.
- **Placeholders:** none left in the game for the siege work. The crew's rope (hauling) and the mangonel's stone in the cup aren't modelled: the haulers pull on nothing, and the stone appears only as the projectile.
- **Size:** `ios/WebGame` grows by **21 MB** for the siege work (building 0.45 MB, ram 6.5, springald 6.2, mangonel 7.7, masks about 0.8). It was 125 MB when this work began; other agents' sets landed in the meantime, and it's 156 MB now.
- **Balance runs** (headless): 2 full rams break an ungarrisoned Castle in 102 s (each ends at half HP), 2 empty rams in 182 s; 5 men-at-arms kill a ram in 5.5 s; a mangonel kills 7 of 12 held pikemen in 30 s; a springald takes 60 HP off a file of 6 men-at-arms walking in from 8 tiles.
- **Open points:** (1) the mangonel ×1 vs buildings, and whether its stone should count as an arrow against the ram; (2) the tint cache: the engines' cloth boxes are large (the crew spread over the whole cell: ram 41 MB, springald 39 MB, mangonel 64 MB as RGBA if every frame were tinted). The LRU (64 MB) and the 3 ms per-frame budget hold this, but a battle with many red engines will re-tint more often. Measured headless with 2 red rams, 2 red mangonels, 6 red knights and 10 red foot on screen (moving, then shooting): 593 patches in 6 s, 21 MB held, no evictions, 0.4 ms a patch on average (peak 2 ms). It is fine at today's armies; smaller per-crewman mask boxes would make it cheaper. Also measured: the siege train doesn't starve the AI's infantry at levels 5 and 7. With the player holding a Castle, the AI keeps 2 rams and the same army (14.8 vs 13.8 at level 5, 19.8 vs 19.8 at level 7, over 10 minutes after its age), because it sits at `milCap` with wood to spare. (3) The crew tunic skirt flares a little on the push (`rig_body.py` weights the skirt to the thighs). (4) An Onager re-skin for the Imperial Age can reuse `rig_siege.py` as is.

**Name (user, 2026-10-18: "i like period correct names").** The bolt thrower is the **Springald**, the name used in 13th-14th-century England and France; "scorpion" (scorpio) is the Roman name. Edward I brought springalds and the great trebuchet *Warwolf* to the siege of Stirling Castle in 1304.

## Imperial Age (IV): maybe later

Not planned yet. **Decided so far:** if it comes, the **Castle trains trebuchets** (not the Siege Workshop), **knights upgrade to Chevaliers**, and **the Mangonel upgrades to the Onager** (user, 2026-10-18; as in AoE II: more damage and a wider splash, a re-skinned engine with the same crew). **Names (user, 2026-10-18):** the knight's Imperial tier is the **Chevalier** (period French for a knight; "Cavalier" is a 1600s word), and **Onager** stays even though it is the Roman name, because players know it from AoE II.

**Onager shot (user, 2026-10-19: "in imp we can have them shoot many boulders, flaming"):** in the Imperial Age the Onager throws a **scatter of flaming stones** instead of the Mangonel's single stone. Proposed first numbers, to tune in the sandbox: 5 stones of about 9 damage each, every one with its own small splash (0.7 tiles), spread at random over a ring about 2 tiles across around the aimed point. The total damage on a clump is higher than the Mangonel's 30, but it is spread thinner, so it shreds a blob of archers and does less to one tough target. The same rules as the Mangonel: half damage to its own side, ×2.5 against buildings (shared across the stones), and it avoids aiming where its own men stand. **Look:** each stone carries fire (an orange core, an ember trail, smoke) and leaves a short burst of flame and scorch where it lands. Burning pitch and tow, no gunpowder. A lingering fire on the ground is a later idea, not part of the first version.

**Cavalry by century** (user, 2026-10-17; reference sheet `art/source/castle_age/ref/armor_by_century.png`, "European Armor through the Centuries"): "i think it can go 12, 13, and 14. 14 reserved for franks."

| Unit | Age | Panel | Look |
|---|---|---|---|
| **Knight** | Castle (III) | 12th century | conical helm with a nasal over a full mail coif (ventail over the chin), mail hauberk, mittens and chausses, long team surcoat, heater shield, sword at the belt; mounted with a couched lance and pennon on a destrier in a team caparison. No great helm, no plate |
| **Chevalier** | Imperial (IV), future | 13th century | flat-topped great helm, full mail, surcoat (not plate) |
| **Gendarme** | Imperial, Franceis only, future | 14th century | transitional plate over mail, visored bascinet: the French civ's top-tier unique upgrade |

Team colour stays flat cloth (surcoat, caparison, shield, pennon); the panels' heraldry (lions, crosses, lilies) is not copied. Confirmed by the user on 2026-10-17.

**Unit lines by age, revised (user, 2026-10-19).** This replaces the man-at-arms plan below.
- **In the game (2026-10-19, branch `feature/castle-infantry`):** Feudal men-at-arms wear the new 12th-century look (`run_maa_v5.sh`: nasal helm over a mail coif, hauberk, plain team surcoat, hose; the v4 arming sword and a procedural kite shield with a team face, on the v4 rig and clips; it replaces the `man_at_arms` set in place). At the Castle Age they become **Two-Handed Swordsmen** on their own, like the archers: `CIV._all` rows `swordsName` / `swordsAtk` / `swordsCdr` / `swordsHp` / `swordsSpd` (one value per age; the Doppelsöldner is a third value later), `uname()`, `uatk()`, `ucdr()`, `uspd()`, the HP on the spot in `advanceAge()`, the Barracks button, and their own set `two_hander` in `dirSet()` (`run_two_hander_v1.sh`: sallet, brigandine, team sleeves and skirt, a procedural Zweihänder; every clip derived from the man-at-arms v4 and keyed, the attack a big overhead cut, 1.3 s). **The campaign keeps plain men-at-arms** (`swLine()` returns the Feudal value while `CAMP` is set): the battles are 1297-1314, and the heroes (Wallace, Moray, Randolph, Edward Bruce, Douglas) carry their own stats. Imperial (Doppelsöldner, Halberdier, Elite) is not started.
- **Man-at-Arms line:** Feudal (II) = Man-at-Arms (a 12th-century look, sword). Castle (III) = **Long Swordsman** (owner, 2026-10-20: longer sword, Castle Age armour; the Two-Handed Swordsman moved to Imperial) (Zweihänder). Imperial (IV) = the German name, the **Doppelsöldner** (Landsknecht "double-pay man").
- **Pikeman** to **Halberdier** in Imperial.
- **Elite:** every unit gets an "Elite" upgrade in Imperial (Elite Longbowman, Elite Crossbowman, Elite Hobelar and so on).
- **Range by age (user, 2026-10-19):** every age gives every ranged unit +1 range (archers, crossbows, mounted shooters; not siege engines). In the Castle Age that makes the Crossbowman 6.5 and the Longbowman 7.5 (5.5 base +1 England +1 age). In Imperial, +1 more for all, and England can buy **Yeomen** at the Castle (the crown tech) for another +1: the Elite Longbowman at 9.5. Ranged units must **never outrange the Castle** (user): they may only match it. So the Imperial Castle rises to range 9.5, the same as the Elite Longbowman with Yeomen (in the Castle Age it's 8 vs 7.5).
- **Order of work:** finish the Castle Age first ("let's focus on getting castle age right before worrying about imp").

**Man-at-Arms line by age** (user, 2026-10-17: "in imp, the maa, becomes the 2 handed swordsmen"):

- Feudal (II): a 12th-century man-at-arms with a sword.
- Castle (III): a 13th-century look, sword.
- Imperial (IV): the **Two-Handed Swordsman**, after the Landsknecht Doppelsöldner with a Zweihänder. Their historical job was breaking up pike blocks, so it keeps and strengthens the man-at-arms' role as the pike counter.
- History note: the real Doppelsöldner date from about the 1480s to the 1540s, later than the 14th-century Imperial look of the other units. That is a deliberate game call.

- **Chevalier:** an age-based upgrade like England's archer→Longbowman: the name comes from a per-age row (as `CIV.archerName` feeds `uname()`), the stats from a per-age bonus, and a new sprite set (a new rider on the same horse rig) chosen in `dirSet()`. The comment on `DEFS.knight` marks the spot; no code yet.

- **Accuracy:** a plain trebuchet scatters (up to 1.5 tiles vs units, 0.5 vs buildings); England's **Warwolf** upgrade at the Castle removes the scatter and leads moving targets (see Civ bonuses).
- A trebuchet would be the one engine that outranges the Castle: range about 16, with pack/unpack (it can't move while set up and can't fire while packed), huge damage vs buildings, near-useless vs units.
- **The code already exists, unused** (`DEFS.treb`, `campTreb()`, the stone projectile, `drawTreb`). It was in the campaign briefly on 2026-10-17 and the user removed it (no trebuchet at the three battles). When the Imperial Age arrives, training it at the Castle is a `cost`/`t` and a button, since the stats are already in `DEFS`.
  - **Stats:** 150 HP, speed 0.8, range 16 tiles, minimum range 4, one shot every 8 s. The stone is lobbed to a ground point (it does not home, so a walking unit leaves the marked ring and is missed), with splash radius 1.3: 40 to a unit at the centre (60% at the rim), x4 to a building (160), half to its own side. Arrows do full damage to it, and it cannot attack in melee, so men-at-arms and knights are its answer.
  - **Behaviour:** an AI trebuchet holds the spot where it was placed, picks the clump with the most enemies in a splash (never one near its own men), drops targets that leave its range instead of walking after them, and backs away from anything inside 4 tiles. When it hurts held AI troops, the nearest six of them sally against it (once per 12 s), so a trebuchet cannot shell a held line for free. A player's trebuchet is a normal unit with attack orders, and fires at the best clump in range on its own when idle.
  - **Art:** drawn on the canvas for now (`drawTreb`): a wooden A-frame, beam, counterweight box and sling, about twice a soldier's height, with the team pennon and a band of team cloth on the counterweight. The arm swings 190 degrees in 0.9 s and is winched back during the reload. No Codex image: the castle sprite's image came from a manual Codex paste, with no script in `tools/`. A baked sprite pair can replace it later.
  - **TODO:** pack/unpack (fires only while set up, moves only packed), and a baked sprite.

## The visual era change

**Decided (user, 2026-10-17), a later job after the knight, no art yet:** the man-at-arms gets age looks from the same reference sheet. **Feudal (II)** = a new 12th-century man-at-arms with a sword; **Castle (III)** = an upgrade to a 13th-century look, also with a sword. The spear stays the pikeman's. The notes below predate that decision.

Castle Age could also change how existing units look, for example plate limbs and bascinets. **This is deferred.**

- The user already decided that re-rendering isn't worth it at phone size, where a unit is about 30 px tall.
- The current man-at-arms already wears plate limbs, so it reads as transitional anyway.
- The age shows instead through the new units, the castle, the II→III badge and the sting.
- Later, if adoption justifies it: re-bake the man-at-arms and archer with an age-III costume on the same rigs and clips. That doubles their sprite sets unless runtime tinting lands first.

## Sprite production plan and size budget

**How units are built today.** All of this runs on the Spark, which is reserved for another agent's renders during this phase.

1. A Codex or GPT turnaround or A-pose sheet.
2. A TRELLIS.2 body (`trellis_units_v1.sh`).
3. A Blender rig: `rig_body.py` for bipeds, `rig_quadruped.py` for the boar and sheep.
4. Motion from Veo clips through MediaPipe and `video_to_clip.py`, plus procedural keys (`idle_v1.sh`, `--synth`).
5. A bake with `bake_sprites.py` at the man-at-arms v4 camera: 8 directions × 12 frames per clip, 4 clips (idle, walk, attack, death).
6. Install with `install_unit_sprites.py`.

| Unit | Path | Effort | Frames | Size per colour |
|---|---|---|---|---|
| **Pikeman** | Reuse the man-at-arms biped rig. The body comes from a Codex A-pose front/back pair (the turntable is the look reference; TRELLIS wants A-pose). The pike is a procedural prop, like the archer's longbow. Clips: walk (the man-at-arms walk with arm gains), idle/braced (pike levelled, keyed), attack thrust (one Veo clip or keyed), death (the man-at-arms death). | **low**: 1-2 days, 0-1 Veo clips | 384, canvas about 160 × 200 because the pike sticks up | about 7 MB |
| **Mounted Knight** | Three parts: a horse body (Codex horse-only sheet, then TRELLIS), `rig_quadruped.py` extended with a trot/gallop and a "fall" death, and a seated rider (biped, parented to a saddle bone) with lance and shield props. Generate the horse and the rider **separately**: one TRELLIS pass on horse and rider together fuses them. Attack is the rider's swing over the horse's walk cycle. Death is the rider falling and the horse going down (boar-style keyed pose). | **high**: 3-5 days, the most expensive item here | 384, canvas about 240 px | 10-13 MB |
| **Longbowman** | **New sprite (user, 2026-10-18):** a red surcoat with England's three gold lions on the chest, worn over mail, with the longbow. Reuse the archer rig and clips with a new Codex A-pose body (red surcoat with three lions passant guardant, mail sleeves and coif showing). **Done 2026-10-19** (`run_longbow_v1.sh`, set `longbow`, chosen in `dirSet()` when `uname()` says Longbowman): baked blue, tinted red at runtime; the lions are gold in both bakes, so they stay out of the team mask and a red or a blue English army keeps gold lions. | **low**: about 1 day, no Veo | 384 | about 6 MB (blue + red sets until runtime tinting lands; the lions stay gold, outside the team mask) |
| **Castle** | Done. A single building sprite. | done | 1 | 0.8 MB |

**Budget.**

- Today `ios/WebGame` is 139 MB: sprites 84 MB, of which 37 MB is the blue set and 37 MB the red set; audio 32 MB; intro 21 MB. The 200 MB cellular-download prompt applies to the whole app.
- **Baked blue + red** (today's method): the new units add about 35-40 MB, for about 175-180 MB. That is uncomfortably close to 200 MB, and every extra colour costs about 60 MB more.
- **Recommended: one base set plus one team-colour mask set, tinted at runtime.** As `ROADMAP.md` already proposes, a mask set is about 40% of a colour set.
  - The new units cost about 25 MB.
  - Converting the existing red sets to masks saves about 22 MB (37 MB of red becomes about 15 MB of masks).
  - Net: about +3 MB, so the app stays around 140 MB, and there can be any number of colours (civs with home colours, alternates when two civs share one).
- **Tinting with no `getImageData`** (file:// taints every canvas on the phone). **Shipped 2026-10-18** (step 2 below):
  - The planned plain `'color'` blend does not match the baked red: it gives every cloth pixel the same chroma, and the blue cloth is a muted navy with about a third of the red cloth's chroma, so the best `'color'` fill is a pinkish brown.
  - The recipe used (`makePatch` in index.html) tints only each frame's cloth box, as a small patch drawn over the blue frame:
    1. Draw the base 4×, so its edge is opaque.
    2. Fill a neutral grey with `'color'`: the cloth becomes grey at its own luminance.
    3. Fill the team colour's fill with `'overlay'`: 2·L·fill, so the cloth keeps its own shading.
    4. Cut to the mask with `source-in`, then to the sprite with `destination-in`.
    - The castle instead gets a whole tinted copy, the patch laid on with `source-atop`, because its flags have soft cut-out edges.
    - **Per-unit recipes (2026-10-18 follow-up).** A set can add a `'screen'` lift before the overlay and a `'color-dodge'` grey (a gain) after it.
      - The knight's baked caparison is a glossy scarlet, lifted in the shadows (red ≈ a + b·L, not 2·L·fill), so overlay alone gave a dull crimson.
      - The tool fits two candidates per set and keeps the one with the lower whole-sprite rms against the baked red: the least-squares overlay fill, and a fill + lift + dodge recipe matched on the quantiles of the distributions. Pixel-wise least squares regresses to the mean and flattens the gloss.
      - Result: the knight and the castle take the new recipe (knight rms 34.7 → 28.4, castle 6.2 → 2.8); the infantry keep their fills.
    - **Rim.** Unit masks include the cloth's part-transparent pixels and its strongly blue anti-aliased rim (2 px), so a pennon has no blue edge. The patch adds at most α(1−α) coverage on those rim pixels.
  - Verified in Playwright WebKit (Linux) and Chromium against a file:// page: identical to the simulated formulas to about 1/255, alpha exact, tainted canvas, no exceptions.
  - Masks come from `art/pipeline/make_team_masks.py`, derived from the blue+red bakes. Each frame's cloth box is cropped and packed into one alpha-only 4-bit PNG strip per clip and facing (`sprites/masks/`, `sprites/manifest_masks.js`), with a per-unit fill fitted to the baked red.
  - Patches are cached per frame and colour in an LRU capped at 32 MB. Every red frame of today's units is about 24 MB, a big battle about 10 MB.
  - Idle and walk are pre-warmed in the background, and a per-frame budget (3 ms) holds a unit's last frame rather than ever drawing it blue.
  - The baked red sets are removed. `?tint=0` forces baked sets, which now exist only in git history.
  - New units: bake blue + red as before, install, then `make_team_masks.py <unit> --prune`.

## Build order (each step playable)

1. **Age-up and Castle.** The Town Center research, the requirement check, the II/III badge, and the Castle using the finished sprite, the flag mask and arrows. England's Longbowmen are stats only. Civ bonuses move into the `CIV` table. This needs *zero new unit art* and is playable at once: the castle is a stone sink and strongpoint, and English archers get +2.
2. **Runtime tinting.** Start with the castle flags, then convert the existing red sets to masks. Do this before any new unit sprite, so new units ship as base + mask from day one.
   - **Done 2026-10-18** (branch `feature/tinting`): man-at-arms, archer, pikeman, both villagers and the castle are base + masks. `ios/WebGame` went from 153 MB to 110 MB.
3. **Pikeman.** The sprite, the `BONUS` table, brace as a pikeman trait with the split factor, and Scotland's speed extended to pikes. The Falkirk and Bannockburn schiltrons become real pikemen.
   - **Done 2026-10-17.** Body: Codex A-pose views (`art/source/pikeman/`, prompts + `run_codex.sh`) → TRELLIS.2 → `art/pipeline/run_pike_v1.sh`. No video: walk = the man-at-arms walk with the pike arm damped to 0.12; idle = braced (keyed, pike levelled ~19° up, two-handed); attack = a keyed two-handed thrust with a short lunge; death = the man-at-arms death with the pike dropped on the ground. The pike is `rig_body.py` prop kind `pike` (7.1 units, 1.7× his height) in three placements (`pike_up` walk, `pike_lvl` idle/attack, `pike_down` death, a `bone=none` ground prop). Baked blue + red, about 6 MB per colour (cells 100-124 px @1x).
   - Rules: `DEFS.pike` (`minAge:3`, Barracks, hotkey E); `BONUS` in `damage()`; braced pikes take ×0.35 from knights and ×0.75 from foot. Until step 4 the campaign's horsemen are men-at-arms with `mounted:true` (commanders, Falkirk's knights, Bannockburn's vanguard and de Bohun), and braced pikes treat them as knights for the brace factor only (no ×3). `brace:true` units keep the old flat ×0.35.
4. **Mounted Knight.** The sprite, the Castle trains it (the Stable since 2026-10-18), the charge, and the AI knight share. The campaign's mounted commanders and English knights become real knights.
   - **Rules done 2026-10-17** (commit 86281f0d): `DEFS.knight` (finished Castle only, Castle Age, hotkey Q), charge, campaign knights and heroes (Falkirk 12 + 5 knights, Bannockburn vanguard 6, de Bohun a 320 HP knight leader; Surrey, Cressingham, Edward I, Edward II and the Bruce mounted; Wallace, Moray, Randolph, Edward Bruce and Douglas on foot). The AI knight share waits for AI aging (step 6).
   - **Attack = a couched-lance strike** (user): the lance is upright or slanted at idle and on the gallop and is lowered, tucked under the arm, for the attack. The whole clip plays for the charge (the +14 first blow, once per 20 s); every later blow in the melee loops the thrust frames around the hit as a short jab (`KNIGHT_JAB`), same frames, no extra size. Possible polish once runtime tinting frees space: "lance on the charge, sword in the melee", a sword clip for post-charge blows (about +3 MB per colour).
   - **Art done 2026-10-18** (blue + red, 8 dirs × 12 frames × idle/walk/attack/death, cells 150-182 px @1x, 10.3 MB for both colours after a 256-colour libimagequant pass, `quantize_sprites.py`; 26.4 MB before). Pipeline: horse = Codex destrier with a blue/red caparison (`art/source/knight/`), TRELLIS.2, `rig_quadruped.py --knight` (gallop, idle, half-rear attack, falling death, saddle bone); rider = 12th-century mail knight (nasal helm, coif, hauberk, chausses), seated clips on `rig_body.py`, lance with team pennon and heater shield props; `rig_knight.py` puts him on the saddle and throws him clear in the death; `run_knight_v1.sh` runs it all. Screenshots: `art/out/castle_age/knight/` (gitignored).
   - Still weak: the caparison is a vivid blue (the TRELLIS texture itself), the falling rider is hard to pick out from the horse in some directions, and the jab loop includes the horse's half-rear frames.
5. **Siege Workshop.** The building, then the ram first (it answers castles and towers and needs no new projectile code), then the springald bolt, then the mangonel's lobbed splash shot. The AI's rams.
   - **Rules, garrison, AI and the building sprite done 2026-10-18** (see The Siege Workshop); the engines' baked sprites with crews follow.
6. **AI aging and levels.** The `ageAt` and `knight` columns, "Start in Castle Age" for levels 8-10, and the campaign `age` field, with Bannockburn in Castle Age.

**Later / other civs (backlog):** cavalry archer (an eastern civ's unique unit); the Imperial Age (IV) with trebuchets from the Castle; age-III costumes for existing units; age variants of buildings; more civs with one-line bonuses and home colours.

## Concept art (phase 1)

All of it is in `art/source/castle_age/`. The prompts are in `prompts/` and the tools in `tools/`. Each sheet is 16 views in a 4×4 grid on grey, like the user's castle sheet, with team cloth in flat blue.

- `knight_turntable.png` (second attempt): a great helm, mail, small couters and poleyns, a plain surcoat and caparison, a heater shield and a lance with a pennon.
  - **Weakest sheet.** The camera is about 20° above the subject, not the castle sheet's 35°, and the 22.5° rotation steps are uneven (rows 1 and 4 nearly repeat).
  - The horse reads as a stocky cob with feathered hooves. Real destriers were not huge, but it looks short beside the rider.
  - Good enough for look and colour; production needs separate horse-only and rider-only sheets anyway.
- `pikeman_turntable.png`: a kettle hat, mail over an aketon, a blue tabard and a buckler. The pike is about 1.7× his height, more a long spear than a 4.5 m schiltron pike.
  - Keep it that length for the sprite: a true pike would roughly double the frame canvas.
- `longbowman_turntable.png`: an aketon, a haubergeon, a kettle hat, a yew longbow in the left hand and a buckler.
  - Stocky, short-legged proportions, and uneven rotation. Not needed for production: the Longbowman reuses the archer sprites.
- `castle_source_codex.png` → `med_castle.png` (+ `_red`, `_mask`, `.json`): the strongest piece, ready for phase 1 step 1.

## Spain and the Conquistador (the Mounted Hand Cannoneer; user, 2026-11-18, renamed 2026-11-19)

**2026-11-19:** the unit is called the Conquistador (`mhc`), hits for 17, and is trained at the CASTLE (`DEFS.mhc.at='castle'`, `CIV.spa.unique`, hotkey Q), not the Stable, which keeps Spain's Mounted Crossbowman. The AI queues it from a finished Castle. The notes below still describe the earlier Stable version.

Spain (`spa`) is the French civ in every number: knights x1.5 vs archers (and vs mounted shooters), Crossbowmen at the Castle Age from `CIV._all`. What changes is the voice (Castilian, the `voice_es` bank: `vill_m_es` / `vill_f_es` / `soldier_es`, made by `art/pipeline/make_voices.py`, Chatterbox Multilingual `language_id="es"`, Kokoro seeds `em_alex` / `ef_dora` / `em_santa`) and one unique unit: the Stable trains the **Mounted Hand Cannoneer** (`mhc`) in place of the Mounted Crossbowman (`CIV.spa.mshoot`).

- Stats: 75 hp, 20 per shot every 3.4 s (5.9 dps, the crossbowman's 4.5), range 4 (+1 an age, `urng`), speed 3.2, 70 wood + 90 gold, 14 s, hotkey E. Not the archer line (`ARCH`): the civ's crossbow bonuses do not apply to it.
- The ball ignores armour: `BONUS.mhc` x1.5 against knights and men-at-arms. Hobelars run it down (x2) and Spain's knights x1.5 like any mounted shooter.
- It kites like the Mounted Crossbowman (rides away from foot closing within `kite` tiles while it loads). The shot is a flat, fast ball (`spawnArrow` kind `shot`, 19 tiles/s) with powder smoke and a synthesised report (`gunShot()`: there is no gun sample in the sfx bank).
- Colours: Spain wears red unless it meets England (blue); France wears blue unless it meets Scotland (`teamColour`), so France v Spain is blue v red.
- Art: the Mounted Crossbowman's rider on the hobelar's garron with a procedural hand-cannon prop (`rig_body.py` kind `handcannon`, `art/pipeline/run_hand_cannoneer_v1.sh`), baked as `mhc`. Until `sprites/manifest_mhc.js` exists the unit wears the crossbowman's set (`DIR_UNIT.mhc`).
- Banner: `img/herald_spain.png`, Castile and Leon quartered (castle on red, purple lion rampant on silver), built from the France banner's cloth and the Scotland lion recoloured.
- Skirmish only: the campaigns stay Scotland / England and England / France. `tests/test_spain.py` covers colours, the picker, the Stable, the shot and the AI.

## Holy Roman Empire at the Castle (2026-11-21; `ios/WebGame/hre.js`)
- Castle buttons for an Empire player: the **Doppelsoldner** (Q; the civ's unique unit via `CIV.hre.unique`, 70 food 70 gold, hp 85, attack 14, reload 1.4, speed 1.9, x1.5 vs pikemen, the `two_hander` set) and the infantry **Hand Cannoneer** (W; 70 wood 90 gold, the dismounted Conquistador's gun on foot, the `mhcf` set; Spain keeps the mounted one). Colours: red unless it meets England or Spain. Details in `docs/OVERWORLD_DESIGN.md` "Holy Roman Empire". The Imperial Age gives it the Arquebusier and the Gothic Gendarme (`docs/IMPERIAL_AGE.md`).
