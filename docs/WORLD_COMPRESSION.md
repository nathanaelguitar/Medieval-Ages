# World Compression: AoE2 Campaign Geography & Proposal for Medieval Ages

> **Scope:** Research into how *Age of Empires II* (AoE2) campaign scenarios compress real-world geography into a single playable RTS map while preserving an open-world feel, followed by a concrete compression, streaming, frontier, and mobile-budget proposal for *Medieval Ages* (`docs/OVERWORLD_DESIGN.md`, `docs/OPEN_WORLD_DATA.md`, `docs/SHIPS.md`, `docs/SAVE_V1.md`, `docs/ENCOUNTERS_API.md`).

---

## Part 1: How Age of Empires II Compresses Real Geography

*Age of Empires II* scenarios do not simulate cartography; they build a **conceptual, topological map** where recognizable silhouettes, relative positions, and iconic obstacles evoke a historical theater inside a tight RTS grid.

### 1.1 Scale Choices & Map Dimensions

Standard AoE2 random-map sizes are square grids measured in tiles (AoE2 Wiki / Steam guides):

| AoE2 Map Size | Tiles | Typical Use |
| --- | --- | --- |
| Tiny | 120 × 120 | 2-player skirmish, tight tutorial/tactical missions |
| Small | 144 × 144 | 3-player skirmish, compact regional scenarios |
| Medium | 168 × 168 | 4-player skirmish, single-valley campaigns |
| Normal | 200 × 200 | 6-player skirmish, multi-faction regional campaigns |
| Large | 220 × 220 | 8-player skirmish, broad theater campaigns |
| Giant (Huge) | 240 × 240 | Sprawling multi-kingdom campaigns |
| Ludicrous | 480 × 480 | 4× Giant area (added later; rarely used in classic campaigns due to pathfinding/pacing) |

Campaign scenarios are custom-built in the Scenario Editor (`.scx` / `.aoe2scenario`) rather than strictly tied to random-map presets, typically spanning roughly **120×120 up to 240×240 tiles** depending on scope *(see Uncertainty Notes — exact per-scenario `.scx` dimensions were not extracted from binary game files)*.

