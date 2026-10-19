#!/usr/bin/env python3
"""The two kings' lines in Spanish for the chess short: the Wallace ES method (../wallace/make_vo_wallace_es.py:
Chatterbox Multilingual, language_id="es", seseo by spelling, Whisper large-v3 match, wav2vec2 IPA check for [θ]
and English phones, then pitch and pace), each king on the EN cut's own reference so the voices match it:

  red   (enemy) "Es tu turno." <- ~/voice/out_chess/red_seed.wav (Kokoro bm_lewis seed)
  blue  (hero)  "Jaque mate."  <- ~/voice/out_narr/refs/narrator_seed.wav (the tutorial narrator seed)

Calm and low, never shouted (the EN grid: exaggeration 0.45-0.6, cfg 0.25-0.4).

    scp art/source/promo/wallace/{make_vo_wallace_es.py,phones_es.py} art/source/promo/revenge/make_vo_revenge.py art/source/promo/chess/make_vo_chess_es.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_chess_es.py gen out_chess_es --takes 8'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_chess_es.py asr out_chess_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_chess_es.py pick out_chess_es'
    rsync -a spark:~/voice/out_chess_es/ art/out/promo/chess/vox_es/   (pick/red.wav, pick/blue.wav)
"""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_vo_wallace_es as W

HOME = Path.home()
LINES_ES = {"red": "Es tu turno.", "blue": "Jaque mate."}   # "Tu turno." alone: the model ran on ("Tu turno, tu turno.")
W.NAMES = []; W.DIGITS = []
W.LINES = {k: (W.tts(v), W.gloss(v)) for k, v in LINES_ES.items()}
W.GRID = [(0.45, 0.3, 0.7), (0.5, 0.4, 0.75), (0.6, 0.3, 0.7), (0.5, 0.25, 0.75)]
W.HOOK_GRID = W.GRID
W.PIN = {}; W.FINISH = {}; W.GAP_AT = {}
W.TEMPO = 1.0
REF_OF = {"red": HOME / "voice/out_chess/red_seed.wav", "blue": HOME / "voice/out_narr/refs/narrator_seed.wav"}


def refs(out):
    # one reference per king; gen() is run once per king with LINES=<king> ES_REFS=<king>
    want = os.environ.get("ES_REFS", "red,blue").split(",")
    return {k: v for k, v in REF_OF.items() if k in want}
W.refs = refs

if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 4
    if mode == "gen":
        for k in os.environ.get("KINGS", "red,blue").split(","):
            os.environ["LINES"] = k; os.environ["ES_REFS"] = k
            W.gen(out, takes)
        os.environ.pop("ES_REFS")
    else:
        {"asr": lambda: W.asr(out), "pick": lambda: W.pick(out)}[mode]()
