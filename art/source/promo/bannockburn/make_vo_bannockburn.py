#!/usr/bin/env python3
"""Narration for the Bannockburn short: the game's narrator in the grave delivery the user liked (the
s24 "Godspeed... my liege." take; no pitch shift). Same engine, references, ranking and finishing as
../revenge/make_vo_revenge.py (Chatterbox, seed + grave-half references, Whisper check, pitch ranked to
the s24 grave take); only the lines, the phrasing pauses and the tempo differ.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/bannockburn/make_vo_bannockburn.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_bannockburn.py --out out_bannockburn --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_bannockburn.py --out out_bannockburn --finish'
    rsync -a spark:~/voice/out_bannockburn/ art/out/promo/bannockburn/vox/
Numbers are written as words; "de Bohun" is spelled "de Boon" so it is said the usual way.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l1": "Bannockburn... thirteen fourteen.",
    "l2": "Edward the Second marched north to relieve Stirling Castle.",
    "l3": "His army outnumbered Bruce's, two, maybe three to one.",
    "l4": "Day one. Henry de Boon saw the Scottish king... and charged.",
    "l5": "Bruce dodged the lance... and swung his axe.",
    "l6": "Day two. The Scots didn't wait. Their spearmen attacked.",
    "l7": "Walls of spears drove the knights back onto boggy ground between the burns.",
    "l8": "The English broke. Edward fled the field.",
    "l9": "The war went on. In thirteen twenty-eight, England recognised Scotland's independence.",
    "l10": "So yes... England could lose like that.",
    "l11": "Next update: choose your banner.",
    "l12": "Blue lion... or three lions?",
}
R.SLOW = {}
# finishing: open the main phrasing pause (seconds) after the given fraction of the words, then atempo
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l1": 0.35, "l4": 0.35, "l5": 0.30, "l10": 0.35, "l12": 0.35})
R.GAP_AT = {"l1": 1 / 3, "l4": 9 / 11, "l5": 4 / 8, "l10": 2 / 7, "l12": 2 / 5}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
