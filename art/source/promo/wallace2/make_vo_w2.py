#!/usr/bin/env python3
"""English narration (the adaptation) for "Wallace: what came after the legend": the game's narrator in the grave s24
delivery, the Wallace/HYW recipe (../revenge/make_vo_revenge.py: Chatterbox, grave-half reference, Whisper check,
pitch ranked to the s24 grave take). The Spanish lead cut is make_vo_w2_es.py.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/wallace2/make_vo_w2.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_w2.py --out out_w2_en --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_w2.py --out out_w2_en --finish'
    rsync -a spark:~/voice/out_w2_en/ art/out/promo/wallace2/vox_en/
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "Everyone knows the legend of Wallace. What came after... almost nobody tells.",
    "l1": "William Wallace came from Scotland's lesser nobility. In twelve ninety-seven, he rose against England.",
    "l2": "Stirling Bridge. So narrow, only two horsemen could cross side by side.",
    "l3": "Wallace and Andrew Moray waited... until the English vanguard was across.",
    "l4": "Then they struck. The men who had crossed were trapped against the river.",
    "l5": "Falkirk, twelve ninety-eight. Edward the First came in person.",
    "l6": "The schiltrons, walls of spears, held against the English knights.",
    "l7": "But the arrows tore them open... until the walls broke.",
    "l8": "Wallace fought on for seven more years. In thirteen-oh-five, a Scottish knight handed him over.",
    "l9": "He was tried in London for treason... and executed that same day.",
    "l10": "But what he started didn't die with him. In thirteen fourteen, Robert the Bruce finished it at Bannockburn.",
    "l11": "The Scottish campaign is playable now. Could you change history?",
}
R.SLOW = {}
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.40, "l1": 0.30, "l2": 0.25, "l3": 0.30, "l4": 0.30, "l5": 0.25, "l7": 0.30, "l8": 0.30, "l9": 0.30,
                 "l10": 0.30, "l11": 0.30})
R.GAP_AT = {"l0": 6 / 13, "l1": 7 / 15, "l2": 2 / 12, "l3": 5 / 11, "l4": 3 / 13, "l5": 3 / 10, "l7": 5 / 10, "l8": 7 / 16,
            "l9": 7 / 12, "l10": 8 / 18, "l11": 6 / 9}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
