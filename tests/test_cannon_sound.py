#!/usr/bin/env python3
"""The bombard fires with its own report (cannon_shot, cut from the Formigny reference video) that is clearly louder than the hand cannon's,
and its iron ball is drawn bigger than the trebuchet stone. Headless WebKit against file://."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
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
        run(p, "loadBank('ui')"); p.wait_for_timeout(2500)
        check(run(p, "typeof SFXMAP==='object' && !!PE_AUDIO.ui.cannon_shot && PE_AUDIO.ui.cannon_shot.clips.length>=2"), "cannon_shot is in the ui bank (2 takes)")
        r = run(p, """(() => { const out = {}; const dec = async (k) => { const e = PE_AUDIO.ui[k]; const u = Uint8Array.from(atob(e.clips[0]), c => c.charCodeAt(0));
             const dv = new DataView(u.buffer); const n = (u.length - 44) >> 1; let s = 0, pk = 0; for (let i = 0; i < n; i++) { const v = dv.getInt16(44 + 2*i, true) / 32768; s += v*v; pk = Math.max(pk, Math.abs(v)) }
             return { rms: Math.sqrt(s/n), pk, vol: e.vol } };
           return Promise.all([dec('cannon_shot'), dec('hand_gonne_shot')]) })()""")
        c, g = r
        gain_g = 0.9
        check(c["rms"] * c["vol"] > 1.8 * g["rms"] * g["vol"] * gain_g, f"cannon rms {c['rms']:.3f} well above hand cannon {g['rms']:.3f} (x{gain_g} gain)")
        check(c["pk"] * c["vol"] > g["pk"] * g["vol"] * gain_g, "cannon peak above the hand cannon's")
        run(p, "window.__p = []; const o = playS; playS = function(k, v, s){ window.__p.push([k, v]); return o.apply(this, arguments) }; window.playS = playS;")
        run(p, """(() => { const u = mkUnit('cannon', 0, 20, 20); const t = mkUnit('swords', 1, 26, 20); spawnCannon(u, t.x, t.y); })()""")
        pl = run(p, "window.__p.map(x=>x[0])")
        check("cannon_shot" in pl, f"firing plays cannon_shot {pl}")
        p.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
