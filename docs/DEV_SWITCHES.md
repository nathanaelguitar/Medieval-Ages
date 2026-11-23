# Developer switches

URL switches for the owner and the test rigs. All of them work only from `file://` or `http://localhost` / `127.0.0.1` (the guard in the inline
script at the top of `ios/WebGame/index.html`); in the app and on any other origin they do nothing. None appears in a menu, roster or shop.

| Switch | What it does |
| --- | --- |
| `?fresh` | Wipes the saved games (`pe_save_v1*`, `pe_roam_v1*`, `pe_world_v1*`) once, then removes itself from the URL. |
| `?cheat` | Keeps wood, food, gold and stone at 99999 while the roam world runs. |
| `?spawn=a,b,c` | Spawns a few of each listed unit next to the Town Center in the roam world, team 0. Names: `condottiero`, `berserker`, `arquebusier`, `genoese_cb`, `monk`, `treb` (the Trebuchet, `trebuchet` sprite set: idle / fire / wind / move / death clips, drawn by `treb.js`; the `G` preview cycle has no clips for it), or `all`. Unknown names are ignored (console warning). |
| `?spawnn=6` | How many of each (default 4, 1 to 12). Applies to `?spawn` and `?spawnfoe`. |
| `?spawnfoe=berserker` | Same names, spawned as team 1 (hostile) about 9 tiles east of the friendly block, so they can be fought. They fight whatever comes within 6.5 tiles. |

## ?spawn in detail

Open the game, go into the roam world, and the units are standing in front of the Town Center:

    file:///.../ios/WebGame/index.html?spawn=condottiero,berserker,arquebusier,genoese_cb,monk#world
    file:///.../ios/WebGame/index.html?spawn=all&spawnn=6&spawnfoe=berserker#world

(Press the World card on the main menu; `?fresh&cheat` can be added.)

- Code: `ios/WebGame/devspawn.js`, injected by the inline dev block only when the URL has `?spawn=` or `?spawnfoe=`. Nothing else in the page changes.
- Sprites: each unit's `sprites/manifest_<key>.js` is written into the page at parse time for the listed units only. A set that is not baked or
  installed yet is skipped with a console warning and a toast `spawn: <unit> sprites not found yet`; reload once it lands, no code change.
- Stats and types: `DEFS` entries are added only under the switch, as copies of the nearest unit (placeholders): condottiero and berserker = man-at-arms,
  genoese_cb = archer (crossbowman), arquebusier = the hand cannoneer without the horse (ranged, `gun`, `gunLag: 0.65`), monk = the existing `DEFS.monk`.
  If a real `DEFS.condottiero` (Imperial phase 0) exists, it is used as is.
- Arquebusier fire: the hand cannon's ignite-then-fire path with the arquebus clips (`arquebus_ignite`, then `arquebus_shot` 0.65 s later), for that type only.
- `G` (with a spawned unit selected): cycles the animation preview, idle, walk, attack, death, heal (if the set has one), then back to live play.
- Saves: spawned units are left out of the roam save and the dormant export, so a reload without the switch never meets an unknown unit type.
  Leaving the window (walking far away) is safe for the same reason, but the spawned units are then not in the save.
- Test: `tests/test_spawn_switch.py`.

## Unrated sessions
`?cheat`, `?spawn=`, `?spawnfoe=`, `?spawnn=` and `#sandbox` also latch the session as UNRATED for the hidden local rating (`PE_RATING_LOCAL.blocked()`, `ios/WebGame/ratinglocal.js`, docs/RATING_SYSTEM.md "Phase 0 status"): no result of such a session changes it. A new dev switch that gives the player an advantage must be added to the regex at the top of `ratinglocal.js` (or call `PE_RATING_LOCAL.taint()`). Test: `tests/test_rating_local.py`.

