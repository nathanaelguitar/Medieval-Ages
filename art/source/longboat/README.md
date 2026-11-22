# Viking longboat (first ship), version 2

Procedural 3D model baked to 8-direction sprites at the game camera (the Condottiero / Arquebusier camera and lighting). The model is
code (no image-to-3D): `longboat2_model.py` builds it from python mesh builders, `bake_longboat2.py` is the Blender bake,
`art/pipeline/post_ship.py` crops, composites the contact shadow and writes the manifest, `art/pipeline/ship_contact.py` makes the
contact sheet, `art/pipeline/ship_compare.py` the old-against-new sheet, `qa_sprites.py` (+ `qa_sprites.html`) is the WebKit load and
tint check, `qa_water.py` draws the set in the real game on the roam sea. Run: `run_longboat_v2.sh` (on the Spark, in the
`medieval-blender` container, inside `spark-claim`). Version 1 (the first, plainer model) is kept in `v1/` with its own README.

Rollback to the version 1 sprites (they are in git history, commit ee91ec3c):

    git checkout ee91ec3c -- 'ios/WebGame/sprites/longboat_*.png' ios/WebGame/sprites/manifest_longboat.js 'ios/WebGame/sprites/masks/longboat_*'
    python3 art/pipeline/make_team_masks.py longboat      # rewrites the longboat entry of manifest_masks.js from the restored set

(if the red frames are no longer there for make_team_masks, copy the `longboat` entry of `manifest_masks.js` from ee91ec3c by hand instead).

## What changed against version 1
* **Prow and stern.** A carved dragon head on a swan neck instead of the ball-and-cone head: long snout with a nasal ridge and carved
  bands, open jaws with a red-painted mouth and tongue, bone teeth with fangs, brow ridges over gilded eyes, swept-back ears, a crest
  of flame lobes down the neck, cheek spirals, lips picked out in ochre, chisel-facet scales in the shader, and a two-strand
  interlace (real relief, ochre on red) on both sides of the neck between raised collars. The stern post ends in a tapering spiral
  (Oseberg style) with the same interlace. The head is 1.3x life size so it still reads at 7 px per unit.
* **Hull.** The ends rake: the strakes sweep up into the stem and stern posts (sheer +3.8 units at the bow, +3.3 aft) instead of
  ending in a blunt point. 9 clinker strakes a side with stepped laps, a thicker wale at the water line (meginhufr), a light oak
  gunwale rail with a red-and-ochre cable moulding under it, a keel and a wedge-section cutwater. Wood shader from UVs: grain along
  each plank, knots, scarf joints, a rivet row with rust bloom through every lap, lap shadow, silvered patches, tar that darkens
  toward the water with a ragged edge and a salt line. Inside: frames with knees between the ports, a stringer, loose deck boards in
  bays, a mast fish. Oar ports with a worn ring and the blade slit.
