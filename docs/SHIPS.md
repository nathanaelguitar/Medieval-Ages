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

## Rules for version 1
- No ship-to-ship RTS battles. A sea encounter between fleets resolves on the overworld in seconds (strength and numbers, with a simple dice-free comparison so it is deterministic).
- A Harbor (port settlements only) builds ships; it is the only naval building.
- A transport carries one army (capacity per ship type); landing beside a settlement starts a siege or a visit on a coastal variant of the 56x56 instance map (shoreline tiles and an open landing beach, water impassable to land units).
- The Carrack's cannons add a bombardment bonus to a coastal siege; nothing else naval happens inside an RTS instance.

## Art (after the world data and save/load work land)
Five ship sets (nef, galley, cog, caravel, carrack) baked as 8-direction sprites like the other units (blue baked, red tinted at runtime); sail and wake effects drawn in the engine. TRELLIS bodies from Codex reference sheets: cog, galley, caravel, carrack, plus the same hull with the player's banner colour on the sail.

## Engine work
DEFS ships on a separate `naval` layer of the overworld only; port and Harbor; sea-lane pathing on the graph; embark and disembark; a fleet-vs-fleet comparison; persistence in SaveV1/overworld save; AI fleets for AI kingdoms.
