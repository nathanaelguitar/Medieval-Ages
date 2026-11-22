# Hanseatic cog (Castle Age transport and archer platform)

Procedural 3D model baked to 8-direction sprites at the game camera, built exactly like the Viking longboat (art/source/longboat/README.md:
same camera, light, direction convention, anchors and shadow), so the engine treats every ship alike. `cog_model.py` is the model (python
mesh builders, no image-to-3D), `bake_cog.py` the Blender bake, `post_cog.py` crops / shadows / writes the manifest (and the platform
offsets), `qa_composites.py` (lineup + sea composite), `qa_water.py` (the real game, Playwright WebKit, run on the Spark) are the QA.
Run: `bash sync_cog.sh` (rsync to `~/wt/ships_cog` on the Spark), then
`ssh -n spark '~/bin/spark-claim -n "medieval ship cog" -d "cog bake" -m 16 -g -- bash ~/wt/ships_cog/art/source/cog/run_cog_v1.sh'`
(`preview_cog.sh sail,3,0 ...` renders single low-sample tiles). Post: `python3 art/source/cog/post_cog.py --tiles art/out/cog/_tiles --out art/out/cog`,
`python3 art/pipeline/install_unit_sprites.py art/out/cog/sprites cog`, `python3 art/pipeline/make_team_masks.py cog --prune`.

