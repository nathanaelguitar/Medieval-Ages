# German voices for the Holy Roman Empire (voice_de)

Status: bank built, **inert**. No civ declares `voice:['de','de']` yet and the HRE civ / Doppelsoeldner unit do not exist in `index.html`.
Nothing here ships to the iPhone until the civ is added.

## What is in it
Three voices in `ios/WebGame/audio/voice_de_bank.js` (`window.PE_AUDIO["voice_de"]`), same sound keys as Spanish/French:

| key | used for |
| --- | --- |
| `soldier_de_select`, `soldier_de_attack` | every HRE soldier, including the Doppelsoeldner (two_hander_* art) |
| `vill_m_de_{select,ack,work}` | male villagers |
| `vill_f_de_{select,ack,work}` | female villagers |

Wording is Early New High German flavour (c. 1500, Landsknechte) in modern spelling: "Zu Befehl", "Wohlan", "Hie gut Kaiserlich!",
"Haut sie nieder!". Lines live in `art/pipeline/make_voices.py` (`DE_VILL_LINES`, `DE_SOLDIER_LINES`, voices `vill_m_de`, `vill_f_de`, `soldier_de`).

## Hooking it up later
`loadBank('voice_'+civ(0,'voice'))` already loads it: add `voice:['de','de']` to the HRE entry in `CIV`. `voice()` then plays
`<vill_m|vill_f|soldier>_de_<set>` (it also plays in Spanish UI language, like fr/es).

## How it is made
Chatterbox Multilingual (`language_id="de"`, MIT, Perth-watermarked). Kokoro has **no German voice**, so the seed is two-stage (`mtl_seed`):
Kokoro reads an English seed (bm_lewis / af_heart / am_onyx) -> `refs/<v>_seed_en.wav`; Chatterbox then renders the German `seed_text`
from it -> `refs/<v>_seed.wav`. The soldier's attack lines use the usual second-stage shout reference.
Whisper-small forced to German scores each take (it hears modern German, so judge by ear).

## Rerun (Spark; read ~/SPARK.md first, Canopy ML research has priority)
```
scp art/pipeline/make_voices.py spark:~/voice/make_voices.py
ssh spark 'cd ~/voice && ~/bin/spark-status'     # must say SAFE and show no priority-0 claim
ssh spark 'cd ~/voice && ~/bin/spark-claim -n "medieval voices" -d "HRE German voices" -m 12 -g -- bash -c "nice -n 10 venv/bin/python make_voices.py seeds gen --voices vill_m_de,vill_f_de,soldier_de --out out_de --good 3 --max-takes 10 && nice -n 10 venv/bin/python make_voices.py post --voices vill_m_de,vill_f_de,soldier_de --out out_de --no-f0"'
rsync -a --delete --exclude candidates spark:~/voice/out_de/ art/out/voice_de/
python3 art/pipeline/pack_audio.py voice_de art/out/voice_de/game/voice_manifest.json   # -> audio/voice_de_bank.js
python3 tests/test_voice_de.py                    # on the Spark: ~/bin/spark-claim -n "medieval voices" -d test -m 2 -- python3 tests/test_voice_de.py
```
Re-pick a take: add `--pick soldier_de/attack/0=t3,t7` to the `post` run. `art/out/voice_de/preview.html` lists every candidate.
To re-render one voice from scratch delete `out_de/refs/<v>_seed*.wav` and `out_de/candidates/<v>/`.

## The Teutonic Knight's Sassa cry (2026-11-27, queue item 48)
The Teutonic Knight hired at a monastery speaks his own line: one of the two Sassa takes the owner recorded, kept in
`art/out/voice_de/gemini/custom/` as `soldier_de_attack_8_g10.wav` and `soldier_de_attack_8_g11.wav`. The trimmed, picked
copy `soldier_de_attack_8_g11.wav` (24 kHz mono, 1.36 s, peak -1.8 dBFS) is the one in the bank; its envelope matches the
`soldier_de_attack` clip at index 8 of `voice_de_bank.js` (score 1.011 against 0.909 for the other take at a 1.1x stretch).

It ships as its own small bank, `ios/WebGame/audio/voice_teutonic_bank.js` (`window.PE_AUDIO["voice_teutonic"]`, key
`soldier_de_sassa`), packed from `art/out/voice_de/gemini/custom/teutonic_manifest.json`:

```
python3 art/pipeline/pack_audio.py voice_teutonic art/out/voice_de/gemini/custom/teutonic_manifest.json
```

`voice()` in `index.html` asks for `soldier_de_sassa` when a Teutonic Knight gets an attack order, for every civ, and falls
back to the civ's own line when the bank or the clip is missing. The take is German, not English, so it keeps playing in the
Spanish UI the way the French and German sets do. Every match start loads the bank (`loadBank('voice_teutonic')` in
`index.html` for skirmish and campaign, `roam.js` for the roam world, `village.js` and `save.js` for instances and restored
saves). The full German unit bank is unchanged: still 9 attack cries.

## War cries and tails (2026-11-20)
`soldier_de` / `soldier_es` attack cries are Gemini TTS takes (Charon) via `art/pipeline/gemini_battlecries.py` (local takes kept in `game_local_attack/`).
Free tier = 10 requests per model per day: the Sadachbia and designed-voice comparison takes resume after the reset
(`--engine prebuilt38 --gemini-voice Sadachbia`, `--engine design`). `fix_voice_tails.py` cleans trailing extra speech / abrupt ends; clips with no clean cut are dropped from the bank.

Owner picks (2026-11-20, `art/out/voice_*/game/voice_cry_picks.json` lists each clip's source): the German attack set is **9 cries** (Hie gut Kaiserlich!, Drauf Brüder!, Haut sie nieder!, Für den Kaiser!, Vorwärts!, Stecht sie nieder!, Zu den Waffen!, Gott mit uns!, Sassa!), the Spanish one 8. `vill_m_de_ack_6` was restored as-is (trailing extra word "her" runs into the line with no gap, so it could not be cut cleanly). Old attack files are in `game_before_picks/`.
