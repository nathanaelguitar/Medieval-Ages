# Ships (design, 2026-11-19)

The overworld needs ships because the English Channel, the Bay of Biscay, the North Sea and the Irish Sea separate Britain from the mainland. Ships move armies and caravans between ports along sea lanes (see docs/OPEN_WORLD_DATA.md: PORT flags and the sea-lane graph). Land units never enter sea or lake cells.

## Roster (owner decision, 2026-11-19: every civ gets every ship for now)

| Ship | Role | Era | Notes |
|---|---|---|---|
| Nef | Small early transport | 1100s | Single square sail; carries a small party; the Feudal Age transport. |
| Galley | Fast, cheap raider and coastal escort | 1100-1500 | Oared, so wind does not slow it on the overworld. |
| Cog | Transport and archer platform | 1150-1400 | Carries an army across the Channel; fore- and sterncastles let archers and crossbowmen shoot down onto decks. |
| Caravel | Fast scout and light raider (Imperial Age) | 1430-1500 | Lateen sails; longest sight range at sea; the explorer. |
| Carrack (Nao) | Late-game heavy ship | 1400-1500 | Largest transport, early wrought-iron cannons on the upper decks; bombards a coastal siege. |

Later civ changes (not now):
- Portugal (when added) gets the Caravel as a civ unique, as in Age of Empires.
- Spain gets Galleons in the Imperial Age (the Imperial Age is a few months out).
- Scotland could swap the Galley for a Birlinn (flavour).
Until then the four ships above are available to every civ (a per-civ ship table `CIV.ships` can narrow this later without touching the units).

## Ages (owner, 2026-11-19: gated strictly by historical era)
- Feudal Age (1100s): Galley (fast oared warship) and Nef (small early single-sail transport).
- Castle Age (1200s-1300s): adds the Cog (heavy transport and archer platform).
- Imperial Age (1400s-1500s): adds the Caravel (fast lateen-rigged scout and raider) and the Carrack (heavy cannon ship). Both stay disabled until the Imperial Age is added.
- Spain (civ exception, owner 2026-11-19): the Caravel is available from the Castle Age, one age early (a `CIV.ships` age override for `spa`). Portugal, when added, gets the same.
Same age gating as the land units (`minAge` on each ship); a port needs a Harbor of at least that age to build the ship. Every civ gets all of them for now.

