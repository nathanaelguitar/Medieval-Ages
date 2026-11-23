# Onager (Imperial Age siege engine, unit set `onager`)
The Mangonel upgrade researched at the Siege Workshop (`PE_IMP` `onager`: six stones a volley, 45% damage each, spread 1.6 tiles). Baked set `onager`, drawn instead of `mangonel` for a team that researched it.
Concept (Codex): `art/source/imperial_siege/gen/concept_onager.png` (a larger, heavier torsion catapult: iron-rimmed wheels, thick sinew skein in an iron-bound frame, ONE arm with a riveted bucket, 4 crew).
Process, scripts and prompts are shared: `art/source/imperial_siege/` (`run_codex.sh`, `prompts/view_onager_*`, `sync_spark.sh`, `run_imperial_siege.sh` with `E=onager`).
- views: `gen/view_onager_{right,front,back,left}.png` (magenta, keyed by `prep_magenta.py`), TRELLIS.2 shape from `right`, one texture pass over the four views.
- rig: `rig_siege.py --engine onager` = the mangonel logic (wheels, `arm`) with the arm pivot measured on the side view (35% from the front, 0.74 of the height) and `--front flip` (the front guess picked the wrong end); length 10.8 = 1.2x the mangonel; 4 crewmen (2 crank, 2 load).
- clips: idle 6, walk 6 (wheels roll), attack 6 (impact 0 = the release; stones spawn 0.4 s later, within a frame), death 6.
- bake: `E=onager STAGES=bake` (CPU Cycles, ~50 min with the Spark shared), `quantize_sprites.py`, `make_team_masks.py onager --prune`, `install_unit_sprites.py art/out/imp_siege/onager/sprites@2x onager`.
Rerun: `bash art/source/imperial_siege/sync_spark.sh`, then on the Spark `~/bin/spark-claim -n "medieval imperial siege" -d onager -m 16 -g -- env E=onager STAGES=shape,texture,rig,bake RIGARGS="--front flip" bash ~/wt/imp_siege/art/source/imperial_siege/run_imperial_siege.sh`.
