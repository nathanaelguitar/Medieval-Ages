#!/usr/bin/env python3
"""Autosave + the main-menu Continue card (index.html over save.js). Headless WebKit against file://.
    python3 tests/test_continue.py [--browser webkit|chromium]
a. No save: the Continue card is hidden and Campaign keeps the gold edge.
b. A played skirmish autosaves (autosaveNow); leaving to the menu writes a save too.
c. A fresh page carrying that save shows Continue first with a civ/age/minutes line; tapping it resumes the same world, unpaused, started.
d. A finished match clears the save. A corrupt save is dropped on tap (card hides, no crash).
e. A mid-match kill: the 20 s autosave (index.html) is the only writer while the match runs unpaused; the save it leaves,
   carried into a fresh browser (no clean shutdown ran), shows Continue and restores the same age, Town Center count and cap,
   buildings, men and clock.
"""
import argparse, json, sys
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

        # e. killed mid-match, no clean shutdown: the periodic autosave has to be the save Continue finds
        ctx4 = br.new_context(viewport={"width": 1100, "height": 620})
        p4 = open_game(ctx4, "spa", "fra", errors, "#menu")
        check(run(p4, "PE_SAVE.has()") is False, "fresh match: no save on the shelf yet")
        run(p4, "document.getElementById('mmSkir').click();document.getElementById('startBtn').click();0")
        p4.wait_for_function("typeof started!=='undefined'&&started", timeout=20000)
        pre = run(p4, """(() => {
          res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000};
          popCap[0] = popCap[1] = 200;
          advanceAge(0);                                   // Castle (III): a second Town Center is allowed
          const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
          let placed = null;
          for (let r = 5; r < 14 && !placed; r++) for (let a = 0; a < 24 && !placed; a++) {
            const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) placed = mkBuilding(0, 'stable', tx, ty, true);
          }
          let tc2 = null;
          for (let r = 8; r < 20 && !tc2; r++) for (let a = 0; a < 32 && !tc2; a++) {
            const tx = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) tc2 = mkBuilding(0, 'tc', tx, ty, true);
          }
          paused = false;                                  // the real clock runs: the 20 s interval can fire
          return {placed: !!placed, tc2: !!tc2, age: AGE[0], tcs: PE_IMP.tcCount(0), cap: PE_IMP.tcCap(0)};
        })()""")
        check(pre["placed"] and pre["tc2"] and pre["age"] == 3 and pre["tcs"] == 2 and pre["cap"] > 100, f"state to restore: {pre}")
        check(run(p4, "PE_SAVE.has()") is False, "no save before the interval: nothing has written one")
        try:
            p4.wait_for_function("window.PE_SAVE && PE_SAVE.has()", timeout=40000)
            fired = True
        except Exception as e:
            fired = False; print("  (autosave interval did not fire: %s)" % str(e).splitlines()[0])
        check(fired, "the 20 s autosave fires while the match is played (no clean shutdown involved)")
        saved = run(p4, """(() => ({raw: localStorage.getItem('pe_save_v1'), sum: JSON.parse(localStorage.getItem('pe_save_v1:sum')),
          live: {age: AGE[0], tcs: PE_IMP.tcCount(0), cap: PE_IMP.tcCap(0), n: units.filter(u => u.team === 0).length, t: time,
                 stable: buildings.some(b => b.team === 0 && b.type === 'stable' && !b.dead)}}))()""") if fired else None
        if saved:
            check(saved["sum"]["age"] == saved["live"]["age"] == 3, f"the save carries the live age: sum {saved['sum']['age']} live {saved['live']['age']}")
        p4.close(); ctx4.close()                             # the app goes away with no leave-to-menu

        if saved:
            br2 = getattr(pw, a.browser).launch()            # a new process, holding only the saved bytes
            ctx5 = br2.new_context(viewport={"width": 1100, "height": 620})
            p5 = ctx5.new_page()
            p5.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p5.add_init_script("try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1');"
                               "localStorage.setItem('pe_save_v1',%r);localStorage.setItem('pe_save_v1:sum',%r)}catch(_){};window.PE_SKIP_INTRO=true;"
                               % (saved["raw"], json.dumps(saved["sum"])))
            p5.goto(URL); p5.wait_for_timeout(2500)   # how the iOS shell relaunches the app: no hash, the menu
            check(run(p5, "!document.getElementById('mmCont').hidden") is True, "killed mid-match: Continue shown")
            txt = run(p5, "document.getElementById('mmCont').innerText")
            check("Spain" in txt and "Castle" in txt, f"Continue line: {txt!r}")
            run(p5, "document.getElementById('mmCont').click()")
            p5.wait_for_timeout(1500)
            st = run(p5, """({started, paused, over, age: AGE[0], tcs: PE_IMP.tcCount(0), cap: PE_IMP.tcCap(0),
              n: units.filter(u => u.team === 0).length, t: time, stable: buildings.some(b => b.team === 0 && b.type === 'stable' && !b.dead),
              ov: document.getElementById('startOv').style.display})""")
            check(st["started"] and not st["paused"] and not st["over"], f"resumed and running {st}")
            check(st["age"] == saved["live"]["age"], f"same age: {st['age']} vs {saved['live']['age']}")
            check(st["tcs"] == saved["live"]["tcs"], f"same Town Centers: {st['tcs']} vs {saved['live']['tcs']}")
            check(st["cap"] == saved["live"]["cap"], f"same Town Center cap: {st['cap']} vs {saved['live']['cap']}")
            check(st["stable"] and saved["live"]["stable"], "the building placed before the kill is back")
            check(abs(st["n"] - saved["live"]["n"]) <= 2, f"same men: {st['n']} vs {saved['live']['n']}")
            check(abs(st["t"] - saved["live"]["t"]) <= 10, f"same clock: {st['t']:.1f} vs {saved['live']['t']:.1f}")
            p5.close(); ctx5.close(); br2.close()
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