## History (what the model follows)
Bremen cog (dated 1380; 23.3 m long, 7.6 m beam, 4.3 m deep, mast about 21-24 m, sail about 180-200 square m), the seals of Stralsund (1329, the
best match: straight raked posts, stern rudder, through-beams, topcastle), Winchelsea (c.1300: crenellated fore- and sterncastles on stanchions,
topcastle, windlass) and Lubeck (1223 to 1280: the early, castle-less cog). Notes were asked from Gemini through the agy CLI
(`/tmp/agy_hist/cog_hull.log`) and checked against the Bremen cog article and the DSM pages. Taken into the model:
* flat bottom (a keel plank, no keel) that turns up to the posts; round hull whose sides flare out to a wide high gunwale (beam about 1:3 of the length)
* clinker side planking, 11 overlapping strakes a side (the Bremen cog has 8 clinker strakes above 4 flush bottom strakes), tarred dark, wet and
  greenish at the water line; two heavy wales; **four through-beam ends a side** poking out of the planking (the cog's signature)
* straight posts: stem about 55 deg, sternpost about 68 deg from the horizontal; the **stern rudder** hung on the sternpost with iron straps and a tiller running forward
  over the sterncastle (the first stern rudder; the Lubeck/Winchelsea ships still steer with a side oar)
* a high crenellated **forecastle** and **sterncastle** on corbels and stanchions, overhanging the hull, with a dark door in the front wall, ladders,
  barrels, windlass (athwartships, in front of the sterncastle) and capstan (on the sterncastle floor), a short bowsprit, an anchor (iron shank, oak stock,
  curved arms with spade flukes) hung from a cathead on the starboard bow
* tall single mast, a stave-built crenellated **top castle** (crow's nest) under the masthead, a yard, one big square sail (plain canvas with three
  broad team-colour bands, darker reef bands, billowing toward the bow), forestay, backstays, shrouds with ratlines, lifts, braces, tacks and sheets
* painted shields (heater shields in alternating colours and charges) hung along the waist and under the castle crenellations, team-colour banners
  with a chalk cross on the castle sides, pennants on the masthead and castle corners, chalk-painted bands under the parapets (Hanseatic red/white
  painted castles are in the sources; kept neutral so the team colour stays the team's)

## What the game needs (SPRITE_KEY 'cog')
* Manifest: `ios/WebGame/sprites/manifest_cog.js` (merges into `window.POCKET_EMPIRES_SPRITES`; add the `<script>` to index.html next to the other
  manifests: this pass did NOT edit index.html). `manifest_masks.js` carries the `cog` team masks.
* Keys: `cog_<team>_<clip>_d<dir>` animation group (`files`, `frames`, `fps`, `duration`), `cog_<team>_<clip>_d<dir>_<frame>` the frame
  (`file, w, h, fp_w, fp_cx, fp_cy`). `team` is `blue` baked; red is tinted from the masks (the red PNGs are pruned). Team colour = the sail bands,
  the castle banners, the furled sail bundle bands and all pennants.
* Clips: `sail` (8 frames, 2.4 s loop: sail set and billowing, gentle bob, roll and pitch, pennants and banners flutter), `moored` (1 frame: sail furled
  on a yard lowered to the castle tops, flags limp, no bob; the engine draws the quay or shore).
* Directions: **d0 = bow toward the lower-right, k turns clockwise on screen** (d1 right, d2 up-right, d3 up/away, d4 up-left, d5 left, d6 down-left,
  d7 toward the camera). Same mapping as the units and the longboat.
* Scale: one tile = 6.36 bake units. `hull_units` = 42 (nominal, **6.6 tiles**; the water-line body is 37.6 = 5.9 tiles, the raked posts and castle
  overhang bring the whole ship to about 48 = 7.6 tiles; beam 14 units = 2.2 tiles). `fp_w` = hull length in sprite px (a disc, the same from every
  direction): draw with `drawSpr(key, sx, sy, hullTiles * TW * 0.7071)` (TW = 64), hull centre on the water line at `(fp_cx, fp_cy)`. Sprites are baked at
  10 px per unit.
* Hull baked EMPTY: no crew, no passengers (docs/SHIPS.md 'Troops aboard'). The sea is clipped at z = 0 (clean water line), the soft contact shadow is
  baked, the wake foam is NOT (the engine draws it under the hull).
* Bob/roll are baked into `sail`; the engine only moves the anchor.

## Deck and castle platforms (for placing the live unit sprites)
Model coordinates (units, +X = the ship's left, bow = -Y, z up, the main deck at z = 3.6, forecastle floor 9.4, sterncastle floor 10.4, top castle
floor 31.2) are in `LM.platforms()`; the baked per-heading offsets are in the `cog` manifest header as `platforms.{deck,fore,stern,top}.d<k>`:
a list of `[dx, dy]` in sprite pixels from the anchor `(fp_cx, fp_cy)` (the ground point under the slot; subtract the unit's own foot offset), to be
multiplied by `targetW / fp_w` like the sprite. The unit's depth order follows the slot's world y (bow-first slots are behind for headings facing away).
* `deck`: 20 slots in a 4 x 5 grid on the open waist (x = -3.9, -1.3, 1.3, 3.9; y = -8.6, -5.9, 0.7, 3.4, 6.1) clear of the mast (y = -2.6); the open
  waist is 20 x 13 units = 260 square units, above the 1.15 x 20 = 23 needed.
* `fore`: 6 slots on the forecastle (y = -14.3 and -17.6), `stern`: 6 on the sterncastle (y = 11.6 and 15.2): ranged only, +15% high ground.
* `top`: 2 optional lookout / archer slots in the top castle (z = 31.2).
* The nearest bulwark is 3.4 units above the deck (a 5-unit man stands waist deep behind it), the castle parapets 1.5 units: shooters on the castles
  show from the knees up; draw the live sprites between the far and the near gunwale as for the longboat.

## Numbers
Bake: 144 tiles (2 teams x (8 + 1) frames x 8 headings) + 72 shared shadow passes in 4814 s on the Spark CPU (docker `medieval-blender`, 14 cpus, 128 requested /
160 actual samples because this Blender has no denoiser, 2x supersample, 10 px per unit), started after about 1.5 h in the heavy queue behind other ship
bakes; post-process 90 s and masks 80 s on the Mac (Pillow + numpy in a venv). Cells differ in size between headings (largest about 610 x 440 px); 15 MB for the 72
blue frames, 31 MB with the red set before it was pruned (red is tinted from `masks/cog_*`, fit rms 6.0/255 against the baked red).
The model is the only source: no reference images were generated. Reproduce: `sync_cog.sh`, `run_cog_v1.sh` (in `spark-claim`), `post_cog.py`,
`install_unit_sprites.py art/out/cog/sprites cog`, `make_team_masks.py cog --prune`, `ship_contact.py ios/WebGame/sprites cog out.png`, `qa_composites.py`, `qa_water.py`.

## For the owner's eye
* The hull is drawn lighter and more golden than the real tarred hulls (the game's sun); the castles are chalk-banded oak. Easy to darken in `make_materials()`.
* The cog is 7.6 tiles over everything, longer than the 6-7 asked for; the water-line body is 5.9. `hull_tiles` (6.6) is what the engine scales by.
* Shield charges are generic heraldry (crosses, per pale), no real coats of arms.

## Runtime sails (2026-11-22)
The `sail` clip is now baked WITHOUT cloth (hull, masts, yards, rigging) and `ios/WebGame/ship_sail_render.js` (`PE_SAILS.draw(ctx, 'cog', sx, sy, dir,
time, {team, civ})`) draws the sails, pennants and ensign at runtime from the `sail_js` header of the manifest, so the cloth looks the same from all eight
headings and takes each civ's colours from `PE_SHIPS.sailFor`. Every sail frame also has a `front` tile (`cog_front_sail_d<k>_<f>.png`: whatever stands
in front of a sail, baked with the sails as holdouts): draw order base, sails, front, flags. Bake: `bash art/pipeline/run_ship_nocloth.sh cog` on the
Spark (64 base tiles x 2 teams + 64 front tiles in 10616 s on a crowded machine; the moored tiles and the shadow tiles of the first bake are reused), then the same post (art/source/cog/post_cog.py) / install / mask steps as above. The banners hung on the castle sides stay baked (team-masked as before); the seven streamers are drawn at runtime. The moored clip is unchanged. Rollback to the baked-cloth frames (git history,
commit 4c225418): `git checkout 4c225418 -- 'ios/WebGame/sprites/cog_*.png' ios/WebGame/sprites/manifest_cog.js 'ios/WebGame/sprites/masks/cog_*'`,
delete the `cog_front_*.png` files and restore the `cog` entry of `manifest_masks.js` from the same commit.
