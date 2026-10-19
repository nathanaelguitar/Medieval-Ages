#!/usr/bin/env python3
"""English narration for the longbow Short ("They were not knights. They were archers."): the game's narrator in
the grave s24 delivery, exactly the Hundred Years' War recipe (../hyw/make_vo_hyw.py -> ../revenge/make_vo_revenge.py:
Chatterbox, seed + grave-half references, Whisper check, pitch ranked to the s24 grave take). French names as an
English narrator says them, as HYW proved: "Cressy" for Crécy, plain "Poitiers" and "Agincourt" (HYW's hyphenated
respellings were read letter by letter).

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/longbow_epic/make_vo_lbe.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_lbe.py --out out_lbe_en --takes 5'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_lbe.py --out out_lbe_en --finish'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_lbe.py --out out_lbe_en --pin'     (the manual picks, PIN)
    rsync -a spark:~/voice/out_lbe_en/ art/out/promo/longbow_epic/vox_en/
The Spanish narration is make_vo_lbe_es.py.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "voice"))
import make_vo_revenge as R

R.LINES = {
    "l0": "They were not knights. They were archers.",
    "l1": "Cressy. Thirteen forty-six.",
    "l2": "They out-shot the Genoese crossbowmen... three arrows to every bolt.",
    "l3": "Then charge after charge of French knights broke under the arrows.",
    "l4": "Poitiers. Thirteen fifty-six. The King of France himself was taken.",
    "l5": "Agincourt. Fourteen fifteen.",
    "l6": "Mud. Sharpened stakes. Seven thousand longbowmen.",
    "l7": "The French sank to their knees... into a storm of arrows.",
    "l8": "Six thousand of them fell. The longbow became a legend.",
    "l9": "In Medieval Ages, England's longbowmen still hold the line.",
}
R.SLOW = {}
# finishing: open the main phrasing pause (seconds) at the given fraction of the line (by words), then atempo
R.FINISH = {k: 0.0 for k in R.LINES}
R.FINISH.update({"l0": 0.40, "l1": 0.20, "l2": 0.30, "l4": 0.30, "l5": 0.20, "l6": 0.30, "l7": 0.30, "l8": 0.40})
R.GAP_AT = {"l0": 4 / 7, "l1": 1 / 4, "l2": 5 / 10, "l4": 3 / 10, "l5": 1 / 3, "l6": 3 / 6, "l7": 6 / 11, "l8": 5 / 10}
R.TEMPO = 0.97

# manual picks after reading the transcripts (--finish ranks by match/pitch/pace only; the numbers lower every match):
# l5 grave t4 is the take Whisper hears as "Agincourt" (t3, the ranked pick, came out "Aging Court"); l6 grave t4
# says "sharpened" in full ("Mud, sharpened steaks [sic], 7,000 longbowmen"; the ranked t1 dropped the -ed)
PIN = "l5=l5_grave_t4,l6=l6_grave_t4"


def pin(out, spec):
    """Finish the named takes exactly as R.finish does (phrasing pause + atempo) -> pick/, logged to pin.txt."""
    import json, subprocess
    import numpy as np, soundfile as sf
    rep = []
    for item in spec.split(","):
        ln, stem = item.split("=")
        w, sr = sf.read(out / "cand" / f"{stem}.wav", dtype="float32")
        pause = R.FINISH.get(ln, 0.0)
        if pause > 0 and ln in R.GAP_AT:
            g = R.gaps(w, sr)
            if g:
                i, j = min(g, key=lambda ij: abs((ij[0] + ij[1]) / 2 - R.GAP_AT[ln] * len(w)))
                if (j - i) / sr < pause:
                    mid = (i + j) // 2; w = np.concatenate([w[:mid], np.zeros(int((pause - (j - i) / sr) * sr), np.float32), w[mid:]])
        tmp = out / "pick" / f"_{ln}.wav"; sf.write(tmp, w, sr, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"atempo={R.TEMPO}", "-ar", str(sr),
                        str(out / "pick" / f"{ln}.wav")], check=True)
        tmp.unlink()
        m = json.loads((out / "cand" / f"{stem}.json").read_text())
        rep.append(f"{ln}: {stem} -> {sf.info(out / 'pick' / f'{ln}.wav').duration:.2f}s :: {m['asr']}")
    (out / "pin.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


if __name__ == "__main__":
    if "--pin" in sys.argv:     # after --finish: make_vo_lbe.py --out out_lbe_en --pin [l5=l5_grave_t4,...]
        i = sys.argv.index("--pin")
        pin(Path(sys.argv[sys.argv.index("--out") + 1]), sys.argv[i + 1] if len(sys.argv) > i + 1 else PIN)
    else:
        R.main()
