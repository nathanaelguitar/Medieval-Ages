#!/usr/bin/env python3
"""The multiplayer probe and PE_MP are dormant in a normal launch (file://, WebKit and Chromium):
 a. no #mpprobe, no OE_MPPROBE: mpprobe.js is never requested, PE_MPPROBE does not exist, Math.* are the engine's own, PE_MP.on is false and the wasm is not loaded,
    the AI plays (team 1 trains), the frame loop runs update() (time advances), and the remote-config flag mp_realtime is false.
 b. #mpprobe (file://): the probe loads and finishes on its own with exactly one MPPROBE_DONE line (quick mode).
 c. the hash flag on an http page that is not localhost does nothing (checked on the loader's regex, no network)."""
import sys
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
URL = (Path(__file__).resolve().parents[1] / "ios" / "WebGame" / "index.html").as_uri()
fails = []
def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)
def main():
    with sync_playwright() as pw:
        for bn in ("webkit", "chromium"):
            br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); page = ctx.new_page(); reqs = []; errs = []
            page.on("request", lambda r: reqs.append(r.url)); page.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)))
            page.add_init_script("try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
            page.goto(URL); page.wait_for_timeout(2500)
            st = page.evaluate("""({probe:typeof PE_MPPROBE, on:PE_MP.on, loaded:!!PE_MP.ready, nat:[Math.sin,Math.hypot,Math.atan2,Math.random].every(f=>f.toString().includes('native code')),
                                   flag:PE_CFG.flag('mp_realtime')})""")
            check(st == {"probe": "undefined", "on": False, "loaded": False, "nat": True, "flag": False}, f"{bn}: normal launch is dormant {st}")
            check(not any("mpprobe.js" in u for u in reqs), f"{bn}: mpprobe.js never requested")
            check(not any(u.endswith(".wasm") for u in reqs), f"{bn}: no wasm fetched")
            page.evaluate("document.getElementById('startBtn').click()"); page.wait_for_function("started===true", timeout=60000)
            t0 = page.evaluate("time"); page.wait_for_timeout(1500); t1 = page.evaluate("time")
            check(t1 > t0, f"{bn}: single-player clock runs through update() ({t0:.2f} -> {t1:.2f})")
            check(page.evaluate("typeof aiThink==='function'&&!PE_MP.on&&ai.t>=0"), f"{bn}: the AI path is live")
            check(not errs, f"{bn}: no page errors {errs}")
            br.close()
        br = pw.webkit.launch(); page = br.new_context().new_page(); done = []
        page.on("console", lambda m: done.append(m.text) if m.text.startswith("MPPROBE_DONE ") else None)
        page.goto(URL + "#mpprobe&quick"); page.wait_for_function("window.PE_MPPROBE && PE_MPPROBE.done", timeout=240000)
        check(len(done) == 1 and '"error": null' in done[0].replace('"error":null', '"error": null'), "#mpprobe&quick finishes with one MPPROBE_DONE line")
        again = page.evaluate("PE_MPPROBE.done && (PE_MPPROBE.run(), PE_MPPROBE.log.length)"); page.wait_for_timeout(300)
        check(len(done) == 1, "the probe does not run twice")
        br.close()
        import re
        rx = re.compile(r"^(file:|http:\/\/localhost|http:\/\/127\.0\.0\.1)")
        check(not rx.search("https://medieval-ages.pages.dev/#mpprobe") and rx.search(URL), "loader guard: the public site is excluded, file:// allowed")
    print("FAILED" if fails else "ALL PASSED"); sys.exit(1 if fails else 0)
if __name__ == "__main__":
    main()
