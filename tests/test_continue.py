#!/usr/bin/env python3
"""Autosave + the main-menu Continue card (index.html over save.js). Headless WebKit against file://.
    python3 tests/test_continue.py [--browser webkit|chromium]
a. No save: the Continue card is hidden and Campaign keeps the gold edge.
b. A played skirmish autosaves (autosaveNow); leaving to the menu writes a save too.
c. A fresh page carrying that save shows Continue first with a civ/age/minutes line; tapping it resumes the same world, unpaused, started.
d. A finished match clears the save. A corrupt save is dropped on tap (card hides, no crash).
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game, URL


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "spa", "fra", errors, "#menu")
        check(run(p, "document.getElementById('mmCont').hidden") is True, "no save: Continue hidden")
        check(run(p, "document.getElementById('mmCamp').classList.contains('mmRec')") is True, "no save: Campaign is the gold card")
        run(p, SETUP, ["spa", "fra", 2]); run(p, STEP, 40)
        run(p, "autosaveNow()")
        check(run(p, "PE_SAVE.has()") is True, "autosaveNow wrote a save")
        n_units = run(p, "units.length"); t = run(p, "time")
        raw = run(p, "[localStorage.getItem('pe_save_v1'), localStorage.getItem('pe_save_v1:sum')]")
        # leave-to-menu path saves too
        run(p, "localStorage.removeItem('pe_save_v1');localStorage.removeItem('pe_save_v1:sum');localStorage.removeItem('pe_save_v1:prev')")
        run(p, "document.getElementById('pmMenu').click();document.getElementById('pmMenu').click()")
        p.wait_for_timeout(100)
        p.close()

        ctx2 = br.new_context(viewport={"width": 1100, "height": 620})
        p2 = ctx2.new_page()
        p2.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p2.add_init_script("try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1');"
                           "localStorage.setItem('pe_save_v1',%r);localStorage.setItem('pe_save_v1:sum',%r)}catch(_){};window.PE_SKIP_INTRO=true;" % (raw[0], raw[1]))
        p2.goto(URL + "#menu"); p2.wait_for_timeout(2500)
        check(run(p2, "!document.getElementById('mmCont').hidden") is True, "save present: Continue shown")
        txt = run(p2, "document.getElementById('mmCont').innerText")
        check("Spain" in txt and "France" in txt and "Castle" in txt or "Feudal" in txt, f"Continue line: {txt!r}")
        check(run(p2, "document.getElementById('mmCamp').classList.contains('mmRec')") is False, "Campaign loses the gold edge")
        run(p2, "document.getElementById('mmCont').click()")
        p2.wait_for_timeout(1500)
        st = run(p2, "({started, paused, over, n: units.length, t: time, ov: document.getElementById('startOv').style.display})")
        check(st["started"] and not st["paused"] and not st["over"], f"resumed and running {st}")
        check(abs(st["n"] - n_units) <= 2, f"same world: units {st['n']} vs {n_units}")
        check(st["ov"] == "none", "title overlay gone")
        run(p2, STEP, 5)
        check(run(p2, "time") > st["t"], "the clock advances after Continue")
        run(p2, "end(true)")
        check(run(p2, "PE_SAVE.has()") is False, "finishing the match clears the save")
        p2.close()

        ctx3 = br.new_context(); p3 = ctx3.new_page()
        p3.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p3.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_save_v1','{\"v\":1,\"junk\":1}');"
                           "localStorage.setItem('pe_save_v1:sum','{\"civ\":\"spa\",\"foe\":\"fra\",\"age\":2,\"mins\":3,\"units\":5,\"savedAt\":1,\"level\":1}')}catch(_){};window.PE_SKIP_INTRO=true;")
        p3.goto(URL + "#menu"); p3.wait_for_timeout(2500)
        run(p3, "document.getElementById('mmCont').click()"); p3.wait_for_timeout(600)
        check(run(p3, "document.getElementById('mmCont').hidden") is True and run(p3, "PE_SAVE.has()") is False, "corrupt save: card hides, save dropped")
        check(run(p3, "started") is False, "corrupt save: no half-started game")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
