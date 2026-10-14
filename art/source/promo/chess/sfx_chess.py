#!/usr/bin/env python3
"""Foley for the chess short, generated with art/pipeline/make_sfx.py's engine (Stable Audio 3
medium-base on the Spark) and its gen/post stages, with this sound table swapped in.

    scp art/pipeline/make_sfx.py art/source/promo/chess/sfx_chess.py spark:~/sfx/
    ssh spark 'flock ~/fasth3_promo.lock env HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/sfx_chess.py gen --out /work/out_chess --seeds 4 --model medium-base'
    ssh spark '~/sfx/run.sh python /work/sfx_chess.py post --out /work/out_chess'
    then CLAP-rank the candidates (clap_chess.py) and audition.

Never used here: arrow_flesh (an earlier promo shipped a 172 Hz beep from it).
"""
import sys
sys.path.insert(0, "/work")
import make_sfx as M

# name -> (prompts, target seconds (lo, hi), generate seconds, centroid band Hz, loudness dBFS RMS, picks)
M.SOUNDS = {
    "piece_click": (
        ["A heavy wooden chess piece set down firmly on a wooden chessboard, one solid knock, close mic, dry, no reverb",
         "Single loud wooden clack of a chess piece placed on a thick oak board, foley, dry"],
        (0.12, 0.6), 1.5, (300, 5000), -17, 4),
    "piece_slide": (
        ["A wooden chess piece slid across a wooden chessboard and stopped with a soft knock, close mic, dry",
         "Felt-bottomed wooden chess piece dragged across a wooden board, short scrape, dry foley"],
        (0.3, 1.2), 2.0, (300, 6000), -20, 3),
    "piece_topple": (
        ["A wooden chess king tipped over, falling onto a wooden board with a hollow clatter and rolling briefly, close mic, dry",
         "Wooden chess piece knocked over, it clatters on the board and rolls to a stop, foley, dry"],
        (0.4, 1.6), 2.5, (300, 5000), -18, 3),
    "hall_fire": (
        ["Quiet candlelit stone hall at night, a hearth fire softly crackling, low room tone, calm, no voices",
         "Soft crackle of a log fire and candles in a large quiet stone room at night, ambience, no music"],
        (3.0, 8.0), 8.0, (200, 4000), -26, 2),
    "hooves": (
        ["Cavalry charge, many heavy horses galloping on hard earth toward the listener, thundering hooves, no music",
         "Galloping warhorses, a group of horses charging at full speed, pounding hooves, dry, no voices"],
        (1.5, 3.0), 3.0, (100, 3000), -16, 3),
    "volley": (
        ["A volley of many arrows whooshing overhead through the air, a dense swarm of whistling arrows, no impacts",
         "Hundreds of arrows flying past overhead, airy rushing whoosh, cinematic foley, no music"],
        (1.0, 2.5), 3.0, (1000, 7000), -18, 3),
    "march": (
        ["Soldiers marching in step, heavy boots and clinking chain mail and shields, close, dry, no voices",
         "A column of armoured men marching, rhythmic footsteps and rattling armour, foley, no music"],
        (1.5, 3.0), 3.0, (200, 5000), -20, 3),
    "boom": (
        ["Battering ram slamming a huge wooden castle gate, one deep heavy boom, close, no music",
         "One massive deep wooden impact, a heavy door slammed by a ram, low thud, dry"],
        (0.6, 2.0), 2.5, (60, 1500), -14, 3),
    "fire_roar": (
        ["A large wooden building burning fiercely, roaring flames and cracking timbers, no voices, no music",
         "Big fire roaring with burning beams snapping and embers, close, ambience"],
        (2.0, 5.0), 5.0, (200, 4000), -18, 2),
    "cheer": (
        ["A medieval army of men cheering in victory, a big roar of many voices outdoors, no words, no music",
         "Crowd of soldiers shouting hurrah together, triumphant roar, outdoors, no music"],
        (1.5, 3.0), 3.0, (300, 3000), -18, 3),
}
M.FADE_OUT_MS.update({"hall_fire": 400, "fire_roar": 300, "hooves": 150, "volley": 150, "march": 150, "cheer": 200, "boom": 120, "piece_topple": 40})

if __name__ == "__main__":
    M.main()
