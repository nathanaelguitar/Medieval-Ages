#!/usr/bin/env python3
"""QA finding F01 (docs/QA_NEON_FINDINGS.md): the Open World must not start over its population cap (it was 6/5 on frame 1: the Town Center could not train a villager).
Checked on HEAD for every playable civ: after the start, popOf(0) <= popCap[0] and the Town Center accepts a villager (tryQueue) with the starting food.  Headless WebKit.
    python3 tests/test_qa_f01_startpop.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;"
CIVS = ["sco", "eng", "fra", "spa", "hre", "por", "ita"]
STATE = """() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); const q0 = tc.queue.length; let ok = false; try { ok = !!tryQueue(tc, 'vill'); } catch (e) { ok = 'err ' + e; }
  return { pop: popOf(0), cap: popCap[0], civ: PE_ROAM.civ, queued: tc.queue.length - q0, ok, food: res[0].f }; }"""


def main():
    fails = []
    with sync_playwright() as pw:
        br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page(); errs = []
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)[:160])); p.add_init_script(SKIP)
        p.goto(URL + "#world"); p.wait_for_timeout(1800); p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=240000)
        for civ in CIVS:
            if civ != p.evaluate("PE_ROAM.civ"):
                p.evaluate("PE_ROAM.restart(%r)" % civ); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active && PE_ROAM.civ === %r" % civ, timeout=240000)
            p.wait_for_timeout(600); s = p.evaluate(STATE)
            ok = s["pop"] <= s["cap"] and s["queued"] == 1
            print("%s %s: pop %s/%s, a villager queued: %s (food %s)" % ("PASS" if ok else "FAIL", civ, s["pop"], s["cap"], s["queued"] == 1, s["food"]))
            if not ok: fails.append(civ)
        br.close()
    if errs: fails.append("page errors %s" % errs[:2]); print("FAIL page errors", errs[:2])
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
