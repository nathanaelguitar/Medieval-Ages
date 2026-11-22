Neon-directed halberd head (owner: "I still don't like the halberd, put Gemini Neon on it").
refs/owner_museum_halberd.jpeg    owner's museum photo (target look)
prompts/_common.txt + v1..v4      reference-sheet prompts (agy gemini-4-neon-high image mode, ref attached); gen/ = the 4 sheets; chosen = v4_swiss
swiss_head_cutout.png             BiRefNet cut-out of the side view (input to TRELLIS.2 shape + texture on the Spark)
halberd_head_swiss_tex.glb        TRELLIS.2 head (19.7k faces, textured); polearm_heads.py reads it when HALBERD_TRELLIS_GLB is set (OPT-IN; default stays procedural)
neon_critiques/round1-4.txt       Neon's critiques of the in-game montages; prompts/neon_critique.txt = the template
montages/                         round 1-4, final, vs v6
Test: art/source/halberdier/headtest_neon.sh (own Spark dir ~/wt/halberd_neon, sync_halberd_neon.sh). Env: HLEN=0.37 METAL=0.88 ROUGH=0.28 GAIN=1.0 BLADEW=1.15.