* **Sail and rig.** The cloth is NOT baked any more: the `sail` clip carries the mast, a bare yard (braced 8 degrees) and the standing
  rigging, and `ios/WebGame/longboat_sail.js` draws the sail and the masthead streamer at runtime (owner's call: the first v2 bake had
  the sail braced 22 to 36 degrees, which read from every side but looked sideways). The runtime sail is a square sail hung across the
  ship as it was in life: full-face from ahead and astern, nearly edge-on from the broadside headings, where the belly still shows a
  crescent of cloth. It is a small mesh hung from anchors in the manifest header (`longboat.sail_js`: per heading `mast_top`,
  `yard_len`, `sail_drop`, `face`, `lit`, and per hull frame the yard centre, half yard, drop, down-wind unit, masthead and mast in
  sprite px from the anchor, so it follows the bob and roll), with 9 stripes, a belly, a curved foot, a travelling ripple, shading by
  sun side and view side, seams, two reef bands, a bolt rope, sheet and tack; the mast is drawn back over the cloth when it is seen
  from aft. Colours come from `PE_SHIPS.sailFor(civ, 'longboat')` (ship_sails.js: field and stripe; `team` = the caller's colour), so
  the same call is the per-civ sail mechanism. The baked cloth (seams, lattice, brails, beitass) is still in longboat2_model.py for a
  bake without `--no-cloth`. Baked rigging: three shrouds a side with toggles, forestay, halyard led aft as the backstay, braces,
  parrel, robands, rope woolding, a gilded masthead vane. Under sail she heels 1.5 degrees.
* **Crew.** `row`: 24 oarsmen on their sea chests who actually pull (lean forward at the catch, back at the finish, both hands on
  the loom), a helmsman on the tiller of the side rudder. `sail`: the helmsman, a cloaked lookout with a spear in the bow and ten of
  the crew resting on their chests. `beached`: nobody aboard (they have landed). Wool tunics in madder, ochre, green, brown and
  undyed wool, leg wraps, hair and beards, wool caps and rounded iron helmets with a nasal (no horns).
* **Shields.** 12 a side on the rail, overlapping like scales: red, yellow, black, natural lime wood, quartered and halved, board
  seams, worn paint, rawhide rim with stitches, iron boss. (Gokstad carried 32 a side, yellow and black alternating.)
* **Furnishings.** 24 trapezoid iron-bound sea chests (the rowing benches), a water cask, coiled lines, a sheaf of spears, a tent roll,
  the oars stowed under the rail when not rowing, the side rudder with its boss, withy and strap on the starboard quarter.
* Unchanged for the engine: set key `longboat`, hull 44 units (6.9 tiles), 12 ports and 24 oars, clips `sail` (8 frames, 2.4 s),
  `row` (8 frames, 2.0 s), `beached` (1 frame), 8 headings, the same manifest schema and anchors (`fp_cx`, `fp_cy`, `fp_w` = 440),
  team colour in the furled sail and streamer of `row` and `beached` (masks) and in the runtime sail of `sail`, the soft contact
  shadow baked (without the sail's shadow now), the wake foam left to the engine, 10 px per unit.

## History notes (asked of Gemini through the agy CLI, cross-checked on the web; log /tmp/agy_hist/longboat2.log)
Double-ended clinker oak hull, radially split strakes riveted through the laps every 15 to 20 cm, a thicker wale at the water line,
T keel into scarfed stem and stern posts; round oar ports with a slit, about 90 cm apart; one pine mast stepped in a keelson and a
mast fish, an 11 to 13 m yard held by a parrel, one square wool sail in bold vertical stripes with a diagonal lattice and reef points;
hemp, bast or walrus-hide rope: 2 to 4 shrouds a side set up with toggles, forestay, halyard as backstay, braces, sheets, tacks,
bowlines, a tacking spar, brails; the side rudder strictly on the starboard quarter with a short tiller; rowers on their own sea
chests; removable carved dragon heads with gaping jaws and crests, the Oseberg spiral stern; round lime-wood shields about 94 cm with
a rawhide rim and iron boss, tied to a shield batten (Gokstad: 32 a side, yellow and black); tarred oak from honey-amber to
chocolate; no horned helmets, no stern-post rudder, no castles. Game licence taken knowingly: the shields stay on the rail while
rowing (in life they covered the ports and were shipped only in harbour or for show), the head is larger than life, and the crew is
24 oarsmen for a hull this size (about a Skuldelev 5: 13 pairs).

## What the game needs (for viking.js, SPRITE_KEY 'longboat')
* Manifest: `ios/WebGame/sprites/manifest_longboat.js` (merges into `window.POCKET_EMPIRES_SPRITES`; add the `<script>` to index.html
  next to the other manifests; `manifest_masks.js` carries the `longboat` team masks).
* Keys: `longboat_<team>_<clip>_d<dir>` is the animation group (`files`, `frames`, `fps`, `duration`), `longboat_<team>_<clip>_d<dir>_<frame>`
  the frame (`file, w, h, fp_w, fp_cx, fp_cy`). `team` is `blue` baked; `red` is tinted from the masks like the other sets (the red PNGs
  are pruned).
* Engine: `longboat_sail.js` (`PE_LONGBOAT.draw / drawAt / dirFor / drawSail`) draws the `sail` clip plus the runtime sail; the hooks are
  one tagged line in index.html and one in viking.js `drawBoat` (LONGBOAT-SAIL): the vector boat stays the fallback until the set has
  loaded, and a docked boat is drawn with the sail lowered. The module loads the manifest and the frames itself, on first use.
* Clips: `sail` (8 frames, 2.4 s loop: NO cloth, bare yard, oars stowed, bob, roll, pitch; sail and streamer drawn at runtime), `row` (8 frames,
  2.0 s loop: sail furled on the lowered yard, 24 oars and oarsmen: drive with the blade in the water, recovery with the blade up),
  `beached` (1 frame: sail furled, oars stowed, nobody aboard, bow up on the sand, leaning on props).
* Directions: the unit convention, **d0 = bow toward the lower-right of the screen, k turns clockwise on screen**: d1 right, d2 up-right,
  d3 up (away), d4 up-left, d5 left, d6 down-left, d7 toward the camera. The bow is the direction of travel. The wind is well aft, a little on the port
  quarter, in every heading (the sail and streamer are part of the ship, they turn with her).
* Scale: one game tile = 6.36 bake units (a man is 5 units tall). The hull is 44 units long = **6.9 tiles** (the posts and the head add
  about 7 units: 8 tiles overall; 1.4 tiles of beam). `fp_w` is the hull length in sprite pixels (440): draw with
  `drawSpr(key, sx, sy, hullTiles * TW * 0.7071)`, hull centre on the water line at `(fp_cx, fp_cy)`.
* The ship carries her own crew (docs/SHIPS.md: crew and rowers are drawn into the hull); passengers, when the engine draws them, go
  on the centre line between the chests (about 2.5 units wide amidships). Drop `build_sail_crew` / `build_rowers` figures in
  longboat2_model.py if a clean deck is wanted.
* Shadow: the soft contact shadow is baked. The wake foam is NOT baked: draw it in the engine. The sea is clipped at z = 0 in `sail`
  and `row`: the hull ends in a clean water line, the oar blades vanish into it.

## Numbers
Bake: 272 tiles (2 teams x (8 + 8 + 1) frames x 8 headings; the shadow pass is shared) in 7791 s (2 h 10 min) on the Spark CPU (docker
`medieval-blender`, Blender 4.0.2, 12 cpus, 160 samples, no denoiser, 2x supersample, 10 px per unit); v1 took 2616 s: the ship has about
88 000 vertices under sail (v1: about 9 000) and textured shaders. The job also waited about an hour for a free heavy slot. Post-process
1 min. Tiles are cropped per (clip, heading) to the union of all frames (largest about 660 x 450 px); 23 MB for the 136 blue frames
(v1: 21 MB). Red is tinted at runtime from `masks/longboat_*` (24 strips, 0.15 MB; fit rms 6.1/255; the red PNGs are pruned). That
Blender build has no OpenVDB, so the carvings are overlapping primitives with the relief modelled directly, not a voxel remesh.
The sail-less `sail` clip was rebaked alone (the row and beached tiles were reused): 64 tiles + shadows in 899 s
(`EXTRA=--no-cloth`; the red tiles of that clip are copies of the blue ones: it has no team colour).
Reproduce: `EXTRA=--no-cloth bash run_longboat_v2.sh` on the Spark, then `python3 art/pipeline/post_ship.py --tiles art/out/longboat/_tiles --out art/out/longboat`,
`install_unit_sprites.py art/out/longboat/sprites longboat`, `make_team_masks.py longboat --prune`, `ship_contact.py`,
`ship_compare.py`, `qa_sprites.py`, `qa_js_sail.py` (before / after sheet of the runtime sail), `qa_water.py [--js-sail]` (Spark). Quick looks while modelling: `--only "sail,0,0;row,2,4" --ss 1 --samples 40`
renders single tiles (a local Blender 5.x works too).

## References (Codex image generation, on the Spark)
`gen/cand_a.png` (isometric three-quarter, tall swan-neck dragon, wide low sail), `gen/side_a.png` (strict side profile). The prompts are
in `prompts/`. The images are references only: nothing in the game is cut out of them.
