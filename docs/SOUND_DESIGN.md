# Sound design: the owner approves every sound (2026-11-20)

Rule: nothing makes a sound in the game until the owner has heard options for it and chosen one. No generated beeps, no synthetic tones, and no
sound at all is better than a bad one. The generated UI clips (Stable Audio foley: ui_select, ui_ok, ui_no, ui_coin, ui_attack, ui_done, ui_pause,
ui_resume, ui_victory, ui_defeat, war_horn) were removed from audio/ui_bank.js; those cues are silent until a pick lands.

Approved so far: hand_gonne_shot (the owner's two picks from the reference video), hand_gonne_ignite (cut from the video), cannon_shot
(cut from the Formigny reference video).

Process for every sound: one picker page per batch (a browser artifact like the gun picker), 3 to 5 labelled options per cue, played in place,
the owner picks one (or "none / silence"), the choice is read back and only then banked in the right audio/*_bank.js with art/pipeline/pack_audio.py.
Sources for options: real recordings (public-domain / CC0 libraries with the licence noted on the card), cuts from the owner's reference videos,
and clean takes from the generator only when it passes a listen. Every option card names its source and licence.

Approved (owner, 2026-11-20): the under-attack horn (sfx bank `attack_horn`, made in Logic Pro: a fortissimo G4 stab then a swelling D5). It is also the 'horn' cue now (the enemy army is marching). The owner owns Logic Pro (grandfathered licence).

Approved 2026-11-20 from picker batch 2 (Logic sound library samples; the owner owns Logic Pro): victory = victory_horns (French horns C-G-C into a held chord, timpani, tubular bell), defeat = defeat_gong (gong and low drum). Coin and building-done: silence (owner chose none). Horn alert stays the Logic attack_horn.

Owner 2026-11-20: villager produced = a Chatterbox 'Shh-hah!' (spawn_m1 male, spawn_f1 female from sfx batch 3; the owner said use Chatterbox; swap via the batch-3 picker if he prefers another take). The queue tap: all batch-3 CC0 taps were rejected; new options coming (batch 4).

Owner 2026-11-21: villager produced = real_a with a longer ha (sfx batch 5: Freesound 418370 'sssh' by elliedixon + 345483 'exhales-01' by isbeorn, both CC0; the 'ha' stretched x1.6, 0.89 s): 'best one so far'. Banked as vill_spawn_m / vill_spawn_f.

Owner 2026-11-21: arquebus report taken from his reference video (/Users/nathanaelguitar/Downloads/gemini_generated_video_914575d3.mp4, 10 s: a pan sizzle at about 5.5-6.2 s, the report at 6.40 s decaying to about 8.5 s; the owner said 'you can use this sound'). Banked in audio/ui_bank.js as arquebus_ignite (pan sizzle, 0.66 s) and arquebus_shot (the report with its natural decay, 2.15 s, 60 ms fade-out, cut on zero crossings). In the video the sizzle peaks at about 5.8 s and the report lands at 6.45 s (about 0.65 s later): use the hand cannon's ignite-then-GUN_LAG pattern with a lag of about 0.65 s for the arquebusier when he is wired (not wired yet). Source clips: art/source/sfx_arquebus/.

## Villager neshama (owner recording)

Owner 2026-11-22: gave a 6.4 s breath recording ('sshh-hah', Inhale/Exhale sounds, m4a) and asked to cut it for the villager-produced sound ('neshama'). The recording holds three events: a breathy ha at 0.10-1.45 s, a fricative shh at 2.28-3.6 s (about 7 dB louder than the has, mostly above 3.5 kHz) and a second ha at 4.25-5.5 s; room noise sits about 45 dB below the events and was left alone (no denoise). Cuts: 90 Hz high-pass, cut points snapped to zero crossings, 12 ms fade-in, 60 ms (shh) and 90 ms (ha) fade-outs so the cut tails do not sound gated, shh set 3 dB RMS under the ha, mono, matched to -19.1 LUFS integrated with peak at -4.4 dBFS (the old clips measured -19.1 LUFS, -4.5 dBFS). Four cuts A-D (art/source/sfx_neshama/cand_*.wav, built by art/pipeline/neshama_cut.py, stdlib only), male as recorded, female the same cut +2.5 semitones (asetrate+atempo; no rubberband in this ffmpeg, so formants move a little too). Banked: cut A (shh 0.50 s, gap 90 ms, ha 0.45 s, 1.04 s) as vill_spawn_m / vill_spawn_f, 24 kHz mono 16-bit WAV like the rest of ui_bank. The previous banked clip (real_a_long, 0.89 s) is kept at art/source/sfx_batch5/old/vill_spawn_old_bank_24k.wav and in git history. The picker had cuts A-D and the old clips for A/B; swap by repacking another cand_*.wav.

Licence: Made by the owner under his paid plan, 2026-11-22; no tool name in player-facing text.

Owner 2026-11-22, after listening to cut A: 'maybe you can just use the first ha from the recording'. The villager neshama is now ONLY the first breathy ha (segment 1, 0.10-1.45 s; no shh). Cuts E-H by art/pipeline/neshama_cut_ha.py (run on the Spark; same 90 Hz high-pass, zero-crossing cuts, matched to -19.1 LUFS): E = the whole ha with its natural tail (0.08-1.36 s, 1.28 s, 15 ms fade-in, 150 ms fade-out, peak -4.7 dBFS; energy under 70 Hz is 30 dB below the clip, so no thump); F = the peak part (0.72 s); G = from the first stir of the breath (0.90 s; the file has no room tone before the breath, -87 dB, so there is no pre-breath to keep); H = high-pass 120 Hz plus a gentle -3 dB low shelf at 250 Hz, 1.0 s, set 2 dB under the matched level. Female = the same cut +2.5 semitones (asetrate+atempo; nobody has listened to the female pitch-shift yet). Banked: cut E as vill_spawn_m / vill_spawn_f (24 kHz mono 16-bit WAV). Cut A (shh + ha) stays at art/source/sfx_neshama/cand_A_*.wav and in git history (commit 2116980d).

## Civ themes (owner recording, 2026-11-22): Spain's "Tierra y memoria"

Owner 2026-11-22: gave `Tierra y memoria.wav` (PCM 16-bit 48 kHz stereo, 187.2 s, 36 MB; made by the owner under his paid generator plan: cleared for commercial use; the tool is never named in player-facing text) and said "a theme for Spanish civ". It is Spain's civ theme.

**The recording.** Peak -2.5 dBFS, integrated -14.5 LUFS (LRA 7.6 LU), stereo correlation 0.51 (side 4.9 dB under the mid: wide but mono-safe). No silence inside it (silencedetect at -45 dB, 0.4 s: only the last second). Structure by 2 s RMS and centroid: intro 0-16 s soft (-23 dB, centroid 1.5 kHz), body 16-146 s (-18 dB, centroid 2.5 kHz, sections change at 16, 38 (a dip), 72, 104 and 138-146 s where it swells to -15 dB), breakdown 146-157 s (-21 to -25 dB), reprise 158-173 s (-16 dB), outro 174-184 s thinning out, and it ENDS by a natural fade-out (-40 dB at 184.7 s, -62 dB at 186.7 s, then silence).

**The cut.** The whole piece ships (the intro is the Spanish start of a world, the ending is a natural fade, nothing to trim), cut only at 186.2 s with a 0.3 s fade where the file runs on in silence: 186.2 s. No re-levelling: it measured -14.5 LUFS against the calm pieces' -14.5 to -14.7 (Village at Dusk A/B and March of the Noble masters; the shipped Dusk A measures -14.6), so it sits with them and does not clash with the sound effects; the battle march ships at -18.6 and stays the quieter piece. The game's own 3 s fade-in and 6 s fade-out sit on top, like on every track.

**Bytes.** AAC-LC stereo 44.1 kHz 112 kb/s (the others are 128 kb/s; the march 98 kb/s): `art/source/music/spain_tierra_y_memoria.m4a` 2,660,469 bytes (tool tags stripped, `+bitexact`, so not even the encoder string in the AAC stream), shipped as `ios/WebGame/audio/music_spa.js` 3,547,525 bytes of base64 (the other tracks: noble 4.01 MB, dusk A 4.31 MB, dusk B 4.29 MB, march 2.12 MB; the whole music set was 14.7 MB of base64 and is now 18.3 MB). Decoded it is about 75 MB, like the others, and only the piece playing is held. Built by `art/pipeline/make_civ_theme.py` (ffmpeg on the Spark; no media work on the Mac): `python3 art/pipeline/make_civ_theme.py in.wav spa spain_tierra_y_memoria --end 186.2`.

**Lazy loading.** Like every music track, `audio/music_spa.js` is a script tag added by `loadTrack` only when that track is about to play, and its base64 is dropped after decoding. Nothing but a Spain game (the civ picker's preview button, or a calm slot of a Spanish player) ever asks for it: France or Scotland never fetch it (tests/test_civ_theme.py logs the requests).

**The hook (generic, any civ).** `CIV.<id>.theme = 'music_<key>'` names the track file; `audio/music_<key>.js` registers `window.PE_TRACKS['<key>']` exactly like `music_noble.js` (the build script writes it). Selection is `ios/WebGame/civtheme.js` (`PE_CIVTHEME.want`), used by `musicWant()` in index.html:
- the calm slots (the Village at Dusk pieces; the title's noble and the battle march are not calm slots) are counted by `themeSlot`, reset to 0 when a new roam world begins (`roam.js`, not on Continue) and when a skirmish starts; slot 0 and every 2nd slot after it is the civ's theme, the other slots are the dusk piece whose turn it is (so Spain hears: theme, dusk A, theme, dusk B, theme ...);
- the theme starts at the first calm slot of the world, so right after the loading card and the intro film, with the usual 3 s fade-in at the music level (`MUSIC_VOL` x the Music slider, 0.16 at 70), 6 s fade-out, 12-30 s rest after it;
- a fight (any blow in the last 25 s) still takes the music over: the theme fades out over 3 s (the dusk rule) and the march comes in, so the theme is never under the arquebus and cannon reports;
- a civ without `theme` keeps the old dusk A / dusk B rotation exactly; a theme that fails to load or decode (`themeBad`) falls back to the dusk pieces instead of silence, and the next new world tries again;
- Music volume 0 (and Music: Off) now fetches and starts nothing at all (it used to play at gain 0).
To add a civ theme: encode the recording with `make_civ_theme.py IN KEY NAME`, add `theme:'music_KEY'` to the civ in CIV, add the unit-test line in tests/unit/civtheme.test.cjs (the "exactly one civ theme" count) and a card needs nothing else (the picker shows the speaker button by itself). Keep the source m4a at <= 3.5 MB; the owner approves each theme.

**Civ picker preview.** A civ card with a theme has a small speaker button: 15 s of the theme from 8.5% in (about 16 s, where the body begins; the first 16 s are the soft intro) at the music level, 1 s in and 1.5 s out, one at a time, a second tap stops it, Back or Start here stops it, and the title music is held off while it plays (`themePreview` / `themePreviewStop` in index.html).

Tests: `tests/unit/civtheme.test.cjs` (selection logic and wiring), `tests/test_civ_theme.py` (Playwright WebKit: Spain's first music is the theme and its file is fetched once, France's is a dusk piece and never fetches it, the failure fallback, a fight, the slot reset, volume 0 and Music Off, the picker button).
