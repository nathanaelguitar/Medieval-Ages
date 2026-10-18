# Castle Age (III): design plan

Status: phase 1 design (2026-10-16). **Build step 1 (age-up, Castle, Longbowmen, `CIV` table) is in `ios/WebGame/index.html` as of 2026-10-17**, and so is **step 3 (the pikeman)**, built ahead of step 2 (runtime tinting) as baked blue + red sets; steps 2 and 4-6 are not. **The campaign moved to the Castle Age on 2026-10-17** (all three missions, real Stirling Castle; see "Levels and campaign").
Concept art: `art/source/castle_age/`. Review board: `art/out/castle_age/overview.png` (gitignored, so rebuild it with
`art/source/castle_age/tools/overview.py`).

## Ages

The game has two ages today. There is no Age I or Dark Age. An Imperial Age (IV) may come later; the only thing decided for it so far is that the Castle then trains trebuchets (see the Siege Workshop section).

| Age | Era and look | What you have |
|---|---|---|
| **Feudal Age (II)**: every game starts here | mail, surcoats, kettle hats (c. 1250-1300) | everything in the game today |
| **Castle Age (III)** | the transition to plate (c. 1300-1350), knights and stone castles | Castle, Mounted Knight, Pikeman, England's Longbowmen, Siege Workshop (ram, mangonel, scorpion) |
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

- **Skirmish:** levels 1-7 start in the Feudal Age. Levels 8-10 could offer "Start in Castle Age (III)" for both sides.
- **Campaign (decided 2026-10-17, in the game):** every mission is fought in the **Castle Age (III) for both sides**, because the missions have castles. `campSetup` sets `AGE[0]=AGE[1]=3` before the armies are built, so England's archers are Longbowmen (7.5 range, 55 HP) from the first second and the HUD pill reads III (it sits beside the mission name). There is no age-up in a mission, and no building (the `!CAMP` gates stay).
  - **Stirling Castle is a real `castle` building** (5x5, 4800 HP, 8-tile arrows, the med_castle sprite, red flags for England) instead of a renamed Town Center. In Stirling Bridge it stands at (28,4) and in Bannockburn at (5,2): one tile north-west of the old 3x3, so its centre, the objective zone and the road are unchanged. England owns it in both missions and in both sides' games, so it shoots at Scots who come within 8 tiles.
  - **No trebuchet in the campaign** (user, 2026-10-17). One was added and removed the same day: Warwolf was at the 1304 siege of Stirling Castle, not at any of these three battles. The trebuchet code stays in the game, unused, for the Imperial Age.
  - Scripted armies can still include knights, because scripted units ignore the age. The campaign currently stands in men-at-arms for knights (the `HERO`/`LEADER` overrides) and for schiltron spearmen (`brace:true`). Phases 1 and 3 replace them with the real units.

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
| Trains | Mounted Knight | |
| Limit | none; the cost is the limit | |

- **Range** is 8 tiles, above the Longbowman's 7.5, so English longbows cannot outrange a castle. The answer is the Siege Workshop's ram (below). Mangonels and scorpions (range 7) are outranged by the castle too; only an Imperial Age trebuchet outranges it.
- **5×5, not 4×4:** the mockup shows why. At 4×4 the castle reads smaller than the 2×2 Guard Tower next to it, because the tower is tall and the castle is wide. At 5×5 it reads as the biggest thing on the map.
- **No Stable:** knights come from the Castle. That keeps the building count and the sprite count down. Pikemen come from the Barracks.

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
| Man-at-Arms *(existing)* | Barracks | 60 food, 20 gold | 95 | 9 | 1.1 | 1.0 | 2.1 | 9 | all-round melee; beats pikemen in a straight fight |
| Archer *(existing)* | Barracks | 40 wood, 30 gold | 50 | 6 | 5.5 | 1.5 | 2.25 | 9 | ranged; kills pikemen |
| **Pikeman** | Barracks (III) | 45 food, 25 wood | 80 | 6 | 1.6 (reach) | 1.3 | 2.0 | 8 | cheap, no gold; **×3 vs knights**; braces |
| **Mounted Knight** | Castle | 70 food, 80 gold | 180 | 14 | 1.2 | 1.2 | 3.4 | 14 | fastest unit; **×1.5 vs archers and longbowmen**; charge |
| **Longbowman** | England's archers, automatic at III | as Archer | 55 | 6 | **7.5** (5.5 +2) | 1.5 | 2.25 | 9 | England's unique upgrade of the archer |

