# Wallace: what came after the legend (history Short, ES lead + EN adaptation)

The follow-up to the Spanish Wallace reel that took off (2026-10-20 brief: no recycled footage; real history,
cinematic shots, the battles shown in the game at the moment the narration tells them; Spanish leads, Colombian
register with usted; English is the adaptation). 9:16, 45-70 s, burned-in captions, the grave narrator in both cuts.
Outputs: `art/out/promo/wallace2/es/` (post first) and `.../en/` (days later). No guns (1297-1314).

## Voice-over (make_vo_w2_es.py, make_vo_w2.py)

| id | Spanish (lead) | English |
|----|----------------|---------|
| l0 | Todos conocen la leyenda. ¿Y lo que vino después? | Everyone knows the legend. But what came after? |
| l1 | En 1297, William Wallace, de la pequeña nobleza escocesa, se levantó contra Inglaterra. | In 1297, William Wallace, of Scotland's lesser nobility, rose against England. |
| l2 | El puente de Stirling. Tan angosto, que solo cabían dos jinetes a la vez. | Stirling Bridge. So narrow, only two horsemen could cross side by side. |
| l3 | Wallace y Andrew Moray esperaron... hasta que cruzó la vanguardia inglesa. | Wallace and Andrew Moray waited... until the English vanguard was across. |
| l4 | Y ahí sí, se les fueron encima. Los que cruzaron quedaron atrapados contra el río. | Then they struck. The men who had crossed were trapped against the river. |
| l5 | Falkirk, 1298. Eduardo Primero, en persona. | Falkirk, 1298. Edward the First, in person. |
| l6 | Los schiltrons, muros de lanzas, aguantaron la carga de los caballeros ingleses. | The schiltrons, walls of spears, held against the English knights. |
| l7 | Pero las flechas los fueron abriendo... hasta que los muros se rompieron. | But the arrows tore them open... until the walls broke. |
| l8 | Siete años después, un caballero escocés lo entregó a los ingleses. | Seven years later, a Scottish knight handed him to the English. |
| l9 | Lo juzgaron en Londres por traición... y lo ejecutaron ese mismo día. | He was tried in London for treason... and executed that same day. |
| l10 | Lo que él empezó, Roberto Bruce lo terminó: Bannockburn, 1314. | What he started, Robert the Bruce finished: Bannockburn, 1314. |
| l11 | La campaña de Escocia ya se puede jugar. | The Scottish campaign is playable now. |

The first pass ran 72 s of Spanish narration (over the 70 s cap); the lines above are the trimmed second pass, with
TEMPO 1.08 in make_vo_w2_es.py. End-card tagline: "¿Será que usted sí cambia la historia?" / "Could you change history?".
Results (2026-10-21): ES 67.70 s, EN 66.90 s, both -14 LUFS, upload copies 9.14 / 9.16 MB.

## Shots (every one new; same pictures for both cuts)

| # | shot | source | VO |
|---|------|--------|----|
| 1 | w2_hook: Wallace alone on the crag at dusk above the bridge (hook text) | FastH3 | l0 |
| 2 | w2_rise: Wallace on a rock, spearmen raise their spears | FastH3 | l1 |
| 3 | s_bridge: the English column crossing the narrow bridge, the castle beyond (the march's hit) | FastH3 | l2 |
| 4 | s_wait: Wallace and Moray hidden in the bracken, holding the men back | FastH3 | l3 |
| 5 | st_trap: GAME, Stirling Bridge mission: the vanguard across, Wallace's and Moray's men close on it against the river | capture | l4 |
| 6 | f_horse: Falkirk, English knights on the spear hedge, a horse rears | FastH3 | l5, l6a |
| 7 | fk_ring: GAME, Falkirk mission: Edward's knights charge the braced schiltron | capture | l6 |
| 8 | f_bows: red longbowmen loose, Edward I under the royal banner | FastH3 | l7a |
| 9 | fk_bows: GAME, the longbowmen shoot into the ring | capture | l7b |
| 10 | w2_taken: Robroyston, night, Wallace seized; a hooded knight turns away | FastH3 | l8 |
| 11 | w2_hall: Westminster Hall, Wallace bound and unbowed | FastH3 | l9a |
| 12 | black (the execution is never shown) | | l9b |
| 13 | b_dawn: Bannockburn, a schiltron advances under the royal banner of Scotland | FastH3 | l10 |
| 14 | bk_adv: GAME, Bannockburn mission, the Scottish schiltrons advance | capture | l11 |
| 15 | end card: MEDIEVAL AGES, tagline, Juegue gratis en su navegador · medieval-ages.pages.dev · Beta para celular abierta | text | |

## Pipeline

1. Keyframes (Spark): `run_codex.sh wallace wallace`, `run_codex.sh english wallace,english ios/WebGame/img/herald_lions3.png`,
   `run_codex.sh scots scots art/source/heraldry/golden_lion_rampant_banner.png` (prompts/). Runs with
   `--sandbox danger-full-access`: codex 0.154's linux sandbox helper panics on the Spark, so the refs could not be
   read nor the PNGs written.
2. FastH3 (Spark): `gen_yaml_w2.py ~/fasth3_w2`, `runner.sh ~/fasth3_w2` (shared lock `~/fasth3_promo.lock`, niced; a
   take starts only with >= 90 GiB MemAvailable, so it never squeezes the owner's Qwen server).
3. VO (Spark): make_vo_w2_es.py gen|asr|pick|trim; make_vo_w2.py (EN).
4. Captures (Oracle VM, niced): `../capture_hist.py scenes_w2.py st_trap|fk_ring|fk_bows|bk_adv OUTDIR --game WebGame`
   (the worktree's ios/WebGame at 97a1a981; no fog, no end card, no damage numbers or blood decals; staged).
5. Text (Mac): `make_text_w2.py es|en art/out/promo/wallace2/text_<lang> keys/b_dawn.png`. Edit: make_edl_w2.py.
   Render (Spark, ~/medieval/promo_hist mirror): `nice -n 10 python3 render_w2.py es|en`.

## Historical notes (sources in captions_*.md)

- Origin: "a member of the lesser nobility"; his seal names his father as Alan Wallace (Wikipedia, William Wallace).
- Stirling Bridge, 11 September 1297: the bridge "broad enough to let only two horsemen cross abreast" (Wikipedia).
  The Scots attacked when "as many of the enemy had come over as they believed they could overcome" (Hemingburgh,
  quoted by Wikipedia), "possibly about 2,000"; HES BTL28: the vanguard was across, the main and rear battles were not.
  The brief's "half the English army" is only what English chroniclers claimed, so the VO says "the vanguard".
  Moray was mortally wounded and dead by November. No flags at the bridge (see ../wallace/script.md).
- Falkirk, 22 July 1298: Edward I led the army; "the schiltrons held firm, with the knights making little
  impression"; then archers, crossbowmen and slingers shot them and the rings "broke and scattered" (Wikipedia).
- 1298-1305: "seven more years". Capture 5 August 1305, betrayed by John de Menteith at Robroyston near Glasgow;
  tried for treason at Westminster Hall, executed at Smithfield on 23 August 1305 (Wikipedia). Never shown.
- Bannockburn, 24 June 1314: Bruce's victory (Wikipedia, Battle of Bannockburn). Wallace had resigned as Guardian
  in 1298 and Bruce became a Guardian after him (Wikipedia, William Wallace): "what he started" is a fair link.
- Look: no kilts, tartan, face paint or saltires; Wallace's look as in ../wallace/script.md. England's archers in
  red (the channel's colour rule); Edward I's royal banner at Falkirk; the Lion Rampant only at Bannockburn.
