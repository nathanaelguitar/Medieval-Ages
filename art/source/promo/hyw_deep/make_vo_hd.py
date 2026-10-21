#!/usr/bin/env python3
"""English narration (the adaptation) for "The Hundred Years' War, deeper": the grave s24 narrator, the HYW recipe
(../hyw/make_vo_hyw.py -> ../revenge/make_vo_revenge.py). French names as the HYW EN cut proved: "Cressy", plain
"Agincourt", "For-meen-yee", plain "Castillon" and "Orleans", "Zhahn darms" for gendarmes. The Spanish lead cut is
make_vo_hd_es.py. l10/l11 are the Formigny/Castillon (guns) beat; dropping them from make_edl_hd.py drops the beat.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/hyw_deep/make_vo_hd.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_hd.py --out out_hd_en --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_hd.py --out out_hd_en --finish'
    rsync -a spark:~/voice/out_hd_en/ art/out/promo/hyw_deep/vox_en/
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "A hundred and sixteen years of war... over a crown.",
    "l1": "Edward the Third of England, grandson of a French king, claimed France.",
    "l2": "Cressy, thirteen forty-six. Three arrows for every crossbow bolt.",
    "l3": "Charge after charge, the French cavalry fell.",
    "l4": "Agincourt, fourteen fifteen. Pure mud.",
    "l5": "And the knights crashed into the archers' stakes.",
    "l6": "France seemed lost... until Joan of Arc.",
    "l7": "At about seventeen, she lifted the siege of Orleans in nine days.",
    "l8": "Then France modernised: a standing army, and its Zhahn darms.",
    "l9": "And the Bureau brothers' guns.",
    "l10": "For-meen-yee, fourteen fifty. Castillon, fourteen fifty-three.",
    "l11": "In France, England kept only Calais.",
    "l12": "The Hundred Years' War campaign is playable now.",
}
R.SLOW = {}
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.40, "l2": 0.30, "l4": 0.30, "l6": 0.35, "l8": 0.30, "l10": 0.35})
R.GAP_AT = {"l0": 7 / 10, "l2": 4 / 10, "l4": 3 / 5, "l6": 3 / 7, "l8": 5 / 10, "l10": 4 / 7}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
