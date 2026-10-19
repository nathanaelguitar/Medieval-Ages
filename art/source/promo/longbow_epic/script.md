# They were not knights. They were archers. (longbow history Short, EN + ES)

The English longbow at its three great victories, Crécy (1346), Poitiers (1356) and Agincourt (1415), then the game:
England's red Longbowmen (Castle Age) shooting down the Franceis Mounted Knights in skirmish. 9:16, ~50 s (EN) /
~52 s (ES), the grave narrator, burned-in captions, two cuts with the same pictures: `art/out/promo/longbow_epic/en/`
and `.../es/`. End card: the Wallace/HYW one (MEDIEVAL AGES, "Can your knights break the line?" / "¿Podrán sus
caballeros romper la línea?", Play free in your browser · medieval-ages.pages.dev · Mobile beta open now (ES: Juegue gratis en su navegador ·
Beta para celular abierta; marketing never names a platform), the
Victors & Conquerors crest). No cannons or gunpowder anywhere (Crécy's article mentions early guns: left out).

## Voice-over

| id | English | Spanish (neutral Latin American) |
|----|---------|----------------------------------|
| l0 | They were not knights. They were archers. | No eran caballeros. Eran arqueros. |
| l1 | Crécy. Thirteen forty-six. | Crécy. Mil trescientos cuarenta y seis. |
| l2 | They out-shot the Genoese crossbowmen... three arrows to every bolt. | Disparaban tres veces más rápido que los ballesteros genoveses... y los hicieron huir. |
| l3 | Then charge after charge of French knights broke under the arrows. | Y carga tras carga, los caballeros franceses se estrellaron contra las flechas. |
| l4 | Poitiers. Thirteen fifty-six. The King of France himself was taken. | Poitiers. Mil trescientos cincuenta y seis. Hasta el rey de Francia cayó prisionero. |
| l5 | Agincourt. Fourteen fifteen. | Azincourt. Mil cuatrocientos quince. |
| l6 | Mud. Sharpened stakes. Seven thousand longbowmen. | Barro. Estacas afiladas. Siete mil arqueros. |
| l7 | The French sank to their knees... into a storm of arrows. | Los franceses se hundieron hasta las rodillas... bajo una tormenta de flechas. |
| l8 | Six thousand of them fell. The longbow became a legend. | Cayeron unos seis mil. El arco largo se volvió leyenda. |
| l9 | In Medieval Ages, England's longbowmen still hold the line. | En nuestro juego, los arqueros ingleses siguen defendiendo la línea. |

EN (make_vo_lbe.py, the HYW/revenge recipe): "Cressy", plain "Poitiers"/"Agincourt" (as HYW proved); manual picks l5
(the take Whisper hears as "Agincourt") and l6 ("sharpened" in full). ES (make_vo_lbe_es.py, the HYW ES method):
Kresí, Puatié, Asincúr, "jenoveses", seseo by spelling; l8 pinned to the take with the full [s e i s]; trailing
silence trimmed (the l4 pick ended in 2.5 s of near-silence). verify_vo_lbe.py: Whisper large-v3 on every pick.

## Music

The game's intro theme (the intro film's march, art/source/intro/edit/music_march_decoded.m4a), NOT the Oriflamme:
the Wallace bed. Its full-range hit (18.112 s) lands on "Crécy" (the cut to the red line on the ridge); low-passed
under the hook; the final cadence (122.983 s) on the end card, faded to true silence. Ducked -9 dB under the VO.

## Shots (same pictures for both cuts)

Colours: England RED (red tunics, the royal banner red with three gold lions), France BLUE with gold fleurs-de-lis
(FRANCE ANCIENT in 1346/1356, FRANCE MODERN in 1415). Stakes only at Agincourt (Crécy had pits).

