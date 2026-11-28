# Overworld design decisions (owner, 2026-11-19)

1. Controls stay minimal: tap the map to move the army (it travels on its own); tap a discovered settlement to jump the camera there
   (the camera moves, not the army). No travel menus, logistics systems or extra mechanics. Nothing may feel like work.
2. Two play styles on one world state (army position + discovered settlements):
   - Walk: steer the army (drag, or tap a spot and it auto-walks); the camera follows; cities are discovered by proximity (sight radius).
   - Map: pan/zoom the whole map, jump the camera to a discovered settlement, send the army with one tap.
   Discovery only comes from the army being near a place, in both styles. A button flips between follow-army and whole-map.
   Reaching a city, enemy or encounter drops into the existing RTS battle view. Water: the army boards a ship at a port and sails itself.
3. Armies are expensive, so the world must be rich in resources, gold above all, spread all over the map (see below).

## Resource density (gold first)
- Gold: mines/deposits and treasure caches everywhere, not only near big towns; every region has several within a day's walk, remote places
  hold the richest ones (reward for exploring). Also settlements pay gold income when held, and discovering a place can pay a one-time purse.
- Food/wood/stone: plentiful at every settlement; no scarcity that sends the player to a menu.
- Tuning knobs live in one table (per terrain/region: gold nodes per 100 cells, purse size, income per settlement rank) so they can be
  adjusted from analytics. Retention goal: the player should rarely be stuck without gold to raise an army.

## Trade (owner, 2026-11-19)
- Gold also comes from trading with allies: trade carts built at your Market (overland) and trade cogs built at your Port (by sea).
- Pay scales with the distance between the two ends, so far allies are worth more; a cog route pays more per trip than a cart route.
- Minimal friction: pick an allied settlement once and the cart or cog runs the route on its own, delivering gold each trip, also while the app
  is closed (capped, like other idle gains). No cargo or price menus.
- Carts and cogs can be raided on the way (a reason to escort or to hold the road); a lost one costs only its build price.
- Needs an ally with a Market (carts) or Port (cogs); allied AI settlements and friends' settlements both count. Cog needs the ship rules in docs/SHIPS.md.

## Diplomacy (owner, 2026-11-19; supersedes the earlier "no diplomacy" call)
- As easy as Age of Empires: ONE small panel listing each other player/realm with a three-way stance toggle: Enemy / Neutral / Ally. Nothing else
  (no treaties, tribute screens, negotiations or timers).
- Ally: shared sight (their settlements count as discovered), trade routes allowed (carts/cogs), their armies do not fight yours, friends
  can co-defend a siege. Neutral: no fighting, no trade, no shared sight. Enemy: at war; the default for AI realms and for anyone attacking you.
- Anyone can set their own stance freely; an Ally stance counts only when both sides set Ally (shown as a small "mutual" tick). Breaking an
  alliance takes effect at once and tells the other side.
- AI realms answer with simple rules (mutual enemies, proximity, strength) and never nag; a first-time player is not asked to manage this.

