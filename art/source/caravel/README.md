# Caravel (Imperial Age scout / light raider)

Procedural 3D model baked to 8-direction sprites at the game camera (the longboat / Condottiero camera and lighting). The model is code
(`caravel_model.py`, built on the shared `art/pipeline/ship_lib.py`); `art/pipeline/bake_ship.py` is the generic Blender bake,
`art/pipeline/post_ship_sail.py` crops, composites the contact shadow and writes the manifest, `art/pipeline/ship_contact.py` makes the contact
sheet, `art/pipeline/ships_lineup.py` the lineup of all ships, `qa_ships.py` / `qa_ships.html` the WebKit check (blue + runtime-tinted red) and
`qa_water.py` draws the set in the real game on the roam sea. Run (on the Spark, inside `spark-claim`): `bash art/source/caravel/sync_spark.sh`, then
`~/bin/spark-claim -n 'medieval ships imperial' -d 'caravel bake' -m 16 -- bash ~/wt/ships_imp/art/pipeline/run_ship_bake.sh caravel`, then
`python3 art/pipeline/post_ship_sail.py --tiles art/out/caravel/_tiles --out art/out/caravel`, `install_unit_sprites.py art/out/caravel/sprites caravel`,
`make_team_masks.py caravel --prune`.

## What it is (historical, Portuguese caravela latina c.1430-1500; the Museu de Marinha lateen caravel, the Nina replica)
Slender carvel-built hull (smooth planking with caulked seams, three proud black wales, a tarred waterline), a low forecastle on a raked stem, a small
raised stern castle (the tolda) on a high narrow stern with a flat transom, a sternpost rudder with iron pintles and a tiller coming in over the
tolda, **three raked pole masts** each with a big triangular **lateen sail** (the yard is scarfed from two spars, heel low and forward, peak high and
aft; the mizzen clew is sheeted to a boomkin aft), no bowsprit, swivel guns (bercos) on yokes along the rails and two small bombards in the waist,
anchors hung from the catheads, shrouds with ratlines, hatch gratings, a windlass, painted pavises along the castles. Sails are cream with a
team-colour stripe parallel to the foot and a **small** cross of the Order of Christ (red, white inner): the cross is the only Portuguese element,
it is small so the ship works for Spain too (drop it by editing `cross=` in `MASTS`). Team colour: the sail stripes, the masthead and yard-peak pennants,
the stern ensign (and the furled-sail bands in `moored`).

## What the game needs (SPRITE_KEY 'caravel')
* Manifest: `ios/WebGame/sprites/manifest_caravel.js` (merges into `window.POCKET_EMPIRES_SPRITES`; add the `<script>` to index.html next to the other
  manifests; `manifest_masks.js` carries the `caravel` team masks). index.html is NOT edited here.
* Keys: `caravel_<team>_<clip>_d<dir>` is the animation group (`files`, `frames`, `fps`, `duration`), `caravel_<team>_<clip>_d<dir>_<frame>` the frame
  (`file, w, h, fp_w, fp_cx, fp_cy`). `team` is `blue` baked; red is tinted at runtime from the masks (the red PNGs are pruned).
* Clips: `sail` (8 frames, 2.4 s loop: three lateen sails set and billowing, bob / roll / pitch, flutter, pennants) and `moored` (1 frame: sails furled
  on lowered yards, anchor cable down, still).
* Directions: the unit convention, **d0 = bow toward the lower-right of the screen, k turns clockwise on screen**: d1 right, d2 up-right, d3 up (away),
  d4 up-left, d5 left, d6 down-left, d7 toward the camera. Same as the units' `dir` (camera yaw 45 + 45*k): the engine's heading-to-dir applies unchanged.
* Scale: one game tile = 6.36 bake units. Hull **38.2 units = 6.0 tiles** long (stem foot to transom), beam 9.8 units (1.5 tiles), mast heads 14-18 units
  above the water, yard peaks up to 28 units (the main lateen), pennants a little more. `fp_w` is the hull length in sprite pixels (10 px per unit): draw with
  `drawSpr(key, sx, sy, hullTiles * TW * 0.7071)` (TW = 64: 6.0 tiles = 272 screen px), hull centre on the water line at `(fp_cx, fp_cy)`.
  The sprites are baked at 10 px per unit, 1.4x the game's draw scale (sharp on retina).