| # | shot | source | VO |
|---|------|--------|----|
| 1 | x_sky: red longbowmen loose, the sky goes dark with arrows (hook) | FastH3 | l0 |
| 2 | c_ridge: Crécy, over the red line on the ridge, the flight arcs down on blue crossbowmen (the march's hit) | FastH3 | l1, l2a |
| 3 | c_genoese: Genoese crossbowmen in the French king's blue (France ancient) under the arrow storm, turning back | FastH3 | l2b |
| 4 | c_charge: French knights (France ancient) charging uphill, a horse rearing, the charge breaking | FastH3 | l3 |
| 5 | x_sky (later part): the arrows again | FastH3 | l4a |
| 6 | f_john (reused from the HYW Short): King John surrenders inside a ring of red-clad soldiers | FastH3 (HYW) | l4b |
| 7 | a_stakes: Agincourt, red archers behind sharpened stakes in the mud, the French far off under blue | FastH3 | l5, l6 |
| 8 | break: the charge breaking on the stakes (the user's Gemini clip, 6.1-7.35 s, reds taken out, make_break_lbe.py) | user clip | l6 end |
| 9 | a_storm: French men-at-arms (France modern) knee-deep in mud, a black storm of arrows coming down | FastH3 | l7, l8a |
| 10 | a_legend: a lone red longbowman at sunset under the royal banner | FastH3 | l8b |
| 11 | gameplay: lbe_line (the red line loosing), lbe_break (the blue charge falling, tracked), lbe_wide (the field) | gameplay | l9 |
| 12 | end card (bg: the a_legend keyframe) | text | |

## Pipeline

1. Keyframes: `run_codex.sh english|english2 english ios/WebGame/img/herald_lions3.png [...herald_france.png]`,
   `run_codex.sh french|french3 french art/source/heraldry/france_ancient_banner.png [ios/WebGame/img/herald_france.png]`
   (prompts/; french2's and french's crossbows read as guns and were redone side-on in french3), cropped to 768x1344.
   On 2026-10-19 the Spark's codex hung at start-up, so the calls ran on the Mac (CODEX=codex).
2. FastH3 on the Spark: `gen_yaml_lbe.py ~/fasth3_lbe`, `runner.sh` reads `~/fasth3_lbe/queue.txt` (shared lock).
3. VO: make_vo_lbe.py (+ --pin), make_vo_lbe_es.py gen|asr|pick|trim; verify_vo_lbe.py.
4. Gameplay: `capture_lbe.py lbe_wide|lbe_break|lbe_line OUTDIR --game ~/medieval/promo_longbow/WebGame` (the Mac's
   current ios/WebGame rsynced; scenes_lbe.py: staged with low knight hp, a longer longbow reach, no damage numbers,
   no blood decals).
5. Fallback pictures (not in the final cut): `make_stills_lbe.py NAME...` pushes in on a keyframe for any take
   FastH3 has not rendered yet (the GPU lock was busy for ~1 h; v1 was rendered that way, the final cut has every take).
6. Text: `make_text_lbe.py en|es OUTDIR keys/a_legend.png` (Mac, Palatino). Edit: make_edl_lbe.py. Render on the Spark
   in tmux `longbow_epic` (~/medieval/promo_longbow, the repo layout): `nice -n 10 python3 render_lbe.py en|es`;
   contact sheet on the Mac (sheets.py).

## Historical notes (Wikipedia: Battle of Crécy, Battle of Poitiers, Battle of Agincourt)

- Crécy, 26 Aug 1346: two to six thousand Genoese crossbowmen; "The Genoese engaged the English longbowmen in an
  archery duel"; the longbowmen "had a rate of fire more than three times greater" (hence "three arrows to every
  bolt"); "The Italians were rapidly defeated and fled"; the French charges "continued late into the night", "broken
  up by effective shooting by the English archers"; 1,542 French noble men-at-arms found dead.
- Poitiers, 19 Sep 1356: 6,000 Anglo-Gascons incl. 2,000 English and Welsh longbowmen vs 14,000-16,000 French; Oxford's
  archers shot the horses' unprotected hindquarters; "Surrounded by enemies, John and his youngest son, Philip,
  surrendered."
- Agincourt, 25 Oct 1415: "approximately 1,500 men-at-arms and 7,000 longbowmen"; pointed stakes; "Recent heavy rain
  had made the battlefield very muddy"; the French "sank up to their knees" (the monk of St Denis); "around 6,000"
  French killed. "Seven thousand longbowmen" and "six thousand of them fell" are these figures.
- The Genoese are shown in the French king's blue (they fought in his service), so the colour rule holds.
