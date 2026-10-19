# Bannockburn, 1314: the day the three lions broke (history Short)

Reply to the comment "England would never lose like that." on the chess short. History first, then the
game's upcoming "choose your banner" update. 9:16, about 50-58 s, grave narrator, burned-in captions.

## Voice-over (TTS text, then the caption text where it differs)

| id  | TTS text (numbers as words) | caption |
|-----|-----------------------------|---------|
| l1  | Bannockburn... thirteen fourteen. | Bannockburn, 1314. |
| l2  | Edward the Second marched north to relieve Stirling Castle. | Edward II marched north to relieve Stirling Castle. |
| l3  | His army outnumbered Bruce's, two, maybe three to one. | His army outnumbered Bruce's two, maybe three to one. (small note: *estimates vary*) |
| l4  | Day one. Henry de Boon saw the Scottish king... and charged. | Day one. Sir Henry de Bohun saw the Scottish king… and charged. |
| l5  | Bruce dodged the lance... and swung his axe. | Bruce dodged the lance… and swung his axe. |
| l6  | Day two. The Scots didn't wait. Their spearmen attacked. | |
| l7  | Walls of spears drove the knights back onto boggy ground between the burns. | Walls of spears drove the knights back onto boggy ground between the burns. |
| l8  | The English broke. Edward fled the field. | |
| l9  | The war went on. In thirteen twenty-eight, England recognised Scotland's independence. | The war went on. In 1328, England recognised Scotland's independence. |
| l10 | So yes... England could lose like that. | |
| l11 | Next update: choose your banner. | |
| l12 | Blue lion... or three lions? | |

About 90 words. "de Bohun" is said "de Boon".

## Shots (one side per shot; the field colour separates the sides)

