# Monastery, monks and relics (design, 2026-11-19)

> **Owner change 2026-11-22:** for now players do NOT build Monasteries and monks are not trained. Monasteries stand on the open-world map as healing stations, and monks are hired like mercenaries (see "Open world: healing stations and mercenary monks" at the end). The Pieces / Status text below describes the building and the trainable monk, which stay in the code behind `PE_MONK.K.playerMonastery` (default `false`).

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

## Status (2026-11-21)
Done (monk.js, small and tunable in `PE_MONK.K`): the **Monastery** is buildable (Castle Age, 3x3, 175 wood + 100 gold, 40 s; villager military page, key T) and trains the **Monk** (100 gold, 14 s, 30 hp, speed 2.0, pop 1, no attack, no bounty; key Q, Repeat toggle like the other trainers). The monk **heals** one wounded friendly soldier within 3 tiles at 6 hp/s (most wounded first; never buildings, siege engines, other monks, and villagers only when `K.healVillagers` is on), drawing a pale-gold light beam (no sound). An idle monk walks to within 2.5 tiles of the most wounded soldier within 8 tiles, never to a spot within 4 tiles of an enemy, and runs from an enemy within 4 tiles; the player orders a heal by right-click / tap on a wounded soldier while only monks are selected. Roam: monks are ordinary units of the group (roster chip, marching party, dormant chunks, save); the away catch-up never heals, so a wounded monk asleep keeps his hp. Spanish strings and the two SVG icons are in.
Art: until the real sprites land the Monastery draws with the Barracks sprite and the Monk with the villager set plus a small gold cross (both marked PLACEHOLDER in index.html / monk.js); the switch is `BLDSPR.monastery` (already mapped to `med_monastery`) and `DIR_UNIT.monk` (picks the `monk` set as soon as `POCKET_EMPIRES_SPRITES.monk` exists).
Not done: relics (carry, deposit, +gold), AI monks, the Monastery's 6-monk garrison and its relic slots, sounds (bell, chant, shimmer: need the owner's approval), a pure away-heal.

## Open world: healing stations and mercenary monks (2026-11-22)
Owner: "for now let's not enable players to make monasteries. Let them just be randomly in the map as healing stations. And maybe you can pay monks like mercenaries so they can tag along with your army."

**One switch, `PE_MONK.K.playerMonastery = false`** (monk.js). Off: the villager's military page has no Monastery (no hotkey T), the AI never builds one (it never did: no AI hook was written), the Monk is not trainable (the Monk button only shows on a finished Monastery). On: everything of the 2026-11-21 status comes back, in skirmish, campaign and the roam village alike. Every code path stays; `tests/test_monk.py` flips the key on for the building and training checks.

