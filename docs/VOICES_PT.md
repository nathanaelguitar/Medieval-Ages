# Portuguese voices for the Portuguese civ and the Arcabuzeiro (voice_pt)

Status: bank built, **inert**. No civ declares `voice:['pt','pt']` and neither the Portuguese civ nor the Arcabuzeiro exists in `index.html`
(art comes later). The only `index.html` change is `'pt'` in the Spanish-UI branch of `voice()` next to fr/es/de.

## Bank (`ios/WebGame/audio/voice_pt_bank.js`, `window.PE_AUDIO["voice_pt"]`, 58 clips, ~5.5 MB)
| key | lines | clips |
| --- | --- | --- |
| `soldier_pt_select` | Meu senhor! / Pronto! / Mandai! ("Senhor!" dropped by the owner) | 3 |
| `soldier_pt_attack` | 9 cries, one clip each, owner's picks (table below) | 9 |
| `vill_m_pt_*`, `vill_f_pt_*` select | Senhor? / Que mandais? / Meu senhor? / Sim? | 4 each |
| ack | Sim, senhor. / De bom grado. / Às vossas ordens. / Assim farei, senhor. / Já vou. / Como mandais. / Agora mesmo, senhor. / Será feito. | 16 each (2 per line) |
| work | Ao bosque. / Vou cortar lenha. / Aos campos. | 3 each |

Attack cries (Aljubarrota to the early Discoveries): Portugal! Portugal!, São Jorge!, Pelo rei!, Por Portugal!, Aviz!, Avante!, Matai-os!, Às armas!, Deus nos ajude!
Tables: `PT_VILL_LINES`, `PT_SOLDIER_LINES` in `art/pipeline/make_voices.py` (voices `vill_m_pt`, `vill_f_pt`, `soldier_pt`).
Sources: the national/royal cries at Aljubarrota (1385: "Portugal!", "São Jorge!" for the Portuguese, "Santiago!" for the Castilians; João I and the house of Aviz).
Modern spelling with period wording ("senhor", "mandai", "mandais"); old orthography would be misread by the TTS.

## Voices
Local: Chatterbox Multilingual `language_id="pt"`, seeds from Kokoro lang "p" (Brazilian phonemizer; no European Portuguese exists in Kokoro):
`vill_m_pt` pm_alex, `vill_f_pt` pf_dora, `soldier_pt` pm_santa (+ shout reference like the Spanish soldier).
Gemini (owner rule: only the CHARGED cries, only a custom designed voice, never prebuilt Charon): `soldier_pt` index 0,1,2,4,8 = Portugal! Portugal!, São Jorge!,
Pelo rei!, Aviz!, Deus nos ajude!. Designed voice "Portuguese soldier c. 1400" (gemini-3.8-flash-tts, lang pt-PT, id in `out_pt/gemini/soldier_pt_voice_id.txt`),
`CRY_STYLE` direction per cry (deep, hoarse, never shrill). 2 takes per cry (`g10`, `g11`). Plain cries and all calm lines stay local.

## Rerun (Spark; read ~/SPARK.md, Canopy ML research has priority: wait if a priority-0 claim exists or spark-status says NOT SAFE)
```
scp art/pipeline/{make_voices,gemini_battlecries,fix_voice_tails,check_voice_clips}.py spark:~/voice/
V=vill_m_pt,vill_f_pt,soldier_pt
ssh spark 'cd ~/voice && ~/bin/spark-claim -g -n "medieval pt voices" -d "pt seeds+gen+post" -m 12 -- bash -c "nice -n 10 venv/bin/python make_voices.py seeds gen --voices '$V' --out out_pt --good 3 --max-takes 10 && nice -n 10 venv/bin/python make_voices.py post --voices '$V' --out out_pt --no-f0"'
# a bad pick: add  --pick soldier_pt/attack/5=t2,t3  to post
ssh spark 'cd ~/voice && venv/bin/python fix_voice_tails.py --dir out_pt/game --voices '$V     # tails: cut ~10 ms before extra speech at a zero crossing, 8 ms fade, natural decay kept
# custom-voice cries (API key in ~/.openclaw/.env, never printed; stops on any 4xx/5xx; first call creates the designed voice once)
ssh spark 'cd ~/voice && venv/bin/python gemini_battlecries.py --voice soldier_pt --out out_pt --engine design --charged --start 10 --takes 2 --no-pick'
ssh spark 'cd ~/voice && venv/bin/python gemini_battlecries.py --voice soldier_pt --out out_pt --engine design --charged --no-gen --keep-local --picks 2 --pick-from g'
ssh spark 'cd ~/voice && venv/bin/python check_voice_clips.py --dir out_pt/game --voices '$V   # Whisper pt vs line: extra words, abrupt ends
rsync -a --delete --exclude candidates spark:~/voice/out_pt/ art/out/voice_pt/
python3 art/pipeline/pack_audio.py voice_pt art/out/voice_pt/game/voice_manifest.json   # -> audio/voice_pt_bank.js
python3 tests/test_voice_pt.py
```
`--keep-local` keeps the local Chatterbox clips of the cries that have no custom take; the local takes of charged cries stay in `game_local_attack/`.

