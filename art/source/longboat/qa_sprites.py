#!/usr/bin/env python3
"""Playwright WebKit check of the longboat sprite set: opens qa_sprites.html (file://) with ?sp= pointing at a sprites folder,
waits for window.QA.done, fails on any image that did not load, a frame whose size or anchor disagrees with the manifest, or a
heading without a team mask, and saves a screenshot (blue and runtime-tinted red at the game's draw scale).

    python3 art/source/longboat/qa_sprites.py --sprites ios/WebGame/sprites --out /tmp/ow_preview/longboat_qa_webkit.png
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
    ap.add_argument("--sprites", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sp = "file://" + os.path.abspath(a.sprites).rstrip("/") + "/"
    url = "file://" + os.path.join(HERE, "qa_sprites.html") + "?sp=" + sp
    errors = []
    with sync_playwright() as p:
        b = p.webkit.launch()
        pg = b.new_page(viewport={"width": 3300, "height": 2500})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url)
        pg.wait_for_function("window.QA && window.QA.done", timeout=180000)
        qa = pg.evaluate("window.QA")
        pg.locator("#c").screenshot(path=a.out)
        b.close()
    qa["pageErrors"] = errors
    print(json.dumps({k: v for k, v in qa.items() if k != "failed"} | {"failed": qa["failed"][:10], "nfailed": len(qa["failed"])}))
    ok = (qa["manifest"] and qa["masks"] and not qa["failed"] and not qa["missingMask"] and not qa["badAnchor"] and not errors
          and qa["all"] == 8 * (8 + 8 + 1))
    print("PASS" if ok else "FAIL", a.out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