**Map monasteries (roam world; encounters.js `placeStations`, roamenc.js).** The roam world passes `withStations: true` to `PE_ENC.placeAll`, which adds, after every other kind and with their own PRNG streams (so no other place moves; `placeAll` without the flag is unchanged):
- (a) abbey sites: a monastery beside each real abbey / shrine town of the baked data (`ABBEY_SITES`: Canterbury, Santiago de Compostela, Cologne, Mont-Saint-Michel, Fulda, Durham, Tours, Aachen, York; matched by node id, 3-8 cells from the town, 3x3 clear land), named `Monastery · <abbey>` (Spanish `Monasterio · <abbey>`). Iona and Saint-Denis are not settlements of the baked data, so they have no site yet;
- (b) random open country: `stationPer1000` (3 per 1000 land cells, about 680 on the baked world, plus the ~180 older random monasteries) at least `stationMin` = 10 cells (40 km) from any other station, off roads and settlements, on a 3x3 patch of clear walkable land, never within `stationHomeMin` = 16 cells (64 km) of the home (the rule is 15 km; the village's start-site search shifts its Town Center when a monastery stands within about 60 km, which moved every pinned start in the tests, so the extra stations keep clear of that; older monasteries too near the home are dropped afterwards). Labelled just `Monastery` / `Monasterio`.
They are the existing 3x3 `monastery` scenery building (the `med_monastery` sprite), neutral team, `use` flag, not attackable, not part of any realm garrison; raids, Vikings and Saracens only look at bandit camps and towns, so they never target them. Relics are unchanged (some of the older monasteries still hand one over: "Take relic"; the relic game stays a later feature); the old "Rest" button stays too.

**Healing.** Every unit of yours (team 0: soldiers, villagers, monks; not enemies, bandits, animals, siege engines or buildings) within `K.stationR` = 3 tiles of the walls (4.5 tiles from the centre) of a map monastery heals `K.stationRate` = 4 hp/s, once however many stations are in reach. A few gold sparkles rise from the healed unit; no beam, no sound. The station heals only while its chunk is awake (it needs your units next to it), so an army anywhere on the map uses any monastery it walks up to, and the away catch-up still never heals. Skipped: the x2 garrison bonus (`K.stationGarrison`, a scenery monastery cannot be garrisoned yet) and the Attack-sheet armies, which are the same live units and heal like any other.
UI: the Targets list shows the two nearest found stations as "Healing station" (+ the abbey name, km, "No loot", a Go there button that marches the group to its walls, `PE_RENC.visit`); the roam minimap draws a small pale cross for each found station (endless.js); the overview Map already draws the monastery cross glyph (livingroad.js).

**Mercenary monks.** Every mercenary camp's hire list gets `2 Monks for 170 gold` (85 each, cheaper than the 100 of the trained Monk; `K.mercN`, `K.mercPrice`) from the Castle Age (`K.mercAge` = 3; not in the Feudal Age). Same rules as the other camp offers: you must stand within the camp's reach, the squad appears beside your units, mercenaries may exceed the population cap (owner 2026-11-21), Italy's `civ.merc` -15% applies (145). The generic camp has no stance rule (only the Viking offers need a truce). Spanish: `Contratar 2 monjes: 170g`.
Tagging along: a hired monk is an ordinary unit of the group. He auto-follows the most wounded soldier within 8 tiles (unchanged), heals while he walks with the army on a march (a `move` order with `rg`), flees from enemies as before, and on a long march (roam.js `hopFor`) he is a plain walker that stops 2.5 tiles short of each hop, so he trails at the back; a monk's own heal walk does not cancel the army's march. The marching party (home.js) takes any unit that is not a villager, so a hired monk walks with it too (at the party's slowest speed).

Tests: `tests/unit/monk.test.cjs` (switch off, station math, merc offer), `tests/unit/encounters.test.cjs` (station placement), `tests/test_monastery_stations.py` (the whole thing in WebKit).

## The Teutonic Knight at a monastery (2026-11-27, queue item 48)
Owner: he asked for the Teutonic Knights and said "Sassa is what teutonic knights say". Item 48 in `docs/UNFINISHED.md`.

**The unit** is `ios/WebGame/teutonic.js` (`DEFS.teutonic`, registered through `PE_CONTENT` and a zero-delay timer like `viking.js` and `hre.js`,
so the multiplayer fingerprint always settles the same rows): 120 hp, 12 attack, 1.1 tile reach, 1.1 s swing, 1.8 speed, Castle Age.
That sits between the Long Swordsman (100 hp, 11 attack, 2.1 speed) and the Berserker (140 hp, 15 attack, 2.8 speed), so it is heavy but never
the best unit in its tier. It has no `BONUS` row, like the Berserker, the Highlander and the Doppelsoldner, so archers do not get their
x3 against him and he adds no new counter. He draws the `longsword` set (the Castle Age heavy foot set) and falls back to `man_at_arms`;
a real Teutonic set is still an art job.

**Hiring.** One knight per monastery, 185 gold, from the Castle Age (the same age gate as the mercenary monks). 185 is the world economy's own
price for the row: `cost {f:70, g:80}` at `resValue` f 0.5 / g 1 times the 1.6 camp markup is 184, rounded to 5. He costs 2.3x a hired
man-at-arms (80 gold) while carrying 1.26x its hp and 1.33x its damage, so buying him is a choice, not a cheaper way to win.
Two paths, one rule:
- the roam world: `roamenc.js` adds the row to a monastery's panel and keeps the once-only mark in the world save as `rec[id].tk`
  (`clean()` carries it, so an old save simply has no knight yet);
- the walk view: `livingroad.js` adds the row to the prompt and `encounters.js` handles `hireTeutonic` (validates the once-only count
  `st.teutonicHired[place]` and the 185 gold) exactly like `hireMonk`.
Spanish strings are in `lang_es.js` ("Caballero teutónico", "Contratar 1 Caballero teutónico: 185g").

**The voice.** The owner's own Sassa take, `art/out/voice_de/gemini/custom/soldier_de_attack_8_g11.wav`, is packed into its own small
bank `ios/WebGame/audio/voice_teutonic_bank.js` (`soldier_de_sassa`) with `python3 art/pipeline/pack_audio.py voice_teutonic art/out/voice_de/gemini/custom/teutonic_manifest.json`.
`voice()` in `index.html` plays it when a Teutonic Knight gets an attack order, for every civ, and falls through to the civ's own line when
the bank or the clip is missing. Details in `docs/VOICES_DE.md`.

**Tests**: `tests/test_teutonic.py` (stats, the Feudal gate, the 185 gold hire, one per house, a 12-damage blow and an ordered fight, the
Sassa hook and the Spanish row), the hire test in `tests/unit/encounters.test.cjs`, and the monastery section of `tests/test_living_road.py`.
