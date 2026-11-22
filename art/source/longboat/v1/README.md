# Viking longboat (first ship)

Procedural 3D model baked to 8-direction sprites at the game camera (the Condottiero / Arquebusier camera and lighting). The model
is code (no image-to-3D): `longboat_model.py` builds it from python mesh builders (clinker hull lofted over 56 stations, 8 strakes a
side, inner skin, gunwale cap, deck boards, thwarts, 12 oar ports a side, 24 round shields, mast, striped square sail, yard, rigging,
masthead pennant, curved dragon-head stem and spiral stern post, steering oar, chests, three small crew); `bake_longboat.py` is the
Blender bake; `art/pipeline/post_ship.py` crops, composites the contact shadow and writes the manifest; `art/pipeline/ship_contact.py`
makes the contact sheet; `qa_water.py` draws the set in the real game on the roam sea. Run: `run_longboat_v1.sh` (on the Spark, in the
`medieval-blender` container, inside `spark-claim`).

## References (Codex image generation, gpt-5.6-luna, on the Spark)
`gen/cand_a.png` (chosen: isometric three-quarter, tall swan-neck dragon, wide low sail), `gen/side_a.png` (strict side profile).
The prompts are in `prompts/`. The images are references only: nothing in the game is cut out of them.

## What the game needs (for viking.js, SPRITE_KEY 'longboat')
* Manifest: `ios/WebGame/sprites/manifest_longboat.js` (merges into `window.POCKET_EMPIRES_SPRITES`; add the `<script>` to index.html
  next to the other manifests, and `manifest_masks.js` already carries the `longboat` team masks).
* Keys: `longboat_<team>_<clip>_d<dir>` is the animation group (`files`, `frames`, `fps`, `duration`), `longboat_<team>_<clip>_d<dir>_<frame>`
  the frame (`file, w, h, fp_w, fp_cx, fp_cy`). `team` is `blue` baked; `red` is tinted from the masks like the other sets (the red PNGs
  are pruned) or you can keep both: the stripes of the sail, the furled sail bundle and the masthead pennant are the only team colour.
* Clips: `sail` (8 frames, 2.4 s loop: sail set and billowing, oars shipped, bob, roll, pitch, sail flutter, pennant), `row` (8 frames,
  2.0 s loop: sail furled on the yard, 24 oars sweeping: drive with the blade in the water, recovery with the blade up), `beached`
  (1 frame: sail furled, oars shipped, bow up on the sand with two props under the hull).
* Directions: the unit convention, **d0 = bow toward the lower-right of the screen, k turns clockwise on screen**: d1 right, d2 up-right,
  d3 up (away), d4 up-left, d5 left, d6 down-left, d7 toward the camera. The bow is the direction of travel. Same mapping as
  the units' `dir` (camera yaw 45 + 45*k), so the engine's heading-to-dir function applies unchanged.
* Scale: one game tile = 6.36 bake units (a man is 5 units tall, DIR_K scale 0.248 on the 2x files = 7.12 screen px per unit). The
  hull is 44 units long = **6.9 tiles** (bow and stern posts add about 2 more: 7.4 tiles overall, about 1.4 tiles of beam at 9 units).
  `fp_w` is the hull length in sprite pixels (a disc, the same from every direction): draw with `drawSpr(key, sx, sy, hullTiles * TW * 0.7071)`
  (TW = 64: 7 tiles = 317 screen px), hull centre on the water line at `(fp_cx, fp_cy)`. The sprites are baked at 10 px per unit, i.e. 1.4x the
  game's own draw scale, so the phone downsizes them (sharp on retina). `hull_tiles` and `fp_w` are in the `longboat` header entry.
* The hull is baked EMPTY of passengers (docs/SHIPS.md: the live unit sprites are drawn on the deck at slot positions). The only people
  baked in are three small crew silhouettes (steersman at the stern, a lookout at the bow, a rower resting by the mast); drop them (`build_crew`
  in longboat_model.py) if they collide with the live passengers. Deck is open planking between the thwarts; the nearest gunwale hides the
  lower legs of anyone standing on the far side at this camera, as it should.
* Shadow: the soft contact shadow is baked (offset toward the upper-left of the screen, for a water or sand ground). The wake foam trail
  is NOT baked: draw it in the engine under the hull (a short white strip behind the stern when the ship moves, a ring when it stops).
  The sea is clipped at z = 0 in `sail` and `row`: the hull ends in a clean water line, the oar blades vanish into it.
* Bob/roll are baked into `sail` and `row`; the engine only moves the anchor.

## Numbers
Bake: 272 tiles (2 teams x (8 + 8 + 1) frames x 8 headings; the shadow pass is shared) in 2616 s on the Spark CPU (docker `medieval-blender`,
16 cpus, 160 samples, no denoiser, 2x supersample, 10 px per unit); post-process 3 min on the Mac. Tiles are cropped per (clip, heading)
to the union of all frames, so cells differ in size between headings (largest about 340 x 250 px; 21 MB for the 136 blue frames). Red is
tinted at runtime from `masks/longboat_*` (fit rms 5.5/255; the red PNGs are pruned).
The Codex candidates: `gen/cand_a.png` (chosen), `gen/cand_c.png`; `cand_b` did not finish (its Codex run was killed to free a slot).
Reproduce: `bash run_longboat_v1.sh`, then `python3 art/pipeline/post_ship.py --tiles art/out/longboat/_tiles --out art/out/longboat`,
`install_unit_sprites.py art/out/longboat/sprites longboat`, `make_team_masks.py longboat --prune`, `ship_contact.py`, `qa_water.py` (Spark).