What makes AoE2's compression work is **variable, elastic scale**:
- **Single-city / micro-theater** (*Joan of Arc 5: The Siege of Paris*, *Saladin 6: The Lion and the Demon*, *Montezuma 4: La Noche Triste*): ~5–30 km of real geography compressed onto ~144–200 tiles (~**0.05–0.2 km/tile**), so walls, bridges, islands, and suburbs read like recognizable urban districts.
- **Regional valley / duchy** (*William Wallace 6–7*, *Joan of Arc 2–3: The Maid of Orleans / The Cleansing of the Loire*, *Saladin 3: The Horns of Hattin*, *El Cid 2: The Cid's Exile*, *Sforza* DE Po Valley): ~80–400 km compressed onto ~168–220 tiles (~**0.5–2.0 km/tile**). Towns that sit 20–50 km apart in reality (Chinon, Blois, Orléans; Jargeau, Meung, Beaugency; Milan, Brescia, Venice) become neighboring tactical pockets.
- **Sub-continental / multi-kingdom sweep** (*Barbarossa 1: Holy Roman Emperor*, *Barbarossa 4: The Lombard League*, *Barbarossa 5: Barbarossa's March*, *Genghis Khan 3: Into China*, *Genghis Khan 4: The Horde Rides West*, *Genghis Khan 6: Pax Mongolia*, *Attila 1–2: The Scourge of God / The Great Ride*, *Tariq ibn Ziyad 1–4*, and AoE2's *Real World* maps of Britain, France, Iberia, Italy, Europe): ~600–2,000+ km compressed onto ~200–240 tiles (~**3–10 km/tile**). Entire countries shrink to a single Town Center plus a ring of walls.

### 1.2 Landmark Placement & Spacing

Ensemble Studios (and later Forgotten Empires) consistently prioritized **relative topology over geodesic distance**:
- **Compass order stays recognizable:** In *Joan of Arc 1 (An Unlikely Messiah)*, Vaucouleurs sits at one end and Chinon at the far end along a clear route; in *Joan 2 (The Maid of Orleans)*, Chinon lies south, Blois northwest, and Orléans north across the Loire; in *Barbarossa 1 (Holy Roman Emperor)*, Barbarossa sits centrally with Austria, Bavaria, Saxony, Swabia, and Burgundy arrayed around him; in *El Cid 2 (The Cid's Exile)*, hostile Castilian towers hold the west while Moorish Zaragoza lies east across mountain ridges; in *Attila 2 (The Great Ride)*, open northern steppe drops into Balkan valleys (Naissus, Sofia, Dyrrhachium, Thessalonica, Adrianople).
- **Spacing tuned to Fog of War and base footprints:** An AoE2 Town Center is 4×4 tiles and a walled town covers ~15–25 tiles across. Neighboring landmarks/bases are typically placed roughly **40–80 tiles apart** center-to-center *(estimate from layout walkthroughs; not measured from binary `.scx` coordinates)* — far enough that fog-of-war hides the neighbor at start and leaves a real battlefield in between, yet close enough that a raid or scouting party hits something interesting every **30–60 seconds**.
- **Peripheral corners hold optional rewards or late threats:** In *Genghis Khan 1 (Crucible)*, tribal camps dot the central steppe while relics, sheep, and the Kara-Khitai wait in the outer corners.

### 1.3 Travel Times in AoE2

In *Age of Empires II: Definitive Edition*, unit speeds are defined in **tiles per in-game second**, multiplied by the game-speed setting (`1.0×` Slow, `1.5×` Casual, `1.7×` Normal — standard competitive/modern play, `2.0×` Fast):

| AoE2 Unit | Base Speed (tiles / game-s) | Real-Time Speed at 1.5× (Casual) | Real-Time Speed at 1.7× (Normal) | Time to Cross 168 Tiles (1.7×) | Time to Cross 240 Tiles (1.7×) |
| --- | --- | --- | --- | --- | --- |
| Villager | 0.80 | 1.20 t/s | 1.36 t/s | 2.06 min | 2.94 min |
| Militia-line (Infantry) | 0.90 | 1.35 t/s | 1.53 t/s | 1.83 min | 2.61 min |
| Knight | 1.35 | 2.03 t/s | 2.30 t/s | 1.22 min | 1.74 min |
| Transport Ship | 1.45 | 2.18 t/s | 2.47 t/s | 1.13 min | 1.62 min |
| Scout Cavalry (Feudal) | 1.55 | 2.33 t/s | 2.64 t/s | 1.06 min | 1.52 min |

*Sources: AoE2 DE unit speed tables (`unitstatistics.com`, AoE2 Fandom Wiki) and game-speed multiplier documentation (`steamcommunity.com`, `r/aoe2`).*

**Design takeaway:** Crossing an **entire regional theater** in AoE2 takes **~1.5 to 3.0 real minutes** for infantry (and ~1 to 1.7 minutes for cavalry). Moving from your Town Center to the next neighboring town or objective takes **~25 to 55 real seconds**. That cadence is why AoE2 scenarios feel open and adventurous without ever turning into an idle walking simulator.

### 1.4 How Rivers, Coasts, and Mountains Are Exaggerated

Real-world features scaled linearly onto a 200-tile map would vanish into sub-tile noise. AoE2 exaggerates them aggressively so they carry tactical weight:
- **Rivers become impassable walls with scripted crossings:** In *William Wallace 6 (Forge an Alliance)*, *William Wallace 7 (The Battle of Falkirk)*, *Barbarossa 1 (Holy Roman Emperor)*, *Genghis Khan 4 (The Horde Rides West)*, and *Sforza* (Po Valley), rivers are widened to **4–10+ tiles** of uncrossable water, pierced only by narrow shallows/fords or stone bridges guarded by towers. In *Genghis Khan 4*, scripted triggers even blow up bridge segments to force transport-ship flanks.
- **Coasts, lakes, and straits are inflated to justify navies:** In *Joan of Arc 2*, the Loire is wide enough to require transport ships; in *Montezuma 1 & 4 (Reign of Blood / La Noche Triste)*, Lake Texcoco dominates the center so causeways and island-hopping transports drive the mission; in *Tariq ibn Ziyad 1 (The Battle of Guadalete)*, the Strait of Gibraltar is expanded into a real amphibious landing theater; in *Real World: Britain*, the Channel and Irish Sea act as major naval buffers.
- **Mountains and forests become hard tactical corridors:** Instead of gentle elevation slopes, AoE2 turns ranges like the Pyrenees (*Tariq 4*), Anatolian highlands (*Barbarossa 5*), and Iberian ridges (*El Cid 2*) into impassable cliff bands and dense timber walls, carving deliberate narrow passes that funnel armies past castles, ambushes, or tolls.

### 1.5 How Scenarios Guide the Player

Even in open-ended maps, AoE2 rarely leaves the player lost:
- **Minimap flares & starting scout reveals:** Key destinations (towns, relics, enemy forts, allied camps) briefly flash through fog-of-war or ping with minimap flares at the start of a mission so the player knows the compass bearing immediately.
- **Visible flags and roads:** Colored flag objects mark rally/destination zones (*Joan of Arc 1* blue flags where neutral troops join you; trigger zones in escort missions); dirt roads visually connect settlements so simply following a road leads to content.
- **Layered & branching victory conditions:** Open sandboxes like *Genghis Khan 1 (Crucible)* ("win over the Mongol tribes"), *Attila 1–2 (The Scourge of God / The Great Ride)* ("raid Roman towns to accumulate gold/tribute"), and *Barbarossa 1 (Holy Roman Emperor)* ("collect 4 relics from rival German duchies") let the player pick their own order of targets while keeping one unmistakable goal.
- **Neutral & conditional towns:** Neutral or conditionally allied settlements (*Saladin 2: Lord of Arabia*, *Attila 1*, *Genghis Khan 1*, *Sforza* DE city-states) act as buffers, diplomatic hooks, trade partners, or conquest prizes — turning geography into choices ("ally, tax, or raid?") rather than a linear hallway.
- **Forts & Castles as spatial signposts:** A fortified watchtower or Castle atop a hill or bridge (*William Wallace 7*, *El Cid*, *Genghis Khan 3* Great Wall) signals "major territory border / high-tier threat" without a single popup menu.

### 1.6 How AoE2 Treats Map Edges

AoE2's engine forces a hard isometric diamond boundary:
- **Hard border + black shroud:** Outside the playable grid is pure black void. Designers mask the straight border by lining edges with dense uncuttable-looking forest belts, cliff walls, mountain ridges, or deep ocean water.
- **Edge-tucked secrets:** Good scenarios reward exploring toward the rim (relics, hidden gold mines, neutral tribes like the Kara-Khitai in *Genghis Khan 1*), but once you reach the rim, the illusion breaks — units literally bump against an invisible square wall against black space.
- **Why Medieval Ages diverges:** Per `docs/OVERWORLD_DESIGN.md`, we must have **no black borders or fog walls**. Every edge of our continuous world must be a believable physical frontier (ocean, mountain wall, primeval forest/marsh, or desert).

### 1.7 What Worked vs. What Did Not

| Worked Well (Adopt for Medieval Ages) | Did Not Work (Explicitly Avoid) |
| --- | --- |
| **Open multi-target sandboxes** (*Attila 1–2*, *Genghis Khan 1*, *Barbarossa 1*): player chooses which neighboring town, fort, or tribe to hit first; every target feeds back into economy/army. | **Infinite-resource AI spam** (*Tariq ibn Ziyad*, original HD *The Forgotten*): enemy towns with no real economy endlessly printing Post-Imperial troops breaks RTS fairness and turns play into a slog. (Our design already mandates AI rebuilds at normal costs/times.) |
| **30–60 s between landmarks, ~2–4 min across a region:** constant sense of forward momentum and discovery. | **Narrow no-build attrition corridors** (*Tariq 4: Crossing the Pyrenees*, parts of *Barbarossa's March*): tight passes cause unit pathfinding traffic jams, while passive cold/attrition damage feels punishing rather than strategic. |
| **Readable natural choke points** (river bridges, coastal landings, mountain passes) that frame fights without trapping units. | **Over-squished peninsulas** (*Real World: Italy / Britain*): compressing land too aggressively leaves no room to build a proper Town Center + farms + walls without colliding with coasts or neighbors. |
| **Neutral towns & shifting local stances** (*Saladin 2*, *Sforza* DE): makes the map feel politically alive with minimal UI (Enemy / Neutral / Ally). | **Hidden pixel-precise trigger fail-states** (HD *Sforza* before DE's rewrite): stepping off an invisible trigger line or missing a scripted beat should never fail a run. |
| **DE's *Sforza* overhaul:** replaced brittle RPG trial-and-error with classic base-building + mercenary raiding + clear signposting. | **"Hunt every last building" cleanup & mirror-match grind** (late classic *Montezuma*/*Saladin*, early HD *Sforza*): raiding should have clear victory/loot caps so winning feels crisp, never tedious. |

### 1.8 Sources & Uncertainty Notes

- **Sources relied on:**
  - *Age of Empires II* map size definitions (`120×120` Tiny to `480×480` Ludicrous): AoE Series Wiki (`ageofempires.fandom.com`), Liquipedia (`liquipedia.net`), Steam Community guides.
  - Unit movement speeds (`Villager 0.80`, `Militia 0.90`, `Knight 1.35`, `Transport Ship 1.45`, `Scout Cavalry 1.55` tiles/in-game-s) and game speed multipliers (`1.0× / 1.5× / 1.7× / 2.0×`): `unitstatistics.com`, AoE Series Wiki, Steam Community, `r/aoe2`.
  - Scenario geography, objectives, and map layouts (*William Wallace 6–7*, *Joan of Arc 1–5*, *Saladin 2–6*, *Barbarossa 1–5*, *Genghis Khan 1–6*, *Attila 1–6*, *El Cid 1–6*, *Montezuma 1–6*, *Sforza* HD vs DE, *Tariq ibn Ziyad 1–4*, and *Real World* maps): AoE Series Wiki, StrategyWiki (`strategywiki.org`), `standardof.net`, `ageofnotes.com`, `namu.wiki`, `r/aoe2`, and official AoE forums (`ageofempires.com`).
- **Explicit uncertainty flags:**
  - *Exact per-scenario tile dimensions:* The AoE Series Wiki does not list raw `.scx` tile widths/heights in a standard infobox; the `120–240` tile range and `40–80` tile inter-town spacing above are inferred from standard editor dimensions and scenario walkthroughs, not parsed from binary `.scx` headers.
  - *Primary designer interviews:* Specific statements by Ensemble Studios designers (e.g., Sandy Petersen, Greg Street) on *exact* geographic compression ratios were not located in web results; conclusions on design intent are inferred from the shipped scenarios and Forgotten Empires' documented DE remake changes (*Sforza* HD vs DE).

---

## Part 2: Concrete World Compression Proposal for Medieval Ages

### 2.1 Ground Truth from Our Codebase & Baked Data

Every number below is measured directly against `art/source/world_out/` (`docs/OPEN_WORLD_DATA.md`) and `ios/WebGame/index.html`:

- **Baked Western Europe grid:** `615 × 687` cells at **4 km/cell** (`2,460 × 2,748 km`), spherical Lambert conformal conic projection (`lon -11..16°E`, `lat 36..60°N`).
  - Terrain cells: `164,428` walkable land, `187,259` sailable water, `917` lake, `1,946` impassable snow, `67,422` VOID (mostly the diagonal eastern cut at `16°E`), `414` carved pass cells across 19 Alpine/Pyrenean passes, `7,203` major-river cells across 328 rivers.
  - Settlements (`nodes.json`): **797 settlements** (`40` tier-1, `71` tier-2, `253` tier-3, `433` tier-4), including **227 ports** (`189` coastal + `38` river/harbour). Nearest-neighbor spacing: min `3.6` cells (`14 km`), p10 `11.0` cells (`44 km`), **median `12.4` cells (`49 km`)**, p90 `15.2` cells (`61 km`).
  - Sea-lane graph (`lanes.z`): `3,462` vertices, `12,097` verified water-only edges.
- **Existing RTS engine (`ios/WebGame/index.html`, `village.js`, `save.js`):**
  - Map/chunk size: **`MAP = 56`** (`56 × 56` tiles), isometric `TW = 64, TH = 32`, default `zoom = 0.85`.
  - Unit speeds (`DEFS`, in **RTS tiles per real second**):
    - Pikeman: `2.0 t/s` · Man-at-Arms: `2.1 t/s` · Archer: `2.25 t/s` (mixed **foot army ≈ `2.1 t/s`**)
    - Villager (starting settler party): **`2.4 t/s`**
    - Mounted Crossbowman / Longbowman: `3.2 t/s` · Mounted Knight: **`3.4 t/s`**
    - Hobelar (scout cavalry): **`4.3 t/s`**
  - Straight-line time to cross one `56×56` chunk on open plains: **`26.7 s`** (foot army), `23.3 s` (settlers), `16.5 s` (knights), `13.0 s` (hobelars). With realistic road curvature and mild hill/forest friction (~`1.15×`), expect **`~30 s/chunk`** for a foot army.

### 2.2 Proposed Compression Factor & Chunk Scale

**Recommendation: `1.0 km per RTS game tile`** — an exact **4 × 4 RTS-tile upsample per baked 4 km cell**, making **1 chunk (`56 × 56` RTS tiles) = `14 × 14` baked cells (`56 × 56 km`)**.

Why `1.0 km/tile` wins over coarser or finer scales:

| Option | Scale | Baked Cells / `56×56` Chunk | Dover Strait Water Width | Median Town Spacing | Edinburgh → Cologne (1,314 km) | Lisbon → East Frontier (~2,900 km) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Coarse | `2.0 km/tile` (2×2 tiles/cell) | 28 × 28 (112 km) | ~18 tiles (2 Carracks long!) | 24.5 tiles (villages collide) | 11.7 chunks (~5.5 min) | 26 chunks (~12 min) | **Too cramped:** towns touch wall-to-wall; archers nearly shoot across Dover; no wilderness. |
| **Recommended** | **`1.0 km/tile` (4×4 tiles/cell)** | **14 × 14 (56 km)** | **~36–37 tiles (3.6× Carrack)** | **49 tiles (~0.88 chunks)** | **23.5 chunks (~10.5–12 min)** | **~52 chunks (~23–27 min)** | **Sweet spot:** integer cell ratio, ~30 tiles of countryside between towns, AoE2 regional cadence (~4–5 min/kingdom). |
| Fine | `0.5 km/tile` (8×8 tiles/cell) | 7 × 7 (28 km) | ~74 tiles (~40 s blue water) | 98 tiles (1.75 chunks) | 47 chunks (~22–24 min) | ~104 chunks (~46–52 min) | **Too sparse for phone:** 4× more chunks, long empty marches between landmarks. |

**Key structural properties of `1.0 km/tile` (`14 × 14` cells/chunk):**
- **Zero fractional resampling:** Every baked 4 km cell maps cleanly to a `4 × 4` block of RTS tiles (smoothed across cell boundaries with deterministic seeded noise so coasts, hills, and forests read organically rather than as 4-tile squares).
- **World chunk grid:**
  - Current Western Europe bake (`615 × 687` cells): `44 × 50 = 2,200` chunks (`673` inland + `459` coastal = **`1,132` land/coastal chunks**, `759` sea-only, `305` void).
  - Extended east to the natural Eastern European frontier (`~756 × 687` cells, `lon -11..25°E`; see §2.6): **`54 × 50 = 2,700` chunks** (`~3,024 × 2,800` tiles; ~`1,500` playable land/coastal chunks).
- **Optional march-speed tuning knob:** All times below use raw `index.html` combat speeds (`2.1 t/s` foot). Adding a gentle **`1.25×–1.30×` out-of-combat road-march bonus** (active only while walking along roads outside combat) is an easy single knob if playtests want a slightly brisker cross-Europe trek without distorting tactical battle speeds.

### 2.3 Benchmark Routes & Target Real-Time Travel Times

Measured directly from `art/source/world_out/nodes.json` cell coordinates at `1.0 km/tile` (`56 tiles/chunk`):

| Route / Leg | Baked Cells (`x,y`) | Distance | Chunks (`56×56`) | Foot Army (`2.1 t/s` plains / `1.85` mixed) | Knights (`3.4 t/s`) | Hobelars (`4.3 t/s`) |
| --- | --- | --- | --- | --- | --- | --- |
| **1 chunk (local walk)** | `14` cells | `56 km` | `1.0` | **0.45 – 0.50 min** (~28 s) | 0.28 min (~17 s) | 0.22 min (~13 s) |
| **Next neighboring town** (median) | `12.4` cells | `49 km` | `0.88` | **0.39 – 0.44 min** (~25 s) | 0.24 min (~14 s) | 0.19 min (~11 s) |
| **Edinburgh → London** *(one kingdom)* | `(222,128)→(265,254)` | `533 km` | **`9.5`** | **4.2 – 4.8 min** | 2.6 – 3.0 min | 2.1 – 2.4 min |
| **London → Dover** | `(265,254)→(289,265)` | `106 km` | `1.9` | **0.8 – 1.0 min** | 0.5 – 0.6 min | 0.4 min |
| **Dover → Calais** *(Channel ferry)* | `(289,265)→(299,270)` | `45 km` (~37 km sea) | `0.8` | **~0.3 min** (~18 s by Cog/Galley) | ~0.3 min | ~0.3 min |
| **Calais → Paris** | `(299,270)→(307,328)` | `234 km` | `4.2` | **1.9 – 2.1 min** | 1.1 – 1.3 min | 0.9 – 1.0 min |
| **Paris → Cologne** | `(307,328)→(387,269)` | `398 km` | `7.1` | **3.2 – 3.6 min** | 2.0 – 2.2 min | 1.5 – 1.8 min |
| **Grand Route: Edinburgh → London → Dover → Calais → Paris → Cologne** | **328.6 cells** | **`1,314 km`** | **`23.5`** | **~10.4 – 11.8 min** | **~6.4 – 7.3 min** | **~5.1 – 5.8 min** |
| **Edinburgh → Rome** *(N–S spine)* | `(222,128)→(514,508)` | `1,917 km` | `34.2` | **~15.2 – 17.3 min** | ~9.4 – 10.7 min | ~7.4 – 8.5 min |
| **Lisbon → Berlin** *(current W–E)* | `(54,588)→(493,215)` | `2,304 km` | `41.1` | **~18.3 – 20.8 min** | ~11.3 – 12.8 min | ~8.9 – 10.2 min |
| **Whole Map W → E: Lisbon → East Frontier (`~24°E`)** | **~725 cells** | **`~2,900 km`** | **`~52`** | **~23 – 26 min** | **~14 – 16 min** | **~11 – 13 min** |

**Why this hits the AoE2 sweet spot:**
- Crossing a **single region or kingdom** (Northern France, Southern England, Castile, Po Valley: ~4–9 chunks) takes **~2 to 5 minutes** on foot — directly matching an AoE2 regional campaign map.
- Crossing **four kingdoms** (Edinburgh → London → Paris → Cologne) takes **~11 minutes** on foot (~6.5 min with cavalry) — long enough to feel like a genuine continental expedition, short enough to play in one phone commute.
- Crossing the **entire continent** edge-to-edge takes **~25 minutes** on foot (~12 min by scout hobelar), giving a true open-world horizon without hours of dead air.

### 2.4 Settlements & Neutral Towns (Town Center Sites)

At `1.0 km/tile`, our `797` baked settlements distribute remarkably evenly across the `1,132` land/coastal chunks:
- **`643` chunks** contain **1** settlement.
- **`74` chunks** contain **2** settlements.
- Only **`2` chunks** contain **3** settlements.
- **`413` land/coastal chunks (~36%)** are pure countryside, forest, uplands, or mountain passes — ideal homes for gold deposits, monasteries, bandit camps, and open battlefields.

**Concrete placement & spacing rules:**
1. **32-tile minimum Town Center spacing:** A full built village (TC `4×4`, houses, farms, barracks, palisade ring) occupies roughly `16–22` tiles across. Enforcing a minimum **`32 tiles` (`32 km`, `8` baked cells)** center-to-center distance between active TC sites keeps **`783` of `797` settlements** (greedily prioritizing lower tier `t` and `cur = 1` medieval sites). The 14 demoted modern-metro neighbors (e.g., tightly packed Ruhr/London-belt/Lombardy suburbs) are not deleted — they spawn as **satellite hamlets, mills, or trade outposts** without a TC plaza, keeping the landscape rich while guaranteeing at least ~10–15 tiles of countryside between any two walled towns.
2. **Claiming neutral towns (per `OVERWORLD_DESIGN.md`):**
   - Neutral settlements are **real ground landmarks inside their chunk**: a cleared dirt crossroads, ruined foundation stones, a signpost naming the town, and rich surrounding resources scaled by settlement tier (`t = 1..4` increases gold-vein richness, forest density, and herd size, **never** free pre-built structures).
   - To claim a neutral town, the player walks a settler/villager onto the site and builds a **Town Center (`275 wood, 100 stone`; unlimited from Castle Age)**. Until a TC is built, the site is open ground you can scout, gather near, or walk straight past.
   - Towns held by **AI realms** spawn with an actual AoE-style base (TC, villagers, towers/palisades/stone walls scaled by distance tier `1..4` from home) that grows and rebuilds after a raze using normal build times and costs.
3. **Chunk-border safety margin:** If a baked node's `(x*4, y*4)` falls within **8 tiles** of a chunk boundary, nudge its TC plaza inward to `[10..46]` inside its chunk so a town's core footprint never straddles a chunk seam, while farms/outskirts can naturally extend toward the edge.
4. **Starting state & grace zone:** The player begins at their civ's home town chunk (e.g., Edinburgh/Stirling for Scotland, London/York for England, Paris/Orléans for France, Toledo/Burgos for Spain; later Aachen/Nuremberg for HRE, Genoa/Florence/Venice for Italy) with **1 TC + 3 villagers** and standard Feudal stock (`350w, 600f, 250g, 100s`). No ordinary bandit camp spawns within `graceRadius` (8 baked cells = 32 tiles; one gentle first-contact camp lies 10..12 cells out), and the grace period is an awareness model (cap `graceMin` 25 min, 7 min after the Castle Age, or the first camp seen: docs/OVERWORLD_DESIGN.md "Pacing").

### 2.5 Exaggerating Rivers, Coasts, and Mountain Passes for Playability

Borrowing AoE2's rule that geographic features must be **tactically legible at RTS unit scale**, we widen linear features during chunk generation from `geo.json`, `river.z`, and `nav.z`:

| Feature | Raw Baked Data | In-Chunk RTS Rendering (`1 tile = 1 km`) | Gameplay Role |
| --- | --- | --- | --- |
| **Minor rivers** (`river & 1`, not major) | `geo.json` polylines + 1-cell mask | **2–3 tiles wide** shallow water with **4-tile fordable shallows** every ~16–20 tiles | Slows crossing slightly; visual guide and ambush point; easy to traverse so local play never feels trapped. |
| **Major rivers** (`river & 2`: Rhine, Seine, Loire, Rhone, Thames, Danube, Ebro, Tagus, Elbe, Garonne) | `geo.json` major polylines (`7,203` cells) | **5–8 tiles wide** deep impassable water, crossed by **4–5 tile wide stone bridges or paved fords** at road intersections and major towns | True AoE2-style strategic barriers (like *Barbarossa 1* / *Genghis Khan 4*): wide enough that archers (`rng 5.5`) barely trade across banks, narrow enough for clear bridgehead fights; forts/bandits naturally guard bridges. |
| **Coasts & narrow straits** (`nav & 2`, `nav & 8`) | 4 km coast/shallows ring; Dover `~9.2` cells (`37 km`), Gibraltar narrower | Keep natural widths where `>= 16 tiles` (**Dover ≈ 36–37 tiles**); **enforce minimum 16-tile channel width** on navigable straits (Gibraltar, Messina, Otranto) so `10×4` Carracks never jam; paint **2–3 tile sandy beaches** (`tiles = 3`) along landing shores | Dover Strait is wide enough to demand ships and allow naval clashes, yet crosses in ~18 seconds. |
| **Mountain ranges & passes** (`terrain = 6, 7`, `nav & 4`) | 19 carved passes (`Roncesvalles`, `Brenner`, `St Gotthard`, `Mont Cenis`, etc.), `414` pass cells | High peaks (`terrain = 7`) become **impassable snow-capped cliff/rock walls**; carved passes (`nav & 4`) open as **8–12 tile wide** winding rocky valleys flanked by elevated ridges (`elev = 1..2`) | Wide enough for a 15-unit column + siege ram without *Tariq 4* pathfinding jams; narrow enough for a single watchtower/fort or bandit camp to control. **No passive cold attrition damage.** |
| **Medieval forests & roads** (`terrain = 4`, settlement links) | Forest mask + `PE_ENC` nearest-neighbor road links | Forest chunks leave **6–10 tile clearings and 3-tile dirt road corridors** between neighboring towns; roads are carved deterministically across chunk boundaries using shared edge-crossing coordinates | Guarantees the player can always follow a visible road from city to city in the walk view without chopping trees or opening the map. |

### 2.6 Handling Seas & Ships Between Ports

Built directly on `docs/SHIPS.md` (`Nef`, `Galley`, `Cog`, `Caravel`, `Carrack`; deck-slot limits; archers firing from deck; grapple-and-board) and `lanes.z` (`3,462` vertices, `12,097` edges, `227` ports):

1. **Two seamless naval travel tiers:**
   - **Short straits & coastal hops (<= 3 chunks / <= 168 tiles, e.g., Dover → Calais ~37 tiles, southern England → Normandy, coastal raids):** Embark at a Harbor (`port > 0` settlement) or beach; sail live through streamed water/coastal chunks at **~2.4–3.2 tiles/s** (Nef/Cog ~`2.4 t/s`, Galley ~`3.0 t/s`, Caravel ~`3.4 t/s`). Dover → Calais takes **~15–18 seconds** — crisp, tactile, and long enough for a naval intercept or coastal bombardment.
   - **Open-sea voyages (> 3 chunks, e.g., Dublin → Liverpool `211` tiles, London → Bordeaux, Genoa → Barcelona, or Trade Cogs):** Ships follow the pre-verified **`lanes.z` Dijkstra route** automatically. Once outside coastal chunks, open-ocean transit applies a **2× blue-water cruise speed** (and runs automatically in the background if the player switches camera back to their home village), so a player is never forced to stare at 60 seconds of empty ocean tiles.
2. **No chunk overhead for open ocean:** The `759` sea-only chunks do not generate tile terrain or save files unless an active ship/naval encounter enters them — and even then they render from a single lightweight water shader/tile pattern plus live ship entities.
3. **Harbor landing & coastal sieges:** Every `port > 0` settlement reserves a guaranteed `8 × 6` tile deep-water harbor bay adjacent to its `2–3` tile landing beach (`nav & 8`), ensuring a `10 × 4` Carrack or `8 × 3` Cog can always dock, disembark melee units, and let deck archers cover the beachhead.
4. **Fixing the Adriatic cut:** Extending the baked map east to `25°E` (below) brings the Strait of Otranto (`~19°E`) inside the data rectangle, unifying Venice/Trieste/Dalmatia with the western Mediterranean sea-lane graph automatically.

### 2.7 The East Frontier (No Black Borders)

> **Status (2026-11-20): implemented as bake revision 2** (756 x 687, no void, impassable east frontier; see `docs/OPEN_WORLD_DATA.md`). The grid edge is a vertical line in projected km (lon ~22 E in the south to ~33 E in the north-east), so the Black Sea and Crimea are not in range.

**Problem in the current bake (`art/source/world_out/`):**
The Copernicus DEM rectangle stops at **`lon = 16°E`**, creating `67,422` `VOID` cells (`terrain === 255`) that slice diagonally right through Poland (Szczecin), Czechia (Prague), Austria (Graz), Slovenia (Ljubljana), Croatia (Šibenik), and Calabria. Walking east from Cologne or Prague hits a hard geometric void wall inside Central Europe.

**Concrete proposal — extend the bake east & wrap all four world edges in natural impassable frontiers (zero VOID rendered):**
1. **Extend the bake rectangle:** Expand `lon_range` from `[-11, 16]` to **`[-11, 25]`** (`lat_range [36, 60]` unchanged). This adds ~140 baked columns (`~560 km` east), growing the grid from `615 × 687` to **`~756 × 687` cells (`54 × 50` chunks)** and adding only ~110–130 KB compressed to the offline bundle (total ~`510 KB`, still `< 7%` of the 8 MB cap). It brings Vienna, Budapest, Kraków, Warsaw, Belgrade, and the Strait of Otranto into playable Europe.
2. **Natural Eastern Frontier (`~21°–25°E`):** Between roughly `20°E` and `23°E` lies a **Wild Frontier Band** (Tier-4 borderlands: sparser towns, steppe/woodland raiders, richest gold deposits and relics to reward eastern expeditions). Beyond `~23°–25°E`, terrain transitions organically into an impassable natural rim:
   - **North-East (Baltic → Belarus border, `lat 52°–60°N`):** The **Baltic Sea** in the far north, then a deepening **Primeval Timber Wall** (Białowieża-inspired impenetrable old-growth forest) merging into **Impassable Marshes** (Pripet-style reed bogs, `nav = 0`, visually rich water-and-sedge tiles rather than black void).
   - **Central-East (`lat 45°–51°N`):** The real **Carpathian Mountain Arc** — elevated and thickened into continuous snow-capped impassable alpine peaks (`terrain = 7`, **no carved passes leading off-map**). A player marching east past Vienna or Kraków literally reaches a towering mountain wall.
   - **South-East (`lat 36°–45°N`):** The **Dinaric / Balkan high mountain ridges** descending into the **Ionian, Aegean, and Black Seas**.
3. **Natural Western, Northern, and Southern Edges:**
   - **West & North (Atlantic / North Sea / Norwegian Sea):** Open ocean transitioning into a **Deep Ocean Squall Band** (outermost 2 chunks: whitecaps, darker water, wind streaks). Ships entering the outer 12 tiles smoothly turn back with a one-line toast (*"Open Atlantic swells — ships turn back"*).
   - **South (Mediterranean & North Africa):** Open Mediterranean plus a narrow playable strip along Gibraltar/North Africa backed by impassable **High Atlas cliffs** and **Trackless Saharan Sand Dunes** (soft shimmer/dune ridges).
4. **Camera clamp:** The camera softly stops inside the natural frontier terrain (2–3 chunks wide) so the player only ever sees sea, alpine peaks, deep forest, bog, or desert — **never a black edge or grid cutoff**.

### 2.8 AoE2 Raid Targets vs. Clash of Clans Home Village

Per `docs/OVERWORLD_DESIGN.md` (*Reference points* + *Open map, compressed like AoE2 campaign scenarios*), the game combines **AoE2 real-time gameplay on one continuous Europe** with a **Clash of Clans persistent home-village meta** — never a Total War turn/map-screen split:

| Layer | Where It Lives | Gameplay & Loop | Pacing / Rules |
| --- | --- | --- | --- |
| **Home Village** *(Clash of Clans hub, AoE2 play)* | Your starting chunk(s) on the real Europe map (always 1 tap away via **Home** camera button) | AoE-style Feudal start (1 TC + 3 villagers). You build economy, walls, towers, barracks, markets, harbors, and train armies. Persistent across sessions; offline gold/tribute/trade fills up to a cap. | Protected by the awareness grace (cap 25 min) and quiet home region; later subject to async AI/human raids with 60 s staging window & shield. Losing a raid costs loot/troops, never deletes the village (defeat only via stranded rule or resign). |
| **Bandit Camps & Road Encounters** *(AoE2 early/mid targets)* | Placed deterministically inside live chunks by `PE_ENC` (`docs/ENCOUNTERS_API.md`) | Real units standing on **defensive stance** around tents/palisades on roads, bridges, and mountain passes. Never chase; always visible before contact; disengage always allowed. | Loot-capped (`120 / 240 / 420 / 680 g` by tier 1–4); cleared camp stays clear on a cooldown before regrowing so it's a raid, not an infinite farm. |
| **Forts & Watchtowers** *(AoE2 border strongpoints)* | Guarding major river bridges, Alpine/Pyrenean passes, and Tier 2–4 gold veins | Compact fortified compounds (tower/keep, palisade or stone wall, garrisoned archers/pikemen on defensive stance). | Mini-siege puzzles rewarding heavy gold caches and opening safe trade/march corridors. |
| **Neutral & Rival AI Towns** *(AoE2 campaign cities)* | Real settlement chunks (`783` TC sites) | Neutral towns are open TC sites to claim (`275w, 100s`). Rival AI towns have walls, towers, and real economies (no infinite-resource spam). | Defeating an AI town either conquers it for automatic **gold + local-troop tribute** or razes it into a ruin for immediate loot (AI rebuilds at normal build times/costs). |
| **Living-Road Landmarks** *(Monasteries, Relics, Mercenaries, Merchants)* | Inside wilderness & road chunks (`PE_ENC`) | Walk up in-chunk to heal wounded troops, hire mercenaries/monks for gold, pick up relics (`24 g/min` at home), or trade resources. | Rewards roaming on foot without ever requiring a menu; feeds gold, relics, and troops directly back to the home village. |
| **Human Realms** | Placed only at Tier 3–4 distance band (never near a new player's home), matched by strength band | Discovered by scouting or mutual alliance; can be traded with (carts/cogs), co-defended, or raided asynchronously via `kind:"city"` snapshots (`docs/SAVE_V1.md`). | Attacks only come from discovered realms, never from the dark. |

**Two zero-friction ways to reach targets (both on the same world):**
1. **Roam in the game view (AoE2 campaign feel):** Select a party/army and walk chunk-to-chunk along roads, scouting new towns, picking up gold/relics, and fighting camps right on the ground.
2. **Dispatch to a discovered target (Clash-style low friction):** Tap any discovered camp/fort/town on the optional overview map (or Targets list) to send your trained army automatically along roads/sea-lanes over the compressed real-time travel duration (~1–4 min locally), jumping your camera straight to the fight on arrival — no map-screen micromanagement.

### 2.9 Phone Practicality (iOS WKWebView: View Distance, Memory, Saves)

Designed specifically for `ios/OEWebGame.m` (`WKWebView` + Canvas 2D renderer in `ios/WebGame/index.html`):

#### View Distance & Active Simulation Ring
- **Screen footprint:** At `TW = 64, TH = 32` and default `zoom = 0.85`, an iPhone screen (`844×390` CSS px landscape / `390×844` portrait) shows roughly **`15–17 × 12–15` isometric tiles** (~16 km across). Allowing pinch-out to `zoom = 0.50` reveals ~**`26 × 22` tiles** (~half a chunk — enough to read a town plus its approaches without turning sprites into dust).
- **3 × 3 Chunk Residency Ring:** Keep at most **9 chunks (`168 × 168` tiles)** loaded in RAM — the camera's active chunk plus its 8 neighbors. As the camera/army crosses into a neighbor chunk, stream in the 3 newly adjacent chunks (~5–15 ms deterministic seeded generation per chunk, easily spread across 3 idle frames so frame rate stays 60 fps) and evict the 3 trailing chunks.
- **Simulation throttling:** Only the **active chunk** (plus an 8-tile seam margin around the active army) runs full 60 Hz pathfinding, collision, and projectile simulation. Off-screen claimed villages and marching trade carts/armies advance via lightweight **catch-up tick math** (economy rates, build timers, straight-path progress) when unloaded — zero CPU wasted simulating idle chunks across Europe.

#### Memory Budget per Chunk
- **Baked world tables (`MAWorld`, loaded once at boot):** 5 `Uint8Array` layers (`terrain`, `elev`, `river`, `nav`, `region`) at `756 × 687` = **`2.60 MB`** raw RAM, plus `nodes.json`, `geo.json`, and `lanes.z` (~`0.8 MB`) -> **`~3.4 MB` total** for all of Europe.
- **Per loaded `56 × 56` chunk (`3,136` tiles):**
  - 6 tile byte planes (`tiles`, `decor`, `waterD`, `elev`, `grid`, `tileCol` index): `6 × 3,136 B` = **`18.8 KB`**.
  - Derived hill/ground offscreen cache (`vhCache` / cached terrain canvas): **`~100–200 KB`** (or shared reusable canvas pool of 9 slots so GC churn is zero).
  - Live entities (typically 15–80 units/buildings/resources): **`~40–120 KB`**.
  - **Total per chunk: `~0.20–0.35 MB`** → **9-chunk active ring = `< 3.2 MB` RAM.**
- Combined world + chunk data RAM (`< 7 MB`) is negligible compared to decoded sprite atlases and comfortably inside iOS `WKWebView` jetsam budgets.

#### Saves & iOS Storage Quota
`docs/SAVE_V1.md` measured a mid-game `56 × 56` village at **`84 KB` raw JSON (`16.7 KB` gzip; `~23 KB` base64 gzip via `PE_SAVE.pack()`)**. Because iOS `WKWebView` caps `localStorage` around **`~5 MB`**, saving every visited chunk as raw JSON in `localStorage` would overflow after ~30–50 chunks (halved by `:prev` backups).

**Three-tier save architecture (reusing `SaveV1`):**
1. **Unmodified chunks — `0 bytes`:** Never saved; regenerated deterministically from `(worldSeed, chunkX, chunkY)` and baked geodata (`village.js` already proves deterministic seeded chunk generation).
2. **Touched wilderness chunks — `~32–120 bytes` per event:** Cleared bandit camps, looted ruins, harvested relics, and depleted mines append to a single compact **world-delta journal** (`pe_world_delta_v1`: chunk key + cleared IDs + regrowth timestamp). Even 1,000 cleared encounters consume `< 60 KB`.
3. **Built / claimed chunks (player TC, walls, or stationed garrison) — full `SaveV1` compressed:**
   - Store `PE_SAVE.pack(snap)` (`~15–25 KB` gzip) in **IndexedDB** (`ma_chunks_v1`, keyed by `c_<cx>_<cy>`, with atomic `:prev` fallback per key), which supports tens to hundreds of megabytes on iOS Safari/`WKWebView`.
   - Keep only the lightweight **world header & Continue summary** (`pe_world_v1`: army position, treasury, discovered bitset `~340 bytes` for 2,700 chunks, diplomacy stances, trade routes, home chunk key) in `localStorage` (`< 20 KB`) for synchronous boot.
   - Note for implementation: as `docs/SAVE_V1.md` notes, `resources[]` is currently the largest raw line (`26 KB`) because `village.js` draws from `Math.random`; once chunk terrain and resource placement use a dedicated seeded PRNG (like `PE_ENC`'s `mulberry32`), chunk saves only need **resource deltas** (chopped trees / mined veins), shrinking built-chunk saves to **`~6–10 KB` gzip**!

---

## Summary of Recommended Numbers (Quick Reference)

| Parameter | Concrete Value |
| --- | --- |
| Compression scale | **`1.0 km / RTS tile`** (`4 × 4` tiles per baked 4 km cell) |
| Chunk size | **`56 × 56` RTS tiles** = `14 × 14` baked cells = `56 × 56 km` |
| Extended world grid | `~756 × 687` baked cells (`lon -11..25°E`, `lat 36..60°N`) = **`54 × 50` chunks** (`3,024 × 2,800` tiles) |
| Active TC sites | **`783` towns** (32-tile min spacing; 14 close modern suburbs → satellite outposts) |
| Target travel: next town | **~25 s** foot (`~14 s` knights) |
| Target travel: 1 kingdom (Edinburgh → London) | **~4.2 – 4.8 min** foot (`9.5` chunks) |
| Target travel: Edinburgh → London → Paris → Cologne | **~10.5 – 12 min** foot (`23.5` chunks; ~6.5–7.3 min knights) |
| Target travel: whole map W → E (Lisbon → East Frontier) | **~23 – 26 min** foot (`~52` chunks; ~14–16 min knights) |
| River / strait / pass widths | Minor river `2–3` tiles; major river `5–8` tiles (bridges `4–5`); Dover `~37` tiles (min strait `16`); mountain passes `8–12` tiles |
| East frontier | Wild Tier-4 borderlands (`20–23°E`) → Baltic + Białowieża timber wall / Pripet marshes + Carpathian snow wall + Balkan/Aegean/Black Sea (`23–25°E`); **zero VOID** |
| Active chunk ring & RAM | **3 × 3 chunks** (`< 3.2 MB` chunk RAM + `~3.4 MB` world data) |
| Chunk persistence | Unmodified `0 B` · Wilderness deltas `~60 B` · Built chunks `SaveV1` gzip in **IndexedDB** (`~15–25 KB`, dropping to `~6–10 KB` with seeded resource deltas) |
