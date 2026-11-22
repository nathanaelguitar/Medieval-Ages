# Monk sprites (unit key `monk`)

Baked 2026-11-21 for docs/MONASTERY_RELICS.md. Installed in `ios/WebGame/sprites/` (blue baked, red = runtime tint from
`masks/monk_*.png`, the same as every other unit). **`index.html` is not wired**: add
`<script src="sprites/manifest_monk.js">` next to the other `manifest_*.js` tags (manifest_masks.js already holds `monk`).

## Keys and anim names
- Set `monk`, 8 directions (d0..d7, same camera convention as the other units), team `blue` baked, `red` tinted.
- Frame key `monk_blue_<clip>_d<dir>_<frame>`, clip entry `monk_blue_<clip>_d<dir>` (`files`, `duration`, `fps`), like `berserker`.
- Clips (all 12 frames, loop except death): `idle` (3.6 s, staff planted), `walk` (1.17 s, staff in right hand),
  `heal` (1.6 s loop: both hands at the chest holding a prayer book, slow lift), `carry` (walk with a reliquary in both
  hands, for a monk carrying a relic), `death` (one shot, last frame held; the staff falls beside him).
- The heal beam is NOT baked: draw it in the engine. Use the `heal` clip while the monk is stationary and healing, `walk`/`carry`
  while moving (carry at 70% speed), `idle` otherwise, `death` on kill.
- Walk speed: use `walk` stride like the villagers (measure_stride.py was not run; the stride is the man-at-arms march x0.72 on thighs/knees, ~0.85 of a villager's), tune WALK_STRIDE by eye.
- Villager-sized: same 14.34 px/unit camera/scale as villagers and infantry (staff is taller than his head, the body is 4.05 units).

## How it was made (all on the Spark, in ~/wt/monk)
1. Images: Codex image generation (`run_codex.sh`, prompts in `prompts/`, refs = the man-at-arms A-pose views) -> 4 A-pose views in `gen/`; `red_views.py` turns the blue scapular red.
2. Body: `art/pipeline/trellis_units_v1.sh monk` (TRELLIS.2, `M=~/wt/monk`; `monk` added to INF_SRC), ~16 min.
3. Rig + bake: `run_monk_v1.sh` (rig_body.py via `rig_monk.py` with staff / prayer book / reliquary props; clips derived from the man-at-arms v4 clips, no video).
4. `install_unit_sprites.py`, `make_team_masks.py monk --prune`, `quantize_sprites.py ios/WebGame/sprites monk_` (run in a scratch tree on the Spark, then copied).
5. QA: `qa_sprites.py` (WebKit on the Spark) -> /tmp/ow_preview/monk_sprites.png.
