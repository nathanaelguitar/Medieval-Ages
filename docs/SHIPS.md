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

## Imperial ships art: caravel and carrack (2026-11-21)
Both Imperial Age ships are baked (procedural Blender models, 8 headings, blue baked and red tinted from masks): set keys `caravel` and `carrack`
(art/source/caravel/README.md and art/source/carrack/README.md hold keys, anchors, draw scale, clip names, deck slots and gun ports; index.html is not edited).
| Ship | Hull | Beam | Clips | Capacity (deck platform slots) |
|---|---|---|---|---|
| Caravel | 6.0 tiles (38.2 units; 20-25 m) | 1.5 tiles | `sail` 8 frames (2.4 s loop), `moored` 1 | 24 (deck 14, fore 4, stern 6) |
| Carrack | 8.5 tiles (54 units; about 30 m, 1.41x the caravel) | 2.6 tiles | `sail` 8 (2.6 s loop), `moored` 1, `fire` 4 (0.8 s, once) | 60 (deck 36, fore 6, half-deck 10, poop 8) |
Each manifest header carries `capacity` and `platforms` (per heading `dK`, sprite-px `[dx, dy]` offsets from the anchor `(fp_cx, fp_cy)`, multiply by
`targetW / fp_w`), the same format as the cog. The caravel is the narrow shallow lateen-rigged scout (three raked pole masts with big triangular lateens, low
forecastle, small stern castle, swivel guns on the rails, no gun ports). The carrack is the wide, deep, tumblehome hull with a towering forecastle on a
beakhead and a stepped stern castle, fore and main square-rigged with course and topsail, a lateen mizzen, a bowsprit with a spritsail, round tops, and
5 + 1 gun ports a side with wrought-iron bombards. `fire` is a hull recoil roll with every gun run out through open lids; the smoke and flash are an engine
effect (nothing is baked for them). Sails are cream with a small cross of the Order of Christ (Portuguese) and a team-colour stripe; Spain and the other civs
need their own arms (see the sail-cloth mask follow-up below). Team colour: sail stripes, pennants, banners, the checky friezes and pavises on the carrack.
Follow-ups: the realism rebake (weathering, patched sail cloth, rope detail, crew), and a sail-cloth mask strip so ship_sails.js can overlay per-civ arms at runtime.
