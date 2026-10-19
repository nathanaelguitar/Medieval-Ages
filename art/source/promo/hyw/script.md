# The longbow won the battles. France won the war. (history Short, EN + ES)

The Hundred Years' War in one reversal: the English longbow beat the French at Crécy, Poitiers and Agincourt;
France answered with a permanent, paid army (Charles VII's compagnies d'ordonnance, 1445) whose heavy cavalry were
the gendarmes, and with the Bureau brothers' artillery, and won Formigny (1450) and Castillon (1453). Then the game:
the Franceis (blue, gold fleurs-de-lis) against England's red longbowmen, in skirmish. 9:16, about 77 s (EN) / 86 s (ES), the
grave narrator, burned-in captions, two cuts with the same pictures: English (`art/out/promo/hyw/en/`) and Spanish
(`.../es/`).

The Gendarme is NOT in the game yet (the Franceis' planned Imperial-age upgrade): the VO says only "And the
Gendarme is coming" / "Y muy pronto llega el gendarme", over skirmish footage of the Franceis' Mounted Knights.
Skirmish only, never the campaign. The end card is the Wallace one: Play free in your browser ·
medieval-ages.pages.dev · iPhone beta on TestFlight (ES, usted: Juegue gratis en su navegador · medieval-ages.pages.dev ·
Beta para iPhone en TestFlight), the Victors & Conquerors crest.

## Voice-over

TTS text spells numbers as words; French names are respelled for each narrator (see make_vo_hyw.py,
make_vo_hyw_es.py); the caption text is in `make_text_hyw.py`.

"Gendarme(s)" retakes (the user heard the first pass as wrong): EN l7, l12, l14 by make_vo_hyw_fix.py. The
first pass's "zhon-darms" came out [z ɔ n d ɑːɹ m z] ("ZON-darms", Whisper "Zondarms"); the picks now are
[ʒ ɑː n d ɑːɹ m z] (l7, spelled "Zhahn darms"), [ʒ ɔ n d ɑːɹ m z] (l12, "Jean-darms") and [ʒ ɑ̃ d ɑː m] (l14,
"Jean-darm"), all three heard by Whisper as "gendarme(s)" (vox_en/pin.txt; first pass kept in vox_en/pick_v1).
ES: l7 and l14 were already [x i n d a ɾ m e s]; l12 had a hard g ([k e n d a r m e s]) and is retaken with the
spelling "jendarmes". Formigny was checked and kept: EN [f ɔːɹ m iː n j iː], ES [f o ɾ m i ɲ i] ("Four mean ye"
is only Whisper failing to spell the name).

| id  | English | Spanish (neutral Latin American) |
|-----|---------|----------------------------------|
| l0  | The longbow won the battles. France won the war. | El arco largo ganó las batallas. Francia ganó la guerra. |
| l1  | Crécy. Thirteen forty-six. | Crécy. Mil trescientos cuarenta y seis. |
| l2  | Poitiers. Thirteen fifty-six. The French king himself is captured. | Poitiers. Mil trescientos cincuenta y seis. Hasta el rey de Francia cae prisionero. |
| l3  | Agincourt. Fourteen fifteen. | Azincourt. Mil cuatrocientos quince. |
| l4  | Each time, English longbowmen shattered the French knights. | Una y otra vez, los arqueros ingleses destrozan a los caballeros franceses. |
| l5  | So France changed the way it fought. | Entonces Francia cambió su forma de pelear. |
| l6  | In fourteen forty-five, Charles the Seventh created a permanent, paid army. | En mil cuatrocientos cuarenta y cinco, Carlos Séptimo creó un ejército permanente, a sueldo. |
| l7  | Its heavy cavalry were the gendarmes... professional men-at-arms in full plate. | Su caballería pesada eran los gendarmes: soldados profesionales con armadura completa. |
| l8  | And the Bureau brothers gave France the best artillery in Europe. | Y los hermanos Bureau le dieron a Francia la mejor artillería de Europa. |
| l9  | Formigny, fourteen fifty. The guns drew the archers out... and the cavalry rode them down. | Formigny, mil cuatrocientos cincuenta. Los cañones sacan a los arqueros de sus puestos... y la caballería los arrolla. |
| l10 | Castillon, fourteen fifty-three. The English charged a fortified gun camp... and the guns cut them down. | Castillon, mil cuatrocientos cincuenta y tres. Los ingleses atacan un campamento lleno de cañones... y los cañones los barren. |
| l11 | It was the last battle of the Hundred Years' War. | Fue la última batalla de la Guerra de los Cien Años. |
| l12 | The longbow won the battles. Guns and gendarmes won the war. | El arco largo ganó batallas. Los cañones y los gendarmes ganaron la guerra. |
| l13 | In Medieval Ages, France's knights ride against England's longbowmen. | En nuestro juego, los caballeros de Francia cabalgan contra los arqueros ingleses. |
| l14 | And the Gendarme is coming. | Y muy pronto llega el gendarme. |

Spanish register: the neutral Latin American of the Wallace cut (no vosotros, nothing regional), kings in their
Spanish forms (Carlos VII), "Azincourt" as Spanish-language histories write it, Crécy/Poitiers/Formigny/Castillon
as they are. Spanish names respelled for the TTS: Kresí, Puatié, Asincúr, Formiñí, Castiyón, Buró; seseo by
spelling (as Wallace ES).

## Music

The user's own French war song, `art/source/music/suno/oriflamme.mp3` (156.2 s, pulse 1.0 s). Sections by
transcript and onsets (track time): instrumental 0-50; verse "Monjoie! Ferez, barons..." 51-67; instrumental 67-75;
chorus 75-88; instrumental 88-92, dip 92.2-94.1, full-band hit 94.147; steady drums 94-110; chant and war cry
110-135; silent break 135.2-138.1; return hit 138.143; last two hits 150.148 / 151.146, silent by 152.6.
Used: the track straight from (94.147 - hit time) to 138.143 (EN: 66.8-138.1; ES: 59.8-138.1 with two pulses
100.1-102.1 repeated so the return hit lands on the end card), then 138.143-140.140 spliced into 149.149-152.9 (the
song's own ending). The 94.147 hit lands on the cut to the gendarmes; the break runs under the last line; the
return hit opens the end card. Ducked -9 dB under the narration, -15 dB where the track is sung. No music credit
in any caption.

## Shots (same pictures for both cuts)

Colours: England RED (longbowmen in red tunics; the royal banner red with three gold lions), France BLUE with gold
fleurs-de-lis. Heraldry by date: FRANCE ANCIENT (blue strewn with lis, art/source/heraldry/france_ancient_banner.png)
in 1346 and 1356; FRANCE MODERN (three lis, two over one, ios/WebGame/img/herald_france.png) from 1415.

| # | shot (take) | source | VO |
|---|-------------|--------|----|
| 1 | Crécy hillside: a line of red English longbowmen loose high, windmill and royal banner behind (h_archers) | FastH3 | l0a |
| 2 | sunset, a gendarme holds up the great three-lis banner (f_banner, first part) | FastH3 | l0b |
| 3 | French knights (France ancient) charge uphill into an arrow storm (f_crecy) | FastH3 | l1 |
| 4 | Poitiers: King John, bareheaded, surrenders his gauntlet inside a ring of red-clad soldiers (f_john) | FastH3 | l2 |
| 5 | Agincourt: French men-at-arms on foot in plate wade through mud under arrows (f_mud) | FastH3 | l3, l4 |
| 5b | arrows glance off a French breastplate in sparks, 1.6 s under the end of l4 (clips/glance_9x16.mp4 from make_glance_hyw.py: the user's Agincourt clip, art/source/promo/gemini_clips/gemini_bbc76b9c.mp4, 3.15-4.25 s only: bare plate, no colours; its archers are undyed and its horses wear red trappers, so the rest is not used; cropped to the impact and warmed) | user clip | l4 end |
| 6 | 1445: a king seals a parchment ordinance, captains watching (c_ordinance) | FastH3 | l5, l6 |
| 7 | ranks of mounted gendarmes in full plate, three-lis trappers (g_muster): the march's hit | FastH3 | l7 |
| 8 | Formigny: two culverins fire in a Norman field (a_field) | FastH3 | l8, l9a-b |
| 9 | gendarmes charge, lances couched (g_charge) | FastH3 | l9c |
| 10 | Castillon: a fortified gun line fires over its rampart (a_guns) | FastH3 | l10, l11 |
| 11 | the three-lis banner at sunset (f_banner, second part) | FastH3 | l12 |
| 12 | gameplay (skirmish, Franceis vs England, Castle Age): the Franceis Mounted Knights' charge (clips/hyw_charge.mp4), then the red English longbowmen loosing as it arrives (clips/hyw_volley.mp4); cut before contact | gameplay | l13, l14 |
| 13 | end card: MEDIEVAL AGES, "Longbow or lance? / Choose your banner.", the CTA, the crest | text | |

## Pipeline

1. Keyframes: `run_codex.sh english english ios/WebGame/img/herald_lions3.png`; `run_codex.sh french14 french
   art/source/heraldry/france_ancient_banner.png ios/WebGame/img/herald_france.png` (and french15, french15b),
   prompts/; cropped to 768x1344 (scale to 896x1344, centre crop).
2. FastH3 on the Spark: `gen_yaml_hyw.py`, then `runner.sh` reads `~/fasth3_hyw/queue.txt` (`../chess/fl2va.py`,
   shared lock `~/fasth3_promo.lock`).
3. VO: `make_vo_hyw.py` (EN, Chatterbox, the s24 grave narrator; ALT=1 retakes for Poitiers/Castillon) and
   `make_vo_hyw_es.py gen|asr|pick` (ES, Chatterbox Multilingual, the Wallace ES method).
4. Gameplay: `capture_hyw.py hyw_volley|hyw_charge OUTDIR` (scenes_hyw.py; the civs Franceis vs England are set
   through the picker's own localStorage keys before load; Castle Age set in the scene; HUD hidden).
5. Text: `make_text_hyw.py en|es OUTDIR f_banner.png`. Edit: `make_edl_hyw.py`. Render: `render_hyw.py en|es`.
   The glance insert: `make_glance_hyw.py` (-> clips/glance_9x16.mp4). Text cards on the Mac (Palatino); the render
   runs on the Spark, not the Mac: rsync the inputs into `~/medieval/promo_hyw/` with the repo layout (art/out/promo/hyw
   gen, clips, vox_*/pick, text_*; this dir; ../assemble_v.py, ../sheets.py, ../chess/assemble_chess.py,
   ../bannockburn/assemble_bannockburn.py; bannockburn/sfx; the Oriflamme mp3; the Monjoie wav), run
   `nice -n 10 python3 render_hyw.py en|es` in tmux `promo_es`, rsync the master and upload copy back, make the
   contact sheet on the Mac (sheets.py uses a Mac font).

## Historical notes and calls

- Crécy, 26 August 1346: the English longbowmen out-shot the Genoese crossbowmen and kept shooting into the French
  mounted charges, which "continued late into the night" (Wikipedia, Battle of Crécy). The windmill on the ridge is
  the traditional spot where Edward III watched; it is scenery only.
- Poitiers, 19 September 1356: King John II was surrounded and captured with his son Philip; the longbowmen's rate
  of fire was decisive. The French "all fought dismounted... except for two small groups of mounted knights"
  (Wikipedia, Battle of Poitiers), so the surrender is shown on foot.
- Agincourt, 25 October 1415: "notable for the extensive use of the English longbow"; archers were nearly 80% of
  Henry V's army; the French vanguard and main battle were men-at-arms fighting on foot through a very muddy field
  (Wikipedia, Battle of Agincourt). Shown as men-at-arms on foot in mud, not a cavalry charge.
- "The French knights" in l4 covers both: mounted at Crécy, dismounted men-at-arms (knights and squires) at
  Poitiers and Agincourt.
- 1445: "Charles VII reestablished a permanent standing army in 1445 with the Compagnies d'ordonnance"
  (Wikipedia, Hundred Years' War). The 1439 ordinance of Orléans came first (Wikipedia, Gendarme (historical);
  Compagnies d'ordonnance). Charles V had kept a standing force earlier, so the VO says only "created a permanent,
  paid army", not "the first standing army in Europe"; the description quotes the Hundred Years' War article ("the
  first standing armies in Western Europe since the Western Roman Empire").
- Gendarmes: "a heavy cavalryman of noble birth, primarily serving in the French army", "regarded as the finest
  European heavy cavalry force" (Wikipedia, Gendarme (historical)). Each lance: a gendarme, a squire, a page and
  two archers (Wikipedia, Compagnies d'ordonnance).
- Bureau brothers: Jean and Gaspard Bureau are "credited with making French artillery the most effective in the
  world"; their artillery aided the victory at Formigny, and Jean commanded at Castillon (Wikipedia, Jean Bureau).
  The VO says "the best artillery in Europe".
- Formigny, 15 April 1450: Clermont's two culverins fired from out of bowshot, the English archers left their
  positions to take them, and Richemont's Breton cavalry (Richemont was Constable of France) arrived on the flank
  and the English were caught in the open; the article calls the cavalry "arguably more decisive" than the guns
  (Wikipedia, Battle of Formigny). Hence "the guns drew the archers out... and the cavalry rode them down".
- Castillon, 17 July 1453: Talbot attacked Jean Bureau's strongly fortified artillery camp and was killed; "the
  first major European battle won through the extensive use of field artillery"; Breton cavalry finished the
  rout (Wikipedia, Battle of Castillon). "The last battle": "the Battle of Castillon is considered the last battle
  of the Hundred Years' War" (Wikipedia, Hundred Years' War); no treaty, England kept only Calais.
- Heraldry: France ancient until the 1370s, France modern (three lis) by 1415 (the user's banners in
  art/source/heraldry and ios/WebGame/img). England's banner is shown as the game's red with three gold lions;
  from 1340 Edward III actually quartered the lions with the arms of France, simplified here to the game's
  England (the colour rule: England is red).
- Gameplay: the game's sprites (Franceis blue with lis, England red) are the game's style, not history; the tag
  says GAMEPLAY.
