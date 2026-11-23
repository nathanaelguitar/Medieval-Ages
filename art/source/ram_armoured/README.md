# Armoured Ram (Imperial Age siege engine, unit set `ram_armoured`)
The Ram upgrade (`PE_IMP` `armoured_ram`, 1000 food: -60% arrow/bolt damage, -10% speed). Baked set `ram_armoured`, drawn instead of `ram`.
Concept (Codex): `art/source/imperial_siege/gen/concept_ram_armoured.png` (a roofed 'cat': sloped roof of riveted iron plates, open lower sides, iron-shod log with a cast ram's head, banner on the ridge).
Process shared with the other two: `art/source/imperial_siege/` (`E=ram_armoured`).
- views: SHELL ONLY (no log, chains or head: they are procedural); the front/back views came out as side profiles, so TRELLIS textures from `right` + `left` only.
- rig: `rig_siege.py --engine ram_armoured` = the ram logic with `find_parts(..., key='ram_armoured')`: roof (`top`, slides off in the death) + procedural log (`build_ram_log`: trunk, iron bands, chains, iron cap, two curled horns) on the `log` bone; 4 crewmen stand under the roof (legs and lower bodies show); team banner on the ridge. Length 10.5 = 1.1x the ram.
- clips: idle 6, walk 6, attack 6 (log drives forward; impact 0 = the blow), death 6 (roof slides off, planks fly).
- install: `quantize_sprites.py`, `make_team_masks.py ram_armoured --prune`, `install_unit_sprites.py art/out/imp_siege/ram_armoured/sprites@2x ram_armoured`.
