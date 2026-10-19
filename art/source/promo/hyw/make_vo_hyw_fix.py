#!/usr/bin/env python3
"""Retakes for the English "gendarme(s)" lines (l7, l12, l14) of the Hundred Years' War short. The first pass's
"zhon-darms" came out as [z ɔ n d ɑːɹ m z] ("ZON-darms": a plain z, no nasal), which the user heard as wrong;
the French word is [ʒ ɑ̃ d a ʁ m], so "ZHAHN-darm". Same narrator, references and grid as make_vo_hyw.py
(the revenge recipe); only the respelling varies, one key per spelling:
    <line><v>   v = a "zhahn-darms" (hyphen), b "zhahndarms", c "Zhahn darms", d "Jean-darms"
Each take is checked by Whisper (the recipe's own ASR) and by the wav2vec2 IPA recogniser (phones_es.py): the pick
needs [ʒ] at the word's start and an open/nasal vowel ([ɑ], [ɑ̃], [a], [ɒ]) before the [d], not [z ɔ n].

    scp art/source/promo/hyw/make_vo_hyw.py art/source/promo/hyw/make_vo_hyw_fix.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_hyw_fix.py --out out_hyw_en_fix --takes 4'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_hyw_fix.py --out out_hyw_en_fix --pin l7=l7b_grave_t1,...'
      (--pin: finish the chosen takes exactly as make_vo_hyw.py's --finish does: phrasing pause + atempo -> pick/)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_hyw as H          # sets make_vo_revenge's LINES/FINISH/GAP_AT/TEMPO for this short
R = H.R
FINISH, GAP_AT = dict(R.FINISH), dict(R.GAP_AT)   # the base lines' phrasing pauses (l7, l12)

BASE = {k: H.R.LINES[k] for k in ("l7", "l12", "l14")}
SPELL = {"a": "zhahn-darm", "b": "zhahndarm", "c": "Zhahn darm", "d": "Jean-darm"}
LINES = {}
for ln, text in BASE.items():
    for v, sp in SPELL.items():
        LINES[ln + v] = text.replace("zhon-darm", sp)
R.LINES = LINES


def pin(out, spec):
    import json, subprocess
    import numpy as np, soundfile as sf
    rep = []
    for item in spec.split(","):
        ln, stem = item.split("=")
        w, sr = sf.read(out / "cand" / f"{stem}.wav", dtype="float32")
        pause = FINISH.get(ln, 0.0)
        if pause > 0 and ln in GAP_AT:
            g = R.gaps(w, sr)
            if g:
                tgt = GAP_AT[ln] * len(w)
                i, j = min(g, key=lambda ij: abs((ij[0] + ij[1]) / 2 - tgt))
                have = (j - i) / sr
                if have < pause:
                    mid = (i + j) // 2
                    w = np.concatenate([w[:mid], np.zeros(int((pause - have) * sr), np.float32), w[mid:]])
        tmp = out / "pick" / f"_{ln}.wav"; sf.write(tmp, w, sr, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"atempo={R.TEMPO}", "-ar", str(sr),
                        str(out / "pick" / f"{ln}.wav")], check=True)
        tmp.unlink()
        m = json.loads((out / "cand" / f"{stem}.json").read_text())
        rep.append(f"{ln}: {stem} -> {sf.info(out / 'pick' / f'{ln}.wav').duration:.2f}s :: {m['asr']}")
    (out / "pin.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


if __name__ == "__main__":
    if "--pin" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1]); (out / "pick").mkdir(parents=True, exist_ok=True)
        pin(out, sys.argv[sys.argv.index("--pin") + 1])
    else:
        R.main()
