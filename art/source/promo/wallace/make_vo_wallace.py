#!/usr/bin/env python3
"""English narration for the Wallace short: the game's narrator in the grave s24 delivery, exactly the
Bannockburn recipe (../revenge/make_vo_revenge.py: Chatterbox, seed + grave-half references, Whisper
check, pitch ranked to the s24 grave take). Only the lines, the phrasing pauses and the tempo differ.
The hook line l0 ("Wallace has come!") is a cry, so it gets its own, hotter exaggeration grid (HOOK=1).

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/wallace/make_vo_wallace.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_wallace.py --out out_wallace_en --takes 5 --lines l1,...,l12'
    ssh spark 'cd ~/voice && HOOK=1 flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_wallace.py --out out_wallace_en --takes 6 --lines l0'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_wallace.py --out out_wallace_en --finish'
    rsync -a spark:~/voice/out_wallace_en/ art/out/promo/wallace/vox_en/
Numbers are written as words. The Spanish narration is make_vo_wallace_es.py.
"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "Wallace has come!",
    "l1": "You know the legend. The war paint. The kilt. The princess.",
    "l2": "None of it happened. Here's what did.",
    "l3": "Twelve ninety-seven. Wallace kills the English sheriff of Lanark... and Scotland rises.",
    "l4": "At Stirling Bridge, he and Andrew Moray wait... until the English vanguard is across.",
    "l5": "Then they attack.",
    "l6": "Wallace is knighted... and named Guardian of Scotland.",
    "l7": "Ten months later, at Falkirk, Edward the First's archers break his spearmen.",
    "l8": "He fights on for seven years... until a Scottish knight hands him to the English.",
    "l9": "London, thirteen-oh-five. Tried for treason, he says he never swore loyalty to Edward.",
    "l10": "He's executed that same day.",
    "l11": "Nine years later, Robert the Bruce wins at Bannockburn.",
    "l12": "Coming soon: lead Wallace at Stirling Bridge.",
}
R.SLOW = {}
if os.environ.get("HOOK"):   # the cry: hotter than the grave grid
    R.GRID = [(1.1, 0.4, 0.8), (1.3, 0.35, 0.8), (0.95, 0.45, 0.8)]
# finishing: open the main phrasing pause (seconds) after the given fraction of the line, then atempo
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l1": 0.30, "l2": 0.30, "l3": 0.35, "l4": 0.30, "l6": 0.30, "l8": 0.30, "l9": 0.30, "l12": 0.25})
R.GAP_AT = {"l1": 4 / 11, "l2": 4 / 7, "l3": 10 / 13, "l4": 9 / 14, "l6": 3 / 8, "l8": 7 / 15, "l9": 3 / 15, "l12": 2 / 7}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
