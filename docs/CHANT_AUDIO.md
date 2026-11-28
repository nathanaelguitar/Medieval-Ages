# Monastery chant audio

Owner idea (2026-11-22): when you walk up to a monastery the monks start chanting. Owner decisions the same day:
chant is ONLY at monasteries (the healing stations), low, loopable, fading in and out with distance; no singing
when units are hired, selected or marching (it would clash with the in-game sound). Teutonic flavour: the
monastery can also sing "Christ ist erstanden" and a Te Deum.

Status: candidate clips only, in `art/source/chant/`. Not wired into the game.

## Decision: our own synthesis, no third-party audio

Chant melodies and Latin/German texts of this age are public domain; every existing RECORDING is copyrighted
(and every modern engraving may be). So the audio has to be ours. The chosen route is classic synthesis written
for this repo (`art/pipeline/chant_synth.py`, numpy + scipy only):

- voice: additive source-filter (glottal harmonics shaped by three vowel formants, vibrato, breath, consonant
  noise bursts), 4-7 detuned/offset voices per clip for the choir effect;
- church: a procedurally generated stone-church impulse response (early reflections + a tail that decays faster
  at high frequencies); the loop wraps the reverb tail onto the start, so loops are seamless by construction;
- no samples, no soundfonts, no neural model, no recorded impulse response, no recorded chant: nothing to license.

numpy and scipy are BSD-3-Clause (the code that runs; they contribute no audio). The scripts and clips are ours.

## Licence checks (every route considered)

| Route | Result | Used |
|---|---|---|
| Own formant/choir synthesis + procedural reverb (numpy/scipy) | No third-party material. Fully ours, commercial use fine. | YES |
| MusicGen weights (facebook/musicgen-*) | Model card license `cc-by-nc-4.0` (checked on the Hugging Face API 2026-11-22). Non-commercial: NOT usable in a paid game. | no |
| Stable Audio Open 1.0 | HF license field `other`, name `stable-audio-community` (Stability AI Community License). Gated on registration. As I remember it, commercial use is free below roughly US$1M annual revenue and needs an enterprise licence above that; the text was NOT read in full here, so confirm before relying on it. Also text-to-audio, poor at sung Latin. | no (untested) |
| ACE-Step v1 3.5B | HF card `apache-2.0` (checked). Permissive on paper, but it is a pop-music generator; a sung-Latin male chant is unlikely and training-data provenance is not documented. Not tried. | no (possible later experiment) |
| YuE (s1 7B) | HF card `apache-2.0` (checked). Lyric-to-song model for pop vocals, same caveats. Not tried. | no |
| Gemini TTS custom designed voices (existing pipeline: `~/voice/gemini_battlecries.py`, engine `design`, gemini-3.8-flash-tts) | Free tier is 10 requests per model per day and the owner's budget rule is free tiers only. It is a speech model: it speaks Latin, it does not sing a melody. Prebuilt voices (Charon etc.) stay off-limits by the owner rule. Not used. | no |
| FluidSynth + free soundfont | The Spark has `libfluidsynth3` and `TimGM6mb.sf2` (MuseScore; GPL-2.0 as packaged by Debian, not re-verified). GM "choir aahs" at 6 MB sounds like a toy and a GPL soundfont would need care when bundled. No fluidsynth CLI is installed. | no |
| DiffSinger / OpenUtau voicebanks | Licence differs per voicebank and many are non-commercial or credit-restricted; each would need its own audit. | no |
| Convolution IRs (OpenAIR, EchoThief) | Licences differ per impulse response (OpenAIR mixes CC-BY, CC-BY-SA and non-commercial; attribution/sharing terms to be checked per file). Avoided: our IR is generated. | no |
| Gregorio / GregoBase GABC data | The Gregorio software is GPLv3 with OFL fonts (checked: its `COPYING.md`). GregoBase scores carry per-score terms; I could not retrieve a licence statement for them, so NO GABC was used. | no |
| Existing recordings of any chant | Copyrighted. Never used, not even as a reference signal. | no |

## Sources for the melodies and texts

