#!/usr/bin/env python3
"""Playwright WebKit check of the runtime ship sails (ios/WebGame/ship_sail_render.js): opens qa_ship_sails.html (file://), waits
for window.QA.done, fails when the module, a set's sail_js header or any draw is missing, and saves the lineup (8 headings per
ship: before with baked cloth when --before is given, runtime sails in blue, runtime sails in red half a second later).

    python3 art/pipeline/qa_ship_sails.py --repo ~/wt/sails_js --sets caravel,cog,carrack --out /tmp/ow_preview/ships_js_sails.png \
        [--sp caravel=DIR ...] [--before caravel=DIR ...] [--zoom 1.2]
"""
import argparse
import json
import os
import sys

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))


def url(d):
    return "file://" + os.path.abspath(os.path.expanduser(d)).rstrip("/") + "/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sets", default="caravel,cog,carrack")
    ap.add_argument("--sp", action="append", default=[], help="set=sprites folder (default: the repo's ios/WebGame/sprites)")
    ap.add_argument("--before", action="append", default=[], help="set=sprites folder of the earlier bake with baked cloth")
    ap.add_argument("--zoom", type=float, default=1.2)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    repo = os.path.abspath(os.path.expanduser(a.repo))
    q = f"?sets={a.sets}&z={a.zoom}&wg={url(repo + '/ios/WebGame')}"
    for kv in a.sp:
        k, v = kv.split("=", 1)
        js, snip = os.path.join(os.path.expanduser(v), f"manifest_{k}.js"), os.path.join(os.path.expanduser(v), "manifest_snippet.json")
        if os.path.exists(snip) and (not os.path.exists(js) or os.path.getmtime(js) < os.path.getmtime(snip)):     # a fresh post_ship output: wrap it like install_unit_sprites.py does
            with open(js, "w") as fh:
                fh.write("window.POCKET_EMPIRES_SPRITES = Object.assign(window.POCKET_EMPIRES_SPRITES || {}, " + open(snip).read().strip() + ");\n")
        q += f"&sp_{k}={url(v)}"
    for kv in a.before:
        k, v = kv.split("=", 1)
        q += f"&before_{k}={url(v)}"
    errors = []
    sets = a.sets.split(",")
    with sync_playwright() as p:
        b = p.webkit.launch()
        pg = b.new_page(viewport={"width": 3900, "height": 1300})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto("file://" + os.path.join(HERE, "qa_ship_sails.html") + q)
        pg.wait_for_function("window.QA && window.QA.done", timeout=240000)
        qa = pg.evaluate("window.QA")
        pg.locator("#c").screenshot(path=a.out)
        b.close()
    qa["pageErrors"] = errors
    print(json.dumps(qa))
    ok = qa["module"] and all(qa["sets"].get(s) for s in sets) and qa["drawn"] == qa.get("expect", -1) >= 16 * len(sets) and not qa["failed"] and not errors
    print("PASS" if ok else "FAIL", a.out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
