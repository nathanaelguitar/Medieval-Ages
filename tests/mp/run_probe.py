#!/usr/bin/env python3
"""Run the #mpprobe page (ios/WebGame/mpprobe.js) in headless WebKit or Chromium and save the report: the same code the iPhone runs, so the output
format, the Math tables and the battle hashes can be diffed against the device.
    python3 tests/mp/run_probe.py --browser webkit [--quick] --out docs/mp/probe_webkit.json"""
import argparse, json, sys
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--quick", action="store_true"); ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=600); a = ap.parse_args()
    done = []; lines = []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = ctx.new_page(); errs = []
        page.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)))
        def on_console(m):
            t = m.text
            if t.startswith("MPPROBE_DONE "): done.append(t[len("MPPROBE_DONE "):])
            elif t.startswith("MPPROBE "): lines.append(t[len("MPPROBE "):])
        page.on("console", on_console)
        page.goto(URL + "#mpprobe" + ("&quick" if a.quick else ""))
        page.wait_for_function("window.PE_MPPROBE && PE_MPPROBE.done", timeout=a.timeout * 1000)
        report = page.evaluate("PE_MPPROBE.report"); summary = page.evaluate("PE_MPPROBE.summary")
        br.close()
    out = {"browser": a.browser, "summary": summary, "report": report, "pageErrors": errs}
    print("MPPROBE_DONE", json.dumps(summary)[:600]); print("lines:", len(lines), "done lines:", len(done), "errors:", errs[:3])
    if a.out: Path(a.out).write_text(json.dumps(out))
    sys.exit(0 if summary and not summary.get("error") and len(done) == 1 else 1)

if __name__ == "__main__":
    main()
