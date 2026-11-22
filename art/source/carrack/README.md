# Carrack / nao (Imperial Age heavy cannon ship)

Procedural 3D model baked to 8-direction sprites at the game camera (same camera, light, shadow and anchor conventions as the longboat and the
caravel). The model is code (`carrack_model.py`, on the shared `art/pipeline/ship_lib.py`); `art/pipeline/bake_ship.py` bakes it,
`art/pipeline/post_ship_sail.py` crops / composites the contact shadow / writes the manifest, `art/pipeline/merge_tiles.py` joins partial bakes
(the bake was split per state and team so several Spark slots could take it), `art/pipeline/ship_contact.py` the contact sheet,
`art/pipeline/ships_lineup.py` the lineup of all ships, `art/source/caravel/qa_ships.py` the WebKit check and `art/source/caravel/qa_water.py` the
in-game sea composite. Run: `bash art/source/caravel/sync_spark.sh`, then per job
`~/bin/spark-claim -n 'medieval ships imperial' -d 'carrack bake' -m 16 -- env PPU=9 SAMPLES=96 MINS=96 CPUS=6 STATES=sail=8 TEAMS=blue OUTSUB=carrack_sail_blue bash ~/wt/ships_imp/art/pipeline/run_ship_bake.sh carrack`
(and `TEAMS=red`, and `STATES=moored=1,fire=4`), then `merge_tiles.py art/out/carrack_*/_tiles --out art/out/carrack/_tiles`,
`post_ship_sail.py --tiles art/out/carrack/_tiles --out art/out/carrack`, `install_unit_sprites.py art/out/carrack/sprites carrack`,
`make_team_masks.py carrack --prune`.

## What it is (historical: Portuguese nau / Santa Maria / Sao Gabriel, c.1450-1520; Mary Rose for the gun ports)
A big round-bellied carvel hull with tumblehome and four proud black wales sweeping up to the ends, a high **forecastle on a beakhead** over the stem
and a **stepped stern castle** (half-deck and poop) on a flat transom with three gilt-framed windows and a gilt device, planked bulkheads with doors
under each raised deck, painted **checky friezes** in team colour and cream under the castle rails, round pavises (team colour / cream with a small
red cross) along the rails, channels with deadeyes, shrouds with ratlines to three **round tops / crow's nests**, **three masts**: fore and main
square-rigged with a course and a topsail each (braced round 26 degrees so they read from every side, billowing forward, reef-point bands), mizzen with
a big **lateen** and a boomkin, a **bowsprit with a spritsail**, forestay and backstays, lifts and braces, two anchors on the catheads, a lantern pair on the
poop, banners on the poop and forecastle, masthead pennants. The two courses and the mizzen lateen carry the cross of the Order of Christ (red,
white inner) painted on a cream sail with a team-colour stripe; topsails and spritsail have the stripe only. Team colour: sail stripes, friezes, pavises,
pennants, banners, the transom boss, the furled bands in `moored`.
**Guns:** wrought-iron breech-loading bombards (hooped barrels 4.4 units long) in **gun ports**: 5 per side on the main deck (y = -14.6, -10.6, -6.6,
-2.6, +1.4; port centre z = 5.95, opening 2.0 x 1.55 units) and 1 per side on the half-deck (y = +10.2, z = 11.45, 1.6 x 1.25), each with a lid hung open (red
inside, as on the Mary Rose); plus two bombards on sled beds on the forecastle (firing ahead) and two on the poop (firing astern) and 7 swivel guns per side on the
rails (y = -25, -22, 8, 11, 16.5, 20, 24).

## What the game needs (SPRITE_KEY 'carrack')
* Manifest: `ios/WebGame/sprites/manifest_carrack.js` (add the `<script>` to index.html next to the other manifests; the `carrack` team masks are in
  `manifest_masks.js`). index.html is NOT edited here.
* Keys: `carrack_<team>_<clip>_d<dir>` is the animation group, `carrack_<team>_<clip>_d<dir>_<frame>` the frame (`file, w, h, fp_w, fp_cx, fp_cy`). `team` is
  `blue` baked; red is tinted at runtime from the masks (red PNGs pruned).
* Clips: `sail` (8 frames, 2.6 s loop: all sails set and billowing, bob / roll / pitch, flutter; ports open, the muzzles just showing), `moored` (1 frame: all
  sails furled on their yards, anchor cable down, still), `fire` (4 frames, 0.8 s, play once: the ports open with every gun run out 3 units beyond the hull and a hull
  recoil: roll 0 / +4.6 / -2.8 / +1.2 degrees, a dip of 0.35 units and a small pitch; sails slack. **No smoke or flash is baked**: the engine draws the puff and
  flash at the muzzles).
* Directions: the unit convention, **d0 = bow toward the lower-right, k turns clockwise on screen** (d1 right, d2 up-right, d3 up, d4 up-left, d5 left, d6 down-left,
  d7 toward the camera); same as the units' `dir`.
