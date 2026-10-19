#!/usr/bin/env python3
"""English narration for the Hundred Years' War short ("The longbow won the battles. France won the war."):
the game's narrator in the grave s24 delivery, exactly the Wallace/Bannockburn recipe
(../revenge/make_vo_revenge.py: Chatterbox, seed + grave-half references, Whisper check, pitch ranked to the
s24 grave take). Only the lines, the phrasing pauses and the tempo differ. French names are respelled the
way an English narrator says them (Cressy, Pwah-tee-ay, For-meen-yee, Kass-tee-yon, zhon-darms).

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/hyw/make_vo_hyw.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_hyw.py --out out_hyw_en --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_hyw.py --out out_hyw_en --finish'
    rsync -a spark:~/voice/out_hyw_en/ art/out/promo/hyw/vox_en/
The Spanish narration is make_vo_hyw_es.py.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "The longbow won the battles. France won the war.",
    "l1": "Cressy. Thirteen forty-six.",
    "l2": "Pwah-tee-ay. Thirteen fifty-six. The French king himself is captured.",
    "l3": "Agincourt. Fourteen fifteen.",
    "l4": "Each time, English longbowmen shattered the French knights.",
    "l5": "So France changed the way it fought.",
    "l6": "In fourteen forty-five, Charles the Seventh created a permanent, paid army.",
    "l7": "Its heavy cavalry were the zhon-darms... professional men-at-arms in full plate.",
    "l8": "And the Bureau brothers gave France the best artillery in Europe.",
    "l9": "For-meen-yee, fourteen fifty. The guns drew the archers out... and the cavalry rode them down.",
    "l10": "Kass-tee-yon, fourteen fifty-three. The English charged a fortified gun camp... and the guns cut them down.",
    "l11": "It was the last battle of the Hundred Years' War.",
    "l12": "The longbow won the battles. Guns and zhon-darms won the war.",
    "l13": "In Medieval Ages, France's knights ride against England's longbowmen.",
    "l14": "And the zhon-darm is coming.",
}
# second pass (ALT=1): the hyphenated respellings came out spelled letter by letter ("T. A.", "Cass T on"), so
# l2/l10 are retried with the plain names ("s" keys are ranked together with the first pass by --finish) and
# with unhyphenated respellings ("x" keys, compared by ear/transcript)
ALT = {
    "l2s": "Poitiers. Thirteen fifty-six. The French king himself is captured.",
    "l10s": "Castillon, fourteen fifty-three. The English charged a fortified gun camp... and the guns cut them down.",
    "l2x": "Pwatyay. Thirteen fifty-six. The French king himself is captured.",
    "l10x": "Kasteeyon, fourteen fifty-three. The English charged a fortified gun camp... and the guns cut them down.",
}
R.SLOW = {}
import os
if os.environ.get("ALT"):
    R.LINES.update(ALT)
# finishing: open the main phrasing pause (seconds) at the given fraction of the line (by words), then atempo
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.40, "l1": 0.20, "l2": 0.30, "l3": 0.20, "l6": 0.20, "l7": 0.30, "l9": 0.30, "l10": 0.30, "l12": 0.35})
R.GAP_AT = {"l0": 5 / 9, "l1": 1 / 3, "l2": 3 / 9, "l3": 1 / 3, "l6": 3 / 11, "l7": 6 / 11, "l9": 9 / 15, "l10": 10 / 16, "l12": 5 / 10}
R.TEMPO = 0.97

if __name__ == "__main__":
    R.main()
