# Trebuchet (Imperial Age siege engine, unit set `trebuchet`)

Owner, 2026-11-21: the canvas-vector trebuchet "looked out of place; follow the same process as with the other units", and he supplied a reference
(`art/source/concepts/trebuchet/owner_reference_treb.jpeg`: a tall squared-oak A-frame with a central post, iron straps, a long tapered arm,
a plank box counterweight heaped with rough stones, a canvas sling hanging from the long end, a windlass drum on the base). THAT is the design.

## Process (the units' process: references -> TRELLIS.2 body -> Blender rig -> bake -> masks -> install)
1. **Concept** (Codex imagegen on the Spark, `run_codex.sh`, prompts in `prompts/`): `clean_sheet.png` = the owner's machine without the field, the
   rope fence, the boulders and the people, from the game's camera (3/4, 30 deg down), with a blue pennant and a blue cloth panel on the box
   (`art/source/concepts/trebuchet/clean_sheet.png`). An earlier own-design sheet (`concept_sheet.png`, 6 views) was set aside for the owner's.
2. **Frame views**: Codex magenta-background views of the FIXED FRAME only (`frame_right|front|back|left`: the A-frame, central post, base sleepers,
   windlass trestle; no arm, box, sling or ropes), keyed by `prep_magenta.py`.
3. **TRELLIS.2 frame body**: shape from `frame_right` + one texture pass (`run_trebuchet_v1.sh`, stages `shape`, `texture`), `art/models/trebuchet_v1/frame.glb`.
4. **Rig** (`art/pipeline/rig_trebuchet.py`, stage `rig`): the frame is the rigid TRELLIS mesh (cut into `body` + wheels when it has them). The moving
   parts are procedural, the one hybrid the owner allows ("procedural parts only for the moving arm/sling"): the tapered throwing arm with iron bands
   and rope lashings (`arm` bone, turns about the axle), the hinged plank box with stones, iron cheeks and a team-colour board (`cw`: hangs plumb
   below the short end and swings a little), the rope sling in 4 segments + leather pouch + stone ball (a rod pendulum on the arm tip with a ground
   clamp, simulated in numpy: it hangs, drags, whips over the top and lets go), a winch cable (wind clip only), a team pennon. Crew: the Siege Workshop
   crewman (the ram's, mangonel's and springald's body and clips), three of them: two crank the windlass, one loads/hauls.
5. **Bake** (`bake_sprites.py`: units' camera, light, 14.34 px/unit, contact shadow; CPU Cycles, `OE_BAKE_CPU=1`), blue + red, 8 facings.
6. `post` (bake_sprites does it), `quantize_sprites.py`, `make_team_masks.py trebuchet --prune`, `install_unit_sprites.py art/out/trebuchet_v1/sprites@2x trebuchet`.

## Clips and the engine (`ios/WebGame/treb.js`)
| clip | frames | what | engine |
|---|---|---|---|
| `idle` | 6 | cocked, ready, the sling hanging, crew standing by | loop |
| `fire` | 16 | arm up and over, the box drops, the sling whips; `impact_frame` = 5 = the release | phased off `u.fire`: frame = floor((time - u.fire) * fps); 2.08 s clip, release at 0.65 s = `u.tp` (`def.release or 0.65`) |
| `wind` | 12 | the crew turn the windlass, the winch cable draws the arm back down; starts at the spent pose, ends at the idle pose | played ONCE over the last 3 s of the 8 s reload (progress, not a loop) |
| `move` | 8 | on its wheels, crew hauling | by distance walked |
| `death` | 12 | the frame breaks, arm and box fall, planks fly | the corpse code (`addCorpse`) |

Keys: `trebuchet_<team>_<clip>_d<dir>[_<frame>]`, `d0` = bow toward the lower right, k turns clockwise on screen (the units' `dirIndex`). `blue` is baked;
`red` is tinted at run time from `sprites/masks/` (the pennon, the box board, the crew tunics). The canvas figure `drawTreb` is the fallback while the
manifest/frames load.

## Run
```
bash art/source/trebuchet/sync_spark.sh                      # own Spark dir ~/wt/trebuchet
ssh spark 'cd ~/wt/trebuchet/art/source/trebuchet && python3 ../../pipeline/prep_magenta.py --in gen --out ../../out/trebuchet_v1/prep frame_right frame_front frame_back frame_left'
ssh spark '~/bin/spark-claim -n "medieval trebuchet" -d "frame shape+texture" -m 16 -g -- env STAGES=shape,texture bash ~/wt/trebuchet/art/source/trebuchet/run_trebuchet_v1.sh'
... STAGES=rig  (filmstrips art/out/trebuchet_v1/previews/treb_<clip>.png), then STAGES=bake
```
