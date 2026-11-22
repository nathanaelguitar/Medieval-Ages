#!/usr/bin/env python3
"""WebKit render of qa_variants.html: the ONE baked Gendarme made into the French / Spanish / HRE looks at runtime (knight_variants.js), 5 headings x idle / attack, plus the red team.
    python3 art/source/gendarme/qa_variants.py --sprites ios/WebGame/sprites --out /tmp/ow_preview/gendarme_variants.png"""
import argparse, json, os, sys
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(); ap.add_argument("--sprites", required=True); ap.add_argument("--out", required=True); ap.add_argument("--kv", default=os.path.join(HERE, "..", "..", "..", "ios", "WebGame", "knight_variants.js"))
a = ap.parse_args()
url = "file://" + os.path.join(HERE, "qa_variants.html") + "?sp=file://" + os.path.abspath(a.sprites).rstrip("/") + "/&kv=file://" + os.path.abspath(a.kv)
errs = []
with sync_playwright() as p:
    b = p.webkit.launch(); pg = b.new_page(viewport={"width": 1800, "height": 2900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url); pg.wait_for_function("window.QA && window.QA.done", timeout=120000)
    qa = pg.evaluate("window.QA"); pg.locator("#c").screenshot(path=a.out); b.close()
print(json.dumps(qa), errs); ok = not qa["failed"] and not errs and qa["drawn"] >= 40
print("PASS" if ok else "FAIL", a.out); sys.exit(0 if ok else 1)
