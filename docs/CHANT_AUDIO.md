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