**Counter loop:** pike beats knight, knight beats archer and longbow, archer and longbow beat pike, and men-at-arms beat unbraced pikes. Men-at-arms stay the generalist that holds the line, and archers stay the Feudal ranged unit for every civ.

**Engine notes:**

- **Bonus damage.** `damage()` has no armour classes today. Add one table, `BONUS[src.type][t.type]` (pike→knight 3, knight→archer 1.5, archer→pike 1.5), applied before the brace check. No armour system is needed.
- **Brace.** The `brace` flag and `braced()` already exist: three or more friends within 3 tiles, standing still, take ×0.35 melee damage. Make brace a **pikeman trait** (on by default for pikemen) and split the factor: ×0.35 against knights, ×0.75 against foot.
  - That keeps "schiltrons stop cavalry" true without making braced pikes immune to men-at-arms.
  - It also stays true to history: Falkirk's schiltrons were broken by archers, then by infantry.
- **Knight charge** (optional and cheap): the first hit after moving 2 or more tiles deals ×2. The unit's `moving` flag already exists.
- **Pikeman reach** of 1.6 lets the second rank strike over the first. That works with the existing `rng`, and no formation code is needed.

**Civ bonuses** (one line each, per age). The two Feudal bonuses are already in the game, hard-coded on team colour in `urng()` and `uspd()`. When the third value arrives, move them into a per-civ, per-age table rather than adding more `TEAM_COL===` checks. For example: `CIV.eng={archerRng:[1,2]}`, `CIV.sco={infSpd:[1.10,1.10], infTypes:[['swords'],['swords','pike']]}`.

| Civ | Feudal Age (II) | Castle Age (III) |
|---|---|---|
| England (red) | archers +1 range *(in the game, `urng()`)* | archers become **Longbowmen**: +2 range in total (7.5) |
| Scotland (blue) | men-at-arms move 10% faster *(in the game, `uspd()`)* | the bonus extends to **pikemen**: fast schiltrons, which close on archers before they can thin the ranks |

- **Proposal (not decided):** a Castle Age escalation for Scotland, so it keeps pace with England's second range step. **Either** Scottish infantry go from +10% to +15% speed in Castle Age (one number, same flavour), **or** "schiltron drill": Scottish pikemen brace with two neighbours instead of three. I lean to the speed step because it is the same idea at a larger number.
- **Longbowman, decided:** the upgrade is automatic at Castle Age, with no research button. That means zero UI and fits "England's archers *are* longbowmen".
  - Alternative: a 150 wood / 150 gold research at the Castle, which would give the Castle a second job.
- **Cavalry archer, backlog:** the user called it "for down the line, totally irrelevant for western Europe", so it moved to the "later / other civs" list below. Hobelars were mounted *infantry*, not horse archers. A horse archer belongs to a future eastern civ (Mongols, Saracens, Magyars, Byzantines). No concept sheet was made.

## The Siege Workshop (user, 2026-10-17)

A Castle Age (III) building that trains **rams, mangonels and scorpions**. It gives a Castle Age army a way to crack castles, towers and walls, and a way to punish packed formations (schiltrons, archer blobs).

| | Value |
|---|---|
| Unlocked by | Castle Age (III) |
| Cost and time | 200 wood, 30 s |
| HP and footprint | 900 HP, 3×3 (the Barracks size) |
| Trains | Ram, Mangonel, Scorpion |

| Unit | Cost | HP | Atk | Range | Cooldown | Speed | Train | Role |
|---|---|---|---|---|---|---|---|---|
| **Ram** | 160 wood, 75 gold | 220 | 4 (×10 vs buildings) | 1.2 | 3.0 | 1.2 | 18 | attacks **buildings only**; takes ×0.2 from arrows (unit, tower or castle); dies to melee |
| **Mangonel** | 160 wood, 135 gold | 70 | 30, splash radius 1.0 | 7, minimum 3 | 6.0 | 1.0 | 20 | area damage vs packed units; hurts its own side in the splash at half damage; slow shot that can be walked out of |
| **Scorpion** | 75 wood, 75 gold | 50 | 10, the bolt passes through every unit on its line | 7 | 3.6 | 1.0 | 14 | anti-infantry lines; ×0.2 vs buildings |

**How they fit the counter loop.**

- **Ram beats Castle and towers:** arrows barely scratch it, so defenders must sally out with melee. Knights and men-at-arms kill rams fast.
- **Mangonel beats braced pikes and massed archers:** Bannockburn's schiltrons and England's longbow lines are exactly the packed targets it wants. Knights run it down inside its 3-tile minimum range.
- **Scorpion beats infantry lines** at range, and loses to knights and to anything that closes the gap.
- None of the three outranges the Castle (8). Only rams survive walking up to it.