## Picker
`python3 art/pipeline/cries_pick_pt_page.py art/out OUT_DIR` builds the private Artifact (template `art/source/cries_pick/picker_pt.tmpl.html`, db collection `criespick_pt`).
Read picks with ArtifactData `list` on `criespick_pt`: docs `pt_cry_<n>` (choice custom1|custom2|local|local2|want_gemini|none; n = cry order above) and
`pt_<voice>_<set>_<n>` (choice keep|drop; n = bank file number). `want_gemini` = render another custom take with `--only <index> --start 20`.

## Results (2026-11-20)
Whisper (pt) check of all 66 clips (before the picks): 0 failing (no extra words, no abrupt ends). Fixed during the run: vill_f select "Senhor?" and soldier "Avante!" re-picked
(misheard takes), the second custom "Deus nos ajude!" take dropped (heard "Teus nozachude"; kept in `game/dropped/`). "Às armas!" is heard by Whisper as "Azarmas" (natural liaison).

## Owner picks applied (2026-11-20, picker collection `criespick_pt`)
**Owner feedback: he finds the local Chatterbox Portuguese ACCENT BETTER than Gemini's custom voice. For any future Portuguese work prefer Chatterbox and do NOT spend more Gemini quota on Portuguese.**
Villagers: owner does not care and picked nothing, every villager clip unchanged.

Soldier attack (bank order = cry order, one clip per cry; `voice_cry_picks.json` beside the manifest):
| # | cry | source |
| --- | --- | --- |
| 1 | Portugal! Portugal! | custom voice take 1 (gemini/custom/soldier_pt_attack_0_g10.wav, raw, finished) |
| 2 | São Jorge! | local Chatterbox (game_local_attack/soldier_pt_attack_3.wav) |
| 3 | Pelo rei! | custom voice take 2 (custom/soldier_pt_attack_2_g11.wav, raw, finished) |
| 4 | Por Portugal! | local Chatterbox take 2 (attack_8.wav) |
| 5 | Aviz! | custom voice take 2 (custom/soldier_pt_attack_4_g11.wav, raw, finished) |
| 6 | Avante! | local Chatterbox take 2 (attack_12.wav) |
| 7 | Matai-os! | local Chatterbox (attack_13.wav) |
| 8 | Às armas! | local Chatterbox (attack_15.wav) |
| 9 | Deus nos ajude! | local Chatterbox (attack_17.wav) |

Soldier select: Meu senhor! (1), Pronto! (2), Mandai! (3, was 4); "Senhor!" dropped (game/dropped/).
Previous attack files + manifest: `art/out/voice_pt/game_before_picks/`; old attack files also in `game/dropped/old_*`.
Applied with `art/pipeline/apply_pt_picks.py` (raw takes: finish_clip + trim_fade_norm + 22.05 kHz mono PCM16, -3 dBFS, natural decay, 18 ms fade), then fix_voice_tails.py (0 of 12 changed)
and check_voice_clips.py (Whisper pt, tail check): 12 soldier clips, 0 failing. Whisper hears "Às armas!" as "Azarmas" (score 0.86, natural liaison). Bank 5.5 MB (< 6 MB).
