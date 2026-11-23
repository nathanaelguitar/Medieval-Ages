#!/usr/bin/env python3
"""Checks the Portuguese (Arcabuzeiro) voice bank, audio/voice_pt_bank.js, without a browser.

    python3 tests/test_voice_pt.py

1. The bank file is the JS the game loads (window.PE_AUDIO["voice_pt"]=...) and parses as JSON.
2. It holds soldier_pt_{select,attack}, vill_m_pt_{select,ack,work} and vill_f_pt_{select,ack,work}, each with >= 3 clips.
3. Every clip decodes as 16-bit mono 22.05 kHz WAV, 0.15 s to 4 s long, and is not silent.
4. index.html loads banks as loadBank('voice_'+civ(0,'voice')), and pack_audio.py knows the 'voice_pt' bank name.
The bank is live: the Portuguese civ declares voice:['pt', ...] (it was inert until Portugal became playable).
"""
import base64, io, json, re, sys, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETS = {"soldier_pt": ("select", "attack"), "vill_m_pt": ("select", "ack", "work"), "vill_f_pt": ("select", "ack", "work")}
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


src = (ROOT / "ios/WebGame/audio/voice_pt_bank.js").read_text()
m = re.search(r'window\.PE_AUDIO\["voice_pt"\]=(\{.*\});\s*$', src, re.S)
check(bool(m), "bank file assigns window.PE_AUDIO[\"voice_pt\"]")
bank = json.loads(m.group(1)) if m else {}
for v, sets in SETS.items():
    for s in sets:
        e = bank.get(f"{v}_{s}")
        n = len(e["clips"]) if e else 0
        check(n >= 3, f"{v}_{s}: {n} clips (>= 3)")
        for i, c in enumerate(e["clips"] if e else []):
            w = wave.open(io.BytesIO(base64.b64decode(c)))
            dur = w.getnframes() / w.getframerate()
            data = w.readframes(w.getnframes())
            ok = w.getsampwidth() == 2 and w.getnchannels() == 1 and w.getframerate() == 22050 and 0.15 <= dur <= 4 and any(data)
            if not ok:
                check(False, f"{v}_{s}[{i}] format/duration ({w.getframerate()} Hz, {dur:.2f}s)")
check(len(bank["soldier_pt_attack"]["clips"]) == 9, "soldier_pt_attack has 9 clips (one per cry, the owner's picks 2026-11-20)")
check(len(bank["soldier_pt_select"]["clips"]) == 3 and len(bank["vill_m_pt_ack"]["clips"]) == 16 and len(bank["vill_f_pt_work"]["clips"]) == 3, "line counts match the German structure (soldier 3 select; villagers 4 select, 8x2 ack, 3 work)")
check(not (set(bank) - {f"{v}_{s}" for v, ss in SETS.items() for s in ss}), "no unexpected sound keys")
html = (ROOT / "ios/WebGame/index.html").read_text()
check("loadBank('voice_'+vk)" in html, "index.html loads voice_<civ voice key>")
check("'voice_pt'" in (ROOT / "art/pipeline/pack_audio.py").read_text() or '"voice_pt"' in (ROOT / "art/pipeline/pack_audio.py").read_text(), "pack_audio.py knows voice_pt")
check("cv==='pt'" in html, "voice() plays the pt set in Spanish UI language")
check("voice:['pt'" in html, "a civ declares voice:['pt', ...] (the bank is live: Portugal is playable)")
sys.exit(1 if fails else 0)
