#!/usr/bin/env python3
"""Second opinion on the picked campaign narration takes: Whisper large-v3 (faster-whisper, CPU int8).
Whisper small.en, used while ranking, drops small words ("the ... of") and writes numbers as digits;
large-v3 hears the full phrasing. Prints each pick's transcript (numbers spelled out) and its match.

    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= ~/repos/FastVideo/.venv/bin/python verify_vo_campaign.py out_campaign'
"""
import difflib, json, re, sys
from pathlib import Path
from faster_whisper import WhisperModel

NUMS = [("1297", "twelve ninety-seven"), ("1298", "twelve ninety-eight"), ("1314", "thirteen fourteen"),
        ("11th", "eleventh"), ("22nd", "twenty-second"), ("23rd", "twenty-third"), ("24th", "twenty-fourth"),
        ("Edward II", "Edward the Second"), ("Edward I", "Edward the First"), ("2 or 3", "two or three"),
        ("two or 3", "two or three"), ("20 ", "twenty ")]
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
out = Path(sys.argv[1] if len(sys.argv) > 1 else "out_campaign")
picks = json.loads((out / "picks.json").read_text())
m = WhisperModel("large-v3", device="cpu", compute_type="int8")
rows, worst = [], 1.0
for k, p in picks.items():
    tx = " ".join(s.text.strip() for s in m.transcribe(str(out / p["file"]), language="en")[0])
    for a, b in NUMS:
        tx = tx.replace(a, b)
    r = difflib.SequenceMatcher(None, norm(tx), norm(p["text"])).ratio(); worst = min(worst, r)
    rows.append(f"{r:.2f}  {k:7s} {tx}")
rows.append(f"worst match {worst:.2f}")
(out / "verify_large_v3.txt").write_text("\n".join(rows) + "\n"); print("\n".join(rows))
