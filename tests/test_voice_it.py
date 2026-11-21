#!/usr/bin/env python3
"""Checks the Italian (Condottiero / Genoese Crossbowman) voice bank, audio/voice_it_bank.js, without a browser.

    python3 tests/test_voice_it.py

1. The bank file is the JS the game loads (window.PE_AUDIO["voice_it"]=...) and parses as JSON.
2. It holds soldier_it_{select,attack}, vill_m_it_{select,ack,work} and vill_f_it_{select,ack,work}, each with >= 3 clips.
3. Every clip decodes as 16-bit mono 22.05 kHz WAV, 0.15 s to 4 s long, and is not silent.
4. index.html loads banks as loadBank('voice_'+civ(0,'voice')), and pack_audio.py knows the 'voice_it' bank name.
The bank is inert: no civ declares voice:['it', ...] yet (that arrives with the Italian civ).
"""
import base64, io, json, re, sys, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETS = {"soldier_it": ("select", "attack"), "vill_m_it": ("select", "ack", "work"), "vill_f_it": ("select", "ack", "work")}
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


src = (ROOT / "ios/WebGame/audio/voice_it_bank.js").read_text()
m = re.search(r'window\.PE_AUDIO\["voice_it"\]=(\{.*\});\s*$', src, re.S)
check(bool(m), "bank file assigns window.PE_AUDIO[\"voice_it\"]")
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
# before the owner's picks: 12 cries, 2 clips each (custom takes for the charged cries, local takes for the rest); after: one clip per cry
check(12 <= len(bank["soldier_it_attack"]["clips"]) <= 24, "soldier_it_attack has 12 (picked) to 24 (unpicked) clips for the 12 cries")
check(len(bank["soldier_it_select"]["clips"]) == 4 and len(bank["vill_m_it_ack"]["clips"]) == 16 and len(bank["vill_f_it_work"]["clips"]) == 3 and len(bank["vill_m_it_select"]["clips"]) == 4, "line counts match the other civs (soldier 4 select; villagers 4 select, 8x2 ack, 3 work)")
check(not (set(bank) - {f"{v}_{s}" for v, ss in SETS.items() for s in ss}), "no unexpected sound keys")
html = (ROOT / "ios/WebGame/index.html").read_text()
check("loadBank('voice_'+vk)" in html, "index.html loads voice_<civ voice key>")
check("'voice_it'" in (ROOT / "art/pipeline/pack_audio.py").read_text() or '"voice_it"' in (ROOT / "art/pipeline/pack_audio.py").read_text(), "pack_audio.py knows voice_it")
check("cv==='it'" in html, "voice() plays the it set in Spanish UI language")
check("voice:['it'" not in html, "inert: no civ declares voice:['it', ...] yet")
sys.exit(1 if fails else 0)
