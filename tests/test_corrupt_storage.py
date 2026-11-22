#!/usr/bin/env python3
"""CORRUPT localStorage must never brick the game (docs/PRODUCTION_READINESS.md section 1). Headless WebKit against file://.

    python3 tests/test_corrupt_storage.py [--browser webkit|chromium]

Every `pe_*` key the game code names (read from the source, so a new key is covered automatically) plus the save slots' `:sum` / `:prev` / `:ck`
companions is filled with garbage BEFORE the page's first script runs, in five shapes: broken JSON, the string "null", an array, an object of the wrong
shape, and a 2 MB string. For each shape the title screen must load, a skirmish must Begin and run a few seconds, and the Open World must start,
with no page error. (Linux WebKit's audio decode EncodingError is ignored: it is raised on every page.)
Fails list the shape and the first error, so the bad reader is easy to find."""
import argparse, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL, ROOT, STEP

SHAPES = {"broken": "{not json", "nullstr": "null", "array": "[1,2,3]", "wrongobj": '{"v":99,"x":"y","units":"no","civ":{"a":1},"disc":"zz","hs":5,"hid":{}}', "huge": "x" * 2_000_000}


def keys():
    ks = set()
    for f in (ROOT / "ios" / "WebGame").glob("*.js"):
        if f.name.endswith("_bank.js") or f.name in ("world_inline.js", "lang_es.js"): continue
        ks |= set(re.findall(r"['\"](pe_[a-z0-9_]+)['\"]", f.read_text(errors="replace")))
    ks |= set(re.findall(r"['\"](pe_[a-z0-9_]+)['\"]", (ROOT / "ios" / "WebGame" / "index.html").read_text(errors="replace")))
    ks |= {"pe_save_v1", "pe_roam_v1", "pe_world_v1", "pe_cfg", "pe_v2_m", "pe_review_ts"}
    out = set(ks)
    for k in ks:
        if k in ("pe_save_v1", "pe_roam_v1", "pe_world_v1"): out |= {k + ":sum", k + ":prev", k + ":ck"}
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    ks = keys(); fails = []
    print("%d storage keys under test" % len(ks))
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for shape, val in SHAPES.items():
            errors = []
            # never the keys that skip the first-run flow: the test wants the real boot with garbage on top of a fresh profile
            init = "try{var K=%r,V=%r;K.forEach(function(k){localStorage.setItem(k,V)});localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;" % (ks, val)
            for mode in ("skirmish", "world"):
                ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
                p.on("pageerror", lambda e, errors=errors: None if "EncodingError" in str(e) else errors.append(str(e)[:200]))
                p.add_init_script(init)
                try:
                    p.goto(URL + ("#world" if mode == "world" else "#menu")); p.wait_for_timeout(2500)
                    if mode == "skirmish":
                        p.evaluate("document.getElementById('startBtn').click()"); p.evaluate("(%s)(5)" % STEP); st = p.evaluate("({started, over})")
                        ok = bool(st and st["started"] and not st["over"])
                    else:
                        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.evaluate("PE_ROAM.ff(5)"); ok = bool(p.evaluate("PE_ROAM.active"))
                except Exception as e:
                    ok = False; errors.append("exception: " + str(e)[:200])
                ctx.close()
                print(("PASS " if ok and not errors else "FAIL ") + "garbage=%s mode=%s %s" % (shape, mode, errors[:2]))
                if not ok or errors: fails.append((shape, mode))
        br.close()
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
