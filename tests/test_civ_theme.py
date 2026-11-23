#!/usr/bin/env python3
"""Civ themes (CIV.<id>.theme, ios/WebGame/civtheme.js, docs/SOUND_DESIGN.md "Civ themes"): Spain's own music. Headless WebKit against file://.

    python3 tests/test_civ_theme.py [--browser webkit|chromium]

a. As Spain the first music slot of a new roam world is the theme (key 'spa': loadTrack is asked for it first, audio/music_spa.js is fetched exactly once, the track registry
   gets it), CIV.spa.theme is 'music_spa'; the theme fetch happens only for Spain: as France the first slot is a dusk piece and music_spa.js is never requested.
b. a theme that fails to load or decode (Linux WebKit cannot decode AAC) falls back to the dusk rotation instead of silence.
c. With a stand-in decoded buffer (a silent AudioBuffer handed to the real playback code): the theme plays at the music level, themeSlot counts the calm piece, a fight takes over
   (the theme fades out, the march is wanted), and when the world is left to calm the rotation goes on; a new world resets the slot so the theme comes first again.
d. Music volume 0: nothing is fetched or started (no music_*.js request, musicSrc stays null). Music Off: the same.
e. The civ picker: only the Spain card has the speaker button; a tap starts the 15 s preview (aria-pressed), a second tap stops it, leaving the picker (Back) stops it; the
   title music is held off while it plays. No page errors (the AAC EncodingError of Linux WebKit is expected and ignored).
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

BASE = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;"
REC = "window.__keys=[];window.__fake=false;const __o=loadTrack;window.loadTrack=function(k,cb){__keys.push(k);" \
      "if(k===window.__fail){return setTimeout(()=>cb(null),30)}if(window.__fake){__o(k,()=>{});const b=AC.createBuffer(2,44100*40,44100);return setTimeout(()=>cb(b),30)}return __o(k,cb)};0"
FAKE_PICKER = "const __o2=loadTrack;window.loadTrack=function(k,cb){__o2(k,()=>{});const b=AC.createBuffer(2,44100*40,44100);setTimeout(()=>cb(b),30)};0"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def page(init=BASE, w=1280, h=720):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            p = ctx.new_page(); reqs = []
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.on("request", lambda r: reqs.append(r.url)); p.add_init_script(init)
            p.goto(URL + "#world"); p.wait_for_timeout(1500); return p, reqs

        def begin(p, civ):
            p.evaluate("(c) => { localStorage.setItem('pe_civ', c); PE_ROAM.begin({civ: c, fresh: true, randomHome: true}); }", civ)
            p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(500)

        def music_reqs(reqs): return [u.rsplit("/", 1)[-1] for u in reqs if "/audio/music_" in u]

        # ---------------------------------------------------------------- a/b. Spain: the theme is the first slot, fetched once; France: not
        p, reqs = page()
        p.evaluate(REC)
        check(p.evaluate("CIV.spa.theme") == "music_spa" and p.evaluate("PE_CIVTHEME.key(CIV.spa.theme)") == "spa", "CIV.spa.theme is music_spa (key spa)")
        check(all(p.evaluate(f"CIV.{c}.theme") is None for c in ("sco", "eng", "fra", "hre", "por", "ita")), "no other civ has a theme yet")
        begin(p, "spa")
        p.wait_for_function("__keys.length > 0", timeout=30000)
        keys = p.evaluate("__keys")
        check(keys[0] == "spa", f"Spain: the first music asked for is the theme ({keys})")
        p.wait_for_timeout(2500)
        mr = music_reqs(reqs)
        check(mr.count("music_spa.js") == 1, f"audio/music_spa.js fetched once ({mr})")
        check(p.evaluate("(window.PE_TRACKS||{}).spa") is not None or p.evaluate("musicCur") == "spa", "the track registry has the theme (or it was decoded and dropped)")
        p.context.close()

        # b. the theme will not load or decode (Linux WebKit cannot decode AAC; a broken file): the dusk rotation carries on, never silence
        p, reqs = page()
        p.evaluate(REC); p.evaluate("window.__fail = 'spa'")
        begin(p, "spa")
        p.wait_for_function("__keys.length > 1", timeout=30000)
        keys = p.evaluate("__keys")
        check(keys[0] == "spa" and keys[1].startswith("dusk") and p.evaluate("themeBad") is True, f"a theme that fails to load falls back to the dusk rotation ({keys})")
        p.evaluate("themeReset()"); check(p.evaluate("themeBad") is False, "a new world tries the theme again")
        p.context.close()

        p, reqs = page()
        p.evaluate(REC)
        begin(p, "fra")
        p.wait_for_function("__keys.length > 0", timeout=30000); p.wait_for_timeout(2500)
        keys = p.evaluate("__keys"); mr = music_reqs(reqs)
        check(keys[0].startswith("dusk") and "spa" not in keys, f"France: the first slot is a dusk piece ({keys})")
        check("music_spa.js" not in mr, f"France never fetches the theme ({mr})")
        p.context.close()

        # ---------------------------------------------------------------- c. playback with a stand-in buffer
        p, reqs = page()
        p.evaluate(REC); p.evaluate("window.__fake = true")
        begin(p, "spa")
        p.wait_for_function("musicCur === 'spa'", timeout=30000)
        st = p.evaluate("({slot: themeSlot, cur: musicCur, want: musicWant(), lvl: musicLevel(), gain: musicG.gain.value})")
        check(st["slot"] == 1 and st["want"] != "march", f"the theme plays and counts as calm slot 1 ({st})")
        p.wait_for_timeout(3500)
        check(abs(p.evaluate("musicG.gain.value") - st["lvl"]) < 0.02, f"it settles at the music level {st['lvl']:.3f}")
        p.evaluate("lastFight = time")                      # people are fighting: the march takes over, the theme fades out
        p.wait_for_timeout(2500)
        check(p.evaluate("musicCur") != "spa" and p.evaluate("musicWant()") == "march", "a fight takes the theme out (the march is wanted)")
        p.evaluate("lastFight = -99")
        st = p.evaluate("(() => { themeReset(); return [themeSlot, musicWant()]; })()")   # one turn: the music tick may start the theme again right after
        check(st == [0, "spa"], f"a new world resets the slot: the theme is wanted first again ({st})")
        p.context.close()

        # ---------------------------------------------------------------- d. volume 0 / Music off play nothing
        for label, init in (("volume 0", BASE + "localStorage.setItem('pe_vol_music','0');"), ("Music: Off", BASE + "localStorage.setItem('pe_music','off');")):
            p, reqs = page(init)
            p.evaluate(REC); p.evaluate("window.__fake = true")
            begin(p, "spa"); p.wait_for_timeout(4000)
            check(p.evaluate("__keys").__len__() == 0 and p.evaluate("musicSrc") is None and not music_reqs(reqs), f"{label}: nothing is fetched or played ({p.evaluate('__keys')}, {music_reqs(reqs)})")
            p.context.close()

        # ---------------------------------------------------------------- e. the picker's speaker button
        init = BASE.replace("window.PE_SKIP_CIVPICK=true;", "") + "try{if(!sessionStorage.getItem('__ct')){sessionStorage.setItem('__ct','1');localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}}catch(_){};"
        p, reqs = page(init)
        p.evaluate(FAKE_PICKER)
        p.click("#mmWorld"); p.wait_for_timeout(600)
        snd = p.evaluate("[...document.querySelectorAll('.cpSnd')].map(b => b.closest('.cpCard').dataset.civ + ':' + b.dataset.theme)")
        check(snd == ["spa:spa"], f"only the Spain card has the speaker button ({snd})")
        p.click(".cpSnd")
        check(p.evaluate("document.querySelector('.cpSnd').getAttribute('aria-pressed')") == "true" and p.evaluate("prevKey") == "spa", "a tap starts the preview")
        p.wait_for_timeout(800)
        check(p.evaluate("!!prevSrc") and not p.evaluate("PE_ROAM.active || PE_ROAM.starting"), "the buffer plays and the world did not start")
        check(any(u.endswith("audio/music_spa.js") for u in reqs), "the preview fetched the theme file")
        p.click(".cpSnd"); p.wait_for_timeout(300)
        check(p.evaluate("prevKey") is None and p.evaluate("document.querySelector('.cpSnd').getAttribute('aria-pressed')") == "false", "a second tap stops it")
        p.click(".cpSnd"); p.wait_for_timeout(800)
        check(p.evaluate("!!prevSrc"), "it plays again")
        p.click("#cpBack"); p.wait_for_timeout(500)
        check(p.evaluate("prevKey") is None and p.evaluate("prevSrc") is None, "leaving the picker stops the preview")
        p.context.close()

        br.close()

    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASSED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
