# Monastery, monks and relics (design, 2026-11-19)

Owner intent: more fun in the game that is already out; a monastery and relics; later the same pieces carry the open world (relics at real abbeys and shrines, friends defending each other). No diplomacy and no unit conversion: the monk heals and carries, he does not convert.

## Pieces
- **Monastery** (building, Castle Age, 3x3, built by villagers, trains Monks, houses relics). Proposed cost 175 wood + 100 gold, build 40 s. Garrison holds up to 4 relics (`relics[]` on the building) and 6 monks for shelter (the existing garrison code). Every relic inside gives its owner +0.4 gold/s (about +24 gold a minute), shown as a small gold tick above the building. Losing the building drops its relics on the ground where it fell.
- **Monk** (unit, trained at the Monastery, Castle Age): 100 gold, 14 s, 30 hp, speed 2.0, no attack. Heals a friendly soldier in 3 tiles at 6 hp/s (kind of like a small "mend" beam, a soft light, no cross-hair), prefers the most wounded. Can pick up a relic (walks at 70% speed while carrying) and drop it into a Monastery. A carrying monk who dies drops the relic. Civ flavour: Franciscan/Benedictine habit by civ colour; Spain's monk is a Dominican-style white habit.
- **Relic** (map object, kind `relic`): a small reliquary on a plinth at a shrine. 4 per skirmish map (two near each base, outside the walls, two in the middle), placed deterministically from the map seed. Any monk can take one. Relics are never destroyed. Names are cosmetic: the True Cross, Stone of Scone (Scotland), St James's remains (Spain), Oriflamme (France), St Thomas's shrine (England), Crown of Thorns.
- **AI:** builds a Monastery in the Castle Age (level 6+), trains 2-3 monks, sends one to fetch a relic when the army is home, and its monks follow the army to heal.
- **Optional win** (not in v1): hold every relic for 4 minutes.

## Art needed (Spark pipeline)
1. Monastery building sprite (stone chapel with a small bell tower and a cloister wall, tiled roof, team colour on the banner), same camera and size grid as the stable / castle (`buildings_from_images.py`, tinted at runtime).
2. Monk unit set (`monk`): TRELLIS.2 body from Codex front views, rig_body.py, clips idle / walk / heal (hands raised, soft glow added in the engine, not baked) / death; carry variant holds the reliquary (can be a second clip set `monk_carry` or a prop). Baked like the other units (blue baked, red tinted at runtime via masks), 8 directions.
3. Relic prop sprite (plinth and gilded reliquary box, 1x1 tile), and an inventory icon.
4. Building and unit icons (the SVG ICON set in index.html).
5. Sounds: a bell toll (monastery done), a chant swell (relic deposited), a soft heal shimmer. Made with the sfx pipeline, not synthesised.

## Engine work (index.html; after the current error/sound agents land)
DEFS: `monastery`, `monk`; `relic` resource kind; monk heal loop in updUnit; carry and deposit orders; relic placement in genTerrain from the seed; AI hooks in aiThink; HUD for relic count; persistence (`relics` in SaveV1); Spanish strings; tests.

## Open world tie-in
Relic sites are real abbeys and shrines in the overworld data (Canterbury, Saint-Denis, Santiago, Iona, Cologne...), captured by taking the settlement. Sworn friends can garrison a relic in each other's monastery (a shared bonus).
