#!/usr/bin/env python3
"""Headless checks for the runtime-error guards in ios/WebGame (the errors the telemetry recorded), against file:// as the iOS app loads it.

    python3 tests/test_errors.py [--browser webkit|chromium] [--html path/to/index.html]

Audio (the --browser engine; the context's resume()/suspend() are stubbed to be refused with "Failed to start the audio device",
which is what iOS does when the app comes back from the background):
 1. A campaign starts through the loading gate with every resume() refused: no unhandled rejection, no page error, the match runs.
 2. A refused resume() on return from the background is retried a few times (bounded), and again on the player's next tap.
 3. While the game is paused a tap does not wake the audio (the retry must not undo the pause).
Reporter (PET):
 4. The same error is sent once (a loop that throws each frame no longer fills the cap of 5), file:line:col come with it, at most 5 are sent,
    and the opaque 'Script error.' is tagged [load3d] while the loading scene is up.
Loading scene (chromium with software WebGL; SKIP is printed where no WebGL exists):
 5. stop() right after start() (the card closing while three.js still polls its shader compile) throws nothing.
 6. A lost WebGL context and a throwing frame both stop the scene quietly (the card falls back to plain CSS) and stop() still works.
No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, sys
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]

# stubs installed before the game's own scripts run
STUBS = """
try{localStorage.setItem('pe_tutorial_done','1')}catch(_){}
window.PE_SKIP_INTRO=true;
try{localStorage.setItem('pe_telforce','https://tel-mock.test')}catch(_){}   // webdriver mutes telemetry (notel.js); this mock host lets the beacon stub see the events, nothing is sent
window.__rej=[];window.__calls=0;window.__scalls=0;window.__fail=true;window.__state='suspended';window.__beacons=[];
addEventListener('unhandledrejection',e=>__rej.push(String(e.reason&&e.reason.message||e.reason)));
(function(){const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
 Object.defineProperty(AC.prototype,'state',{get(){return window.__state},configurable:true});
 AC.prototype.resume=function(){__calls++;if(__fail)return Promise.reject(new DOMException('Failed to start the audio device','InvalidStateError'));window.__state='running';return Promise.resolve()};
 AC.prototype.suspend=function(){__scalls++;if(__fail)return Promise.reject(new DOMException('Failed to start the audio device','InvalidStateError'));window.__state='suspended';return Promise.resolve()};
})();
navigator.sendBeacon=(u,b)=>{b.text().then(t=>{try{__beacons.push(JSON.parse(t))}catch(_){}});return true};
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--html", default=str(ROOT / "ios" / "WebGame" / "index.html"))
    a = ap.parse_args()
    url = Path(a.html).resolve().as_uri()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    def open_page(ctx, hash_, tag):
        page = ctx.new_page()
        page.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(f"{tag}: {e}"))
        page.add_init_script(STUBS)
        page.goto(url + hash_)
        page.wait_for_timeout(1500)
        return page

    def err_events(page):
        page.evaluate("PET.flush()")
        page.wait_for_timeout(300)
        return page.evaluate("__beacons.flatMap(b=>b.ev).filter(e=>e.e==='err').map(e=>e.p.m)")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=1)

        # 1. a campaign starts with every resume() refused
        page = open_page(ctx, "#camp=1sco", "audio-start")
        page.evaluate("document.getElementById('bfGo').click()")
        page.wait_for_timeout(5000)
        calls = page.evaluate("__calls")
        check(calls > 0, f"the stubbed resume() was reached ({calls} calls)")
        check(page.evaluate("started") is True, "the campaign match started with the audio device refused")
        rej = page.evaluate("__rej")
        check(not rej, f"no unhandled rejection {rej[:2]}")
        check(not [m for m in err_events(page) if "audio device" in m], "no audio error reached telemetry")
        page.close()

        # 2 + 3. the background return and the retry on a tap, and not while paused
        page = open_page(ctx, "#camp=1sco", "audio-retry")
        page.evaluate("document.getElementById('bfGo').click()")
        page.wait_for_timeout(5000)
        page.evaluate("window.__calls=0;if(typeof acTries!=='undefined')acTries=0;document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_timeout(3500)
        n = page.evaluate("__calls")
        check(2 <= n <= 5, f"a refused resume on return from the background is retried a bounded number of times ({n} calls)")
        check(not page.evaluate("__rej"), "no unhandled rejection after the background return")
        page.evaluate("paused=true;window.__calls=0")
        page.evaluate("window.dispatchEvent(new Event('pointerdown'))")
        page.wait_for_timeout(300)
        check(page.evaluate("__calls") == 0, "a tap while paused does not wake the audio")
        page.evaluate("paused=false;window.__fail=false;window.dispatchEvent(new Event('pointerdown'))")
        page.wait_for_timeout(500)
        check(page.evaluate("__state") == "running", "the next tap resumes the audio once the device allows it")
        check(not page.evaluate("__rej"), "no unhandled rejection after the tap")
        # pausing and resuming the match with the audio refused must not throw either
        page.evaluate("window.__fail=true;window.__state='running'")
        page.evaluate("setPaused(!paused)")
        page.wait_for_timeout(300)
        page.evaluate("setPaused(!paused)")
        page.wait_for_timeout(500)
        check(not page.evaluate("__rej"), "no unhandled rejection from pause / unpause")
        page.close()

        # 4. the reporter
        page = open_page(ctx, "#menu", "reporter")
        page.evaluate("""(()=>{for(let i=0;i<10;i++)dispatchEvent(new ErrorEvent('error',{message:'boom same',filename:'file:///x/y/three.min.js',lineno:8,colno:9}));
          for(let i=0;i<8;i++)dispatchEvent(new ErrorEvent('error',{message:'boom other '+i,filename:'file:///x/y/z.js',lineno:i+1,colno:1}))})()""")
        ms = err_events(page)
        same = [m for m in ms if m.startswith("boom same")]
        check(len(same) == 1, f"the same error is sent once ({len(same)})")
        check(same and "three.min.js:8:9" in same[0], f"file, line and column come with it: {same[:1]}")
        check(len(ms) <= 5, f"at most 5 errors are sent ({len(ms)})")
        page.close()
        page = open_page(ctx, "#menu", "reporter-opaque")
        page.evaluate("window.PE_L3D=1;dispatchEvent(new ErrorEvent('error',{message:'Script error.'}))")
        ms = err_events(page)
        check(any(m.startswith("Script error.") and "[load3d]" in m for m in ms), f"an opaque 'Script error.' names the loading scene: {ms[:2]}")
        page.close()
        br.close()

        # 5 + 6. the loading scene (software WebGL in chromium)
        br = pw.chromium.launch(args=GL_ARGS)
        ctx = br.new_context(viewport={"width": 900, "height": 500})
        page = open_page(ctx, "#menu", "load3d")
        has_gl = page.evaluate("(()=>{try{const c=document.createElement('canvas');return !!(c.getContext('webgl2')||c.getContext('webgl'))}catch(_){return false}})()")
        if not has_gl:
            print("SKIP loading scene: no WebGL in this browser")
        else:
            LOAD = """async()=>{const ld=s=>new Promise((res,rej)=>{const e=document.createElement('script');e.src=s;e.onload=res;e.onerror=()=>rej(s);document.head.appendChild(e)});
              await ld('vendor/three.min.js');await ld('loading3d.js');
              const ov=document.getElementById('loadOv');ov.style.display='';ov.classList.add('on');window.__ov=ov;return true}"""
            START = "(opt)=>{window.__fails=[];window.__h=window.PE_LOAD3D.start(window.__ov,Object.assign({step:210,pat:[[0,0,1,0],[3,1,.5,0],[4,0,.62,0],[6,1,.85,0],[8,0,1,0],[10,1,.5,1]],p0:()=>performance.now(),arms:'sco',fail:e=>window.__fails.push(String(e&&e.message||e))},opt||{}))}"
            page.evaluate(LOAD)
            e0 = len(errors)
            for delay in (0, 30, 150):
                page.evaluate(START)
                if delay:
                    page.wait_for_timeout(delay)
                page.evaluate("__h.stop()")
                page.wait_for_timeout(1200)
            check(len(errors) == e0 and not page.evaluate("__rej"), f"stop() right after start() leaves no error ({errors[e0:e0 + 2]})")
            check((page.evaluate("window.PE_L3D") or 0) == 0, "the scene flag is cleared by stop()")
            # lost context
            page.evaluate(START)
            page.wait_for_timeout(1200)
            page.evaluate("""(()=>{const cv=__ov.querySelector('canvas');const gl=cv.getContext('webgl2')||cv.getContext('webgl');gl.getExtension('WEBGL_lose_context').loseContext()})()""")
            page.wait_for_timeout(700)
            check(not page.evaluate("__ov.querySelector('canvas')&&__ov.querySelector('canvas').classList.contains('on')"), "a lost WebGL context hides the scene (plain card shows)")
            page.evaluate("__h.stop()")
            page.wait_for_timeout(500)
            check(len(errors) == e0, f"a lost context and stop() leave no error ({errors[e0:e0 + 2]})")
            # a throwing frame (a fresh page: the previous scene's context is gone)
            page.close()
            page = open_page(ctx, "#menu", "load3d-throw")
            page.evaluate(LOAD)
            page.evaluate(START)
            page.evaluate("(()=>{THREE.PerspectiveCamera.prototype.lookAt=function(){throw new Error('render boom')}})()")   # called once per frame
            page.wait_for_timeout(1200)
            fl = page.evaluate("__fails")
            check(len(fl) == 1 and "render boom" in fl[0], f"a throwing frame is reported once through fail(): {fl}")
            page.evaluate("__h.stop()")
            page.wait_for_timeout(300)
            check(len(errors) == e0 and not page.evaluate("__rej"), f"a throwing frame raises no page error ({errors[e0:e0 + 2]})")
        page.close()
        br.close()

    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