* The hull is baked EMPTY (docs/SHIPS.md): no crew, no passengers. Deck room for the live passengers: the waist (y -14.4 .. 7.6 = 22 units long, 8.4 wide
  = 3.5 x 1.3 tiles) plus the foredeck and the tolda deck; the hatches are low coamings, nothing stands on the deck except the three masts, the
  windlass and a few barrels on the tolda.
* Shadow: soft contact shadow baked (offset toward the upper-left of the screen). The wake foam trail is NOT baked (engine effect). The sea is clipped
  at z = 0: the hull ends in a clean water line. Bob / roll are baked into `sail`; the engine only moves the anchor.
* Guns: swivel guns (iron barrels 1.9 units long) on the rails at y = -7, -3.5, +2.8 (both sides) and y = +12, +16.2 on the tolda; two small
  bombards on sleds in the waist. There are no gun ports (historically none): ranged fire from the deck.

## Numbers
Bake: 144 tiles (2 teams x (8 + 1) frames x 8 headings) + 72 shared shadow passes in 4053 s on the Spark CPU (docker `medieval-blender`, 8 cpus, 128 requested / 160
actual samples because this Blender has no denoiser, 2x supersample, 10 px per unit), most of it queued behind other bakes; post-process 6 s and masks 12 s on the Mac
(Pillow + numpy + scipy in a venv). 72 blue frames, 10.3 MB (largest cell 539 x 433 px); red is tinted from `masks/caravel_*` (fit rms 5.7/255, untinted 42.6).
Header: `capacity` 24 and `platforms` {deck 14, fore 4, stern 6} (`caravel_platforms.py`, checked with `art/pipeline/ship_platforms_check.py`).
Preview renders at 6 px per unit take about 110 s for 16 tiles. QA: contact sheet /tmp/ow_preview/caravel_sprites.png, WebKit `qa_ships.py` PASS (32 frames, no missing masks).

## For the owner's eye
* It is the stylised-clean look (smooth planks, painted cross, flat-lit cloth), not the photoreal bar of art/source/concepts/ships/owner_realistic_longboat.jpeg: the realism
  pass (weathered oak, tar, stained and patched canvas, rope detail, crew on deck) is a later rebake; the model is the base for it.
* The cross of the Order of Christ is painted small on each sail (Portuguese); Spain and the other civs need their own arms: bake a sail-cloth mask strip in the realism rebake so
  `ship_sails.js` can overlay per-civ arms at runtime.
* The sails are big (a lateen yard is longer than half the hull, as in the sources); they hide part of the deck from some headings.

## Runtime sails (2026-11-22)
The `sail` clip is now baked WITHOUT cloth (hull, masts, yards, rigging) and `ios/WebGame/ship_sail_render.js` (`PE_SAILS.draw(ctx, 'caravel', sx, sy, dir,
time, {team, civ})`) draws the sails, pennants and ensign at runtime from the `sail_js` header of the manifest, so the cloth looks the same from all eight
headings and takes each civ's colours from `PE_SHIPS.sailFor`. Every sail frame also has a `front` tile (`caravel_front_sail_d<k>_<f>.png`: whatever stands
in front of a sail, baked with the sails as holdouts): draw order base, sails, front, flags. Bake: `bash art/pipeline/run_ship_nocloth.sh caravel` on the
Spark (64 base + 64 front tiles in 2680 s; the moored tiles and the shadow tiles of the first bake are reused), then the same post / install / mask steps as above. The moored clip is unchanged. Rollback to the baked-cloth frames (git history,
commit d2d0548d): `git checkout d2d0548d -- 'ios/WebGame/sprites/caravel_*.png' ios/WebGame/sprites/manifest_caravel.js 'ios/WebGame/sprites/masks/caravel_*'`,
delete the `caravel_front_*.png` files and restore the `caravel` entry of `manifest_masks.js` from the same commit.
