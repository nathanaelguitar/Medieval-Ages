# Gendarme sprites (unit key `gendarme`), Imperial Phase 1 knight line

Baked 2026-11-22 for docs/IMPERIAL_AGE.md (Knight -> Cavalier -> Gendarme). Installed in `ios/WebGame/sprites/` (blue baked, red = runtime
tint from `masks/gendarme_*.png`, like every other unit). **`index.html` is not wired by this work**: add
`<script src="sprites/manifest_gendarme.js">` next to the other `manifest_*.js` tags (manifest_masks.js already holds `gendarme`).
`PE_IMP.knightSet(u)` (imperial.js) already picks the key `gendarme` by upgrade state once `POCKET_EMPIRES_SPRITES.gendarme` exists.

## Keys and anim names
- Set `gendarme`, 8 directions (d0..d7, same camera / scale / lighting as `knight`: 14.34 px per unit), team `blue` baked, `red` tinted.
- Frame key `gendarme_blue_<clip>_d<dir>_<frame>`, clip entry `gendarme_blue_<clip>_d<dir>` (`files`, `duration`, `fps`, `impact_frame` for attack),
  identical in shape to `knight`. Clips (12 frames each): `idle` (3.0 s loop), `walk` (0.5 s loop, the gallop), `attack` (1.2083 s, lance
  thrust, impact frame 6), `death` (one shot, thrown from the saddle, last frame held). Same clip names and timings as `knight`, so a
  drop-in swap for `DIR_UNIT.knight` (knights never dismount). Horse and rider are baked together; there is no separate pony set.

## Look
FULL STEEL: a complete polished fluted white harness with a closed armet and visor, mail skirt, gauntlets, a tall PLUME on the helm in
TEAM COLOUR; the horse in full steel barding (chamfron with spike, crinet, peytral, flanchards, croupiere, steel war saddle) over a
TRAPPER CLOTH in team colour. Plume and trapper are the only team-coloured parts (the mask). Lance with team pennon; no shield.
The mask covers a lot of the horse, so the tint reads on the trapper and the plume only; the steel stays bright for every team.

## Plume (owner, 2026-11-22) and civ helmets: the plan
- Current bake (v1) = FRENCH Gendarme: smooth rounded armet with visor, one tall blue plume bunch (mask-tinted). Follow-up commits redo the
  rider with the owner's plume choice (A: 2-3 tall curved ostrich feathers, main feathers team colour, one white behind; B: long flowing
  horsehair from a steel crest; concept renders at /tmp/ow_preview/gendarme_plume_options.png; default B if he does not pick). Only the rider
  is re-generated and re-baked; the barded horse and its team trapper cloth (also in the mask) stay as baked.
- Helmets by civ: French = the smooth armet; German / HRE = Gothic fluted armet or sallet with a pointed visor (later set `gendarme_gothic`,
  with the Gothic fluted harness); Spanish = Castilian / Iberian celada or armet (rounder bowl, rolled visor, c.1490-1500). The plume is the same
  mask-tinted piece on all of them.
- Can the ENGINE composite a per-direction head layer over a shared body? Yes, cheaply: a head layer baked with the same camera, cell size and
  anchor as the body (same `fp_cx / fp_cy`, same frame keys under another set name, e.g. `gendarme_head_fr`) can simply be drawn on top of the body
  frame at the same position (no per-frame offsets, since the cells are aligned); it needs a second `drawImage` and its own mask (plume). The body
  would be baked HEADLESS once (the head mesh hidden). Catches: the rider's lance and the horse's neck can pass in front of the head (the layer
  always sits on top: minor), and the rider needs a separate head mesh.
