# Italian voices for the Italian civ, the Condottiero and the Genoese Crossbowman (voice_it)

Status: bank built, **inert**. No civ declares `voice:['it','it']` and neither the Italian civ nor its units exist in `index.html` (art comes later).
The only `index.html` change is `'it'` in the Spanish-UI branch of `voice()` next to fr/es/de/pt.
The owner picked on 2026-11-21 (see "Final attack cries"); the picks are applied and the bank is repacked.

## Bank (`ios/WebGame/audio/voice_it_bank.js`, `window.PE_AUDIO["voice_it"]`)
| key | lines | clips |
| --- | --- | --- |
| `soldier_it_select` | Mio signore! / Pronto! / Capitano! / Comandate! | 4 |
| `soldier_it_attack` | 12 cries (below), one picked clip each, in cry order | 12 |
| `vill_m_it_*`, `vill_f_it_*` select | Messere? / Che comandate? / Mio signore? / Sì? | 4 each |
| ack | Sì, messere. / Volentieri. / Agli ordini vostri. / Così farò, messere. / Vado subito. / Come comandate. / Subito, messere. / Sarà fatto. | 16 each (2 per line) |
| work | Al bosco. / Vado a tagliar legna. / Ai campi. | 3 each |

Attack cries (index = order in `IT_SOLDIER_LINES["attack"]`): 0 Avanti!, 1 San Giorgio! (patron of Genoa), 2 Per Genova!, 3 Viva San Marco! (Venice),
4 Per la Repubblica!, 5 Addosso!, 6 Ammazzateli!, 7 Alle armi!, 8 Dio lo vuole!, 9 Dio ci aiuti!, 10 Mira!, 11 Scoccate! (the last two for the crossbowmen).
Tables: `IT_VILL_LINES`, `IT_SOLDIER_LINES` in `art/pipeline/make_voices.py` (voices `vill_m_it`, `vill_f_it`, `soldier_it`).
Modern spelling with period wording ("messere", "comandate"); old orthography would be misread by the TTS.

## Voices
Local: Chatterbox Multilingual `language_id="it"`, seeds from Kokoro lang "i": `vill_m_it` im_nicola, `vill_f_it` if_sara, `soldier_it` im_nicola (+ shout reference like the other soldiers).
Gemini (owner rule: only the CHARGED cries, only a custom designed voice, never prebuilt Charon): `soldier_it` index 1,2,3,4,8,9
(San Giorgio!, Per Genova!, Viva San Marco!, Per la Repubblica!, Dio lo vuole!, Dio ci aiuti!). Designed voice "Italian condottiero/crossbowman c. 1400"
(gemini-3.8-flash-tts, lang it-IT, created once; id in `out_it/gemini/soldier_it_voice_id.txt`), `CRY_STYLE` direction per cry (deep, hoarse, never shrill).
2 takes per cry (`g10`, `g11`). Every cry is ALSO rendered locally (2 takes) so the owner can compare local vs custom per cry: the owner decides the Italian accent.

## Rerun (Spark; read ~/SPARK.md, Canopy ML research has priority: wait if a priority-0 claim exists or spark-status says NOT SAFE)
```
scp art/pipeline/{make_voices,gemini_battlecries,fix_voice_tails,check_voice_clips}.py spark:~/voice/
V=vill_m_it,vill_f_it,soldier_it
ssh spark 'cd ~/voice && ~/bin/spark-claim -g -n "medieval it voices" -d "it seeds+gen+post" -m 12 -- bash -c "nice -n 10 venv/bin/python make_voices.py seeds gen --voices '$V' --out out_it --good 3 --max-takes 10 && nice -n 10 venv/bin/python make_voices.py post --voices '$V' --out out_it --no-f0"'
ssh spark 'cd ~/voice && venv/bin/python gemini_battlecries.py --voice soldier_it --out out_it --engine design --charged --start 10 --takes 2 --no-pick'   # key in ~/.openclaw/.env, never printed; stops on any 4xx/5xx
ssh spark 'cd ~/voice && venv/bin/python gemini_battlecries.py --voice soldier_it --out out_it --engine design --charged --no-gen --keep-local --picks 2 --pick-from g'
ssh spark 'cd ~/voice && venv/bin/python fix_voice_tails.py --dir out_it/game --voices '$V'; venv/bin/python check_voice_clips.py --dir out_it/game --voices '$V
ssh spark 'cd ~/voice && venv/bin/python fix_voice_tails.py --dir out_it/game_local_attack --voices soldier_it; venv/bin/python check_voice_clips.py --dir out_it/game_local_attack --voices soldier_it'   # the local takes of the charged cries
rsync -a --delete --exclude candidates spark:~/voice/out_it/ art/out/voice_it/
python3 art/pipeline/pack_audio.py voice_it art/out/voice_it/game/voice_manifest.json   # -> audio/voice_it_bank.js
python3 tests/test_voice_it.py
```
Note: `game_local_attack/` keeps the local takes of every cry (files `soldier_it_attack_{2i+1,2i+2}` for cry i); the bank's charged cries hold the custom takes.
Misheard custom takes (Whisper heard "Teal of Wall-E", "Tio C'hai utile?") were moved to `game/dropped/` and out of the manifest: `soldier_it_attack_18` (Dio lo vuole! take 2) and `_20` (Dio ci aiuti! take 1).

## Picker
`python3 art/pipeline/cries_pick_it_page.py art/out OUT_DIR` builds the private Artifact (template `art/source/cries_pick/picker_it.tmpl.html`, db collection `criespick_it`).
Read picks with ArtifactData `list` on `criespick_it`: docs `it_cry_<n>` (n = 1..12 = cry order above; choice custom1|custom2|local|local2|want_gemini|none) and
`it_<voice>_<set>_<n>` (choice keep|drop; n = bank file number). Tapping a chosen button again unchooses it. `want_gemini` = render another custom take with `--only <index> --start 20`.
Applying the picks: `art/pipeline/apply_it_picks.py` (adapted from `apply_pt_picks.py`), then check again.

## Final attack cries (owner picks, applied 2026-11-21)
Bank order = cry order; one clip per cry. Select clips (soldier + villagers) and every villager set stay as they were (owner: keep the rest).
| # | cry | source |
| --- | --- | --- |
| 1 | Avanti! | local take 2 (Chatterbox) |
| 2 | San Giorgio! | custom voice, take 2 |
| 3 | Per Genova! | custom voice, take 1 |
| 4 | Viva San Marco! | custom voice, take 2 |
| 5 | Per la Repubblica! | custom voice, take 2 |
| 6 | Addosso! | local take 1 |
| 7 | Ammazzateli! | local take 2 |
| 8 | Alle armi! | local take 2 |
| 9 | Dio lo vuole! | custom voice, take 1 |
| 10 | Dio ci aiuti! | custom voice, take 1 |
| 11 | Mira! | local take 2 |
| 12 | Scoccate! | local take 2 |
Applied by `art/pipeline/apply_it_picks.py --out art/out/voice_it --picks art/pipeline/it_cry_picks.json` (rerunnable; backs up the unpicked
attack files + manifest in `game_before_picks/`, replaced files in `game/dropped/old_*`, writes `game/voice_cry_picks.json`), then
`check_voice_clips.py` on the soldier_it voice and `pack_audio.py voice_it`. The picked clips are copied as they are (already finished game-format files).

## Before the picks (2026-11-21)
Whisper (it) tail check of the 74 rendered clips: the only failure was `soldier_it_attack_18` (dropped, above); `_20` was dropped as well (score 0.73, misheard). The local takes in `game_local_attack/` were checked separately (see report in the session notes).
