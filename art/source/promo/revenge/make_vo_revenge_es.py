#!/usr/bin/env python3
"""Spanish (neutral Latin American) narration for the revenge short: the Wallace ES method
(../wallace/make_vo_wallace_es.py: Chatterbox Multilingual, language_id="es", seseo by spelling, Whisper
large-v3 match, wav2vec2 IPA check for [θ] and English phones, then pitch and pace), with this short's lines.
The old man's voice is the EN cut's own: the grave half of the s24 narrator take ("grave"), the reference the
English revenge narration was picked from; the Kokoro narrator seed ("seed") is the second reference.

    scp art/source/promo/wallace/{make_vo_wallace_es.py,phones_es.py} art/source/promo/revenge/{make_vo_revenge.py,make_vo_revenge_es.py} spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_revenge_es.py gen out_revenge_es --takes 6'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_revenge_es.py asr out_revenge_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_revenge_es.py pick out_revenge_es'
    rsync -a spark:~/voice/out_revenge_es/ art/out/promo/revenge/vo_es/      (the render reads vo_es/pick/<line>.wav)
"""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_vo_wallace_es as W

HOME = Path.home()
# id: the line as written (what a transcript should read). "…" pauses are where the EN cut pauses.
LINES_ES = {
    "l1": "Tenía ocho veranos... cuando llegaron.",
    "l2": "Capas rojas. Tres leones en sus estandartes.",
    "l3": "Quemaron todo... lo que mi padre construyó.",
    "l4a": "Saqué su estandarte de entre las cenizas.",
    "l4b": "Y juré... venganza.",
    "l5": "Veinte inviernos entrené. Construí. Esperé.",
    "l6": "Ahora... cabalgo bajo el león de mi padre.",
    "l7": "Y ahora... arden ellos.",
}
W.NAMES = []
W.DIGITS = [("veinte", "20"), ("ocho", "8")]
W.LINES = {k: (W.tts(v), W.gloss(v)) for k, v in LINES_ES.items()}
# the EN revenge narration's grave settings (exaggeration 0.65-0.8, cfg 0.25-0.3), a little calmer for Spanish
W.GRID = [(0.7, 0.25, 0.75), (0.6, 0.3, 0.7), (0.65, 0.25, 0.7)]
W.HOOK_GRID = W.GRID
W.PIN = {"l7": ("grave", 0, True)}   # the ranking put grave t4 first, but Whisper hears "arde en ellos" in it
# phrasing pauses (minimum length, where in the take): the subtitles and the cut split l2, l5 and l7 at them
W.FINISH = {"l1": 0.30, "l2": 0.30, "l3": 0.25, "l4b": 0.30, "l6": 0.25, "l7": 0.40}
W.GAP_AT = {"l1": 3 / 6, "l2": 2 / 7, "l3": 2 / 7, "l4b": 2 / 3, "l6": 1 / 8, "l7": 2 / 4}
W.TEMPO = 1.0     # an old man, slow: no speed-up


def refs(out):
    r = {"grave": out / "grave_ref.wav", "seed": HOME / "voice/out_narr/refs/narrator_seed.wav"}
    if not r["grave"].exists():
        import make_vo_revenge as R
        R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", r["grave"])
    want = os.environ.get("ES_REFS", "grave").split(",")   # one narrator for every line (seed takes sit ~15 Hz higher)
    return {k: v for k, v in r.items() if k in want}
W.refs = refs

if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 4
    {"gen": lambda: W.gen(out, takes), "asr": lambda: W.asr(out), "pick": lambda: W.pick(out)}[mode]()
