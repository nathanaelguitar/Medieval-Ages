#!/usr/bin/env python3
"""Playwright WebKit check of the runtime longboat sail (ios/WebGame/longboat_sail.js): opens qa_js_sail.html (file://), waits for
window.QA.done, fails when the module, the manifest's sail_js header or any of the 24 draws is missing or the heading mapping is
off, and saves the before / after sheet.

    python3 art/source/longboat/qa_js_sail.py --repo ~/wt/longboat2 --before qa/before_sprites --out qa/longboat_js_sail.png
"""
import argparse
import json
import os
import sys

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--before", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    repo = os.path.abspath(os.path.expanduser(a.repo))
    q = "?sp=file://" + repo + "/ios/WebGame/sprites/&wg=file://" + repo + "/ios/WebGame/"
    if a.before:
        q += "&before=file://" + os.path.abspath(a.before).rstrip("/") + "/"
    errors = []
    with sync_playwright() as p:
        b = p.webkit.launch()
        pg = b.new_page(viewport={"width": 3800, "height": 1500})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto("file://" + os.path.join(HERE, "qa_js_sail.html") + q)
        pg.wait_for_function("window.QA && window.QA.done", timeout=180000)
        qa = pg.evaluate("window.QA")
        pg.locator("#c").screenshot(path=a.out)
        b.close()
    qa["pageErrors"] = errors
    print(json.dumps(qa))
    ok = qa["manifest"] and qa["module"] and qa["sailjs"] and qa["drawn"] == 24 and not qa["failed"] and not errors and qa.get("dirs") == list(range(8))
    print("PASS" if ok else "FAIL", a.out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
