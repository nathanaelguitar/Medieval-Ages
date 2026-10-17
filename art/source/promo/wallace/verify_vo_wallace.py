#!/usr/bin/env python3
"""Second opinion on the picked Wallace narration (EN or ES): Whisper large-v3 (faster-whisper, CPU int8) in the
line's language, numbers mapped back to words, matched against the TTS text and a plain gloss.
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= ~/repos/FastVideo/.venv/bin/python verify_vo_wallace.py out_wallace_en en'
"""
import difflib, re, sys, unicodedata
from pathlib import Path
from faster_whisper import WhisperModel
out, lang = Path(sys.argv[1]), sys.argv[2]
EN = {"l0": "Wallace has come!", "l1": "You know the legend. The war paint. The kilt. The princess.",
      "l2": "None of it happened. Here's what did.", "l3": "1297. Wallace kills the English sheriff of Lanark... and Scotland rises.",
      "l4": "At Stirling Bridge, he and Andrew Moray wait... until the English vanguard is across.", "l5": "Then they attack.",
      "l6": "Wallace is knighted... and named Guardian of Scotland.", "l7": "Ten months later, at Falkirk, Edward I's archers break his spearmen.",
      "l8": "He fights on for seven years... until a Scottish knight hands him to the English.",
      "l9": "London, 1305. Tried for treason, he says he never swore loyalty to Edward.", "l10": "He's executed that same day.",
      "l11": "Nine years later, Robert the Bruce wins at Bannockburn.", "l12": "Coming soon: lead Wallace at Stirling Bridge."}
def norm(s):
    s = unicodedata.normalize("NFKD", s.lower()); return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))
if lang == "es":
    sys.path.insert(0, str(Path.home() / "voice")); from make_vo_wallace_es import LINES
    ref = {k: (g or t) for k, (t, g) in LINES.items()}
else:
    ref = EN
m = WhisperModel("large-v3", device="cpu", compute_type="int8")
rows, worst = [], 1.0
for k in sorted(ref, key=lambda x: int(x[1:])):
    p = out / "pick" / f"{k}.wav"
    if not p.exists(): continue
    tx = " ".join(s.text.strip() for s in m.transcribe(str(p), language=lang, beam_size=5)[0])
    r = difflib.SequenceMatcher(None, norm(tx), norm(ref[k])).ratio(); worst = min(worst, r)
    rows.append(f"{r:.2f}  {k:4s} {tx}")
rows.append(f"worst match {worst:.2f}")
(out / "verify_large_v3.txt").write_text("\n".join(rows) + "\n"); print("\n".join(rows))