Scots = the royal arms of Scotland only: a gold field, ONE red lion rampant (blue claws and tongue), a red
double tressure with fleurs-de-lis (reference art/source/heraldry/golden_lion_rampant_banner.png, moved onto a plain rectangular war
banner on a lance, with no tassels or hanging rail). The banner and Bruce's own surcoat carry it; the
spearmen do not. They wear their own clothes: padded jacks, a little mail, steel caps, and carry long spears.
No saltires anywhere in the history part.
English = Edward II's royal arms only: a red field with THREE gold lions passant guardant (ios/WebGame/img/herald_lions3.png),
on the royal banner and Edward's own surcoat. The rank and file wear mail, plain surcoats, kettle hats.
De Bohun carries no device (his own arms, azure a bend argent between six lioncels or, would read as the
game's blue-and-gold side), a great helm, and a lance.
1314 kit: mail hauberks, surcoats, great helms, bascinets/kettle hats, long spears. No plate harness, no firearms.

| # | shot (take / file) | source | VO |
|---|------|--------|----|
| 1 | Stirling Castle on its crag above the misty carse, dawn; the comment, then BANNOCKBURN 1314 (e_castle) | FastH3 | (comment), l1 |
| 2 | the English host on the march: mounted knights, foot, the royal banner (red, three gold lions) (e_host) | FastH3 | l2, l3 |
| 3 | Bruce on a small grey horse at the wood's edge, a gold circlet on his helm, the royal banner behind (s_bruce) | FastH3 | l3 "Bruce's", l4 |
| 4 | de Bohun charging at the camera, no device (e_bohun) | FastH3 | l4 "and charged", l5a |
| 5 | Bruce turns his horse and lifts the axe: cut at the top of the swing (s_axe, first + last frame) | FastH3 | l5b |
| 6 | half a second of black (the blow is never shown) | | |
| 7 | dawn: Scots spearmen kneeling in prayer rise, the royal banner over them (s_kneel) | FastH3 | l6 |
| 8 | the schiltron advancing, a hedge of levelled spears; the music's hit on "attacked" (s_spears) | FastH3 | l7a |
| 9 | English knights' horses floundering in a boggy burn, the royal banner tilting (e_bog) | FastH3 | l7b, l8a |
| 10 | Edward (red surcoat, three gold lions, crown on the helm) and his bodyguard ride away (e_flee) | FastH3 | l8b, l9a |
| 11 | the royal banner of Scotland raised over the field at sunrise (s_banner) | FastH3 | l9b |
| 12 | Medieval Ages gameplay: Scotland (blue, Lion Rampant standard) and England (red, Three Lions standard) face off (clips/faceoff.mp4, scenes_bannockburn.py) | gameplay | l10 |
| 13 | the game's blue Scotland team, the user's art (art/source/heraldry/scottish_banner_golden_hour.png) animated (g_scots) | FastH3 | l11 |
| 14 | the real title screen's "Choose your banner": Scotland selected, then England on "or three lions?" (capture_start.py) | game UI | l12 |
| 15 | end card: MEDIEVAL AGES, "Choose your banner.", FREE ON MOBILE · SOON, the Victors & Conquerors crest | text | |

## Pipeline

1. Keyframes: `run_codex.sh english english ios/WebGame/img/herald_lions3.png`, `run_codex.sh scots_bruce scots art/source/heraldry/golden_lion_rampant_banner.png`, `run_codex.sh scots_field scots <same>` (prompts/), cropped to 768x1344 (centre 9:16).
2. FastH3 on the Spark: `gen_yaml_bannockburn.py`, then `runner.sh` reads `~/fasth3_bannockburn/queue.txt` (`../chess/fl2va.py`, shared lock `~/fasth3_promo.lock`).
3. VO: `make_vo_bannockburn.py` (Chatterbox, the s24 grave narrator). SFX: the chess and revenge masters, plus an ffmpeg axe whoosh.
4. Gameplay: `capture_bannockburn.py faceoff` and `capture_start.py`, both on the current build.
5. Text: `make_text_bannockburn.py`. Edit: `make_edl_bannockburn.py`. Render: `render_bannockburn.py` (`assemble_bannockburn.py`, -14 LUFS loop, upload copy, sheet).

## Historical notes and calls

- Date and place: 23-24 June 1314, by the Bannock Burn just south of Stirling (HES BTL4; Wikipedia).
- Why Edward came: Stirling Castle's governor, Sir Philip de Mowbray, had agreed to surrender it if it was not relieved by midsummer, 24 June 1314 (HES).
- Numbers (only as a ratio, "estimates vary"): HES gives about 6-7,000 Scottish spearmen and 500 horse against about 2-3,000 heavy cavalry and about 14-16,000 English foot. Wikipedia cites 20-25,000 English (Tucker, Grant) and Watson's 1.5 to 3 times the Scots. A Britannica search summary says roughly three to one. Barbour's 100,000 is rejected by HES.
- De Bohun: he recognised Bruce by the gold circlet on his helmet and charged. Bruce evaded him and killed him "with a single axe-blow to the head" (HES, several sources). Bruce was on a small horse in light armour (Wikipedia, from Barbour). The broken axe shaft is in later retellings and is not used. Death is implied: the cut comes on the swing.
- Day two: the Scots advanced from the New Park (they knelt in prayer first). Their schiltrons "continued to advance and drove the English cavalry back" (HES). The English had camped on the carse with the Bannock Burn and the Pelstream on two sides. The exact second-day field (Carse or Dryfield) is disputed, so the VO says only "boggy ground between the burns". Keith's horse against the archers is left out: HES treats it as possibly Barbour's embellishment.
- Edward's flight: Mowbray refused him entry to Stirling. He went by Dunbar and by sea to Berwick (HES).
- What it settled and what it didn't: Bruce was de facto king and Stirling surrendered, but the war went on for 14 years. The Treaty of Edinburgh-Northampton (1328) recognised Scotland's independence and Bruce as king (HES; Wikipedia).
- Heraldry:
  - The lion rampant as a royal emblem is recorded from Alexander II (1222), and the double tressure from Alexander III, so the arms predate 1314 (Wikipedia, Royal Banner of Scotland).
  - That Bruce wore the arms on his surcoat at Bannockburn is a common depiction, unsourced. He is shown that way, flagged as assumed.
  - Saltire: St Andrew on his cross appears on Scottish seals from about 1180 and on the Guardians' seal (1286), but the first order to wear a white saltire as a field sign is from 1385 (Wikipedia, Flag of Scotland). No saltire flags or shields are shown in 1314.
  - England: three gold lions on red were the royal arms from Richard I (1198), so Edward II's arms are correct.

## Spanish cut (2026-10-18)

Same pictures, re-timed on Spanish narration (the Wallace ES method: `make_vo_bannockburn_es.py`, Chatterbox
Multilingual, the EN narrator's grave reference, seseo by spelling, Whisper large-v3 and the IPA check). Text:
`make_text_bannockburn.py text_es <still> --lang es`. Edit: `make_edl_bannockburn.py es` (split hints in `ES_HINTS`,
measured on the picked takes; the hit lands on "atacaron"). Render: `render_bannockburn.py es` ->
`art/out/promo/bannockburn/es/`. Captions: `art/out/promo/bannockburn/es/captions.md`.

| id  | Spanish (TTS, neutral Latin American) |
|-----|----------------------------------------|
| l1  | Bannockburn... mil trescientos catorce. |
| l2  | Eduardo Segundo marchó al norte para socorrer el castillo de Stirling. |
| l3  | Su ejército era dos, tal vez tres veces más grande que el de Bruce. |
| l4  | Primer día. Henry de Bohun vio al rey escocés... y cargó. |
| l5  | Bruce esquivó la lanza... y levantó el hacha. |
| l6  | Segundo día. Los escoceses no esperaron. Sus lanceros atacaron. |
| l7  | Muros de lanzas empujaron a los caballeros hacia el terreno pantanoso entre los arroyos. |
| l8  | Los ingleses se desbandaron. Eduardo huyó del campo de batalla. |
| l9  | La guerra siguió. En mil trescientos veintiocho, Inglaterra reconoció a Escocia como reino independiente. |
| l10 | Así que sí... Inglaterra sí podía perder así. |
| l11 | Y en el juego, ya puedes elegir tu bandera. |
| l12 | ¿León azul... o tres leones? |

Changes from the EN script: the banner picker is live on medieval-ages.pages.dev now, so l11 says "ya puedes
elegir tu bandera" (not "next update"), and the end card carries the site CTA (JUEGA GRATIS EN TU NAVEGADOR /
medieval-ages.pages.dev / Beta para iPhone en TestFlight) instead of FREE ON MOBILE · SOON. The hook names the
chess Short ("UN COMENTARIO EN NUESTRO SHORT DE AJEDREZ"). The Spanish line names Bruce only at its end, so the
cut to the king comes on "tal vez tres veces"; short takes are slowed to fit (never below 0.69x).
