# Cavalier sprites (unit key `cavalier`), Imperial Phase 1 knight line

Baked 2026-11-22 for docs/IMPERIAL_AGE.md (Knight -> Cavalier -> Gendarme). Installed in `ios/WebGame/sprites/` (blue baked, red = runtime
tint from `masks/cavalier_*.png`, like every other unit). **`index.html` is not wired by this work**: add
`<script src="sprites/manifest_cavalier.js">` next to the other `manifest_*.js` tags (manifest_masks.js already holds `cavalier`).
`PE_IMP.knightSet(u)` (imperial.js) already picks the key `cavalier` by upgrade state once `POCKET_EMPIRES_SPRITES.cavalier` exists.

## Keys and anim names
- Set `cavalier`, 8 directions (d0..d7, same camera / scale / lighting as `knight`: 14.34 px per unit), team `blue` baked, `red` tinted.
- Frame key `cavalier_blue_<clip>_d<dir>_<frame>`, clip entry `cavalier_blue_<clip>_d<dir>` (`files`, `duration`, `fps`, `impact_frame` for attack),
  identical in shape to `knight`. Clips (12 frames each): `idle` (3.0 s loop), `walk` (0.5 s loop, the gallop), `attack` (1.2083 s, lance
  thrust, impact frame 6), `death` (one shot, thrown from the saddle, last frame held). Same clip names and timings as `knight`, so a
  drop-in swap for `DIR_UNIT.knight` (knights never dismount). Horse and rider are baked together; there is no separate pony set.

## Look
Knight with a heavier harness: plate pauldrons, rerebraces, couters, vambraces, gauntlets, cuisses, poleyns and greaves over the mail hauberk, a plain open
kettle-style helmet with a chain collar and NO plume or comb (owner 2026-11-22: the first bake's blue comb was removed; the rider views were re-edited and only
the rider rebaked, the horse reused). The horse is in light barding: steel chamfron and crinet over the short team caparison. Team colour (the mask) = the caparison and
the lance pennon. Lance with team pennon; no shield (owner approved shieldless). Built with `art/pipeline/run_knightline_v1.sh` (`VTAG=_nc` for the no-comb rider; see gen_nocomb.sh).
