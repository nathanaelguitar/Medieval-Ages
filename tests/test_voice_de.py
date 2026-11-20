#!/usr/bin/env python3
"""Checks the German (Holy Roman Empire / Doppelsoeldner) voice bank, audio/voice_de_bank.js, without a browser.

    python3 tests/test_voice_de.py

1. The bank file is the JS the game loads (window.PE_AUDIO["voice_de"]=...) and parses as JSON.
2. It holds soldier_de_{select,attack}, vill_m_de_{select,ack,work} and vill_f_de_{select,ack,work}, each with >= 3 clips.
3. Every clip decodes as 16-bit mono 22.05 kHz WAV, 0.15 s to 4 s long, and is not silent.
4. index.html loads banks as loadBank('voice_'+civ(0,'voice')), and pack_audio.py knows the 'voice_de' bank name.
The bank is inert: no civ declares voice:['de', ...] yet (that arrives with the HRE civ).
"""
import base64, io, json, re, sys, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETS = {"soldier_de": ("select", "attack"), "vill_m_de": ("select", "ack", "work"), "vill_f_de": ("select", "ack", "work")}
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


src = (ROOT / "ios/WebGame/audio/voice_de_bank.js").read_text()
m = re.search(r'window\.PE_AUDIO\["voice_de"\]=(\{.*\});\s*$', src, re.S)
check(bool(m), "bank file assigns window.PE_AUDIO[\"voice_de\"]")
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
check(len(bank["soldier_de_attack"]["clips"]) == 9, "soldier_de_attack has the owner's 9 war cries")
check(len(bank["vill_m_de_ack"]["clips"]) == 15, "vill_m_de_ack has 15 clips (14 + the restored ack_6)")
es = re.search(r'window\.PE_AUDIO\["voice_es"\]=(\{.*\});\s*$', (ROOT / "ios/WebGame/audio/voice_es_bank.js").read_text(), re.S)
check(bool(es) and len(json.loads(es.group(1))["soldier_es_attack"]["clips"]) == 8, "voice_es soldier_es_attack has the owner's 8 war cries")
check(not (set(bank) - {f"{v}_{s}" for v, ss in SETS.items() for s in ss}), "no unexpected sound keys")
html = (ROOT / "ios/WebGame/index.html").read_text()
check("loadBank('voice_'+vk)" in html, "index.html loads voice_<civ voice key>")
check("'voice_de'" in (ROOT / "art/pipeline/pack_audio.py").read_text() or '"voice_de"' in (ROOT / "art/pipeline/pack_audio.py").read_text(), "pack_audio.py knows voice_de")
sys.exit(1 if fails else 0)
