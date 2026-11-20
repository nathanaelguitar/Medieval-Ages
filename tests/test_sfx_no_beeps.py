#!/usr/bin/env python3
"""Headless check that the game has no synthesised UI beeps: every UI cue is an authored clip from audio/ui_bank.js.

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

CUES = ["sel", "ok", "no", "coin", "atk", "horn", "done", "crash", "victory", "defeat"]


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
        # 2. the bank is not there yet: create the context, call every cue at once, before decodeAudioData can have finished
        early = page.evaluate("""(() => {
          initAudio();
          const had = Object.keys(BANK).filter(k => k.startsWith('ui_') || k === 'hand_gonne_shot').length;
          window.__osc.length = 0; window.__bufsrc = 0;
          for (const k of %s) sfx(k);
          return [had, window.__osc.length, window.__bufsrc];
        })()""" % CUES)
        check(early[0] == 0, f"bank not decoded yet at the first cue (ui keys in BANK: {early[0]})")
        check(early[1] == 0 and early[2] == 0, f"cues before the bank decodes are silent: {early[1]} oscillators, {early[2]} buffer sources")
        page.evaluate("loadBank('sfx')")           # 'crash' (a building lost) is the sfx bank's building_collapse; the game loads it at Begin
        page.wait_for_timeout(4000)
        # 1. banks decoded
        want = sorted({m[0] for m in page.evaluate("Object.values(SFXMAP)")} | {"hand_gonne_shot", "ui_pause", "ui_resume"})
        have = page.evaluate("(w => w.map(k => [k, BANK[k] ? BANK[k].bufs.length : 0]))", want)
        for k, n in have:
            check(n > 0, f"bank clip {k}: {n} decoded take(s)")
        gun = dict(have).get("hand_gonne_shot", 0)
        check(gun >= 2, f"hand_gonne_shot has {gun} takes (want 2 or more, taken in turn)")
        # 3. every cue: buffer source, no oscillator
        for k in CUES:
            r = page.evaluate("""(k => { window.__osc.length = 0; window.__bufsrc = 0; sfx(k); return [window.__osc.length, window.__bufsrc]; })""", k)
            check(r[0] == 0 and r[1] == 1, f"sfx('{k}'): {r[0]} oscillators, {r[1]} buffer source(s)")
        # 4. pause / resume
        page.evaluate("document.getElementById('startBtn').click()")
        page.wait_for_timeout(800)
        r = page.evaluate("""(() => { window.__osc.length = 0; window.__bufsrc = 0; setPaused(true); const a = [window.__osc.length, window.__bufsrc];
          window.__osc.length = 0; window.__bufsrc = 0; setPaused(false); return [a, [window.__osc.length, window.__bufsrc]]; })()""")
        check(r[0][0] == 0 and r[0][1] >= 1, f"pause cue: {r[0][0]} oscillators, {r[0][1]} buffer source(s)")
        check(r[1][0] == 0 and r[1][1] >= 1, f"resume cue: {r[1][0]} oscillators, {r[1][1]} buffer source(s)")
        # 5. the gun
        r = page.evaluate("""(() => { const u = units.find(x => x.team === 0); const [sx, sy] = w2s(u.x, u.y); camX = sx; camY = sy; zoom = 1.5;
          window.__osc.length = 0; window.__bufsrc = 0; window.__biquad = 0;
          const takes = new Set(); let bs = 0;
          for (let i = 0; i < 6; i++) { gunShot(u, [u.x + 3, u.y]); }
          return [window.__osc.length, window.__bufsrc, window.__biquad]; })()""")
        check(r[0] == 0 and r[1] == 6 and r[2] == 0, f"6 gunShot(): {r[0]} oscillators, {r[1]} buffer sources, {r[2]} filters (want 0 / 6 / 0)")
        # nothing in the whole session made an oscillator
        n_osc = page.evaluate("window.__osc.length")
        check(n_osc == 0, f"oscillators created after the banks loaded: {n_osc}")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
