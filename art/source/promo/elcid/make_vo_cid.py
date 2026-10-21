#!/usr/bin/env python3
"""English narration (the adaptation) for "El Cid Campeador": the grave s24 narrator, the HYW recipe
(../revenge/make_vo_revenge.py). The Spanish main cut is make_vo_cid_es.py.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/elcid/make_vo_cid.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_cid.py --out out_cid_en --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_cid.py --out out_cid_en --finish'
    rsync -a spark:~/voice/out_cid_en/ art/out/promo/elcid/vox_en/
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "He won his last battle... after he died. So the legend says.",
    "l1": "Rodrigo Díaz de Vivar, a Castilian knight, born around ten forty-three.",
    "l2": "Fighting for King Sancho the Second, he earned the name Campeador: the champion.",
    "l3": "But Alfonso the Sixth exiled him in ten eighty-one.",
    "l4": "With no king and no land, he served the Muslim king of Zaragoza... even against Christians.",
    "l5": "They would call him El Cid: from the Arabic for lord.",
    "l6": "In ten ninety-four he took Valencia... and ruled it as his own.",
    "l7": "He died there in ten ninety-nine.",
    "l8": "The legend says Jimena tied him to Babieca... and sent him to the front.",
    "l9": "And the besiegers ran.",
    "l10": "The truth: Valencia fell three years later.",
    "l11": "In Medieval Ages, you build your own kingdom.",
}
R.SLOW = {}
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.35, "l1": 0.25, "l2": 0.25, "l4": 0.35, "l5": 0.3, "l6": 0.35, "l8": 0.35, "l10": 0.3})
R.GAP_AT = {"l0": 7 / 12, "l1": 4 / 11, "l2": 6 / 13, "l4": 11 / 15, "l5": 5 / 10, "l6": 6 / 12, "l8": 8 / 13, "l10": 2 / 7}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
