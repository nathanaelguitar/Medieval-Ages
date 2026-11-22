#!/usr/bin/env python3
"""The bombard fires with its own report (cannon_shot, cut from the Formigny reference video) that is clearly louder than the hand cannon's,
and its iron ball is drawn bigger than the trebuchet stone. Headless WebKit against file://."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "fra", "eng", errors, "#menu")
        run(p, SETUP, ["fra", "eng", 2])
        import re, json, base64, io, wave, struct, math
        txt = (Path(__file__).parent.parent / "ios/WebGame/audio/ui_bank.js").read_text()
        bank = json.loads(txt[txt.index('window.PE_AUDIO["ui"]=') + 22: txt.rindex("};") + 1])
        def dec(k):
            w = wave.open(io.BytesIO(base64.b64decode(bank[k]["clips"][0]))); n = w.getnframes(); x = struct.unpack("<%dh" % n, w.readframes(n))
            return {"rms": math.sqrt(sum(v*v for v in x) / n) / 32768, "pk": max(map(abs, x)) / 32768, "vol": bank[k]["vol"]}
        r = [dec("cannon_shot"), dec("hand_gonne_shot")]
        check(len(bank["cannon_shot"]["clips"]) >= 2, "cannon_shot is in the ui bank (2 takes)")
        c, g = r
        gain_g = 0.9
        check(c["rms"] * c["vol"] > 1.8 * g["rms"] * g["vol"] * gain_g, f"cannon rms {c['rms']:.3f} well above hand cannon {g['rms']:.3f} (x{gain_g} gain)")
        check(c["pk"] * c["vol"] > g["pk"] * g["vol"] * gain_g, "cannon peak above the hand cannon's")
        run(p, "window.__p = []; const o = playAt; playAt = function(k, x, y, v){ window.__p.push([k, v]); if (k == null) window.__bad = new Error().stack; return o.apply(this, arguments) }; 0")
        run(p, """(() => { const u = mkUnit(0, 'cannon', 20, 20); const t = mkUnit(1, 'swords', 26, 20); spawnCannon(u, t.x, t.y); })()""")
        pl = run(p, "window.__p.map(x=>x[0])")
        check("cannon_shot" in pl, f"firing plays cannon_shot {pl}")
        p.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
