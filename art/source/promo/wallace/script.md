# William Wallace: the legend and what really happened (history Short, EN + ES)

Hook in the spirit of the Latin American "Corazón Valiente" dub: "¡HA LLEGADO WALLACE!" (our own line;
no audio, footage, music or likeness from the film). Then the legend everyone remembers, and what is
documented, 1297-1305, then what came after (Bruce, Bannockburn), then the game: the Stirling Bridge
campaign mission with Wallace as a hero unit. 9:16, about 60 s, the grave narrator, burned-in captions,
two cuts with the same pictures: English (`art/out/promo/wallace/en/`) and Spanish (`.../es/`).

The campaign is not public yet (only on the local build), so the end card says "Play free in your
browser" (the site) + "iPhone beta on TestFlight", and teases "Campaign coming soon: play Stirling Bridge
as Wallace" / "Próximamente: la campaña de Stirling Bridge".

## Voice-over

TTS text spells numbers as words; the caption text is in `make_text_wallace.py`.

| id  | English (TTS) | Spanish (TTS, neutral Latin American) |
|-----|---------------|----------------------------------------|
| l0  | Wallace has come! | ¡Ha llegado Wallace! |
| l1  | You know the legend. The war paint. The kilt. The princess. | Todos conocen la leyenda: la cara pintada, la falda escocesa, la princesa. |
| l2  | None of it happened. Here's what did. | Nada de eso ocurrió. Esto sí. |
| l3  | Twelve ninety-seven. Wallace kills the English sheriff of Lanark... and Scotland rises. | Mil doscientos noventa y siete. Wallace mata al sheriff inglés de Lanark... y Escocia se levanta. |
| l4  | At Stirling Bridge, he and Andrew Moray wait... until the English vanguard is across. | En el puente de Stirling, él y Andrew Moray esperan... a que cruce la vanguardia inglesa. |
| l5  | Then they attack. | Entonces atacan. |
| l6  | Wallace is knighted... and named Guardian of Scotland. | Wallace es armado caballero... y nombrado Guardián de Escocia. |
| l7  | Ten months later, at Falkirk, Edward the First's archers break his spearmen. | Diez meses después, en Falkirk, los arqueros de Eduardo Primero destrozan a sus lanceros. |
| l8  | He fights on for seven years... until a Scottish knight hands him to the English. | Resiste siete años más... hasta que un caballero escocés lo entrega a los ingleses. |
| l9  | London, thirteen-oh-five. Tried for treason, he says he never swore loyalty to Edward. | Londres, mil trescientos cinco. Acusado de traición, responde que nunca juró lealtad a Eduardo. |
| l10 | He's executed that same day. | Lo ejecutan ese mismo día. |
| l11 | Nine years later, Robert the Bruce wins at Bannockburn. | Nueve años después, Roberto Bruce vence en Bannockburn. |
| l12 | Coming soon: lead Wallace at Stirling Bridge. | Próximamente: guía a Wallace en el puente de Stirling. |

Spanish register: the neutral Latin American of the dubs (ustedes, no vosotros, no regional slang), kings
in their Spanish forms (Eduardo Primero, Roberto Bruce; "Roberto Bruce" is how Spanish-language histories
name him). "Sheriff" stays "sheriff" (the word Latin American audiences know from dubbed westerns); place
names stay as they are (Lanark, Falkirk, Bannockburn; "el puente de Stirling" for the bridge).

## Shots (same pictures for both cuts)

Wallace looks the same in every shot: about 27, tall, dark-brown hair and short beard (his looks are not
recorded; this is an assumption), mail over a padded gambeson, a plain brown surcoat with NO arms, a long
cruciform sword. Scots in their own drab clothes, long spears. NO kilts, tartan or plaid; NO face paint;
NO saltires; NO lion on Wallace. The only flag in the history part is Edward I's royal banner (red, three
gold lions) at Falkirk, where the king was present.