## Troops aboard (owner, 2026-11-19: unlike Age of Empires, units fight FROM the boat; hulls sized so every soldier visibly fits; hard cap per ship)
- **Passengers fight from the deck.** Ranged troops (archers, crossbowmen, longbowmen, hand cannoneers) fire from the deck at land or ship targets in range; the ship never has to unload first. Melee troops ride and fight only after they land or after a grapple lets them board an enemy ship (see below). The existing high-ground term gives a deck with a castle (cog, carrack) the same bonus as a hill (ranged +15%); a shooter on a rowing galley or a nef gets none. A moving ship has a firing penalty (shooters aim only while the ship is nearly still or at half speed: rule set in the engine pass).
- **Capacity is a hard cap in deck slots.** One foot soldier = 1 slot, a villager = 1, a mounted unit = 3 slots (horse space), a siege engine (ram, springald) = 4. Crew and rowers are not counted (the ship has its own, drawn into the hull).
| Ship | Deck slots (cap) | Mounted? | Deck area (tiles, L x W) | Notes |
|---|---|---|---|---|
| Nef | 8 | no | 5 x 2 | small, open deck |
| Galley | 12 | no | 7 x 2 | oars either side; soldiers stand on the centre deck |
| Cog | 20 | yes (up to 4) | 8 x 3 plus a forecastle and sterncastle (6 slots each, ranged only) | the archer platform: the castles hold shooters |
| Caravel | 8 | no | 5 x 2 | small and fast |
| Carrack | 30 | yes (up to 6) | 10 x 4 plus castles | cannon ship |
- **Fit rule (art must satisfy, checked by a test):** each slot is a 1.0 x 1.0 world-unit square of deck (a soldier sprite is about one unit wide at the bake scale, 14.34 px per unit), and the deck area is at least 1.15 x the capacity in slots so nobody overlaps. Troops are drawn ON the ship at fixed slot positions per facing (they are not baked into the hull sprite: the hull is baked empty, the passengers are the live unit sprites drawn at the slot offsets, with the ship's bob and roll applied), so a full ship shows a full deck and an empty one shows none. A fit test renders a fully loaded ship in all 8 facings and fails if any slot sprite leaves the deck polygon.
- **Ships in the RTS instances.** Troops aboard are garrisoned in the ship (the same garrison machinery the ram uses for foot soldiers: `gcap`, `garrison[]`), but unlike a normal garrison they remain targetable shooters. A ship has its own hp; when it sinks the troops aboard are lost or swim ashore only if within 2 tiles of land. The Carrack's cannons are the only gun the ship itself fires; the others do nothing but carry.

## Grapple and board (owner, 2026-11-19: a ship that gets right up against an enemy ship can throw an anchor and fight at close quarters with melee troops)
- **Grapple:** when a ship's hull is within 1.2 tiles of an enemy ship the player can order Grapple. A grapnel (the thrown anchor) takes 2 s to land; both ships then slow to a drift and are locked together (relative position fixed, they turn together at the slower ship's speed). The target's crew can Cut the line (3 s, only if some crew survive and the ship is not itself grappling another).
- **Boarding:** once locked, a plank bridge opens and melee troops cross (and ranged troops can still shoot) in a few seconds. Deck slots limit how many fight at once: the attacker lands at most as many troops as the free deck slots of the target hull. On deck it is ordinary melee, with the existing damage rules (no high-ground bonus on the water).
- **Capture or sink:** when no defender is left alive on the target deck the ship is captured (it joins the captor's fleet at its current hp, with surviving attackers aboard); an attacker who wins nothing can still Cut free (3 s) and sail on. A sinking ship drops everyone aboard who cannot swim ashore within 2 tiles.
- **No ramming** and no ship-to-ship melee except boarding; cannons stay a Carrack-only ship weapon.
- This replaces the earlier "no boarding" line: boarding via grapple is in version 1.

## Rules for version 1
- No ramming. Boarding only through the grapple above. Fleets meet on the overworld and resolve by strength and numbers in seconds (a deterministic comparison); inside a coastal RTS instance ships can exist and their passengers can shoot at targets, but there is no ship-vs-ship melee.
- A Harbor (port settlements only) builds ships; it is the only naval building.
- A transport carries one army (capacity per ship type); landing beside a settlement starts a siege or a visit on a coastal variant of the 56x56 instance map (shoreline tiles and an open landing beach, water impassable to land units).
- The Carrack's cannons add a bombardment bonus to a coastal siege; nothing else naval happens inside an RTS instance.

## Art (after the world data and save/load work land)
Five ship sets (nef, galley, cog, caravel, carrack) baked as 8-direction sprites like the other units (blue baked, red tinted at runtime); sail and wake effects drawn in the engine. TRELLIS bodies from Codex reference sheets: cog, galley, caravel, carrack, plus the same hull with the player's banner colour on the sail.

## Engine work
DEFS ships on a separate `naval` layer of the overworld only; port and Harbor; sea-lane pathing on the graph; embark and disembark; a fleet-vs-fleet comparison; persistence in SaveV1/overworld save; AI fleets for AI kingdoms.

## Viking longboat art (2026-11-21, first ship; version 2 the same day)
The Viking longboat is baked (procedural Blender model, 8 headings x `sail` / `row` / `beached`, team stripes tinted by mask): set key `longboat`,
hull 6.9 tiles, see art/source/longboat/README.md for keys, anchors, draw scale and anim names. Wake foam is left to the engine.
Version 2 replaced the first model under the same keys and anchors (nothing to change in viking.js): a carved dragon-head prow and spiral
stern, raked clinker hull with riveted laps and tar, a sail braced round and twisted so it reads from every heading, full rigging,
24 oarsmen who pull the oars, a helmsman and lookout, painted shields, sea chests. The crew is drawn into the hull (no passengers baked).
Version 1 sources are in art/source/longboat/v1/; the rollback command is in the README.
Sail at runtime (2026-11-22, owner): the `sail` clip is baked WITHOUT cloth and `ios/WebGame/longboat_sail.js` draws a square sail hung across
the ship (8 degree brace) and the streamer from anchors in the manifest header (`longboat.sail_js`), coloured through `PE_SHIPS.sailFor`: the
per-civ sail mechanism for this hull. Hooks tagged LONGBOAT-SAIL (index.html, viking.js drawBoat; the vector boat is the fallback).

## Naval guns per civ (owner, 2026-11-21; placeholder numbers, no ship code yet)
England and Scotland have no hand guns, but both have artillery and ship guns (flags `handGuns` / `artillery` / `shipGuns`), but they are NOT the best. The best naval guns are the Atlantic and Mediterranean powers and world superpowers. Tuning table `GUNACC.T.SHIP_GUN_ACC` (base accuracy at range vs a stationary target; x0.75 vs a moving ship or target):

| tier | civ | base |
|---|---|---|
| S / A | Portugal | 0.80 |
| S / A | Spain | 0.78 |
| A- | Italy (Venetian / Genoese galleys and galleasses) | 0.72 |
| standard | France (same as England) | 0.60 |
| B- | Holy Roman Empire (Hanse cogs and later gunned ships; they can have cannon ships, but the open world rarely needs them unless crossing the North Sea / Channel to England: low priority) | 0.58 |
| standard | England | 0.60 |
| standard- | Scotland: the CANNON GALLEON (the Great Michael, 1511) | 0.55 |

Misses follow the same lane rule as land guns and artillery (docs/OVERWORLD_DESIGN.md "Gun accuracy": the shot ploughs on along its line and can hit a ship behind). The land tiers (Portugal S, the Empire A, Spain / France / Italy B, England and Scotland no hand guns (artillery for all)) are in "Gunpowder tiers per civ".

**Scottish cannon galleon (roster note, owner 2026-11-21)**: Scotland gets a unique gunned ship, the cannon galleon, historically the Great Michael (1511, the largest ship of its day, a gunned carrack / galleon; fits the pre-1600 cutoff). Its guns use `SHIP_GUN_ACC.sco` (0.55). Scotland still has no hand guns (it has artillery: Mons Meg). Art and stats later.

## Hanseatic cog art (2026-11-21)
The cog is baked (procedural Blender model after the Bremen cog of 1380 and the Stralsund and Winchelsea seals): set key `cog`, 8 headings x `sail` (8 frames) / `moored` (1 frame),
team colour in the sail bands, castle banners and pennants (tinted from masks). Hull 6.6 tiles (the whole ship with the raked posts is about 7.6), baked EMPTY: the manifest header
`cog.platforms` gives the sprite-px offsets of 20 open-deck slots, 6 forecastle, 6 sterncastle and 2 top-castle slots per heading for the live passengers. Details, keys and anchors:
art/source/cog/README.md.

## Realistic ships (2026-11-22): photoreal hulls, per-ship / per-civ sails, capacity from size
Owner direction: the procedural ships looked stylised; the bar is art/source/concepts/ships/owner_realistic_longboat.jpeg (the lineup jpeg is only a size comparison).
Process (the units' process): Codex image generation on the Spark (empty hull, magenta background, 3/4 view at the game camera, crew left out so it can
be drawn moving) -> `art/source/ships_real/key_ship.py` -> TRELLIS.2 `shape` (`run_trellis.sh`) -> Blender hybrid bake: the generated hull plus the procedural moving parts
(mast and rigging, crew, oars; the sail and pennants are NOT baked, they come from `ios/WebGame/ship_sail_render.js` over the sail-less bake with `sail_js` anchors)
-> `post_ship_sail.py` (crop, shadow, manifest, platforms + capacity) -> `make_team_masks.py` -> install under NEW set names `longboat_r`, `cog_r`
(the v1/v2 `longboat` and `cog` sets stay installed; the swap is a one-line alias in the manifests once the new sets are verified in the game).
Sources: `art/source/ships_real/` (prompts, gen/ concept images, bake_longboat_r.py, bake_cog_r.py, longboat_r_model.py = hull placement via `load_hull()`
(PCA turns the long axis onto the ship's Y; HULL_LEN / HULL_BEAM / HULL_ZS / HULL_WL / HULL_FLIP are the knobs), run_*.sh, sync.sh). Spark dir `~/wt/ships_real`.
Sail cloth textures (gen/longboat_sailtex.png, gen/cog_sailtex.png): generated stained, patched, reefed cloth; `sail_js.sail_tex` (R = detail, G = stripe mask)
is the optional header field the sail renderer reads.

### Sails per ship and per civ (ios/WebGame/ship_sails.js)
`PE_SHIPS.sailFor(civ, set)` is the single source of cloth: `{layout: stripes|band|arms, field, emblem: cross|saltire|fleur|arms|stripes|none, emblemCol, band, bandCol}`;
`'team'` slots take the player colour. Longboat: red/cream stripes with the team colour as the stripes (all civs). Cog: plain cream with a team-colour band (HRE: Hanseatic red band).
Caravel / carrack: white (or the civ field) with the civ's mark, no team colour on the sail (the renderer adds a team band): Portugal Cross of Christ, Spain Castile-Leon arms (quartered),
France fleur-de-lis on azure, England St George cross, Scotland saltire (white on blue), Genoa / Italy red cross, HRE black cross on cream. Mechanism = runtime cloth (no extra sprite sets, no extra bakes per civ).

### Size decides capacity (owner, 2026-11-22)
`hull_tiles` follow real relative sizes (longboat 25 m, cog 18 m but beamy and deep, caravel 22 m, galley 40 m, nef 28 m, carrack 30 m, galleon 48 m later);
the deck platform slots in each manifest (`platforms.deck/fore/stern/top`, per-heading sprite-pixel offsets from the anchor) are the capacity source and each ship manifest header carries
`capacity` = the number of usable slots. `PE_SHIPS.capacity(type)` returns the manifest's value (table fallback): longboat 20, cog 34 (20 + 6 + 6 + 2), caravel 24, galley 40, nef 45, carrack 60, galleon 70.
Cargo-heavy hulls (cog, nef, carrack) may trade men for resources (engine decision, not done here).
