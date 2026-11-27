#!/usr/bin/env python3
"""The v1.1 build has no intro film. A host that still names it (the Mac shell once did) must not leave the page stuck.
Loads a COPY of the web root without any intro video, under the flag combinations the native shells inject, against file://.

    python3 tests/test_intro_missing.py [--browser webkit|chromium]

Shell flag sets (macos/OEMacWebGame.m injects OE_NATIVE_INTRO + OE_MAC + OE_MUTED at document start, then dispatches
'oe-intro-done' from didFinishNavigation; iOS/Android inject OE_NATIVE_INTRO too):
  plain, mac (event after load), mac_early (event before load), mac_never (event never comes), native_skip (OE_INTRO={skip:1}).
For each: the menu (or, on a first run, the match) is up quickly, no page error, no request for an intro/video file,
and Skirmish -> Begin and Campaign both work. Also: the repo ships no intro video, and no project file names one.
"""
import argparse, re, shutil, sys, tempfile
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
MAC_FLAGS = "window.OE_NATIVE_INTRO=true;window.OE_MAC=true;window.OE_MUTED=false;"
VARIANTS = {
    "plain": ("", None),
    "mac": (MAC_FLAGS, "late"),
    "mac_early": (MAC_FLAGS + "window.OE_INTRO_DONE=true;dispatchEvent(new Event('oe-intro-done'));", None),
    "mac_never": (MAC_FLAGS, None),
    "native_skip": (MAC_FLAGS + "window.OE_INTRO={skip:1,t:0.4};", "late"),
}
BENIGN = ("EncodingError: Decoding failed",)  # Linux WebKit cannot decode the audio banks


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    fails = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    # static: the shipped sources do not carry or name the film
    check(not any(p.name.lower().startswith("intro") and p.suffix.lower() in (".mp4", ".mov", ".m4v") for p in WEB.rglob("*")),
          "web root has no intro video")
    html = (WEB / "index.html").read_text()
    check(not re.search(r"""<video[^>]*id=["']introVid""", html) and 'id="introOv"' not in html, "index.html has no intro <video>/overlay element")
    mac_main = (ROOT / "macos" / "main.m").read_text()
    live = re.search(r"applicationDidFinishLaunching.*?\n}\n", mac_main, re.S).group(0)
    check("[self playIntro]" not in live and "introFinished" in live, "Mac launch does not play the film (opens on the game)")

    tmp = Path(tempfile.mkdtemp(prefix="ma_intro_")) / "open-empire-mobile"
    shutil.copytree(WEB, tmp, ignore=shutil.ignore_patterns("intro*.mp4", "intro*.mov"))
    url = (tmp / "index.html").as_uri()
    base = tmp.as_uri() + "/"
    # match the web root, not the temp directory's name (prefix "ma_intro_" used to trip this regex itself)
    signed = lambda u: bool(re.search(r"intro|\.mp4|\.mov", u.replace(base, ""), re.I))

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for name, (flags, when) in VARIANTS.items():
            for first_run in (False, True):
                tag = f"{name}{'/first-run' if first_run else ''}"
                ctx = br.new_context(viewport={"width": 1100, "height": 620})
                page = ctx.new_page()
                errs, bad = [], []
                page.on("pageerror", lambda e: None if any(b in str(e) for b in BENIGN) else errs.append(str(e)))
                page.on("requestfailed", lambda r: bad.append(r.url) if signed(r.url) else None)
                page.on("response", lambda r: bad.append(r.url) if r.status >= 400 and signed(r.url) else None)
                seed = "" if first_run else "try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1')}catch(_){};"
                page.add_init_script(seed + flags)
                page.goto(url + ("" if first_run else "#menu"), wait_until="load")
                if when == "late":  # what OEMacWebGame.sendIntroFinishedEvent does from didFinishNavigation
                    page.evaluate("window.OE_INTRO_DONE=true;dispatchEvent(new Event('oe-intro-done'))")
                if first_run:
                    page.wait_for_function("(typeof started!=='undefined'&&started)||getComputedStyle(document.getElementById('startOv')).display==='none'", timeout=5000)
                    st = page.evaluate("({started:typeof started!=='undefined'&&started, ov:getComputedStyle(document.getElementById('startOv')).display})")
                    check(st["started"] or st["ov"] == "none", f"{tag}: first run opens on the game {st}")
                else:
                    page.wait_for_timeout(300)
                    vis = page.evaluate("(()=>{const b=document.getElementById('mmSkir');const r=b.getBoundingClientRect();"
                                        "return getComputedStyle(document.getElementById('startOv')).display!=='none'&&r.width>0&&r.height>0})()")
                    check(vis, f"{tag}: menu visible within 300 ms of load")
                    page.click("#mmSkir")
                    page.wait_for_timeout(300)
                    check(page.evaluate("getComputedStyle(document.getElementById('skSetup')).display!=='none'"), f"{tag}: Skirmish opens the setup")
                    page.click("#startBtn")
                    page.wait_for_timeout(1500)
                    check(page.evaluate("started===true"), f"{tag}: Begin starts the match")
                    page.evaluate("document.getElementById('pmMenu')&&0")
                    page.goto(url + "#menu", wait_until="load")
                    page.wait_for_timeout(600)
                    page.click("#mmCamp")
                    page.wait_for_timeout(500)
                    check(page.evaluate("getComputedStyle(document.getElementById('campOv')).display!=='none'"), f"{tag}: Campaign opens")
                page.wait_for_timeout(500)
                check(not errs, f"{tag}: no page errors {errs[:2]}")
                check(not bad, f"{tag}: no failed intro/video requests {bad[:2]}")
                ctx.close()
        br.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