| # | shot (take) | source | VO |
|---|-------------|--------|----|
| 1 | Wallace raises his sword at the head of his spearmen, dawn mist: "WALLACE HAS COME!" / "¡HA LLEGADO WALLACE!" (w_hook) | FastH3 | l0 |
| 2 | close-up, Wallace's unpainted face in the wind; the three myths on screen, struck through (w_face) | FastH3 | l1, l2 |
| 3 | night, Lanark: Wallace and armed men stride up a torchlit street (w_lanark) | FastH3 | l3 |
| 4 | the narrow wooden bridge over the Forth, the English column crossing two abreast, castle on its crag (e_bridge) | FastH3 | l4 |
| 5 | the Scots charge off the foot of the crag, Wallace in front (w_charge) | FastH3 | l5 (the music's hit) |
| 6 | Wallace knighted in a forest kirk (w_knight) | FastH3 | l6 |
| 7 | Falkirk: English archers draw, Edward I and his royal banner behind (e_archers) | FastH3 | l7a |
| 8 | arrows fall on the schiltron (e_arrows) | FastH3 | l7b |
| 9 | the hunted years: Wallace and a few men in a rainy forest (w_forest) | FastH3 | l8a |
| 10 | night: men seize Wallace outside a farmhouse (w_capture) | FastH3 | l8b |
| 11 | London: Wallace led bound through a jeering crowd (w_london2, cropped; see fixes) | FastH3 | l9 |
| 12 | black, a bell (the execution is never shown) | | l10 |
| 13 | the royal banner of Scotland raised over Bannockburn (s_banner, reused from the Bannockburn short) | FastH3 | l11 |
| 14 | gameplay, the Stirling Bridge mission as Scotland (local HEAD build 294969b6, `index.html#camp=1sco`): the English vanguard under Cressingham crossing the bridge (clips/bridge.mp4), then Wallace (the gold-ringed, named hero) leading his men toward the bridgehead, cut before contact (clips/charge.mp4, first 1.6 s only: hit numbers and arrows start at ~1.8 s) | gameplay | l12 |
| 15 | end card: MEDIEVAL AGES, Play free in your browser · medieval-ages.pages.dev, iPhone beta on TestFlight, Campaign coming soon, the Victors & Conquerors crest | text | |

## Pipeline

1. Keyframes: `run_codex.sh wallace wallace`, `run_codex.sh english english ios/WebGame/img/herald_lions3.png`
   (prompts/), cropped to 768x1344 (centre 9:16).
2. FastH3 on the Spark: `gen_yaml_wallace.py`, then `runner.sh` reads `~/fasth3_wallace/queue.txt`
   (`../chess/fl2va.py`, shared lock `~/fasth3_promo.lock`).
3. VO: `make_vo_wallace.py --lang en|es` (EN: Chatterbox, the s24 grave narrator, as Bannockburn; ES: see
   "Spanish voice" below). SFX: the Bannockburn sfx set.
4. Gameplay: `capture_camp.py` (the local HEAD build, `index.html#camp=1sco`, file://, Playwright WebKit).
5. Text: `make_text_wallace.py en|es`. Edit: `make_edl_wallace.py`. Render: `render_wallace.py en|es`.

## Fixes made after looking at the takes

- w_london grew a Victorian street lamp on a bracket, drainpipes and brick chimney pots on the hall (modern
  objects). Re-keyed as w_london2 (timber-framed houses, no lamps/pipes/chimneys in the prompt); the retake
  still put a chimney and a chimney pot on the roofs at the top of the frame, so the edit crops it out
  (crop 629x1100 at 70,230, scaled back to 768x1344, `reframe()` in make_edl_wallace.py).
- The campaign's opening hints pause the mission script (H.on), so the first captures showed an empty bridge;
  capture_camp.py now dismisses them (hintEnd()). A probe (`--probe`) found the vanguard on the deck at
  mission t = 14-18 s; the charge clip is used only before contact (no damage numbers, no blood).
- Overlays that spilled a few frames over a cut broke assemble_chess's fades (negative start); they are now
  snapped to the cut.
- Spanish: the Castilian [θ] and "Wayas" for Wallace (see "Spanish voice").

## Historical notes and calls

- Lanark, May 1297: Wallace's "first definitely known act" is killing William de Heselrig, the English
  sheriff of Lanark (Wikipedia, William Wallace). "Scotland rises" is a fair summary: risings by Moray in
  the north and others happened that summer, but they were not all caused by Lanark; the VO keeps it short.
- Stirling Bridge, 11 September 1297: Wallace and Andrew Moray waited at the foot of the Abbey Craig; the
  bridge was so narrow "a pair of horsemen could scarcely and with difficulty cross at the same time"
  (Guisborough, quoted by HES BTL28). The Scots attacked once "as many had crossed as they could deal
  with": Cressingham's vanguard was across, the main and rear battles were not (HES). The VO says "until the
  English vanguard is across" (not "half the army", which is only what English writers claimed).
  The ground at the bridgehead was "flat and soft" (HES), shown as soft green ground. Moray was badly
  wounded and died before the end of 1297 (HES; Wikipedia).
- The bridge's exact form is unknown; shown as a long narrow timber bridge on trestles. Stirling Castle
  in 1297 is shown as a plain stone fortress on its crag (the Renaissance palace is later).
- No flags at Stirling Bridge: HES mentions only that "the King's and the Earl's standard bearers were
  amongst the first across". Surrey's arms (chequy gold and blue) would read as the game's blue side, so no
  English flag is shown there.
- Knighted and Guardian: Wallace was knighted toward the end of 1297 at the Kirk o' the Forest, Selkirk,
  probably by one of the earls of Carrick, Strathearn or Lennox, and he and Moray acted as Guardians in
  the name of King John Balliol (Wikipedia). The knighting earl is unknown, so he is shown as an older
  nobleman in a plain surcoat with no arms.
- Falkirk, 22 July 1298: Edward I was there in person. Archers, crossbowmen and slingers shot the
  schiltrons, and then horse and foot attacked: "the schiltrons broke and scattered" (Wikipedia, Battle of
  Falkirk). "Ten months later" = September 1297 to July 1298. Wallace resigned as Guardian by
  September/December 1298 (sources differ on the month; not in the VO).
- "He fights on for seven years": 1298-1305. Part of it was diplomacy (France, Philip IV's letter of 7 Nov
  1300) and by 1304 he was fighting again (Happrew, Earnside) (Wikipedia). "Fights on" covers both.
- Capture, 1305: John de Menteith, "a Scottish knight loyal to Edward, turned Wallace over to English
  soldiers at Robroyston, near Glasgow" (Wikipedia). The day is given as 3 or 5 August in different
  sources, so no day is said.
- Trial and execution: tried for treason at Westminster Hall; his defence was that he had "never sworn
  allegiance to Edward"; "following the trial, on 23 August 1305" he was taken to Smithfield and executed
  by hanging, drawing and quartering (Wikipedia). The VO says only "executed that same day", and the
  picture cuts to black: no scaffold, no gallows, no blood.
- After: Robert the Bruce was crowned in 1306 and won at Bannockburn in 1314, nine years after Wallace's
  death; the shot is the Bannockburn short's royal banner (Bruce was king by then, so the Lion Rampant is
  correct there).
- Braveheart's inventions avoided in the pictures (Wikipedia, Braveheart): the belted plaid was "not
  introduced until the 16th century"; the woad face paint is "1,000 years too late" (Traquair); Isabella
  of France "was a child living in France" at the time of Falkirk, and the romance is "based neither on
  history nor Blind Harry". The film also leaves the bridge out of Stirling Bridge and Moray out of the
  battle; our cut shows both.
- Heraldry:
  - Wallace's own seal (on the Lübeck letter, 11 October 1297) names his father as Alan Wallace and
    bears an archer's bow (Wikipedia). No arms of his are recorded from his lifetime (arms shown for him in later armorials are
    later attributions, not checked here), so he wears a plain surcoat and carries no banner.
  - The Lion Rampant is the royal arms; in 1297 the king (John Balliol) was a prisoner of Edward, so it is
    not shown on Wallace or at his battles. It appears only at Bannockburn (Bruce's royal banner) and as
    the game's Scotland banner in the gameplay.
  - England: three gold lions on red were the royal arms from Richard I, so Edward I's banner at Falkirk is
    correct.
  - No saltire flags: the first order to wear a white saltire as a field sign is from 1385 (Wikipedia, Flag
    of Scotland).
- Gameplay: the game's in-game sprites (Scotland blue, England red) are the game's style, not history; the
  tag says GAMEPLAY.

## Spanish voice

Probed before writing a line (`probe_es.py`, `phones_es.py`; ~/voice/out_es_probe on the Spark):

- Engine: Chatterbox Multilingual (`ChatterboxMultilingualTTS`, `language_id="es"`, same package as the EN
  narrator; weights `t3_mtl23ls_v2`). Verified with Whisper large-v3 in Spanish (faster-whisper) and an IPA
  phoneme recogniser (wav2vec2-lv-60-espeak-cv-ft) for the accent.
- Round 1 (references: the EN narrator's grave s24 half; Kokoro `em_alex` / `em_santa` seeds): every take was
  detected as Spanish (p 0.98-1.00) and transcribed word-perfect, but Kokoro's Spanish phonemises with espeak
  "es", which is Castilian: "Escocia" -> eskˈoθja, "traición" -> tɾaiθjˈon. Those seeds (and plain Kokoro)
  carry the Spain "th" (distinción), ruled out by the brief. Spanish "ll" also turned "Wallace" into "Wayas".
- Round 2: seeds re-made with espeak "es-419" (seseo: eskˈosja); names respelled for the TTS (Uálas, chérif,
  Ándru Múrei, Stírling, Lánark, Fálkirk, Bánokbern, Roberto Brus). The phoneme recogniser separates the
  calibration cleanly (Kokoro "es": [θ] in diez/destrozan/lanceros/Escocia; "es-419": none). Chatterbox with
  the `em_santa` seed still produced [θ] in most takes (rejected); with the EN narrator's grave reference and
  the es-419 `em_alex` seed, [θ] only now and then (filtered per take), no English [ɹ]/[ə]/[æ], seseo, taps
  and the soft b/d/g of native Spanish.
- Choice: the EN narrator's own voice (grave reference) speaking Spanish, so both cuts have the same narrator;
  the es-419 `em_alex` seed is the fallback reference. Each line: 4 takes per reference, ranked on the large-v3
  match, zero [θ] and zero English-accent phones, then pitch and pace (`make_vo_wallace_es.py`).

## ES v2 (2026-10-18): new site, campaign live

The site moved to medieval-ages.pages.dev (the end card's CTA now says so; github.io only redirects), and the
full game, campaign included, is now playable there. The Spanish cut was re-rendered as
`es/medieval_ages_wallace_es_9x16_v2.mp4` (`render_wallace.py es --suffix _v2`) with only these changes: the CTA
URL; the end-card tagline "Ya disponible en tu navegador: / la campaña de Stirling Bridge." (was "Próximamente:");
and l12, "Ahora te toca a ti: guía a Wallace en el puente de Stirling." (was "Próximamente: guía a Wallace en el
puente de Stirling.", new take pinned in make_vo_wallace_es.py) with its subtitle. Every other line, shot and
caption is unchanged. The English cut was already posted and is untouched.