**Engine notes.**

- The ram's buildings-only targeting is one check in target selection; the ×10 vs buildings and the scorpion's ×0.2 go into the same `BONUS` table as pike→knight (keyed on `t.kind==='bld'`).
- The ram's ×0.2 from arrows goes in `damage()`, beside the brace check, for any ranged source (units, towers and the castle).
- **Mangonel:** a new projectile kind in `arrows[]`: lobbed to a ground point (not homing), splash on landing, minimum-range check in `combat()`.
- **Scorpion:** a bolt that keeps flying to full range and damages each enemy unit it passes within 0.4 tiles of, once each. Both are small additions to the existing arrow code (`spawnArrow`, about line 1055).
- Siege units are not villagers or soldiers: they don't garrison, don't brace, and don't count toward the "return fire" logic as melee.
- **AI:** in Castle Age, the AI builds one Siege Workshop when the player has a Castle or two or more towers, and sends 2 rams with its next wave. Mangonels come at levels 8-10 only.

**Sprites.** Siege engines are rigid props, which makes them the cheapest units to make: a Codex turntable, then a TRELLIS mesh with no skeleton. Animation is keyed in Blender: wheels roll for walk, the ram's log swings, the mangonel's arm throws, the scorpion recoils; death is a collapse into planks. About 6 frames per clip instead of 12 is enough. The team colour is a small pennon or cloth, so a mask set is tiny. Roughly 3 MB each, base + mask.

**History note.** In 1300s western Europe the bolt thrower was the **springald**; "scorpion" is the Roman name. Edward I brought springalds and the great trebuchet *Warwolf* to the siege of Stirling Castle in 1304. Keeping the name Scorpion is fine for a game. "Springald" is the period-correct option if we want it.

## Imperial Age (IV): maybe later

Not planned yet. **Decided so far:** if it comes, the **Castle trains trebuchets** (not the Siege Workshop).

- A trebuchet would be the one engine that outranges the Castle: range about 16, with pack/unpack (it can't move while set up and can't fire while packed), huge damage vs buildings, near-useless vs units.
- **The code already exists, unused** (`DEFS.treb`, `campTreb()`, the stone projectile, `drawTreb`). It was in the campaign briefly on 2026-10-17 and the user removed it (no trebuchet at the three battles). When the Imperial Age arrives, training it at the Castle is a `cost`/`t` and a button, since the stats are already in `DEFS`.
  - **Stats:** 150 HP, speed 0.8, range 16 tiles, minimum range 4, one shot every 8 s. The stone is lobbed to a ground point (it does not home, so a walking unit leaves the marked ring and is missed), with splash radius 1.3: 40 to a unit at the centre (60% at the rim), x4 to a building (160), half to its own side. Arrows do full damage to it, and it cannot attack in melee, so men-at-arms and knights are its answer.
  - **Behaviour:** an AI trebuchet holds the spot where it was placed, picks the clump with the most enemies in a splash (never one near its own men), drops targets that leave its range instead of walking after them, and backs away from anything inside 4 tiles. When it hurts held AI troops, the nearest six of them sally against it (once per 12 s), so a trebuchet cannot shell a held line for free. A player's trebuchet is a normal unit with attack orders, and fires at the best clump in range on its own when idle.
  - **Art:** drawn on the canvas for now (`drawTreb`): a wooden A-frame, beam, counterweight box and sling, about twice a soldier's height, with the team pennon and a band of team cloth on the counterweight. The arm swings 190 degrees in 0.9 s and is winched back during the reload. No Codex image: the castle sprite's image came from a manual Codex paste, with no script in `tools/`. A baked sprite pair can replace it later.
  - **TODO:** pack/unpack (fires only while set up, moves only packed), and a baked sprite.

## The visual era change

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
| **Longbowman** | **No new sprite.** England's archers are already the red archer set; the upgrade is stats only. Optional later: re-bake with a taller bow. | none | 0 | 0 |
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
4. **Mounted Knight.** The sprite, the Castle trains it, the charge, and the AI knight share. The campaign's mounted commanders and English knights become real knights.
5. **Siege Workshop.** The building, then the ram first (it answers castles and towers and needs no new projectile code), then the scorpion bolt, then the mangonel's lobbed splash shot. The AI's rams.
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