## Pacing: peaceful start, danger grows with exploration (owner, 2026-11-19)
- Start peaceful, but not for long (owner, 2026-11-21: "the 45 min grace is too long ... it shouldn't be boring, but it shouldn't be stressful for new
  players either"). The grace is an AWARENESS model, not a flat clock. Tuning table (PE_OW.tune, overworld.js), game minutes of play:
  - `graceAfterCastleMin` = 7: the grace ends this long after the player reaches the Castle Age,
  - or EARLIER the moment the player has SEEN a bandit camp (its ground enters the discovered fog, e.g. the Hobelar's auto-explore; `graceOnSeen` = 1),
  - `graceFloorMin` = 6: the Castle Age countdown never ends the grace before this many minutes of play (a sighting is not held back),
  - `graceMin` = 25: the old flat grace, now the HARD CAP, so it cannot run forever for a player who never ages up or looks out.
  The earliest of the three ends it (`PE_ENC.graceActive(t, { ca, sn }, tune)`, pure; the clock `ca` / `sn` is saved in the roam sidecar `enc.gr`).
  While it lasts, camps near home (`graceRadius` x `graceZone` cells) stand their ground; afterwards they are defensive as before and still NEVER chase.
  So what changes is awareness and the danger of walking into a camp, not a threat that comes to you: no stress for a new player.
- First contact: `graceRadius` is 8 cells (32 km), so ordinary camps may stand from 8 cells outward (tiers still rise with distance; tier 1 near home).
  On top of that the world always holds ONE gentle first-contact camp (`PE_ENC.placeAll`, `firstContact`, data.firstContact): tier 1, three men
  (`firstContactForce`: 2 men-at-arms, 1 archer; an ordinary tier-1 camp has five), the normal tier-1 purse (120 gold), 10..12 cells (40..48 km) from home in
  a direction with land and an open straight line over walkable ground (never across the sea), placed from the world seed (same on every device). It lies
  outside the 36 km home region revealed at the start and inside the Hobelar's 80 km scout radius, so his first Explore finds it.
- Awareness cue: the first camp seen shows one small toast "Bandit camp spotted N km <direction>" (km and direction from the village; Spanish in lang_es.js),
  once per game (flag saved), no sound, no panel, no pause; the camp is in the Map's Targets list as before.
- Why: with a 45 minute grace and no camp within 72 km the open world felt empty. Now a scout meets a first, gentle camp within a few minutes, the
  Castle Age brings awareness within 7 minutes, and the cap is 25 minutes.
- First opponents are low-level AI realms near home (weak armies, slow to attack, easy diplomacy defaults: Neutral until provoked).
- Strength scales with distance from home: the further the army explores, the stronger the AI realms it finds. The tier is visible on the
  settlement card (a small skull/pips rating), so exploring is a choice, never a surprise.
- Humans come last: other players' realms appear only further out and are matched to your strength band; a human realm is never placed beside
  a new player's home. Attacks on you come from a realm you have met (discovered), never from the dark.
- Everything stays optional: a player who only builds and trades is not forced to fight; pressure rises only as they go looking for it.

## Conquest tribute and starting over (owner, 2026-11-19)
- Conquered cities pay tribute: gold AND soldiers (a small trickle of that city's own troops, so a Spanish army can hold a few French pikemen).
  Tribute is automatic (collected into the treasury / spawned at the city), capped while the app is closed, scaled by the city's rank. Conquest
  is therefore the second income after trade, not just a score.
- If you fall (your home is lost), it is not a game over: you choose a different civ and start again. Dying should be fun, a reason to try Spain
  after France, not a punishment. Tuning (to confirm with the owner): the new run keeps what the player learned (discovered map outline, medals),
  not armies or gold; the old realm stays on the map as an AI realm others can meet.
- Refinement (owner): switching civ is only an offer. After a loss the card asks "Want to try a different civ?" with the civ picker as one
  option and "Start again as <your civ>" as the default; nothing forces a change.
- Decided (owner): when you start again, your old realm stays on the map as an AI realm. Any of its towns that were conquered keep paying tribute
  to their conqueror (the conqueror may be you in an earlier run's world, another AI, or a human).

## Picking your kingdom, and no new worlds (owner, 2026-11-21)
- The World card shows a kingdom picker (ios/WebGame/civpicker.js) before the map: one card per civ in CIV (herald, name, flavour / unique unit, "Start here"; phones
  scroll the cards sideways with snap, desktop shows two columns). `pe_civ` is only a preselection. A card names **no city**: the start settlement differs per player.
- **The start site is per player** (owner, 2026-11-21: "Let the engine pick... Not all players need to be in the same city"). A world started from the picker (or from the
  defeat / resign card) calls `PE_ROAM.begin({civ, fresh, randomHome})` / `restart(civ, {randomHome})`; `homepick.js` (pure, tests/unit/homepick.test.cjs) chooses the
  settlement: players start IN THEIR CIV'S COUNTRY, spread over its home regions (sco Scotland; eng England; fra Normandy, Brittany, Aquitaine, Burgundy, Languedoc, France;
  spa Castile and Aragon, one civ: owner 2026-11-21; Navarre, Portugal and the Moorish south stay out; the pick takes a region first, then a settlement in it). Only hamlets /
  villages / towns (`roamHomePool`; never a capital, a city or a great city), on open flat land (not a river centre, not a small island, not within 6 cells of the map edge), and
  with the NEAREST other settlement of the baked world (the player's own country's towns count: they are neutral AI settlements too) at least `roamHomeMinRivalKm` = 18 km away
  (no AI town next to the start) and, where the map allows, within `roamHomeNearKm` = 35 km (foes and neutral settlements are quickly found; this replaces the old 60 km rule).
  The baked towns of some countries are further apart than 35 km (Spain's closest pairs are about 43 km, Scotland's 34 km): a region with fewer than `roamHomeRegionMin` = 6
  such settlements keeps its 6 with the closest neighbour (`widened`), so the pool is never empty. (realm.js still ungarrisons towns closer than `realmMinKm` = 60 km: a separate rule.)
  The pick is deterministic from a random 32-bit seed generated when the world is created; the sidecar (`pe_roam_v1`) keeps the home id (`hid`) and the seed (`hs`), so
  Continue restores the same start and the same camps / scenery (all derived from the home). An old save has no `hid`: it keeps the civ's classic home (Stirling / Winchester /
  Tours / Burgos). `PE_ROAM.begin()` / `begin({civ})` without `randomHome` also keep the classic home (tests, `?fresh&cheat`). Everything downstream reads the chosen home
  (`PE_ROAM.home` / `node`): first-contact camp, Viking eligibility and landing, enemy-realm distances and tiers, raids, the economy's places (`PE_OW.econ.init(civ, fresh, homeId)`).
- **Clans (docs/CLANS_FRIENDS.md):** `PE_ROAM.pickHome(civ, seed, avoid, world, opts)` (needs the decoded world: `await PE_ROAM.getWorld()`) is the same pure rule; `avoid` is a list
  of `{x, y}` cells of other players (kept `roamHomeSpreadKm` = 40 km away), `opts.near = {x, y, maxKm}` keeps a clan mate within reach of a leader.
- Owner rule: **no starting new worlds unless you die or resign.** A saved world is opened directly by the World card (Continue only: no "New world", no confirm).
  The picker shows (a) on the very first World start (nothing saved) and (b) after the world ENDS: the defeat card (lost / stranded) or Resign (pause menu "Resign" with
  its two-step confirm; roam routes it to `PE_ROAM.defeat('resigned')`). Both clear the saved world; "Want to try a different civ?" -> "Choose a civ" opens the picker
  (Back / Escape returns to the defeat card), "Start again as X" keeps the civ.
- Dev / test paths are unchanged: `?fresh`, `PE_ROAM.begin({civ})` and `window.PE_SKIP_CIVPICK` bypass the picker (tests/test_overworld.py INIT sets the flag).

## Sieges leave ruins; AI towns rebuild (owner, 2026-11-19)
- A siege can destroy a town completely (buildings razed). Nothing is permanently deleted: the town stays on the map as a ruin.
- AI realms rebuild their towns on their own at a normal pace (same build times and costs a player would pay, no cheats), so a razed AI town
  is back after a while, and a player cannot farm one forever. A rebuilt town starts at a low rank/size and regrows.
- A razed town pays little or no tribute until it recovers, so wrecking a city trades long-term income for short-term loot.
- The same applies to a player's own razed town: it can be rebuilt (resources permitting), and nobody is eliminated by one lost siege.
- Defeat rule (owner): you are NOT defeated by losing a town or a siege. You are defeated only if you resign, or every last villager AND every
  production building you own is destroyed. Until then you can rebuild (resources permitting), including a razed home town. Only a real
  defeat or a resignation triggers the "Want to try a different civ?" card.
- Stranded rule (owner): "defeated" is checked practically, not only literally. If you have no Town Center (or other production building) AND
  no villager who could found one (a villager alive plus enough wood for the cheapest production building, about 50 wood), you are
  stranded and treated as defeated: nothing you can do would get you back. Same card, same "Want to try a different civ?" offer.
  Soldiers alone do not save you. A villager with the wood does. (Skirmish and campaign keep their current end rules.)

## Town Centers: unlimited from the Castle Age (owner, 2026-11-19)
- Before the Castle Age you have your one starting Town Center. From the Castle Age you can build as many Town Centers as you like (normal cost,
  built by villagers anywhere on land you can reach), so expanding to a new site, mine or settlement is always possible.
- Each Town Center is a production building, trains villagers, raises the pop cap, shoots, and shelters units, so losing the original one is
  no longer the end (skirmish end rule: defeat when your LAST Town Center falls once multiple are allowed; see below).
- Open world: a new Town Center is how you found/claim a village on ground that is free; it ties in with the stranded rule (50 wood + a villager).
- Engine work (not done yet): add Town Center to the Castle Age build list for the player and the AI; change checkEnd() (index.html) to
  "no Town Centers left" instead of "the first one"; AI to expand sparingly; keep the one-TC start; test the skirmish win/loss still triggers.
- Cost (owner): a Town Center costs 275 wood and 100 stone.
- Imperial Age (owner correction 2026-11-21): there is NO Town Center limit in the Castle or the Imperial Age (an earlier 1/3/4 cap was withdrawn); the 200 population limit (`PE_OW.econ.tune.popMax`) is the practical cap.
- Stranded rule follows from this: the check is "a living villager AND enough resources for the cheapest production building you can build"
  (not necessarily a Town Center, which needs 275 wood + 100 stone). If the cheapest production building is the owner's "about 50 wood" one,
  that is the threshold; confirm against DEFS when implementing so the number is read from the data, never hard-coded.
- Correction (owner): 50 wood is a LUMBER CAMP, and that is enough to come back: one villager + 50 wood -> lumber camp -> gather wood -> a mining
  camp for stone -> a new Town Center (275 wood, 100 stone), then train villagers again. So the stranded rule is:
  stranded (= defeated) when you have NO villager, OR (no production building AND no gathering camp AND less than the cost of a lumber camp,
  50 wood, AND no resource drop-off to carry to). Any villager with 50 wood or an existing drop-off camp is NOT stranded. Read the camp cost from DEFS.

## Civ roadmap (owner, 2026-11-19)
- After Spain, the next civ is the Holy Roman Empire, with the Doppelsöldner as its unique unit (Castle-trained like the Conquistador once added).
  The overworld start-town table should carry a Holy Roman home region (central Europe: e.g. a German/Austrian/Bohemian capital) when the civ lands.
- Update (owner): the Doppelsöldner art is already made (assets on the Spark); only its voice lines are still to record. HRE also gets an
  infantry Hand Cannoneer (HC); Spain keeps the mounted one (Conquistador). To do when the Spark is reachable: locate the Doppelsöldner assets,
  wire the unit, record voice lines (Early German / Landsknecht-flavoured, same pipeline as voice_fr), make the on-foot HC set.
- Update (owner, 2026-11-20): an Italian civ is planned too. The overworld start-town table should get an Italian home region (e.g. a northern
  Italian city-state such as Genoa, Venice or Florence; the data already covers the peninsula) when the civ lands. Order so far: Spain, Holy
  Roman Empire, Italy (Portuguese later).

## Roaming and encounters (owner, 2026-11-20)
- You can walk from one city to another entirely in the walk view, never opening the map. The map is optional (see Controls).
- The road is alive. Along the way the army can meet, in the walk view and in sight before contact (a small marker and a one-line toast, never
  from the dark; the player can steer away or fight):
  - Bandits / raiders: a band that blocks or chases the army. Contact drops into a short RTS skirmish on a small map with the army you have
    (escape by walking off is allowed while they are still approaching). Reward: gold and loot; they scale with distance from home, none in the
    home region during the grace period.
  - Mercenaries: a camp where you can buy troops for gold (price listed, one tap), the owner's idea. Good for expensive armies (armies cost a lot).
  - Mercenaries and the population cap (owner decision 2026-11-21): hiring mercenaries ignores the population cap, because the player pays gold for the overshoot (pop 55/50 shows normally). The cap still gates TRAINING: a building keeps a queued unit waiting (and Repeat production waits) until pop is under the cap again. Viking mercenaries use the same hire path. Hired troops count in pop for raid strength and chance as any soldier.
  - Relics and shrines: collectible relics (docs/MONASTERY_RELICS.md), shown on the map once found, with a small bonus each.
  - Monasteries: a place to rest and heal the army, hire monks, and sometimes receive a relic (docs/MONASTERY_RELICS.md).
  - Smaller finds: an abandoned camp or ruin with a gold cache, a wandering merchant (sell or buy resources), a hunting ground (food).
- Rules: encounters are placed deterministically from the world seed (same road, same finds), visible on approach, optional where possible, never
  a fail state (a lost skirmish costs some troops or gold, never the game: see the defeat rule), and never required to progress.
- Tuning lives in the same table as gold density (encounter chance per cell walked, scaled by distance from home, bandit strength tiers).

## Walk view is complete on its own (owner, 2026-11-20)
- The open world must be fully playable without ever opening the map: World opens into the zoomed-in follow-army walk view, a small "Whole map" / "Follow army" button flips views (default follow), and a non-blocking "Enter <name>" prompt appears when the army is within a few cells of a discovered settlement (tap to enter, ignore to keep walking). Back from a village returns to the walk view at the same spot. The map style (Go, Send army) stays as the alternative.
- Entering a settlement (slice 3): village.js opens a 56x56 village on the skirmish engine, seeded by the settlement id and the terrain round its cell; saved per settlement in SaveV1 slot `pe_save_v1:s<id>`; a quiet neighbour only where a rival realm holds the place; no attacks in the grace period (TUNE.graceMin).
- Refinement (owner, 2026-11-20): bandits are on DEFENSIVE stance. They do not chase or ambush; they guard their spot, so picking a fight with them is
  the player's choice. They may sit on the road, so sometimes a fight is the only way through (a way around may exist: more reason for the walk
  view to show them early). You can always disengage and walk away. If you lose your army you walk back to base and raise a new one (troops are
  expensive, so it hurts, but it is never a game over: see the defeat and stranded rules).

## Starting state: AoE style (owner, 2026-11-20)
- You build everything. Every start, in the world and in every village, is exactly a skirmish start in the Feudal Age: a Town Center and 5 villagers
  with the standard starting stock (350 wood, 600 food, 250 gold, 100 stone), nothing pre-built, no soldiers.
- The world army therefore starts as a small settler party (villagers only). Soldiers come from training them in a village you built up, or from
  hiring mercenaries with gold found on the road. Settlement rank only changes how rich the surrounding land is, never the starting kit.

## Most of the game is IN-GAME, not the map (owner, 2026-11-20)
The overview map is a convenience. The world itself is played in the real game view (the RTS ground view with units, buildings, terrain and the
normal commands), not as an abstract map you click around. Decision for the next architecture step ("the chunked world"):
- The world is a grid of CHUNKS. One chunk is one 56x56 RTS map generated deterministically from the baked world cells it covers (terrain, rivers,
  coast, forest, hills, resources from the same data and seed as villages today), so what you walk through looks like the real land.
- You roam in the game view: your selected group (settlers and soldiers) walks off the edge of a chunk and arrives, in the same game view, in the
  neighbouring chunk (a short fade, no menu, no map). Units you leave behind stay where they are, working, and chunks save themselves
  (SaveV1 per chunk key) so anything you built is there when you return.
- Settlements are real places in their chunk (a town site you can see on the ground, a ruin, a camp), not an 'Enter' button. A neutral town's land is
  yours to settle: found your own village by building a Town Center (275 wood, 100 stone; unlimited from the Castle Age) and build everything yourself.
- Encounters live in chunks as real units and camps: bandits stand on defensive stance in their camp where you can see them, mercenary camps and
  monasteries are buildings you walk up to and use, gold deposits are real gold mines, relics are real objects. Battles happen right there with the
  same RTS commands (no separate battle screen).
- The overview map shows where you are and lets you jump the camera or send a group, but nothing requires it.
- Time scale: chunk-to-chunk travel is compressed so crossing a region takes minutes, not hours (tuning knob).
- Build order: (1) streaming/chunk transitions with a travelling group and per-chunk saves, (2) settlements, camps and gold as real objects in chunks,
  (3) bandits/mercenaries/monasteries as in-chunk entities, (4) the overview map becomes optional chrome. The existing overworld, village and
  encounter code is reused: the village generator becomes the chunk generator, PE_ENC places the entities, the economy table drives resources.

## Reference points: AoE gameplay, Clash of Clans meta, NOT Total War (owner, 2026-11-20; refines the chunked-world note above)
- The game is an AoE-style RTS first: you build a village, gather, train and fight in the real game view with the normal RTS commands. It is NOT a
  Total War style strategy map where armies march around a campaign map and battles are separate screens.
- The meta layer borrows from Clash of Clans: your VILLAGE is home. It is persistent (it keeps growing between sessions, resources and gold mines
  fill, tribute and trade pay in), it is the thing you invest in, and the world is where you go to RAID targets for loot and to find allies/rivals:
  1. Home village: AoE-style start (TC + 5 villagers, Feudal), you build everything. Always playable in the game view, no map needed.
  2. Targets: nearby sites to attack (bandit camps, neutral and AI towns, later human bases), found by scouting and listed/shown on an optional
     map. Choosing one sends your army automatically (a short travel time, no micromanagement, no army-on-a-map moves).
  3. Raid: the target is played as a real RTS map (their base with towers, walls, defenders on defensive stance); you attack with the army you trained
     or hired, using the normal commands. Loot is capped per target (so it is a raid, not a farm), a defeated camp re-grows later.
  4. Returns: loot, relics, mercenary offers and tribute feed the home village; losing a raid costs troops, never the village.
  5. Defence: others (AI first, humans later) can raid your village asynchronously; the 60 s staging window and shield/grace rules already
     decided apply. Friends can help defend. Your village is saved so you can come back to what you built.
- Roaming on foot between chunks stays an OPTIONAL way to explore and discover places (scouting), not the core loop. The chunk generator is
  reused for the target maps (the same seeded generator that builds villages builds raid maps).
- Consequence for the build order: (1) the home village as the persistent hub and the World as an optional 'Targets' layer; (2) raid maps with
  defensive bases and loot caps; (3) scouting/roaming and the overview map as the way to find targets; (4) async raids on home. The streamed-chunk
  travel idea is on hold unless the owner asks for it again.

## Open map, compressed like AoE2 campaign scenarios, no dark edges (owner, 2026-11-20)
- Reference: Age of Empires 2 campaign scenarios compress real regions and events into one playable map that is still exciting and feels open. We do
  the same: the world is ONE continuous open map, geography compressed (a region that is days of travel is minutes of play), landmarks and cities
  kept in their real relative places so it still feels like Europe.
- Unlike AoE there are NO dark/blacked-out edges around the map: you can keep going until the real edge of the world, which is Eastern Europe. The
  edge is natural terrain (a frontier, never a black border or fog wall): the baked data must be extended east so the edge is a believable frontier
  (steppe and forest fading into impassable wilderness / mountains / sea), not the current diagonal cut through Germany and Poland.
- This brings back roaming in the game view (see the chunked-world note), but on a compressed scale, with the village-as-home and the raid meta layer
  on top (see Reference points). Research task: how AoE2 campaign maps compress geography (scale, landmarks, travel time, edges) -> docs/WORLD_COMPRESSION.md.
- Engine decision (owner, 2026-11-20: "figure out how you want the engine to do it, C or JavaScript, streamed if heavy, all in if not"): stay in
  JavaScript (the game, saves, UI and tests are JS; a C port is out of scope). The world is a global compressed tile map held as typed arrays;
  the RTS engine simulates a sliding ACTIVE WINDOW around the player's group and everything outside is dormant (stored per chunk, saved with SaveV1
  keys). Roaming keeps going to the east edge; minutes of play, not hours; cities look like real European cities (see below).