- Christ ist erstanden: pitches and rhythm of the first stanza follow the melody printed in the Evangelisches
  Gesangbuch 99 version as given in LilyPond on Wikibooks ("Liederbuch/ Christ ist erstanden"). The melody is
  from Salzburg 1160 / Klosterneuburg 1325 / Tegernsee 15th c. (public domain); only the notes were read, not
  the engraving or the Wikibooks text. Sung in a Middle High German spelling ("Crist ist erstanden von der
  marter alle, des sul wir alle vro sin, Crist wil unser troest sin, Kyrieleis"); the spelling and the pronunciation
  are ours and worth a medievalist's glance.
- Wikipedia (de/en "Christ ist erstanden", checked 2026-11-22): oldest surviving liturgical song in German, near
  Victimae paschali laudes (Wipo); Wigand of Marburg's chronicle (Latin) says the Order's army sang it after Kaunas
  castle fell in 1362; William Urban says the Order sang it as "their anthem" before Grunwald 1410.
- IMPORTANT correction of the brief: the "Alle wollen wir froh sein, alle Heiden sind gestraft" victory verse is NOT
  attested. Wigand's text is Latin; the German words are a conjecture by Theodor Hirsch ("wir alle wellen vrolich
  sin, di heiden sint in allem pin"). The clip uses only the real first stanza and the Kyrieleis. Recommend not
  adding the "heathens" verse to the game.
- Salve Regina: own simplified transcription after the simple tone, mode V colour. Text public domain. A scholar or
  GregoBase/Liber Usualis check is needed before any credit line says "Salve Regina, simple tone".
- Kyrie: our own modal arrangement on the ninefold Kyrie text; not a catalogued Kyrie.
- Te Deum laudamus: public-domain 4th-century text on a simple recitation formula (rising intonation, tenor on A,
  mediant, cadence). NOT the Solemn Te Deum melody; no PD source for that was retrievable in this pass.

## Clips (`art/source/chant/`)

Every clip: 44.1 kHz stereo, one static gain to about -23 LUFS integrated, limiter at -1 dBFS true-peak-ish, loop WAV
(seamless), a 1.5 s fade-in/out WAV, OGG (Vorbis q4) of each, MP3 of the loop for the picker. Generated by
`art/pipeline/chant_make.sh` (Spark: `~/wt/chant`).

| Clip | What |
|---|---|
| a_monks_unison | six monks, Salve Regina, slow unison, big stone church |
| b_drone_unison | four monks (Kyrie) over a three-part D drone, church |
| c_muffled_far | the chant heard from outside the walls: mono, dark, far reverb, slow level breathing |
| d_christ_erstanden | Christ ist erstanden (Middle High German), seven men in unison, church (Teutonic) |
| e_te_deum | Te Deum laudamus, six men, monastery interior (Teutonic arrival chant) |

Repo holds the OGG (loop + fade) and the picker MP3 of each; the lossless loop/fade WAVs (about 8 MB each) stay on the
Spark in `~/wt/chant/out` and regenerate with `chant_make.sh` (about 1 minute). The picker page is built by
`art/pipeline/chant_picker.py`. Loop lengths: a 44 s, b 48 s, c 40 s, d 52 s, e 64 s. Loops are seamless by construction
(reverb tail folded onto the start); the chant ends before the loop point, so each repeat has a few seconds of
decaying reverb and near silence, like a real nave between verses. Final measurement: -23.0 LUFS integrated each,
sample peaks about -10 dBFS.

Caveat: these are formant-synthesised voices. They were checked for loudness, seams and clipping by measurement, not by
ear, so how convincing the choir sounds is the owner's call (the picker is for that).

Dropped on the owner's instruction: a hire/select cantor phrase, an army-arrival greeting, and any marching or
battle-song version.

## Wiring notes for later (not done)

Loop the file while the player (or an army) is within the monastery radius; fade gain with distance (the clip is
already -23 LUFS, so scale down from there: the owner wants it low). Use `c_muffled_far` beyond the walls and cross-fade
to a/b/d/e inside. Pick the Teutonic clips when the monastery belongs to the Teutonic civ. Play OGG in the web build
(seamless loop via an AudioBufferSource) and the WAV or OGG in native.

## Logic Pro route (owner 2026-11-22: male voices only, try Logic's own sound library)

Status: MIDI ready, audio NOT yet rendered (needs two manual steps, below). The synthesised clips above are all male
already and stay as the fallback.

### Licence (Apple Logic Pro Software License Agreement, read from this Mac)

Source: `/Applications/Logic Pro X.app/Contents/Resources/Logic Pro License Agreement.pdf` (Logic Pro 10.6.3, form
EA1734). Apple's web copy (https://www.apple.com/legal/sla/) is a product picker and could not be fetched here; check the
current Logic Pro 11 agreement there before shipping. Clause 2.C "Sample Content":

> "Except as otherwise provided, all Sample Content included in the Apple Software may be used on a royalty-free basis
> to create your own original soundtracks for your film, video and audio projects. You may broadcast and/or distribute
> your own soundtracks that were created using the Sample Content, however, individual Sample Content assets may not be
> commercially or otherwise distributed on a standalone basis, nor may they be repackaged in whole or in part as audio
> samples, clipart, music beds, sound effects, sound files, sound libraries, stock animation, or similar assets."

("Sample Content" explicitly includes audio loops, built-in sound files, impulse responses, samples, sound sets.)

Assessment: a chant we perform and render from the sampled choir instruments is "your own original soundtrack", and the
agreement allows royalty-free distribution of it. Risk points: (1) the text names "film, video and audio projects"; a
game is not listed, so a game soundtrack is the natural reading but not explicit; (2) our clip is a bare looping sound
file of mostly one sampled voice type, which sits close to the banned "music beds / sound files" repackaging if someone
extracts it from the game. Verdict: probably fine to ship inside the game as part of its soundtrack, not certain. FLAG
FOR THE OWNER: if the Logic clips win the A/B, send Apple a one-line question (or accept the small risk). Never publish
the clips (or the sampler files under `/Library/Application Support/Logic/`) as a standalone download or asset pack. The
synthesised clips have no such question.

### What the Logic MCP can and cannot do (probed 2026-11-22)

Can: launch/open/save/close projects, set tempo, add default instrument tracks, send live MIDI, insert a plug-in by name,
mixer levels; `bounce` only opens the dialog. Cannot: load a library patch, import a .mid, write regions, press OK in the
bounce dialog. Launching Logic re-opened the owner's `Podcast_Jeff`, so nothing was created in Logic.

### Route actually used: offline render of Logic's male choir samples

Logic's "Choir Male" multisamples are plain WAV files with loop points and the root note in the file name
(`/Library/Application Support/Logic/Alchemy Samples/Vocals/Choir/Choir Male {Ah,Eh,Ee,Oh,Oo,Mm} {ff,pp}N/`, roots F1..F3
every minor third, Logic octave naming so F1 = MIDI 41). No EXS parsing was needed. `art/pipeline/chant_render_logic.py`
plays the melodies from `chant_synth.py` through them: per note it picks the vowel of the syllable, the nearest root,
resamples to pitch, holds the sustain on the file's own loop with a crossfade, raised-cosine attack/release, three unison
layers (different takes) plus one an octave lower, humanised timing/pitch/level, the D drone on the Kyrie, then the same
procedural church reverb, folded onto the loop start. `chant_make.sh` (with `SKIP_SYNTH=1`) does loudness/loops/OGG/MP3.
Output: `art/source/chant/<clip>_logic_{loop,fade}.ogg` and `<clip>_logic_loop.mp3`. Loops: a 44 s, b 77 s, c 49 s,
d 53 s, e 64 s (b is longer than the synthesised one because the full Kyrie now fits). Measured only (no listening):
-23.0 LUFS, true peak -7 to -10 dBFS, no NaN, seam jump under 0.01, tail decays to silence before the loop end.

Licence handling: the samples are used in place or as a temporary private copy on the Spark (deleted afterwards); no
sample, converted instrument or SFZ is in the repo or in any artifact, only the finished performances (clause 2.C above).
Caveat: single-voice-type ensemble samples resampled by up to a few semitones, so formants shift slightly; the first
render is a starting point for the owner's ears.

Render on the Spark only (`spark-claim -m 16 -- python3 chant_render_logic.py out` with `CHOIR_DIR` pointing at a private
copy of the Choir Male folders): 13 s wall, peak RSS 0.97 GB. Never run it on the Mac.

MIDI: `art/source/chant/midi/*.mid` (from `art/pipeline/chant_midi.py`, same notes and tempos as `chant_synth.py`, lightly
humanised, files named `<clip>_logic.mid`).

### Second render (owner: first Logic render was too choral / pad-like), `chant_render_plain.py`

Rules followed: free rhythm (syllables 0.35-0.6 s, accented 0.75-1.3 s, finals 1.6-2.8 s, 0.6-1.2 s breaths, short phrases
merged to 5-11 s), six singers in unison as two half-choirs (+-13 % pan, 12 ms Haas), no octave layer, no vibrato added,
each note is the sample's sustain loop (random loop offset, no re-triggered attack) joined by 80-150 ms power
crossfades, 120 ms attack only at phrase starts, consonant noise at -32 dB, breath bed, +-6 cent detune per singer,
slow drift, +-20 ms scatter, 2.3 kHz warm low-pass, church IR RT60 5.8/5.0/2.0 s, 30 ms pre-delay, 30 % wet; far clip
mono, 2.5 kHz low-pass, 80 % wet, +-2 dB 0.1 Hz breathing; chant ends, then 3 s rest before the loop point; Kyrie has a
-30 dB D drone. Loops: a 22 s, b 34 s, c 23 s, d 31 s, e 35 s.

Measurements (`chant_check.py`, pyin on the dry render, numbers in `art/source/chant/neon_critiques/measurements_round1.txt`):
pitch within 20 cents of the planned melody for 100 % of tracked notes (mean |error| 3.6-5.8 cents, pyin resolution about
10 cents); vibrato 3.5-7 Hz median 0-2.5 cents (max 2.7); note lengths 0.45-0.54 s short, 0.95-1.19 s accented,
2.3-2.4 s final; deepest dip inside phrases -7 to -18 dB (no silent gaps, the deepest are consonant gaps); centroid
967-1366 Hz (target 700-1500); short-term level range 8.5-12.6 dB (target 6-10; d and e a little wide); -23 LUFS.

NOT done / limits: the Gemini Neon listening loop (agy returned 429 quota, resets in about 2.4 h; log in
`neon_critiques/neon_attempt_quota.log`, rerun with `art/pipeline/chant_neon_listen.sh`), so no Neon rating exists and
no clip has been heard by anyone. The melodies are NOT verified against the Vatican edition (Salve Regina, Kyrie and the
Te Deum recitation are our own arrangements; GregoBase's simple-tone score has no stated licence and was not used;
the Solemn Te Deum was not transcribed). Christ ist erstanden is the EG 99 melody but spans a ninth, wider than an octave.
The singer formant scale (+-3 %) was not implemented (needs a formant shifter); singer variety comes from different
ensemble takes, loop offsets and detune. The samples are ensemble recordings, so a trace of choir blend remains.

### Owner's own recording of Christ ist erstanden (2026-11-22)

`art/source/chant/owner/christ_ist_erstanden_owner.m4a` (Opus, 48 kHz stereo, 64.8 s; tagged lyrics: the first stanza,
Kyrieleis, then "Wär er nicht erstanden ... Halleluja"). Processed like the others as `d_owner_christ_erstanden_*` (loop
and fade OGG, loop MP3): -23 LUFS (limiter at -1 dBFS), +1.5 s of silence appended (the file already decays to silence at
its end, so the loop has about 3 s of rest) and a 0.25 s fade-in. The loop is simply the recording repeated, not a
reverb-folded seamless loop.

Licence: Made by the owner under his paid plan, 2026-11-22; no tool name in player-facing text.

Measured (`chant_owner_analyse.py`, `neon_critiques/owner_recording_measurements.txt`): voiced 82 % of frames; f0 median
117 Hz, 5-95 % range 24 semitones (a wide range, or a low drone/octave doubling confusing the tracker); vibrato 3.5-7 Hz
on voiced runs over 1 s: median 3.7 cents, p90 18, max 30 (so some runs have audible vibrato, unlike our renders);
alignment of its pitch track to the EG 99 first stanza fits best at -14 semitones with a 121 cents mean deviation per
step, a loose fit (the tracker is monophonic, so this says "same contour family", not "note perfect"); spectral centroid
1119 Hz; short-term level range 17.4 dB (our renders 8.5-12.6); crest 16.4 dB; only 1.8 % of the first 60 s is more than
20 dB below the median level (almost no breaths or gaps). The Neon comparison against our rendered d clip is pending
(agy quota 429, resets in about 2.3 h).

### Songs: made and candidates

Made (five clips, each in the picker): Salve Regina (a, far version c), Kyrie (b, with the soft drone), Christ ist
erstanden (d, plus the owner's recording), Te Deum (e). Candidates not yet made, each public domain as text and
plainchant (melodies would need the Vatican-edition check first): Pater noster, Dies irae, Veni Creator Spiritus,
Ave Maria. Pick any and the render takes about a minute.

### Owner's own recording of Kyrie eleison (2026-11-22)

`art/source/chant/owner/kyrie_eleison_owner.m4a` (Opus, 48 kHz stereo, 97.3 s; tagged Intro Kyrie x2, Chant Christe x2,
Response Kyrie). Processed as `b_owner_kyrie_eleison_*` (-23 LUFS, 0.25 s fade-in, last 1.8 s faded out because the file
did not decay to silence on its own, then 2.5 s of rest). The loop is a straight repeat. Licence: Made by the owner under his paid plan, 2026-11-22; no tool name in player-facing text.

Measured (`neon_critiques/owner_kyrie_measurements.txt`): voiced 87 %; f0 median 87 Hz, 5-95 % range 23.6 semitones;
vibrato 3.5-7 Hz on runs over 1 s median 3.7 cents, p90 15, max 20; pitch track fits our Kyrie arrangement loosely
(-14 semitones, 140 cents mean per step; the melodies differ, so this says little); centroid 1112 Hz; short-term level
range 11.2 dB; crest 15.2 dB; 2.7 % of the first 60 s more than 20 dB under the median. Neon comparison pending (agy quota).

### In-game use of the owner recordings (proposal)

Both are long single performances (65 s and 97 s), so do not loop them back to back. Play one full pass per approach,
then 3-5 s of rest (the files already end in a tail; add the rest with a timer, not silence baked into the file), then
the next pass (alternate with the other clip or the rendered ones so it never feels like one loop). Fade gain with
distance as planned (the clips are -23 LUFS; the slider in the picker shows the intended range); start the clip at its
beginning when the player enters the radius, fade out over 1.5 s when leaving and remember nothing (restart next time).
Which suits what: Christ ist erstanden (65 s, singing from the first second, Teutonic flavour) for "arrive at a
monastery" (a Teutonic army) because its start is a clear moment; the Kyrie (97 s, quieter first second, steady and
meditative) for ambient near the walls, where a long unobtrusive piece fits. Our rendered short loops remain the cheap
default for any monastery that is not the arrival moment.

### Owner's own recording of Custodi hanc domum (2026-11-22)

`art/source/chant/owner/custodi_hanc_domum_owner.m4a` (AAC 112 kb/s, 48 kHz stereo, 163.6 s, 2.3 MB; the owner's 31 MB WAV is
not in the repo, the tool tag was stripped). 'Custodi hanc domum' = 'Guard this house' (Latin, a house blessing, probably an
original text). Licence: Made by the owner under his paid plan, 2026-11-22; no tool name in player-facing text.

Measured (`neon_critiques/owner_custodi_measurements.txt`, `chant_owner_analyse.py` + `chant_structure.py`): voiced 78 %;
f0 median 88 Hz, 5-95 % 26 semitones; vibrato median 3.5 cents, p90 19.8, max 57; centroid 1291 Hz; short-term level
range 11.4 dB; crest 17.2 dB; 2.3 % of the first 60 s more than 20 dB below the median.

Structure: 1.3 s of silence, then 0-10 s a higher voice (f0 about 176 Hz, quieter, -14 dB under the body); the low
unison (88 Hz) enters at about 10 s and carries to the end, with a louder passage at 20-110 s and a higher-pitched
episode at 120-130 s (f0 94 Hz median, only 38 % voiced: fewer clean tones). Phrase pauses (6 dB or deeper dips) at 8,
16, 27, 61, 70, 117, 145, 149, 154 s; no silence of 1.2 s or more after the start. Section changes by timbre at 18, 42,
90, 98, 112, 133, 145, 154 s. THE ENDING: it does not end, it is cut: the last second is at -15 dB under the body and
the file stops at 163.5 s. The full version therefore gets a 1.8 s fade-out.

Clips (`chant_owner_make.sh`): `f_owner_custodi_hanc_domum_*`. full (-23 LUFS, leading silence trimmed to 0.15 s, 0.25 s
fade-in, 1.8 s fade-out, 2.5 s rest, 165 s), near loop (47.2 s, source 70.4-117.6 s: both ends on phrase pauses 12-13 dB
down, level mismatch 0.15 dB, chroma correlation 0.91 between the start and the end; a 1.2 s equal-power cross-fade of the
material after the end under the head, so the join is continuous: step at the seam 546 against a typical 115 and a
maximum of 2541), 1.5 s fade version, OGG and MP3. The alternative 61 s passage (30.1-91.3 s, chroma 0.93) is the one to
use if a longer loop is wanted.

### Owner's own recording of Ave, mater, lumen pacis (2026-11-22)

`art/source/chant/owner/ave_mater_lumen_pacis_owner.m4a` (Opus, 127.6 s, 2.1 MB; tool tag removed, tagged lyrics kept:
'Ave, mater, lumen pacis, Mane nobiscum'). An original Latin hymn. Never processed before (the earlier agent was
stopped); processed now like Custodi, clips `g_owner_ave_mater_lumen_pacis_*`. Licence: Made by the owner under his paid plan, 2026-11-22; no tool name in player-facing text.

Measured (`neon_critiques/owner_ave_measurements.txt`): voiced 83 %; f0 median 88 Hz, 5-95 % 24.1 semitones; vibrato
median 4.8 cents, p90 23, max 35; centroid 941 Hz (darker than Custodi's 1291); short-term level range 13.3 dB; crest
17.1 dB; 2.8 % of the first 60 s more than 20 dB below the median.

Structure: no silence of 1.2 s anywhere. 0-10 s a higher voice (178 Hz), the low unison from 10 s; a real pause at 41.6 s
(34 dB deep dip, the one hard break), higher voices again at 20-40 s (f0 130-170 Hz) and a brighter bar at 70-80 s. Section
changes at 11, 20, 33, 42, 56, 65, 100, 108, 117 s. THE ENDING: it ends properly, decaying to -26 dB under the body in the
last second (-30 dB in the last 0.5 s), so the full version has no extra fade. Near loop: 49.1 s from 19.25-68.36 s (both
ends on phrase pauses at -10 dB, level mismatch 0.4 dB, chroma 0.92), 1.2 s cross-fade, the same recipe. Alternative:
19.25-101.6 s (82 s, chroma 0.99) if one long ambient is wanted.

### The four owner recordings and a combined in-game proposal

Made so far: Christ ist erstanden (65 s, d_owner_christ_erstanden), Kyrie eleison (97 s, b_owner_kyrie_eleison), Ave,
mater, lumen pacis (128 s, g_owner_ave_mater_lumen_pacis), Custodi hanc domum (164 s, f_owner_custodi_hanc_domum).
All four were made by the owner (licence line above), they are all one low male unison around 88 Hz with a higher
voice in the opening seconds, so they sit together without clashing in pitch.

Where each plays:
- Arrival at a monastery: the two with a clear start moment, Christ ist erstanden (Teutonic army, sings from the first
  second) and Ave, mater, lumen pacis (a soft opening with one higher voice in the first 10 s). Play the full version once.
- Ambient near the walls: the near loops, Custodi hanc domum first (steady, 47 s, no climax: it reads as a house at
  prayer), Kyrie eleison as the second, Ave's near loop third.
- Night / rest: Custodi full or its 61 s loop, at a lower gain than the day (about -6 dB under the slider's default) and
  with the high-pitched passages left out (play from 10 s to 110 s; the 120-130 s episode is the brightest). 'Guard this
  house' is the right text for a rest building.
- Relics / blessing: Ave, mater, lumen pacis full, played once when the relic is acquired or the building is blessed
  (it ends on a real tail, so it can stop on its own without a fade).

Alternation scheme so it never reads as one loop: keep a per-monastery playlist of the four near loops and pick the
next at random but never the one just played and never the same one twice within the last two picks (a no-repeat-in-2
shuffle). Join them with 3-5 s of rest (a timer, not silence in the file), start each at a random one of its phrase
pauses (the dip times listed above) instead of always at its beginning, shift the playback rate by a random +-2 % per
play, and swap the order after every full pass. Once per about 10 passes substitute a full piece for a loop. The
rendered short loops (a, b, c, d, e) remain the default for monasteries that are not special.

## Wired in the game (2026-11-27, queue item 47)

`ios/WebGame/chant.js` uses the existing WebAudio path (`initAudio`, `loadBank`, `BANK`,
`audioGateG`) and is packed by `art/pipeline/pack_chant.py` into
`ios/WebGame/audio/chant_bank.js`. The tick runs from `PE_RENC.tick`, so it exists only in the
roam world, where the map monasteries are.

- Files: the four loop recordings named for this item, `a_monks_unison_loop.ogg`,
  `a_monks_unison_logic_loop.ogg`, `b_drone_unison_loop.ogg` and
  `b_drone_unison_logic_loop.ogg`. One pass per play; no-repeat-in-2 shuffle.
- Determinism: every draw is a pure hash of the world seed (`PE_WINDOW.state().seed`), the
  neighbouring monastery (its encounter id, or its global cell) and the pass number. There is
  no `Math.random` in the selection, so a replay of the same game state hears the same chant.
- Full-piece substitution: the first at pass 10, then 8 to 12 passes apart
  (`PE_CHANT.K.subEvery/subJitter`). That pass plays the longest render of a piece other than
  the one just heard, from its start at playback rate 1.0. The bank holds only the four loop
  files, so the longest renders available are the 44 s `a` and 48 s `b` main mixes; the true
  full recordings listed above are not packed. No key outside `audio/chant_bank.js` is used.
- Distance: measured from the monastery walls (centre distance minus half the 3x3 footprint).
  Full gain within 3 tiles, silent beyond 16 tiles, smoothstep between; the gain moves over
  1.1 s, so leaving fades instead of cutting. Peak gain 0.20 on top of the Sound slider.
- Rest: 3-5 s between plays (`PE_CHANT.K.restMin/restMax`), playback rate +-2%.
- Gating: only team 0 units that are alive, out of a garrison and not `hired` or `conscript`;
  enemies never count. Hired mercenaries and monks are tagged in `roamenc.js hire()`.
- Not wired yet: `c_muffled_far`, the Teutonic `d`/`e` clips and the owner near loops
  (`b_owner_kyrie_eleison`, `d_owner_christ_erstanden`, `f_owner_custodi_hanc_domum`,
  `g_owner_ave_mater_lumen_pacis`). No monastery in the world carries a Teutonic civ flag yet.
- Day/night gain variants: NOT added. The game has no day/night state to read. `roam.js`,
  `window.js` and `chant.js` carry no time-of-day flag, and the warm light in the `index.html`
  render() is a constant afternoon grade. The "Village at Dusk" pieces in `index.html` are
  music track names, not a world state. Inventing a clock would be a new system, so the gain
  stays one value until a world clock exists.
