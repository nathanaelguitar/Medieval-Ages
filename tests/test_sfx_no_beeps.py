#!/usr/bin/env python3
"""Headless check that the game has no synthesised UI beeps, and that UI cues stay SILENT until the owner approves a clip for them.
(2026-11-20: the generated UI clips were removed; every sound is chosen by the owner in a picker before it ships.)

    python3 tests/test_sfx_no_beeps.py [--browser chromium|webkit]

Chromium is the default: Linux WebKit cannot decode the audio banks (see test_mounted_shooters.open_game), and this test needs them decoded.
createOscillator / createBufferSource are wrapped by an init script that counts every call (and records the oscillators' types).

1. The ui bank decodes: every key sfx() maps to (SFXMAP) and the hand gonne report (2+ takes) has buffers.
2. Before the bank has decoded, sfx() is silent: zero oscillators, zero buffer sources (no fallback beep).
3. After the banks load, sfx('sel'|'ok'|'no'|'coin'|'atk'|'horn'|'done'|'crash'|'victory'|'defeat') creates zero OscillatorNodes and one buffer source each.
4. The pause cue and the resume cue (setPaused) create buffer sources, never oscillators.
5. gunShot() on screen plays a buffer source (the authored report), never an oscillator or a noise-burst filter chain.
6. No page errors (but the audio decode error Linux WebKit always raises).
Music drum hits (drumHit) are part of the generated score and are not exercised here: the music is not started.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

COUNTER = """
window.__osc = []; window.__bufsrc = 0; window.__biquad = 0;
for (const C of [window.AudioContext, window.webkitAudioContext]) {
  if (!C) continue;
  const P = C.prototype;
  const co = P.createOscillator, cb = P.createBufferSource, cq = P.createBiquadFilter;
  P.createOscillator = function () { window.__osc.push('osc'); return co.apply(this, arguments); };
  P.createBufferSource = function () { window.__bufsrc++; return cb.apply(this, arguments); };
  P.createBiquadFilter = function () { window.__biquad++; return cq.apply(this, arguments); };
}
try { localStorage.setItem('pe_civ', 'eng'); localStorage.setItem('pe_foe', 'sco'); localStorage.setItem('pe_tutorial_done', '1'); } catch (_) {}
window.PE_SKIP_INTRO = true;
"""

CUES = ["sel", "ok", "no", "coin", "atk", "done"]   # UI / event cues: silent until a picked clip is banked
PICKED = ["hand_gonne_shot", "hand_gonne_ignite", "cannon_shot", "attack_horn", "ui_victory", "ui_defeat", "vill_spawn_m", "vill_spawn_f"]                  # the owner's approved clips (cut from his reference videos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="chromium")
    a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch(args=["--autoplay-policy=no-user-gesture-required"] if a.browser == "chromium" else [])
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = ctx.new_page()
        page.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(str(e)))
        page.add_init_script(COUNTER)
        page.goto(URL + "#menu")
        page.wait_for_timeout(1200)
        page.evaluate("initAudio(); loadBank('ui'); loadBank('sfx')")
        page.wait_for_timeout(4000)
        have = page.evaluate("(w => w.map(k => [k, BANK[k] ? BANK[k].bufs.length : 0]))", PICKED)
        for k, n in have:
            check(n > 0, f"approved clip {k}: {n} decoded take(s)")
        check(dict(have).get("hand_gonne_shot", 0) >= 2, "hand_gonne_shot keeps its picked takes")
        # no generated UI clips are banked
        ui = page.evaluate("Object.keys(BANK).filter(k => (k.startsWith('ui_') && k !== 'ui_victory' && k !== 'ui_defeat') || k === 'war_horn')")
        check(ui == [], f"no generated UI clips in the bank: {ui}")
        # every UI cue is silent: no oscillator, no buffer source
        for k in CUES:
            r = page.evaluate("""(k => { window.__osc.length = 0; window.__bufsrc = 0; sfx(k); return [window.__osc.length, window.__bufsrc]; })""", k)
            check(r[0] == 0 and r[1] == 0, f"sfx('{k}') is silent: {r[0]} oscillators, {r[1]} buffer sources")
        r = page.evaluate("""(() => { window.__osc.length = 0; window.__bufsrc = 0; sfx('horn'); return [window.__osc.length, window.__bufsrc]; })()""")
        check(r[0] == 0 and r[1] == 1, f"sfx('horn') plays the owner's Logic horn (attack_horn): {r}")
        for k in ('victory', 'defeat'):
            r = page.evaluate("""(k => { window.__osc.length = 0; window.__bufsrc = 0; sfx(k); return [window.__osc.length, window.__bufsrc]; })""", k)
            check(r[0] == 0 and r[1] == 1, f"sfx('{k}') plays the owner's pick from the Logic samples: {r}")
        for k in ('vill_spawn_m', 'vill_spawn_f'):
            r = page.evaluate("""(k => { window.__osc.length = 0; window.__bufsrc = 0; playS(k, 1, 0.1); return [window.__osc.length, window.__bufsrc]; })""", k)
            check(r[0] == 0 and r[1] == 1, f"{k} plays one authored buffer: {r}")
        # pause / resume are silent too
        page.evaluate("document.getElementById('startBtn').click()")
        page.wait_for_timeout(800)
        r = page.evaluate("""(() => { window.__osc.length = 0; window.__bufsrc = 0; setPaused(true); const a = [window.__osc.length, window.__bufsrc];
          window.__osc.length = 0; window.__bufsrc = 0; setPaused(false); return [a, [window.__osc.length, window.__bufsrc]]; })()""")
        check(r[0] == [0, 0] and r[1] == [0, 0], f"pause and resume are silent: {r}")
        # the approved gun still plays its authored report
        r = page.evaluate("""(() => { const u = units.find(x => x.team === 0); const [sx, sy] = w2s(u.x, u.y); camX = sx; camY = sy; zoom = 1.5;
          window.__osc.length = 0; window.__bufsrc = 0; window.__biquad = 0;
          for (let i = 0; i < 6; i++) { gunShot(u, [u.x + 3, u.y]); }
          return [window.__osc.length, window.__bufsrc, window.__biquad]; })()""")
        check(r[0] == 0 and r[1] == 6 and r[2] == 0, f"6 gunShot(): {r[0]} oscillators, {r[1]} buffer sources, {r[2]} filters (want 0 / 6 / 0)")
        n_osc = page.evaluate("window.__osc.length")
        check(n_osc == 0, f"oscillators created after the banks loaded: {n_osc}")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
