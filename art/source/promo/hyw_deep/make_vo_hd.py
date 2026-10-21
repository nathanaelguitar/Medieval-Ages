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
    "l0": "A hundred and sixteen years of war... and it all began with a crown.",
    "l1": "Edward the Third of England was the grandson of a French king. He wanted the French crown.",
    "l2": "Cressy, thirteen forty-six. Three English arrows for every crossbow bolt.",
    "l3": "Charge after charge, the French cavalry fell under the arrows.",
    "l4": "Agincourt, fourteen fifteen. It rained all night. The field was pure mud.",
    "l5": "The archers drove sharpened stakes into the ground... and the French knights crashed into them.",
    "l6": "France seemed lost... until a peasant girl of about seventeen appeared.",
    "l7": "Joan of Arc. In nine days, she lifted the siege of Orleans.",
    "l8": "Then France modernised: a standing army, paid all year round. Its heavy cavalry: the Zhahn darms.",
    "l9": "And the Bureau brothers' artillery.",
    "l10": "For-meen-yee, fourteen fifty. The guns drew the archers out... and the cavalry rode them down.",
    "l11": "Castillon, fourteen fifty-three. The war was over. In France, England kept only Calais.",
    "l12": "The Hundred Years' War campaign is playable now, on either side. Which side do you fight for?",
}
R.SLOW = {}
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.40, "l1": 0.30, "l2": 0.30, "l4": 0.30, "l5": 0.30, "l6": 0.30, "l7": 0.25, "l8": 0.30, "l10": 0.30,
                 "l11": 0.30, "l12": 0.30})
R.GAP_AT = {"l0": 7 / 15, "l1": 12 / 17, "l2": 3 / 11, "l4": 3 / 13, "l5": 8 / 15, "l6": 3 / 12, "l7": 3 / 11, "l8": 10 / 16,
            "l10": 9 / 16, "l11": 4 / 14, "l12": 10 / 17}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
