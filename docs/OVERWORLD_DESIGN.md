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