- Cities: neutral and AI cities are generated from a city-layout generator (walls, gate, church or cathedral, market square, river/harbour side, keep or castle,
  houses by rank and region style) so they read as real places; famous landmarks can get hand-made silhouettes later through the art pipeline.

## Civ roadmap update (owner, 2026-11-20)
- Portuguese are next to get voices (recording starts now): unique unit the Arcabuzeiro (arquebusier), trained at the Castle in the Castle Age like the
  Conquistador; they also keep the caravel (docs/SHIPS.md). Order so far: Spain (done), Holy Roman Empire, Italy, Portugal.

## Raiding and defence details (owner, 2026-11-20)
- Defence needs no new system: raids on your village are defended with the walls, gates, towers and stakes you can already build (AoE style).
- Attacking AI or bandits: for every enemy building you raze you collect a little gold (a fraction of its cost, tuning knob ECON razeFrac, default 20%;
  neutral scenery cities are not razable and pay nothing). Combined with the caps on camp loot this makes raiding worthwhile without farming.
- Everything the village earns while you are away goes into the gold stockpile (food, wood and stone valued at market sell price).

## Scotland: the Border Reivers (owner, 2026-11-21)
- The Hobelar line is Scotland's cavalry. Scotland's light cavalry gets +1 attack in the Feudal Age and +1 more per later age (+1 / +2 / +3 at ages 2 / 3 / 4, `CIV.sco.lightCavAtk`, imperial.js), on top of the +10 HP per age every civ's light cavalry gets (docs/IMPERIAL_AGE.md). Roam world only for now (the Imperial flag).

## Italy: unique units (owner, 2026-11-22)
- The Genoese Crossbowman (pavise) is trained at the Italian Castle in the Castle Age; the Condottiero joins it at the Imperial Age. Numbers: docs/IMPERIAL_AGE.md.

## Halberdier (owner, 2026-11-22)
- Shock infantry, an optional Imperial Barracks research that converts pikemen (good against archers and cavalry, countered by the man-at-arms line; the Berserkers also grow by age). Numbers in docs/IMPERIAL_AGE.md.

## Italians (owner, 2026-11-20)
- The Italian civ gets two signature units: the Condottiero (a mercenary captain: the hired-sword tradition; think heavy cavalry or armoured
  swordsman leading hired troops, discount or bonus when hiring mercenaries is a natural civ flavour) and the Genoese Crossbowman with a Pavise shield
  (a crossbowman who plants a large standing shield for cover: braced/deployed mode that cuts incoming arrow damage while he reloads, slower to move).
  Exact stats and training building (Castle vs Barracks) to settle when art starts. Home region: northern Italy (Genoa, Venice or Florence).
- Order so far: Spain (done), Holy Roman Empire, Portugal (voices done), Italy. Voices for Italy next (Italian of the 14th-15th centuries).
- Start kit addition (owner, 2026-11-20): you also start with ONE HOBELAR (light mounted scout) so you can explore while the villagers build. This needs
  a real split of the player's units: a long walk or explore order applies to the units you sent (the hobelar), never to the builders; the villagers keep their
  build/gather orders; the scouting unit becomes its own marching party when it leaves the active window; the window follows the village/focus, not the scout
  (see docs/ENGINE_WINDOW_SPIKE.md and home.js). The hobelar's sprite set must be loaded (HOB_ON); fog of war is revealed by the scout's sight as it rides.
- Scout behaviour (owner, 2026-11-20): the starting Hobelar can AUTO-SCOUT within a certain radius of your city (an 'Explore' command on the unit, like the
  Age of Empires scout): it rides on its own to reveal the fog around home, prefers unexplored ground, avoids bandit camps it has seen (they are defensive
  and would not chase, but a lone scout should still not ride into one), returns to the village when the area inside the radius is explored or when idle
  too long, and never leaves the radius (tuning knob ECON scoutRadius, default about 80 km); the player can still ride it manually or send it further.
- Implemented (2026-11-21): ios/WebGame/scout.js. The roam start makes the Hobelar as soon as his sprite set is loaded (old saves get none). u.sc = {m '' | 'x' explore | 'h' return | 'w' long walk, r, tx, ty, ...} is saved with the unit (SaveV1 'sc') and in pe_roam_v1 (`sc`). Explore = breadth-first over 4 tile blocks inside ECON scoutRadius to the nearest undiscovered block, never through water/rock or within scoutCampMargin of a seen bandit camp, home when done or after scoutIdleS s without a new cell. Out of the window he is parked and marches as his own party (PE_WINDOW.parkUnit / moveUnit, fog revealed with PE_ENDLESS.discoverDisc); the window follows the village (window.js group() ignores an exploring scout). Long walks belong to the units sent (R.walkers; replaced walks live on in R.xw; scouts walk through the scout engine). Note: the Hobelar counts for population, so a start shows 6/5 until a house stands.

## Portugal / Italy unit art and gameplay notes (owner, 2026-11-21)
- Studio workflow for new units: reference images, then a 3D model, then rig/bake if needed; reuse existing models wherever possible.
- Portuguese Arcabuzeiro reuses the hand cannoneer model (foot variant too) with the hand cannon replaced by an arquebus (longer barrel, curved butt, serpentine matchlock lever with slow match, early 1500s). Gameplay: arquebusier accuracy is HIGHER than the hand cannoneer's; same reload class unless tuned.
- Genoese pavise crossbowman reuses the crossbow model but needs its OWN shoot/reload animation set (crossbow stays braced on the pavise between shots, no lowering); arquebus sound may be re-engineered later (leave the hand-cannon shot for now).
- Concept references and composite mocks: art/source/concepts/arcabuzeiro/ and art/source/concepts/genoese_pavise/. The Condottiero is a new body, handled in a separate art run.