- Cost of each route (Spark time, wall-clock with load roughly 2x):
  - per-civ FULL-BODY variant (today's route: new Codex views, rider TRELLIS about 25 min, rig + combine 4 min, bake 12 min, masks): about 1 h Spark, about 15 MB per
    set in the app, no engine work. A horse is reused (no horse re-bake needed if only the rider changes? no: the bake renders both, so the whole bake is redone).
  - HEAD LAYER (per civ): Codex head views 10 min, TRELLIS head + plume as a separate mesh about 12 min, attach as a head-bone prop (needs a small
    `glb` prop kind in the rig wrapper, one-off 1-2 h of tooling), head-only bake about 10 min, masks: about 35 min Spark per civ and about 1-1.5 MB per set (mostly
    transparent cells), plus a ONE-OFF headless body re-bake (about 20 min) and about 2 h of engine work for the layer draw and the mask.
  Recommendation: ship the French Gendarme full-body now; add the head-layer route only if three or more civ helmets are wanted.

## Civ variants (owner references 2026-11-22: owner_reference_gendarme.jpeg, owner_reference_french_vs_german.jpeg in art/source/concepts/gendarme/)
The variants differ by more than the helmet, so each is a FULL-BODY set (the head-layer route above only suits the helmet swap and is not worth it):
- `gendarme` (FRENCH, the first deliverable; v2 = the owner's reference look): smooth armet with visor, long flowing horsehair plume (team colour), velvet
  surcoat in team colour with gold brocade, velvet caparison to the knees with gold tassels and a fleur-de-lis patch, steel chamfron + crinet + peytral. Mask = plume +
  surcoat + caparison. Spanish later: this cloth-caparison style with a Castilian celada / armet and the arms of Castile-Leon.
- `gendarme_gothic` (GERMAN / HRE, later): FLUTED Maximilian-Gothic harness, armet with a pointed ridged visor, black-and-yellow ostrich plume, and a horse in a FULL
  bare fluted steel bard (fluted chamfron, crinet, peytral, flanchards, crupper, NO cloth caparison): a different horse mesh. Team colour = the plume feathers (the mask)
  plus a small sash / surcoat; little cloth, so the plume carries it.
- Cost of the German bake (Spark, unloaded): Codex views (4 rider + 4 horse, edits of the French ones) about 15 min; horse TRELLIS shape + blue/red textures about 25 min; rider TRELLIS
  about 25 min; rigs + combine about 6 min; bake blue + red about 12 min; install, masks, quantize about 5 min: about 1.5 h, 2-3 h wall-clock on a busy Spark. App size about 5 MB.
  The Spanish set is the same recipe on the French horse style (about 1.2 h), no engine work for either.

## Spanish variant (owner reference 2026-11-22: art/source/concepts/gendarme/owner_reference_spanish.jpeg), set `gendarme_spa`, later
Supersedes the earlier guess (French cloth style). Blued / blackened steel harness with GOLD-etched borders and engraved panels (rider and horse), a rounder armet-like
helm with a visor and a flat comb, a RED SASH across the chest (team colour area) and a short curved ostrich plume in red and yellow/gold (the RED feather is the mask),
blued steel chamfron, crinet and peytral with gold borders, a plain dark saddle cloth with gold braid (no heavy velvet caparison), arming sword. Full-body set with its own horse mesh,
same recipe and cost as the German set (about 1.5 h Spark, about 5 MB). Summary of the three: FRENCH = velvet + horsehair plume (mask: plume, surcoat, caparison); GERMAN =
fluted bright steel + black/yellow ostrich plume (mask: plume feathers + small sash); SPANISH = blued steel with gold etching + red/yellow plume (mask: sash + red feather).

## French look, final (owner reference 2026-11-22: owner_reference_french_blue.jpeg), supersedes the red velvet / horsehair French look above
Bright steel plate, smooth armet with visor; ROYAL BLUE velvet surcoat (short sleeves) and horse caparison scattered with gold fleurs-de-lis (azure semy-de-lis), gold braid borders, tassels to the
knees, the crowned royal arms on the trapper hip, steel chamfron + crinet + peytral, a blue / white / red sash, a blue-and-white OSTRICH feather plume (3-4 tall curved feathers). Mask = the BLUE velvet and the BLUE feathers
(gold fleurs-de-lis, white feathers, braid and steel stay put; red team = red velvet and feathers). The spiral-striped lance of the reference is not done: the lance is the rig's procedural prop (team pennon).
The horsehair plume (gen/option_b views) remains an alternative; ostrich feathers chosen because the owner's latest reference has them. Generated by gen_v2.sh (Codex edits of the v1 views, reference as `-i` style image).

## Shared rig, variants (owner direction 2026-11-22) and what is built
- ONE rig / animation set for every variant: `art/pipeline/run_knightline_v1.sh` is the same script for the Cavalier and every Gendarme (same skeleton, clips, timings, lance, camera, light);
  a variant is only `KEY=gendarme VTAG=_hre SRC=art/source/gendarme/gen_hre bash art/pipeline/run_knightline_v1.sh` (own views -> own TRELLIS bodies -> same rig -> same bake), no new rigging or
  animation work. The armour is TRELLIS-generated geometry fused into one mesh per rider / horse, so parts are swapped at the IMAGE level (the Codex edit of the same views), not as separate meshes.
- Staged plan (cheap path first): (1) first-form Cavalier + Gendarme as baked (stopgap, plume baked); (2) Cavalier without the comb (rider rebake, horse reused); (3) ONE shared Gendarme body, French royal look,
  NO plume, bake with cloth mask + a METAL mask channel (`make_metal_masks.py`, same packed format); (4) `ios/WebGame/knight_variants.js` (new file, not wired): `PE_KNIGHTS.variantFor(civ, type)` -> cloth tint, metal grade, plume
  style, caparison pattern; per-civ JS plumes (French blue/white fan, HRE black/yellow, Spain short red/gold) with sway at the per-frame `head` anchor; (5) head layers per civ (head-only bakes, a few minutes each);
  (6) the German steel-bard (no hanging cloth) is the one silhouette that may need its own full bake (`gendarme_gothic`, about 1.5 h of Spark, the same script): decide after the owner sees the runtime lineup.

## STATUS (2026-11-22): the shared body is baked
The installed set `gendarme` is now the ONE shared body (VTAG=_v3, views in gen_v2/, Codex edits of the first views with the owner's french_blue reference as a style image): bright steel plate, smooth
closed armet with visor and NO plume, royal blue velvet surcoat (short sleeves) with gold fleurs-de-lis, a blue / white / red sash, arming sword, lance with team pennon; the horse in a blue velvet caparison semy-de-lis to the knees with gold braid, tassels and
the royal arms, steel chamfron, crinet, peytral. Masks: cloth (`masks/gendarme_<clip>_d<dir>.png`: velvet, sash cloth, pennon) and METAL (`masks/gendarme_metal_<clip>_d<dir>.png`, tagged `PE_TEAM_MASKS.gendarme.metal`, art/pipeline/make_metal_masks.py).
The manifest frames carry `head_x` / `head_y` (cell px, the middle of the helmet, art/pipeline/add_head_anchor.py + bake_sprites.py); `ios/WebGame/knight_variants.js` (NOT wired: no tag, no call yet) draws the per-civ plume there, grades the steel and recolours the cloth: `PE_KNIGHTS.variantFor(civ, 'gendarme')`.
Lineup of French / Spanish / HRE made from these sprites: /tmp/ow_preview/gendarme_variants.png (art/source/gendarme/qa_variants.py). Head layers (per-civ helmets), the Spanish blazon, the German steel-bard full bake: not done, see the plan above.
Caveats: the pennon stays blue in non-team variants (it is not recoloured by the cloth recolour); the baked fleurs-de-lis stay gold for every civ (Spain gets a red velvet with gold lilies).
