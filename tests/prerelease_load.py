#!/usr/bin/env python3
"""Pre-release load check: the shipped web bundle loads over file:// (how the iPhone/Mac apps load it) AND over http (how the web build and the Android asset host
serve it), the title screen appears, Begin starts a skirmish, three seconds are played, and no page error is raised (Linux WebKit's audio EncodingError ignored)."""
import functools, http.server, sys, threading
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]; W = ROOT / "ios" / "WebGame"
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(W)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
TARGETS = [("file://", (W / "index.html").as_uri() + "#menu"), ("http", "http://127.0.0.1:%d/index.html#menu" % srv.server_address[1])]
fails = []
with sync_playwright() as pw:
    br = pw.webkit.launch()
    for name, url in TARGETS:
        ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page(); errs = []
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)[:160]))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        try:
            p.goto(url); p.wait_for_timeout(2500)
            p.evaluate("document.getElementById('startBtn').click()"); p.wait_for_timeout(3000)
            st = p.evaluate("({started, over, units: units.length, t: time})")
            ok = st["started"] and not st["over"] and st["units"] > 0 and st["t"] > 1 and not errs
        except Exception as e:
            ok = False; errs.append(str(e)[:160]); st = None
        print("%s %s: %s %s" % ("PASS" if ok else "FAIL", name, st, errs[:2])); ctx.close()
        if not ok: fails.append(name)
    br.close()
sys.exit(1 if fails else 0)