## Gun accuracy (owner, 2026-11-21; `ios/WebGame/gunacc.js`, tests `tests/test_gun_accuracy.py`, `tests/unit/gunacc.test.cjs`)
The hand cannon is supposed to MISS sometimes, but a mass volley is still deadly. The arquebus (newer) is more accurate than the hand cannon and quicker (arquebusier gunLag 0.20 s vs the hand cannon's GUN_LAG 0.26 s).
- **Model** (`GUNACC.accuracy`, pure): `acc = base * (1 - 0.4 * dist/range)` (100% of base point-blank, 60% at max range), x0.85 vs a MOVING target, x0.80 vs a target in a garrison or against its own wall / tower / gate, x0.75 if the shooter is moving (gunners stop to shoot: a safety hook), `+ bonus` (veteran hook, default 0) `+ volleyBonus`, clamped to [0.05, 0.98]. A hit does exactly today's damage (`uatk`); animation timing, GUN_LAG and cooldowns are unchanged. Buildings and hunted animals are always hit. `DEFS.<type>.acc` overrides the table for one unit type.
- **Point blank is a sure hit (owner, 2026-11-21: "100 percent at point blank"; 2026-11-27: "one or two tiles away").** Inside `T.pbAt` (2 tiles) `accuracy()` returns exactly 1, ahead of every multiplier and ahead of the [0.05, 0.98] clamp, so a hand cannon, an arquebusier and the Bombard all connect on a nearby target whatever it is doing. The radius is passed in by the caller (`gunAcc()` for the hand guns, `cannon()` for the Bombard), so a caller that passes no radius keeps the plain curve; `gunHitFactor` is one of those and is unaffected. Outside 2 tiles the old curve returns, unchanged, and misses happen at the rate above (measured: 57 percent at 2.1 tiles, 46 percent for the HRE hand cannon at 4 tiles).
- **Gunpowder accuracy depends on the CIV and no research or upgrade ever changes it** (Ballistics is for ARROWS only).
- **Miss lane rule**: a missed ball is not deleted. It leaves 2-8 degrees off the line (either side, seeded `GUN_RNG`, which falls back to the game's `rnd()`; tests call `GUN_RNG.seed(n)`) and flies on to max range as a straight lane ball (lane width 0.45 tile), hurting the FIRST enemy unit or building it touches (the original target is excluded: it was passed). So a lone gunner vs a lone target misses fairly often, while a dense mass still takes the hit from the lane. Friendly fire is OFF for gun misses (only the other team is ever touched). A miss shows a small dust puff where it lands (a few particles, no text) and reuses the existing 'arrow_hit' clip if it lands on someone: NO new audio.
- **Mass volley rule**: no special rules beyond the lane; plus `volleyBonus` +0.05 per OTHER gunner of the same team that shot the same target within 0.5 s, max +0.15.
- `gunHitFactor(type[, civ])` returns the expected-hit factor (stationary target at half range, no volley; 1 for non-guns) for the raid sim / defence strength to use later; no sim number changed.
- **Test numbers (seeded, 400 shots, Spain)**: `tests/test_gun_pointblank.py` measures 400 of 400 at 0.1, 0.6, 1.0 and 1.4 tiles for the hand cannon and 0 misses of 400 for the Bombard at 0.3, 0.5, 1.0 and 1.4, then falls back to the curve just outside (see the line above). The rest of the mid-range numbers are at the end of this section.

### Gunpowder tiers per civ (owner, 2026-11-21; Portugal is S tier)
| civ | hand guns | hand cannon (Castle Age) | arquebus (Imperial Age) | artillery (Bombard) | naval guns (placeholder, no ships yet) |
|---|---|---|---|---|---|
| Portugal | S tier | 0.78 | 0.95 | 0.70 | 0.80 (best) |
| Holy Roman Empire | A tier (they made it: Bohemian handgonnes, Nuremberg and Augsburg gunsmiths) | 0.68 | 0.90 | 0.75 (gun-makers) | 0.58 (B-: Hanse cogs and later gunned ships; they exist for crossings such as the North Sea / Channel to England, low priority in the open world) |
| Spain | B | 0.58 | 0.82 | 0.70 | 0.78 (best, with Portugal) |
| Italy | B | 0.55 | 0.80 | 0.70 | 0.72 (A-: Venetian and Genoese galleys / galleasses) |
| France | B | 0.55 | none (no arquebusier: Cerignola 1503, Spain crushed the gendarmes) | 0.85 TOP (Bureau brothers: Formigny 1450, Castillon 1453) + civ bonus | 0.60 (standard) |
| England | no hand guns (longbows are so strong) | none | none | 0.60 (BELOW standard: the English leaned on longbows) | 0.60 (standard, same as France) |
| Scotland | no hand guns | none | none | 0.70 (standard: Mons Meg, the royal gun foundry) | 0.55 (the CANNON GALLEON: the Great Michael, 1511, largest ship of its day) |
- Arquebusiers: Spain, Portugal, the Empire, Italy (`civArquebus(civ)`; France keeps hand cannoneers but never the arquebusier). Arquebus is always better than the hand cannon within a civ.
- Three independent civ flags, `CIV.<id>.guns = {handGuns, artillery, shipGuns}` (table `GUNACC.T.CIV_GUNS`; `civGuns(civ)` returns them): `handGuns` (hand cannoneers, arquebusiers) true for fra, spa, por, ita, hre and FALSE for England and Scotland; `artillery` (land cannons / Bombard) true for ALL civs; `shipGuns` true for all (the Scottish cannon galleon, English ships...). The gate applies to unit rosters when those units are wired to civs; the Conquistador (Spain's unique) is untouched.
- Artillery: the Bombard's cannonball uses the same lane ball (`spawnCannon`, lane 0.8, splash): accuracy per the artillery column x the range falloff (100% to 70%); a miss deviates 2-8 degrees and ploughs on to max range along its lane (every unit in the lane is hurt, as the bombard already does; its own side takes half, the existing rule, unchanged). France's `CIV.fra.artillery = {cdr: 0.90, rng: +1, splash: x1.10}` is wired for the Bombard (`GUNACC.artMul/artAdd` in `ucdr`, `urng`, `spawnCannon`).
- Table keys in the tuning object `GUNACC.T`: `GUN_ACC_CIV`, `ARQUEBUS`, `ART_ACC_CIV`, `ART_BONUS`, `GUNPOWDER`, `SHIP_GUN_ACC` (base at range, 0.75 vs a moving target; no ship code yet).

### Arrows and dodging (owner, 2026-11-21; roam world only, tuning flag `GUNACC.T.ARROW_MISS`, default ON; skirmish, campaign and tutorial keep homing arrows)
- An archer-type unit's arrow (archer, longbowman, crossbowman, mounted archers / crossbowmen, jinete javelins; not buildings, not gunpowder) is a REAL projectile: speed 9 tiles/s, so it takes `distance/9` seconds to arrive. **Without Ballistics** it is aimed at the target's position when released: a target that keeps moving sideways has walked out of the way, a target moving toward or away from the archer has not (only the cross-track displacement counts, no special case in the code: it is just where the arrow lands). **With Ballistics** the archer leads the target (aims at its predicted position assuming constant velocity; the lead is a per-arrow N(0.7, 0.3) share of the true displacement: the archer judges the pace imperfectly), so it only misses when the target turns or from scatter.
- **Scatter**: every arrow has a lateral error, sigma = 0.32 tile x (0.25 + 1.5 x distance/range) (0.32 at mid range, growing with range); Ballistics x0.8. The arrow can only strike over the last 30% of its flight (it flies over the ranks in front), hurts the first enemy within 0.5 tile of its path, and flies on 2.5 tiles past its aim point so a miss can hit someone behind. Volleys of many archers therefore cover an area; hits rise with the number of arrows with NO artificial boost.
- Velocity comes from the target's path (next waypoint at its speed), else its recent displacement. A unit ordered to move dodges naturally; there are no player controls.
- **Ballistics tech** (`PE_IMP.TECH.ballistics`): Barracks, Castle Age (not Imperial), 250 food + 150 gold, 45 s, per team, saved with the other techs (SaveV1 `imp`, roam sidecar), Spanish 'Balística'. Tooltip 'Ballistics: archers lead moving targets'. It changes arrow accuracy only: never gunpowder.

## Population and production (owner, 2026-11-21)
- AoE flow: a good player keeps every Town Center producing villagers continuously; you build 2-3 Town Centers in the Castle Age and a 4th in the
  Imperial Age to reach about 130-150 villagers inside a pop limit of 200. In the open world the pop limit is 200 for now (tunable
  PE_OW.econ.tune.popMax, may go to 300; the skirmish stays at 60).
- Continuous production must be easy on a phone: a 'Repeat' toggle on each Town Center's villager button (and later other production buildings):
  while it is on, the building re-queues the unit whenever food and population room allow, until you turn it off; the queue and the repeat state show
  on the building; houses still limit it ('Population limit: build a House'). It keeps working while the village is off-screen (the away catch-up sim
  trains repeating villagers by elapsed time within food and pop limits).
- **Repeat built 2026-11-21** (`index.html` repeatTick/repQueue/setRepeat, `home.js` repeatPlan, test `tests/test_repeat_production.py`): every unit button of a finished production building
  (Town Center villager, Barracks, Stable, Siege, Castle) has a small circular-arrow badge (hollow = off, gold = on, gold + dashed = waiting for food; 28 px tap area; Shift + the unit's key
  also toggles). State = `b.rep = {unitType: 1}` per building and unit type, saved in SaveV1 (`rep`, old saves load with it off) and carried by the dormant records. ON: every 0.3 s, if the queue is
  under 2, the unit is queued and paid like a manual queue when the food and pop room (pop + all queued units < cap) allow; otherwise it waits silently ('Population limit: build a House'
  toast at most once per 20 s). Tapping the queue strip cancels the last queued unit (refund) and turns that Repeat off. Off-screen: `PE_HOME.repeatPlan` (pure) trains
  floor(away seconds / unit time) units within the home food stock and pop room, at most 100 per building per catch-up, the next one banked as progress when time stopped it; it runs after the
  gatherers so these units add no gathering credit for the away time (F5 untouched). Away food income is converted to gold as before, so the repeat spends the food stock only.
- Wording: the owner dislikes 'sleeping'; player-facing text and my reports call chunks outside the active area 'off-screen' (internal code keeps dormant).

### Pavise look (owner inspiration image, 2026-11-21: art/source/concepts/genoese_pavise/inspiration_pavise_line.jpeg)
- Tall RECTANGULAR pavise (flat top, slightly rounded corners, a little taller than a crouching man's head), a central vertical ridge, weathered cream/white face with a RED CROSS (vertical + horizontal bands) and rows of rivets/studs along the edges; not heater-shaped (the first mock was; redo it).
- The crossbow rests on top of the shield rim, the crossbowman crouches/stands behind it; a spare man-at-arms/captain stands behind the line. A shield wall is a line of pavises side by side.
- Because the pavise is a plain board, it can be modelled as a simple procedural prop (box with a ridge + a cross texture) instead of generated art.

### Condottiero plan change (owner inspiration image, 2026-11-21: art/source/concepts/condottiero/inspiration_steel_captain.jpeg)
- The Condottiero REUSES the existing steel man-at-arms body/armour model (bascinet with visor, mail aventail, full steel harness, weathered steel, belt and
  scabbard) so no new Hunyuan body is needed; his difference is the ANIMATION SET: he carries a long sword resting on the shoulder in a one-handed grip
  while advancing (idle/walk), and fights differently from the man-at-arms (heavier, deliberate two-handed chops/pommel-forward half-sword work rather than
  the man-at-arms sword-and-shield pattern): new idle/walk/attack clips, death can reuse the man-at-arms set. Colour: team cloth only on a small
  surcoat/belt sash; richness comes from gilt trim on the steel.
- **Sprites built 2026-11-21** (`art/source/condottiero/run_condottiero_v1.sh`, set `condottiero`, 368 blue PNGs + 32 mask strips, 3.0 MB after the
  256-colour pass; red tinted at runtime, fill #925456). Body: the October steel-harness man-at-arms (`art/models/man_at_arms_v4`: the only steel
  full-harness body we have; its helm is a kettle-hat sallet, there is NO bascinet model) with the tabard's undyed half turned black, the team half
  kept. Sword: `rig_condottiero.py` kind `bastard` (hand-and-a-half, straight cross-guard, big gilt wheel pommel; no shield). Clips derived from the
  man-at-arms v4 clips: idle/walk with the sword resting back on the right shoulder in one hand, attack = short wind-up off the shoulder into a
  two-handed overhead chop (10 frames, 1.2 s, impact frame 5), death = the man-at-arms death with the sword dropped. Same camera, light and
  14.34 px/unit as the infantry. QA: `art/source/condottiero/qa_sprites.py` (Playwright WebKit, standalone page, PASS: 128 frames, all masks).
  Not wired: no DEFS entry, and index.html needs `<script src="sprites/manifest_condottiero.js"></script>` beside the other manifests to load it.
  Open: no gilt trim on the steel (the TRELLIS texture atlas has no steel-edge mask); no half-sword/pommel move (one chop only).

### Italian unit bonuses (owner, 2026-11-21)
- Condottiero: attack BONUS against GUNPOWDER units (hand cannoneers, arquebusiers, cannons' crews), a professional captain who closes with gunners.
- Genoese Crossbowman with Pavise (GC): attack BONUS against CAVALRY (the pavise wall plus crossbows stops horse).
- Numbers are tuned when the units are wired (use the existing bonus mechanism in DEFS/damage tables; keep them in the tuning table with the other unit stats).

## Hero units (owner note, 2026-11-21; later, not started)
- Hero units are planned down the line. First candidate: **Giovanni Giustiniani Longo**, the Genoese condottiero who led the Italian mercenaries (about 700 men,
  pavise crossbowmen and men-at-arms) in the defence of Constantinople, 1453. Inspiration image: art/source/concepts/heroes/giustiniani_inspiration.jpeg
  (long hair and beard, polished half-plate over mail, red-quilted skirt and sleeves, crossed straps, long sword on the shoulder in one gauntleted hand, a
  line of pavise crossbowmen kneeling with red-cross pavises around him).
- Design pointers: a unique named unit (one at a time, revives at a building or is lost for the match), aura or bonus for nearby Italian mercenaries
  (Condottieri / Genoese crossbowmen), shares the Condottiero body and shoulder-sword animation set but with his own look.
- Not planned yet: how heroes are obtained in the open world (campaign reward? relic? mercenary camp?), their stats and their voice lines.

## Vikings / Nordic realm (owner, 2026-11-21; slice D3, after the raids slice D2)
- A VIKING realm lives in the Nordic part of the map (baked region 26 'Scandinavia': Denmark, Sweden, Norway; Finland is in the same region id, treat as the Nordic fringe).
  Inspiration image: art/source/concepts/vikings/inspiration_raiders.jpeg (nasal helms with mail aventails, wolf-fur cloak, bearded axe-man, round painted shields
  green/red/natural, mail, two-handed bearded axe, swords).
- VIKING RAIDS from the sea: they arrive in LONGBOATS (landing from the coast) in the FEUDAL AGE, LATE Feudal (after the player has had time to build army and
  economy), never in the early grace. Raids strike coastal and river-side villages first; inland villages are reached only by river or after landing.
- THREAT / DANEGELD: before raiding, the Vikings send a THREAT: a small card/message from their jarl 'Pay N gold within X minutes or we raid you'
  (N scales with the player's age/stock, capped like other raid losses; X is generous, about 4-6 game minutes, with a visible countdown on the chip). Pay in gold
  = no raid from that realm for a cooldown (they may come back with a bigger demand later); refuse or ignore = the raid sails in at the deadline using the D2
  raid model (telegraphed by longboats on the minimap, first raid still small). Accepting the demand never makes the realm Ally (stance stays Neutral/Enemy).
  New-player safety: the first threat comes with an obvious 'Pay' button and plain wording, and the first raid after a refusal is tier-1-sized.
- VIKING MERCENARIES: buy Viking mercenaries (axemen / raiders; Huskarl-like) at the Mercenary camps and from Viking longboat landings that you have made peace
  with (Neutral or Ally), for gold (use the existing mercenary-camp hire UI and ECON prices); they are expensive and fast to field.
- Viking CIV (later, with its own roster, art and voices): longboats as the key unit (raid ships), axe infantry, Huskarl-style elite; art follows the standing unit
  pipeline (Gemini refs via agy -> Hunyuan3D -> Blender; reuse existing models where possible).
- Engine plan: raids D2 first (raid model), then D3 adds (1) the Nordic realm entity + diplomacy stance rules (Vikings default Neutral until the threat clock runs), (2) threat card + pay action
  + countdown chip, (3) longboat landing as the raid vector (sea spawn + beach landing near the village), (4) Viking mercenary roster entries.

- Viking VOICES (owner, 2026-11-21): when the Viking civ is made, the Vikings speak OLD NORSE (not modern Swedish/Danish/Norwegian): war cries, unit selection and
  command lines in Old Norse, recorded like the other civs' voice banks (Chatterbox for most lines; Gemini custom designed voices only for charged cries such as
  battle cries / religious / jarl lines; the owner approves every line via a picker; Old Norse text written with a scholarly normalised orthography and checked,
  accent/pronunciation notes in docs/VOICES_NORSE.md when started). Not started; the Berserker unit has no voice yet.
- **Berserker sprites built 2026-11-21** (`art/source/berserker/run_berserker_v1.sh`, unit key/set `berserker`; the Viking raiders' axeman, later a mercenary; NOT wired:
  no DEFS entry, shop, roster or UI). The large central axeman of the inspiration image: references by Gemini (agy CLI, gemini-4-neon-high) in
  `art/source/berserker/gen` (3 front variants, A picked: wolf pelt with the head over one shoulder, nasal helm + mail aventail, mail under a dark green wool
  tunic, belt, bracers; team cloth = a royal-blue wool belt sash + wrist cuffs), body from TRELLIS.2 the man-at-arms v5 way (`trellis_units_v1.sh berserker`),
  skin tone pulled down with recolor_glb.py. Axe: `rig_berserker.py` kind `daneaxe` (ash shaft ~1.5 m, iron socket collar, big bearded head), clips derived
  from the man-at-arms v4 clips (idle/walk = the axe held two-handed across the body, head up and forward; attack = lifted back over the head, diagonal
  overhead chop, 10 frames, 1.2 s, impact frame 5; death = the man-at-arms death with the axe dropped). 368 blue PNGs + 32 mask strips; red tinted at
  runtime. QA: `art/source/berserker/qa_sprites.py` (Playwright WebKit). To load it: add `<script src="sprites/manifest_berserker.js"></script>` beside the
  other manifests in index.html (deliberately NOT done).

## Spain: Saracen raiders (owner, 2026-11-21; `ios/WebGame/saracen.js`, `PE_SARACEN`)
In Iberia the raids can come from Saracen riders: Almoravid light horse from al-Andalus (the south or south-east of the home). A raid SOURCE for `raid.js`, hooked in the way `viking.js` is.
- **Who**: the whole Iberian peninsula: a civ of Spain or Portugal, or a home in a baked Iberian region (12 Castile with Leon, 13 Aragon, 14 Navarre, 15 Portugal). Never Scotland, England or France.
- **When**: after the grace, from LATE FEUDAL: `saracenLateFeudalMin` (12) game minutes or the Castle Age, whichever first (the Vikings' rule), up to `saracenMaxAge` (3). Before that an Iberian village's first raid waits, so the FIRST raid is a Saracen one. Later each raid is Saracen with probability `saracenShare` (0.6, also `raidSaracenShare`), else the generic bandit-camp raid. Never two at once (one active raid).
- **Roster** (`force(tier)`): riders `jn` (javelin light cavalry, kite 2.2) + a few archers / swordsmen: tier 1 = 3 riders + 1 archer (3 to 5 men after the power cap), tiers 2 to 4 grow; still capped by `raidMaxStrength`. Away, the pure `raidResolve` settles it with that roster.
- **Fast and annoying (but fun)**: warned `saracenWarnSec` (75) + up to `saracenWarnJitterSec` (15), faster than the 150 s foot warband. HARASSMENT: they pick the nearest villagers and outlying economy buildings at range; the engine's kite rides them away from foot that closes in while they reload; the Archer Stakes hurt a horseman who rides through them. They stay `saracenLiveSec` (90 s, the generic raid 150 s), then RIDE AWAY for `saracenFleeSec` (6 s) before they are gone (hit and run); the gold taken is the resolver's, capped as in D2.
- **New-player safety**: the first Saracen raid WOUNDS villagers but never kills one (`saracenFirstRaidLethal` false: a blow stops at 1 hp). Later raids may kill; losses are capped as in D2.
- **Counterplay (teachable)**: ARCHERS (5.5 range against the riders' 4: ranged beats kiting cavalry), TOWERS and castles (they out-range the riders, who keep OUT of a tower's reach and never target the buildings it guards), STAKES, garrisoned soldiers, walls. The first warning toast says it once: 'Saracen riders come from the south, about 1 minute. Archers and towers keep them off.' The report says 'Repelled by towers / archers / towers and archers' when relevant. Melee alone cannot catch the riders: the raid ends by the withdraw timeout.
- **Banner**: the Almoravid herald (`img/herald_almoravid.png`, the El Cid content) in the warning toast, on the chip, on the minimap marker (green line and dot), on the standard that the live raiders carry (`drawStandards` via `PE_SARACEN.armsFor`) and on the report card.
- **Realm**: no Andalusian region is baked, so the Saracens are a region-less pseudo-realm (id 90, 'Saracens', the herald) listed in the diplomacy panel after the first raid; Enemy by hand starts raids on `saracenEnemyFirstMin` (3) / `saracenEnemyIntervalMin` (8). Neutral is the default.
- **Wording**: 'Saracen riders' in every player-facing text (Spanish: jinetes sarracenos); the unit stays `jn` (Jinete) in DEFS. Without the `jn` set (`MS_ON.jn`) raid.js fields the foot archer in its place.
- Save: sidecar key `sx` (count, hint said, revealed, Enemy clock); an old save has none. Tests: `tests/unit/saracen.test.cjs`, `tests/test_roam_saracens.py`.

## Italy civ plan (owner, 2026-11-21)
- ITALY plays like FRANCE (same base roster and tech tree as the French civ; copy it as the starting point) with two Italian specials:
  1. GENOESE CROSSBOWMAN with PAVISE available from the CASTLE AGE (bonus vs cavalry; reuses the crossbowman model plus the pavise prop and its own braced
     shoot/reload animations; see 'Pavise look' and 'Portugal / Italy unit art and gameplay notes').
  2. CONDOTTIERO (elite mercenary captain, bonus vs gunpowder units) available from the IMPERIAL AGE, which the game does not have yet: the Imperial Age
     (age 4) must be added to the age ladder (AGE[], age-up costs, building/unit gating, Town Center count rule 'a 4th TC in Imperial', pop limit 200) before
     the Condottiero can be unlocked. Until then the Condottiero sprite set (unit key 'condottiero', installed but not loaded) stays unwired.
- The Italian hero (Giustiniani) is a later addition (see 'Hero units').
- Voices: Italian banks exist (voice_it_bank.js); wired 2026-11-22 (CIV.ita.voice `['it','it']`, the existing `loadBank('voice_'+civ(0,'voice'))` path).

## Italy: the sixth civ (built 2026-11-22; `ios/WebGame/italy.js`, `civ_unlock.js`, tests `tests/test_italy.py`, `tests/unit/italy.test.cjs`)
- **Civ row:** `CIV.ita` (index.html) = voice `['it','it']`, `gendarme: 1`, `arquebus: true`, `merc: 0.85`. France-like roster: the knight line and the Gendarme (Italy's has the standard +50 HP: `hpOf` in imperial.js keeps France's +80 for France only), Hand Cannoneers and the Arquebusier in the Imperial Age (`ARQ.civs`, accuracy 0.55 / 0.80 in gunacc.js). No knights-vs-archers bonus (only France has it). No `CIV.unique`: the Castle buttons come from imperial.js (`UNIQUE3.ita = 'gcb'`, hotkey Q: Genoese Crossbowman in the Castle Age; `UNIQUE4.ita = 'condottiero'`, hotkey E: the Condottiero in the Imperial Age). The picker's "Unique unit" line reads `PE_IMP.UNIQUE3` for such civs (the Genoese Crossbowman).
- **Bonus: Condottieri tradition, mercenary camp hire prices x0.85** (`CIV.ita.merc`, `PE_ITALY.mercOffer`, one `.map` in roamenc.js, squads stay in steps of 5 gold, the Viking axemen of the camps included). Why: docs/CIV_HISTORY_CHECK.md says Italy's real strength was gold and hiring (merchant republics, condottieri contracts), not a combat edge; the camps are the only hire economy the game has; ships have no gameplay yet (a maritime-republic bonus on docks or galleys would do nothing today); it does not touch any unit's stats, so the Genoese Crossbowman and Condottiero stay as in docs/IMPERIAL_AGE.md. The picker line says "mercenaries hired 15% cheaper".
- **Home region = 17, "Italian States", ONE civ and ONE realm.** The baked world has a single Italian region (Savoy 19 is separate and keeps the French roster). Genoa / Venice / Florence / Milan / the Papal States / Naples are not separate region ids, so separate realm rows would need new region geometry in the data (docs/OPEN_WORLD_DATA.md); one row "Italy" is also what Spain (Castile + Aragon) and the Empire (+ Bohemia) do. The start pool (`PE_HOMEPICK.REGIONS.ita = [17]`, hamlets / villages / towns on open flat land, nearest settlement >= 18 km) holds six settlements: Brindisi, Lecce, Otranto, Pordenone, Siena, Udine (the baked towns of Italy are mostly further apart than 35 km, so the pool is the `widened` one); `it-siena` is the default home id (roam.js / overworld.js / encounters.js). Italy's realm for everyone else: `REALM_CIV[17] = 'ita'` (conscripts: pikemen), garrison rows for `ita` in `banditForce` (France's numbers, the roster the region had before), `NAMES[17] = 'Italy'` in diplomacy.js. For an Italian player the realm is "Yours" (never an enemy, mutual); `FRIENDLY.ita = [16, 19]` (Empire, Savoy) are the realms that answer Ally.
- **Banner and tint:** `img/herald_italy.png` (the Cross of St George of Genoa, see "Italy and Portugal banners and tints"), registered in CIV_ARMS / PICK_ARMS / ARMS_TXT ("Cross of St George") / CIV_NAME, civpicker.js, banner.js (`ARMS_SRC`, `DEF_INI` IT) and the skirmish banner row; `DEF_COL.ita = 'blue'`. Default foe France (blue v blue is avoided by `teamColour`: the foe wears red).
- **Paid-civ switch (generic, any civ):** remote-config key `civ_paid` (a comma-separated string such as `ita,por`, default `''` = every civ selectable; `remoteconfig.js` + `telemetry-worker/src/config.js`, equal defaults) read by `civ_unlock.js` (`PE_CIVUNLOCK.paid / locked / owned / unlock / request / onRequest / onChange`; a localStorage `pe_civ_paid` list is the dev override and `pe_civ_owned` the unlocked civs). civpicker.js shows a LOCKED card for a paid civ (greyed herald, button "Play as Italy: unlock"); Start / Enter does nothing but call the purchase handlers registered with `onRequest` (none yet: the card says "Coming soon"). The civ still lives in the world: its realm, towns and soldiers are neighbours and enemies for everybody else. To make a civ paid: `INSERT ... config (k,v) ('civ_paid','ita')`; to let a purchase flow in later: `PE_CIVUNLOCK.onRequest(function(civ){...; PE_CIVUNLOCK.unlock(civ)})`.
- Spanish: the picker card, the flavour line and the unit names (`Ballestero genovés`, `Condotiero`) are in lang_es.js.

## Italy and Portugal banners and tints (owner, 2026-11-21: historic banner per civ, then a tint that goes with its colour)
Heralds are 163x256 swallow-tail banners like `herald_france.png`, made with Codex image generation on the Spark (prompts and the 1000 px originals in `art/source/banners/`, `make_herald.py` makes the transparent backdrop and the final size). They are registered, NOT wired, in `ios/WebGame/banners_new.js` (`PE_BANNERS_NEW.italy|portugal`: herald, arms label, mainColour, tint, candidates). The civ agents add them to CIV_ARMS / PICK_ARMS / ARMS_TXT / CIV_NAME / civpicker.js ARMS_FALLBACK / banner.js ARMS_SRC + DEF_INI.
- **Italy: `img/herald_italy.png`, the Cross of St George of Genoa** (argent, a cross gules). Italy had no single banner c.1400-1500 (after Lodi 1454 armies marched under the employer's gonfalone plus the condottiero's own standard). Options: (1) Genoa, red cross on white: the commune's insigna cruxata, documented on land from 1218, the state, naval and war flag through the 15th c. (portolans), painted on Genoese pavises, flown by the Banco di San Giorgio (founded 1407) fortresses and by the Genoese colonies (Chios, Caffa until 1475); the figurative flagship banner (St George slaying the dragon on red) was ceremonial. (2) Venice: gold winged lion of St Mark (andante, open book) on crimson, six tails, the standard red war ensign c.1400-1500 (Bellini 1496, Carpaccio). (3) Milan (Visconti/Sforza quarterly) and Florence (red lily on white) as city banners. **Picked (1)**: it is the pavisier's own arms (the game's Genoese crossbowmen with pavises are the civ's signature, `docs/UNIT_HISTORY_REFERENCE.md`), the oldest continuous banner, and it matches the owner's Genoese/Condottieri flavour. Caveat: it is the same flag as England's national flag, which is no clash in the picker (England's herald is the three lions) but means the Cross of St George must never be used for England. Venice's lion stays the alternative if a Venetian flavour is wanted later.
- **Portugal: `img/herald_portugal.png`, the royal arms as reformed by Joao II in 1485**: argent, five escutcheons azure in cross, ALL upright, each with five bezants argent in saltire, a bordure gules with seven castles or, on a white cloth, no crown, no text. Reasoning: before 1485 (Joao I 1385 to early Joao II) the two side escutcheons lay sideways and the green cross fleury of Aviz stood behind the shield (the quinas then carried 11 bezants in some versions), and the flag was the arms stretched over a square cloth; the 1485 reform (Beja; Rui de Pina, Garcia de Resende) made all five upright, fixed five bezants each and dropped the Aviz cross; the crowned shield on white is from c.1495 (Manuel I). The reformed arms are the one in force for the Arcabuzeiro / caravel-to-nau years (1485-1500) and read best at 110 px. Order of Christ (red cross pattee with a white inner cross on white) is the Henry the Navigator (administrator 1420) emblem; it is solidly documented on sails only from Da Gama 1497 and Cabral 1500, so it is the alternative for a ship-sail/sea banner, not the civ herald. Caveat: Gemini and FOTW (crwflags.com pt-hist, pt-1485) agree on 1485 and the 1495 white field; the exact bezant count of the pre-1485 flag varies by source.
- **Aragon / Spain (checked, nothing changed):** Spain is ONE realm, Castile + Aragon (`realm.js` MERGE 13 to 12, `diplomacy.js`, `homepick.js` REGIONS spa [12, 13]); the picker, chip and card all show `herald_spain.png`, quartered Castile (castle) and Leon (lion) only. There is no separate Aragon banner anywhere in the code. If one is ever wanted (the Aragonese pales: or, four pales gules), it is a new herald, not a variant of Spain's.
- **Tint (the runtime mask tint on the unit sprites; the banner stays historic).** Probe: `tests/banner_tint_probe.py` (own team in 3 candidate fills, 2 swordsmen + 2 archers each side, the foe in the opposite default colour, grass), screenshots `/tmp/ow_preview/banner_tint_<fra|spa>_<tint>.png` (fra = Italy's France-like roster, spa for Portugal).
  - **Italy = blue** (kept). Candidates blue / green / black on the same grass. Green sinks into the grass; black is the weakest read at this unit size (dark cloth on shadowed armour). Blue is the cool colour the red cross needs (white and red banner, blue the third Italian-republic colour: Savoy blue, Genoese and Milanese trimmings), contrasts with grass, and sits opposite the red foe (England, or any foe: `teamColour` gives the opposite). Fill `#3060c0` is the baked blue, no new fill.
  - **Portugal = red** (kept). Candidates red / green / gold. The banner's border and castles are red and gold, and red is the colour of the Order of Christ cross; red stands out against grass (green hides, gold washes out at unit size), and the foe (France, Spain) is blue, so teams never match. Spain is blue, so the two Iberian neighbours differ. Fill is the baked red (`TINT_FILL.red`).
  - Both picks equal the planned `DEF_COL` (`ita: 'blue'`, `por: 'red'`): no change to index.html is needed; the candidates and fills are recorded in `banners_new.js`.

## Holy Roman Empire: the fifth civ (built 2026-11-21; `ios/WebGame/hre.js`, tests `tests/test_hre.py`, `tests/unit/hre.test.cjs`)
- **Civ row:** `CIV.hre` (index.html) = voice `['de','de']` (the German bank `audio/voice_de_bank.js` loads through the existing `loadBank('voice_'+civ(0,'voice'))`, see `docs/VOICES_DE.md`), unique `['dop','dop']`, `gendarme: 1`, `gothic: true`, `arquebus: true`. No knights-vs-archers bonus (only France has it). Gunpowder A tier already in `gunacc.js` (hand cannon 0.68, arquebus 0.90, artillery 0.75, naval 0.58).
- **Doppelsoldner** (`DEFS.dop`, Castle from the Castle Age, hotkey Q on the Castle page): hp 85, attack 14, reload 1.4, speed 1.9, 70 food + 70 gold, x1.5 against pikemen (the real two-hander "broke pike squares"). Art = the installed `two_hander` set (the Two-Handed Swordsman's: Zweihander, sallet, brigandine). The German name stays German in Spanish ("Doppelsöldner").
- **Hand Cannoneer** (`DEFS.hcn`, Castle Age, Castle button W): the Empire's INFANTRY gunner (Spain keeps the mounted Conquistador): the Conquistador's gun on foot (75 hp, 17 attack, 3.4 s reload, range 4, speed 2.2, `gunLag` 0.26, 70 wood + 90 gold, x1.5 vs knights and men-at-arms), art = the on-foot `mhcf` set. The Imperial Arquebusier (Barracks) comes from `CIV.hre.arquebus` / `ARQ.civs`.
- **Gendarme for Spain and Italy (2026-11-22):** `CIV.spa.gendarme` and `CIV.ita.gendarme` are set; same research, name Gendarme, standard +50 HP; per-civ looks in knight_variants.js (docs/IMPERIAL_AGE.md Q1 extended).
- **Gothic Gendarme:** the Empire buys the Gendarme line too (Chevalier, then Gendarme 1300f 700g), named **Gothic Gendarme** (`uname`), with the STANDARD Gendarme HP (+50; France's +80 stays France's: `hpOf(d, ty, team)` in imperial.js). The angular fluted South-German harness c. 1450-1500 is a later art bake: `PE_IMP.knightSet` returns the set `gendarme_gothic` when it is loaded; until then the Empire's Gendarme uses the `gendarme` / `cavalier` / knight set with a steel-grey plume marker (France keeps the team-colour plume).
- **Banner:** `img/herald_hre.png` (163x256): the black double-headed eagle with red tongue and claws on imperial gold, braided gold-red trim, made with Codex image generation on the Spark. Picker line: "Imperial Eagle". The Reichssturmfahne (red-gold) is the later alternative. Unit tint: see the table below (owner, 2026-11-21: the tint is only the team colour on the sprites; banners and heralds stay historic per civ, the Empire's is the imperial eagle, the Reichssturmfahne is the later alternative flag).
- **Default unit tint per civ** (`DEF_COL` in index.html, ONE line per civ; the sprites are blue with masks, red is the runtime mask tint): Scotland blue, England red, France blue (as before), Spain **blue** (was red), Holy Roman Empire **deep gold** (`#d9a521`, black accents: the owner's German Gendarme reference has a black-and-yellow plume; red and black were screenshotted too, `PE_HRE.setTint`), Portugal red, Italy blue (the last two are another agent's; only the table is exposed). A tint other than blue / red (`TINT_ALT` gold, black) is a runtime mask tint with no bakes: the player sits in the red slot, the foe is blue. Rule (`teamColour(c, foe, player)`): the PLAYER's civ colour wins; the opposing team gets the opposite, so teams never match; England and Scotland are fixed even as the foe, and a civ whose default equals a fixed foe's takes the other colour (France v Scotland red, Spain v Scotland red, Empire v England blue). Neutral realms keep their own banners. `tests/test_hre.py` screenshots a Doppelsoldner in each candidate: `hre_tint_red|gold|black.png`. Banner: the imperial gold banner with the black double-headed eagle (Sigismund adopted the double-headed eagle in 1433; it is the Empire's standard under Maximilian I, c. 1500), chosen over the single-headed Reichsadler (a king's, earlier) and the red Reichssturmfahne with the white cross (a war flag of the 13th-14th c.).
- **Home:** `PE_HOMEPICK.REGIONS.hre = [16]` (the baked Holy Roman Empire region: Germany, Austria, Switzerland; pool of villages and towns away from capitals, like every civ); classic start `de-ulm` (`HOME_ID`, `overworld.js HOME`, `encounters.js HOME_IDS`). Bohemia (region 20) is not a start region but is the same REALM in diplomacy and realm garrisons (`MERGE {20: 16}`, one row "Holy Roman Empire", the Empire's rosters `REALM_CIV[16] = [20] = 'hre'`, conscripts: pikemen). None of it is hostile to an Empire player. Default foe France (`FOE_DEF.hre`).
- **Limits:** the AI Empire trains the Doppelsoldner only (the AI knows one unique unit); Gothic Gendarme art, the Imperial-castle Landsknecht look and the red-gold Reichssturmfahne are later; encounter / realm rosters for the Empire reuse the default rows (swords, archers, pikes, knights).

## Italy and Portugal banners and tints (owner, 2026-11-21: historic banner per civ, then a tint that goes with its colour)
Heralds are 163x256 swallow-tail banners like `herald_france.png`, made with Codex image generation on the Spark (prompts and the 1000 px originals in `art/source/banners/`, `make_herald.py` makes the transparent backdrop and the final size). They are registered, NOT wired, in `ios/WebGame/banners_new.js` (`PE_BANNERS_NEW.italy|portugal`: herald, arms label, mainColour, tint, candidates). The civ agents add them to CIV_ARMS / PICK_ARMS / ARMS_TXT / CIV_NAME / civpicker.js ARMS_FALLBACK / banner.js ARMS_SRC + DEF_INI.
- **Italy: `img/herald_italy.png`, the Cross of St George of Genoa** (argent, a cross gules). Italy had no single banner c.1400-1500 (after Lodi 1454 armies marched under the employer's gonfalone plus the condottiero's own standard). Options: (1) Genoa, red cross on white: the commune's insigna cruxata, documented on land from 1218, the state, naval and war flag through the 15th c. (portolans), painted on Genoese pavises, flown by the Banco di San Giorgio (founded 1407) fortresses and by the Genoese colonies (Chios, Caffa until 1475); the figurative flagship banner (St George slaying the dragon on red) was ceremonial. (2) Venice: gold winged lion of St Mark (andante, open book) on crimson, six tails, the standard red war ensign c.1400-1500 (Bellini 1496, Carpaccio). (3) Milan (Visconti/Sforza quarterly) and Florence (red lily on white) as city banners. **Picked (1)**: it is the pavisier's own arms (the game's Genoese crossbowmen with pavises are the civ's signature, `docs/UNIT_HISTORY_REFERENCE.md`), the oldest continuous banner, and it matches the owner's Genoese/Condottieri flavour. Caveat: it is the same flag as England's national flag, which is no clash in the picker (England's herald is the three lions) but means the Cross of St George must never be used for England. Venice's lion stays the alternative if a Venetian flavour is wanted later.
- **Portugal: `img/herald_portugal.png`, the royal arms as reformed by Joao II in 1485**: argent, five escutcheons azure in cross, ALL upright, each with five bezants argent in saltire, a bordure gules with seven castles or, on a white cloth, no crown, no text. Reasoning: before 1485 (Joao I 1385 to early Joao II) the two side escutcheons lay sideways and the green cross fleury of Aviz stood behind the shield (the quinas then carried 11 bezants in some versions), and the flag was the arms stretched over a square cloth; the 1485 reform (Beja; Rui de Pina, Garcia de Resende) made all five upright, fixed five bezants each and dropped the Aviz cross; the crowned shield on white is from c.1495 (Manuel I). The reformed arms are the one in force for the Arcabuzeiro / caravel-to-nau years (1485-1500) and read best at 110 px. Order of Christ (red cross pattee with a white inner cross on white) is the Henry the Navigator (administrator 1420) emblem; it is solidly documented on sails only from Da Gama 1497 and Cabral 1500, so it is the alternative for a ship-sail/sea banner, not the civ herald. Caveat: Gemini and FOTW (crwflags.com pt-hist, pt-1485) agree on 1485 and the 1495 white field; the exact bezant count of the pre-1485 flag varies by source.
- **Aragon / Spain (checked, nothing changed):** Spain is ONE realm, Castile + Aragon (`realm.js` MERGE 13 to 12, `diplomacy.js`, `homepick.js` REGIONS spa [12, 13]); the picker, chip and card all show `herald_spain.png`, quartered Castile (castle) and Leon (lion) only. There is no separate Aragon banner anywhere in the code. If one is ever wanted (the Aragonese pales: or, four pales gules), it is a new herald, not a variant of Spain's.
- **Tint (the runtime mask tint on the unit sprites; the banner stays historic).** Probe: `tests/banner_tint_probe.py` (own team in 3 candidate fills, 2 swordsmen + 2 archers each side, the foe in the opposite default colour, grass), screenshots `/tmp/ow_preview/banner_tint_<fra|spa>_<tint>.png` (fra = Italy's France-like roster, spa for Portugal).
  - **Italy = blue** (kept). Candidates blue / green / black on the same grass. Green sinks into the grass; black is the weakest read at this unit size (dark cloth on shadowed armour). Blue is the cool colour the red cross needs (white and red banner, blue the third Italian-republic colour: Savoy blue, Genoese and Milanese trimmings), contrasts with grass, and sits opposite the red foe (England, or any foe: `teamColour` gives the opposite). Fill `#3060c0` is the baked blue, no new fill.
  - **Portugal = red** (kept). Candidates red / green / gold. The banner's border and castles are red and gold, and red is the colour of the Order of Christ cross; red stands out against grass (green hides, gold washes out at unit size), and the foe (France, Spain) is blue, so teams never match. Spain is blue, so the two Iberian neighbours differ. Fill is the baked red (`TINT_FILL.red`).
  - Both picks equal the planned `DEF_COL` (`ita: 'blue'`, `por: 'red'`): no change to index.html is needed; the candidates and fills are recorded in `banners_new.js`.

## Portugal: a playable civ (built 2026-11-22; `ios/WebGame/portugal.js`, tests `tests/test_portugal.py`, `tests/unit/portugal.test.cjs`)
Owner 2026-11-22: "add all the new civs to the game too". Portugal (`por`) follows the Spain / Holy Roman Empire pattern (a CIV row, name, herald, picker and foe tables, a home pool, realm mapping, Spanish strings) with its code in a new file, `portugal.js`.
- **Picker card and banner**: `img/herald_portugal.png` (the royal arms of 1485, see "Italy and Portugal banners and tints"), "Royal Arms of Portugal", registered in `CIV_ARMS` / `PICK_ARMS` / `ARMS_TXT` / `CIV_NAME`, `civpicker.js` (ARMS_FALLBACK, FLAVOUR, FOE_DEF), `banner.js` (ARMS_SRC, DEF_INI `PO`), the skirmish side row and the foe row. Default foe: **Spain** (the Iberian rival, blue against Portugal's red). Locked when remote config `civ_paid` lists `por` (`civ_unlock.js`: the card shows "Play as Portugal: unlock", the civ stays in the world as a neighbour).
- **Tint**: red, `DEF_COL.por` (unchanged; the baked red set, foe blue).
- **Voice**: `CIV.por.voice = ['pt','pt']`: the existing `voice_pt` bank loads through `civ(0, 'voice')` (skirmish, campaign-free starts and the roam start already do `loadBank('voice_' + key)`); in Spanish the `pt` key plays like `es` / `de` / `it`. No audio file changed.
- **Unique unit: the ARCABUZEIRO** (`DEFS.arc`, `CIV.por.unique = ['arc','arc']`, hotkey Q at the Castle). The notes (Civ roadmap update 2026-11-20 and "Portugal / Italy unit art and gameplay notes") fix him as Portugal's arquebusier "trained at the Castle in the Castle Age like the Conquistador"; the owner's rule gives the arquebus to Spain, Portugal, the Empire and Italy in the IMPERIAL Age at the Barracks (`imperial.js ARQ.civs`, unchanged: Portugal still gets that one too). So the Portuguese edge is **one whole age earlier**: a foot arquebusier at the Castle from the Castle Age, 70 wood 90 gold (the Conquistador's price, the Castle button label), 70 HP, 16 attack, range 4.5, reload 3.2 s (hand cannon 3.4 s, Imperial arquebusier 3.0 s), gunLag 0.20 s (the arquebus's quicker match), speed 2.2, x1.5 against knights and men-at-arms (the ball ignores mail and plate, `BONUS.mhc`). Art = the `arquebusier` set (manifest loaded lazily the first time a Portuguese team exists; the on-foot hand cannoneer set `mhcf` draws him meanwhile). Accuracy: `gunClass('arc') = 'arq'` (one line in `gunacc.js`) so he uses Portugal's S-tier arquebus row, 0.95 (hand cannon 0.78): the accuracy is the existing table, not a second bonus.
- **Civ bonus: Age of Discovery** (`CIV.por.scoutSight = 2`): a Portuguese Hobelar sees 2 tiles further (`sightOf`, which both the fog and the scout engine use: +5 km of sight at the roam's x2.5), so Portuguese scouts find towns, camps and relics sooner. One small historic bonus (the Avis navigators), deliberately NOT a gun bonus (the S-tier accuracy is already in `gunacc.js`).
- **Start region**: `homepick.js REGIONS.por = [15]` (the baked Portuguese region). The baked map has 26 Portuguese settlements but only six hamlets, villages and towns on open flat ground (Aveiro, Evora, Faro, Odemira, Portimao, Vendas Novas), all 46 to 53 km from their nearest neighbour (>= 18 km: allowed), so the pool is the 'widened' six (the same relaxation as Spain and Scotland). Default start `pt-evora` (`roam.js`, `overworld.js`, `encounters.js` HOME ids; the Alentejo, flat and central).
- **Realm mapping**: region 15 is now Portugal's own (`realm.js REALM_CIV[15] = 'por'`, `encounters.js REGION_CIV[15] = 'por'`, `overworld.js REALM.por = [15]` and Spain's list is 12, 13, 14): its towns field a Portuguese roster (swordsmen, archers, hobelars, knights; `encounters.js` por rows) for the other civs, and the diplomacy panel lists "Portugal" as its own realm (`diplomacy.js`: it was a friendly neighbour row of England and Spain, and still is). For a Portuguese player nobody starts as an enemy (stances default Neutral); friendly table `por: [1, 12]` (England: the Treaty of Windsor, 1386; Spain: Tordesillas 1494 and the royal marriages). `village.js` FOE_DEF por to spa.
- **Spanish**: "Portugal", "Armas Reales de Portugal", "Arcabuzeiro" (the Portuguese name stays), the flavour line (`lang_es.js`).
- **Caravel and ships**: unchanged here (docs/SHIPS.md); `ship_sails.js` already has the Portuguese Cross of Christ sail.

## Portugal: a playable civ (built 2026-11-22; `ios/WebGame/portugal.js`, tests `tests/test_portugal.py`, `tests/unit/portugal.test.cjs`)
Owner 2026-11-22: "add all the new civs to the game too". Portugal (`por`) follows the Spain / Holy Roman Empire pattern (a CIV row, name, herald, picker and foe tables, a home pool, realm mapping, Spanish strings) with its code in a new file, `portugal.js`.
- **Picker card and banner**: `img/herald_portugal.png` (the royal arms of 1485, see "Italy and Portugal banners and tints"), "Royal Arms of Portugal", registered in `CIV_ARMS` / `PICK_ARMS` / `ARMS_TXT` / `CIV_NAME`, `civpicker.js` (ARMS_FALLBACK, FLAVOUR, FOE_DEF), `banner.js` (ARMS_SRC, DEF_INI `PO`), the skirmish side row and the foe row. Default foe: **Spain** (the Iberian rival, blue against Portugal's red). Locked when remote config `civ_paid` lists `por` (`civ_unlock.js`: the card shows "Play as Portugal: unlock", the civ stays in the world as a neighbour).
- **Tint**: red, `DEF_COL.por` (unchanged; the baked red set, foe blue).
- **Voice**: `CIV.por.voice = ['pt','pt']`: the existing `voice_pt` bank loads through `civ(0, 'voice')` (skirmish, campaign-free starts and the roam start already do `loadBank('voice_' + key)`); in Spanish the `pt` key plays like `es` / `de` / `it`. No audio file changed.
- **Unique unit: the ARCABUZEIRO** (`DEFS.arc`, `CIV.por.unique = ['arc','arc']`, hotkey Q at the Castle). The notes (Civ roadmap update 2026-11-20 and "Portugal / Italy unit art and gameplay notes") fix him as Portugal's arquebusier "trained at the Castle in the Castle Age like the Conquistador"; the owner's rule gives the arquebus to Spain, Portugal, the Empire and Italy in the IMPERIAL Age at the Barracks (`imperial.js ARQ.civs`, unchanged: Portugal still gets that one too). So the Portuguese edge is **one whole age earlier**: a foot arquebusier at the Castle from the Castle Age, 70 wood 90 gold (the Conquistador's price, the Castle button label), 70 HP, 16 attack, range 4.5, reload 3.2 s (hand cannon 3.4 s, Imperial arquebusier 3.0 s), gunLag 0.20 s (the arquebus's quicker match), speed 2.2, x1.5 against knights and men-at-arms (the ball ignores mail and plate, `BONUS.mhc`). Art = the `arquebusier` set (manifest loaded lazily the first time a Portuguese team exists; the on-foot hand cannoneer set `mhcf` draws him meanwhile). Accuracy: `gunClass('arc') = 'arq'` (one line in `gunacc.js`) so he uses Portugal's S-tier arquebus row, 0.95 (hand cannon 0.78): the accuracy is the existing table, not a second bonus.
- **Civ bonus: Age of Discovery** (`CIV.por.scoutSight = 2`): a Portuguese Hobelar sees 2 tiles further (`sightOf`, which both the fog and the scout engine use: +5 km of sight at the roam's x2.5), so Portuguese scouts find towns, camps and relics sooner. One small historic bonus (the Avis navigators), deliberately NOT a gun bonus (the S-tier accuracy is already in `gunacc.js`).
- **Start region**: `homepick.js REGIONS.por = [15]` (the baked Portuguese region). The baked map has 26 Portuguese settlements but only six hamlets, villages and towns on open flat ground (Aveiro, Evora, Faro, Odemira, Portimao, Vendas Novas), all 46 to 53 km from their nearest neighbour (>= 18 km: allowed), so the pool is the 'widened' six (the same relaxation as Spain and Scotland). Default start `pt-evora` (`roam.js`, `overworld.js`, `encounters.js` HOME ids; the Alentejo, flat and central).
- **Realm mapping**: region 15 is now Portugal's own (`realm.js REALM_CIV[15] = 'por'`, `encounters.js REGION_CIV[15] = 'por'`, `overworld.js REALM.por = [15]` and Spain's list is 12, 13, 14): its towns field a Portuguese roster (swordsmen, archers, hobelars, knights; `encounters.js` por rows) for the other civs, and the diplomacy panel lists "Portugal" as its own realm (`diplomacy.js`: it was a friendly neighbour row of England and Spain, and still is). For a Portuguese player nobody starts as an enemy (stances default Neutral); friendly table `por: [1, 12]` (England: the Treaty of Windsor, 1386; Spain: Tordesillas 1494 and the royal marriages). `village.js` FOE_DEF por to spa.
- **Spanish**: "Portugal", "Armas Reales de Portugal", "Arcabuzeiro" (the Portuguese name stays), the flavour line (`lang_es.js`).
- **Caravel and ships**: unchanged here (docs/SHIPS.md); `ship_sails.js` already has the Portuguese Cross of Christ sail.
