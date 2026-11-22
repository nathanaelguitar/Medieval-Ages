# Halberdier sprites (unit key `halberdier`)

The Pikeman's Imperial upgrade (docs/IMPERIAL_AGE.md). ONE shared body and animation set for every civ; no regional full bakes.
Installed in `ios/WebGame/sprites/` (blue baked, red = runtime tint from `masks/halberdier_*.png`). `manifest_halberdier.js` is loaded
from index.html next to the berserker's tag. The engine agent adds an upgrade-aware set choice like `PE_IMP.knightSet` (pike + Halberdier
upgrade -> `halberdier`); the spawn-switch agent may add `halberdier` to devspawn's list.

## Keys and anim names
- Set `halberdier`, 8 directions (d0..d7, same camera / scale / lighting as `pike`: 14.34 px per unit), team `blue` baked, `red` tinted.
- Frame key `halberdier_blue_<clip>_d<dir>_<frame>`, clip entry `halberdier_blue_<clip>_d<dir>` (`files`, `duration`, `fps`, `impact_frame`).
- Clips, 12 frames each: `idle` (3.6 s loop, halberd upright at the right side, butt grounded), `walk` (1.17 s loop, carried upright),
  `attack` (1.3 s, two-handed OVERHEAD CHOP, impact frame 6: the main attack), `attack2` (1.3 s, diagonal THRUST with the spike forward,
  impact frame 6; an alternate attack variant if the engine supports variants, otherwise ignore it), `death` (one shot, the halberd is let
  go and falls beside him). Timings and the impact convention match the pikeman. 480 frames, 3.0 MB after quantizing.

## Look (Gemini via agy, owner references 2026-11-22)
c.1520 Swiss / Landsknecht halberdier: open burgonet with a comb and a tall team-colour plume, polished breastplate with tassets over a mail
skirt, steel pauldrons and arm harness, team-coloured and cream striped puffed slashed sleeves, charcoal hose, cuffed brown boots, sword on the hip.
Halberd (procedural prop, `rig_halberdier.py`): ash shaft, long langets, crescent axe blade, long top spike, downturned rear fluke, iron shoe.
Mask (team colour) = plume + sleeve stripes (small: the team read is weakest on this unit). Concept views: `gen/`, candidates `cand/`.

## Regional variants: reuse and runtime (owner 2026-11-22), nothing new baked
- Landsknecht (HRE) is the baked look. Its mask is the plume and the sleeves: the runtime two-tone (red/yellow) can be a pattern overlay on those mask pixels.
- England (billman, kettle hat), Spain/Portugal/Italy (cabasset), France (kettle / sallet): the burgonet is part of this body, so a helmet swap
  is a runtime head layer drawn over the head, using the `knight_variants.js` / gendarme approach (a layer baked with the same camera, cell and
  anchor; see art/source/gendarme/README.md). It needs the head hidden or covered: the cheapest route is a one-off HEADLESS re-bake of this body
  plus one small head-only bake per helmet (kettle from the pikeman / man-at-arms, cabasset from the arquebusier, sallet from the knight / crossbow sets),
  about 35 min Spark each. Not done; do it only if the engine agent wants a shared PE_HEADS.
- Period: Imperial Age ~1450-1520: the cabasset / sallet, not the late-1570s morion, for Spain.
- Cloth tint per civ: the team mask, nothing to bake.

## Pipeline (Spark, ~/wt/halberdier; bake ~35 min on a loaded Spark)
1. Codex image generation (Codex's own file copy is broken in the Spark sandbox: `run_codex.sh` copies from `~/.codex/generated_images`), refs = man-at-arms A-pose; `red_views.py`.
2. `M=~/wt/halberdier bash art/pipeline/trellis_units_v1.sh halberdier` (TRELLIS.2, ~25 min with the texture passes).
3. `run_halberdier_v1.sh` (rig via `rig_halberdier.py`, clips derived from the man-at-arms v4 clips and the pikeman brace/thrust curves, bake).
4. `install_halberdier.sh` (install, masks, quantize in a scratch tree), QA `qa_sprites.py` (WebKit), then copy to the repo.
