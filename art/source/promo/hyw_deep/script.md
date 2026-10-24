# The Hundred Years' War, deeper (history Short, ES lead + EN adaptation)

The deeper HYW episode (2026-10-20 brief): Edward III's claim, Crécy and the longbow, Agincourt's stakes and mud,
Joan of Arc at Orléans, and how France won (the standing army, the gendarmes, the Bureau brothers' guns at Formigny
and Castillon: the owner lifted the no-guns rule for this episode on 2026-10-20). Every picture is new; the battles
are shown in the game at the moment the narration tells them (Crécy's charge into the longbows; Agincourt's knights
into the new Archer Stakes, as the owner asked). 9:16, 45-70 s, burned-in captions. Music: the owner's "Siege of
the Iron Gate" (make_edl_hd.py). Outputs: art/out/promo/hyw_deep/es (post first), .../en (days later).

The guns beat (l9-l11, b_guns, x_castillon, x_calais) is self-contained: `GUNS=0
render_hd.py es` cuts it and the rest re-times itself. In-game cannons were not in feature/zeroad-artwork at capture
time (97a1a981), so the guns are cinematic only; if they land, a fresh capture can replace b_guns' second half.

## Voice-over: see make_vo_hd_es.py (Spanish) and make_vo_hd.py (English); captions in make_text_hd.py. The first
Spanish pass ran 79 s; the lines were trimmed (TEMPO 1.08) to about 52 s of narration.

## Shots

| # | shot | source | VO |
|---|------|--------|----|
| 1 | c_ridge2: red longbowmen draw and loose in unison on the ridge (hook) | FastH3 | l0 |
| 2 | h_claim: Edward III raises the second crown, the royal banner behind | FastH3 | l1 |
| 3 | c_fall: French knights (France ancient) charge uphill under the arrows, a horse goes down | FastH3 | l2 |
| 4 | cr_volley: GAME, Crécy mission: the French charge falls under the longbows | capture | l3 |
| 5 | a_mud2: Agincourt, a French man-at-arms knee-deep in mud (France modern) | FastH3 | l4, l5a |
| 6 | ag_stakes: GAME, Agincourt mission: French knights ride into the Archer Stakes in front of the longbowmen | capture | l5 |
| 7 | f_lost: the French banner trampled in the mud (the music's break) | FastH3 | l6 |
| 8 | j_joan: Joan of Arc rides at Orléans under her white standard (the music's hit) | FastH3 | l7 |
| 9 | g_muster: ranks of gendarmes in plate (the standing army) | FastH3 | l8 |
| 10 | b_guns: the Bureau culverins fire at Formigny | FastH3 | l9, l10 (Formigny) |
| 11 | x_castillon: the gun line fires from the fortified camp | FastH3 | l10 (Castillon) |
| 12 | x_calais: dusk over Calais, the last English banner | FastH3 | l11 |
| 14 | ag_wide: GAME, the Agincourt field (the campaign, playable now) | capture | l12 |
| 15 | end card | text | |

## Pipeline: as ../wallace2/script.md (run_codex.sh english|french|french2|french3, gen_yaml_hd.py ~/fasth3_hd,
runner.sh ~/fasth3_hd, make_vo_hd_es.py/make_vo_hd.py, ../capture_hist.py scenes_hd.py, make_text_hd.py with the
x_calais keyframe, make_edl_hd.py, render_hd.py).

## Historical notes (sources in captions_*.md)

- 116 years: 24 May 1337 to 19 October 1453 (Wikipedia, Hundred Years' War infobox).
- Edward III claimed the French crown "as the grandson of Philip IV of France" through his mother Isabella
  (Wikipedia, Edward III). The second crown in h_claim is a picture of that claim, not a recorded scene.
- Crécy, 26 August 1346: the longbowmen's rate of fire "more than three times" the Genoese crossbowmen's (Wikipedia,
  Battle of Crécy) = "three arrows for every bolt"; France ancient arms in 1346.
- Agincourt, 25 October 1415: stakes, heavy rain, a muddy field; the French cavalry failed against the archers'
  stakes (Wikipedia, Battle of Agincourt). France modern arms by 1415.
- Joan of Arc: born c. 1412, "about seventeen" when sent to Orléans; entered the city 29 April 1429; the siege was
  lifted 8 May 1429 (nine days) (Wikipedia, Joan of Arc; Siege of Orléans (1428-1429)). Her standard carried words
  and figures; here it is white with gold lis and no lettering (no text in frame), a simplification.
- Standing army: the 1439 laws, 15 compagnies d'ordonnance (~9,000 men) by 1445, built around the gendarme
  (Wikipedia, Compagnies d'ordonnance). "France modernised" is the owner's framing.
- The Bureau brothers: Jean master gunner by 1439, Gaspard master of ordnance (Wikipedia, Jean Bureau).
- Formigny, 15 April 1450: two culverins out of bowshot drew the archers out of their positions; Richemont's
  cavalry then caught them in the open ("arguably more decisive") (Wikipedia, Battle of Formigny).
- Castillon, 17 July 1453: Jean Bureau's fortified artillery park, "up to 300 guns" (not said); cited as the end of
  the war (Wikipedia, Battle of Castillon). Afterwards England kept only the Pale of Calais on the continent
  (Wikipedia, Hundred Years' War); the VO says "in France".

## Results (2026-10-21)

ES 65.87 s, EN 62.77 s, both -14.1 LUFS; upload copies 9.22 / 9.20 MB. The guns beat is in (GUNS=1); cinematic only,
since in-game cannons were not on feature/zeroad-artwork at capture time.
VO notes: ES l1's every take (10 tried) shows one [θ] at the line-final "Francia" in the phone recogniser although the
TTS text is seseo-spelled ("Fransia"); judged a recogniser artifact at the line end, the best take kept. EN l4 pinned to
the take Whisper hears as "Agincourt" (make_vo_hd.py PIN).
