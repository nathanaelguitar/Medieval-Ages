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

Owner 2026-11-21: arquebusier ignite-to-shot lag = 0.20 s (the hand cannon's is 0.26 s; the arquebus is newer, so quicker). The banked sizzle clip (0.66 s) now overlaps the report: fine for now; trim it if it sounds muddy.