* Scale: one game tile = 6.36 bake units. Hull **54.0 units = 8.5 tiles** (stem foot to transom; the beakhead and bowsprit add about 11 units at the bow and the
  rudder 2 at the stern), beam 16.6 units (2.6 tiles), poop rail 17.4 above the water, main masthead 43. Clearly bigger than the caravel (6.0 tiles, 9.8 beam).
  `fp_w` is the hull length in sprite px (9 px per unit here, 1.27x the game's draw scale): draw with `drawSpr(key, sx, sy, hullTiles * TW * 0.7071)` (TW = 64:
  8.5 tiles = 384 screen px), hull centre on the water line at `(fp_cx, fp_cy)`. `hull_tiles` and `fp_w` are in the `carrack` header entry.
* The hull is baked EMPTY (no crew or passengers). Deck room for the live passengers: waist y -19.2 .. 6.2 (25.4 units long, about 15.5 wide = 4.0 x 2.4 tiles) with two hatch
  coamings, the forecastle (y < -19.2, z 10.9, windlass and two bombards), the half-deck (y 6.2 .. 14.6, z 10.8, capstan) and the poop (y > 14.6, z 15.9, barrels, two
  bombards). Header: `capacity` 60 and `platforms` {deck 36, fore 6, half 10, poop 8} (`carrack_platforms.py`, checked with `art/pipeline/ship_platforms_check.py`).
* Shadow: soft contact shadow baked (upper-left), wake foam NOT baked, the sea is clipped at z = 0, bob / roll are baked into `sail` and `fire`.

## Numbers
Bake: 208 tiles (2 teams x (8 sail + 1 moored + 4 fire) frames x 8 headings) + 104 shared shadow passes, split into four Spark jobs (sail blue 4029 s, sail red 4972 s, moored+fire blue
2421 s, moored+fire red 2217 s; docker `medieval-blender`, 6 cpus each) after about 3 h in the heavy queue (load average 60-100); 9 px per unit, 2x supersample, 96 samples (no denoiser in
this Blender; the floor was lowered from 160 with `--min-samples` to fit the queue; the full 160-sample caravel looks the same); post-process 17 s and masks 20 s on the Mac. 104 blue frames,
31.8 MB (largest cell 768 x 611 px; the runtime red tint needs 68 MB of cloth boxes as RGBA), fit rms of the red tint 6.0/255 (untinted 42.5). An earlier 10 px / 160-sample run was stopped to fit the
queue (one lost hour, nothing reused). QA: contact sheets /tmp/ow_preview/carrack_sprites.png, lineup /tmp/ow_preview/ships_lineup_all.png, WebKit `qa_ships.py` PASS, in-game sea composite `qa_water.py`.

## For the owner's eye
* Stylised-clean look, not the photoreal bar of art/source/concepts/ships/owner_realistic_longboat.jpeg: the realism pass (weathered oak, tar, patched and stained canvas, rope detail, crew) is a later
  rebake on this model; bake a sail-cloth mask strip then so `ship_sails.js` can overlay each civ's arms (the Order of Christ cross is painted into the course sails now).
* The ports and lids: the lids hang open (red inside) in every clip so the guns read; in `sail` and `moored` only the muzzles show (0.55 units), in `fire` they are run out 3 units.
* Size order caravel (6.0 tiles) < carrack (8.5, 1.41x) < the later galleon; hull length is the water-line body, the bowsprit and beakhead add about 11 units.

## Runtime sails (2026-11-22)
The `sail` clip is now baked WITHOUT cloth (hull, masts, yards, rigging) and `ios/WebGame/ship_sail_render.js` (`PE_SAILS.draw(ctx, 'carrack', sx, sy, dir,
time, {team, civ})`) draws the sails, pennants and ensign at runtime from the `sail_js` header of the manifest, so the cloth looks the same from all eight
headings (for `fire` pass `clip: 'fire'`) and takes each civ's colours from `PE_SHIPS.sailFor`. Every sail frame also has a `front` tile (`carrack_front_sail_d<k>_<f>.png`: whatever stands
in front of a sail, baked with the sails as holdouts): draw order base, sails, front, flags. Bake: `bash art/pipeline/run_ship_nocloth.sh carrack` on the
Spark (all three clips, in three parallel jobs of about 2 h each on a crowded machine), then the same post / install / mask steps as above. ALL clips were rebaked: the square yards are braced 8 degrees now (SQ `br` in carrack_model.py, was 26) so the sails hang across the ship; `sail` and `fire` are cloth-less with front tiles (`carrack_front_<clip>_d<k>_<f>.png`, 96 of them), `moored` keeps its furled sails on the re-braced yards. The set is now baked at 10 px per unit like the other ships (`fp_w` 540, was 486 at 9 px per unit; `platforms` are in the new pixels; `hull_tiles` and the draw size are unchanged): 35 MB of base frames + 8 MB of front tiles (was 31 MB). The castle frieze and gun-port lids keep the team colour (masks); the front tiles are baked in blue only, so a strip of frieze that stands in front of a sail stays blue on a red ship. Rollback to the baked-cloth frames (git history,
commit d2d0548d): `git checkout d2d0548d -- 'ios/WebGame/sprites/carrack_*.png' ios/WebGame/sprites/manifest_carrack.js 'ios/WebGame/sprites/masks/carrack_*'`,
delete the `carrack_front_*.png` files and restore the `carrack` entry of `manifest_masks.js` from the same commit.
