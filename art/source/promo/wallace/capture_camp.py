#!/usr/bin/env python3
"""Campaign gameplay capture for the Wallace short: ../capture.py's deterministic recorder (manual rAF clock,
540x960 @2x = 1080x1920, Playwright WebKit on the Spark), but the page boots straight into a campaign
mission (index.html#camp=1sco: Stirling Bridge as Scotland) from the LOCAL build (git HEAD of
ios/WebGame, file://; the campaign is not on the public site), and "To Battle" is pressed instead of Begin.

Usage: capture_camp.py SCENE OUTDIR --game DIR [--fps 30] [--still]
Scenes (all on the Stirling Bridge map; the player is Scotland, team 0, blue under the Lion Rampant):
  bridge   the English vanguard (red) filing over the narrow bridge, the camera drifting along the deck
  charge   Wallace (the gold-ringed, named hero) leads his spearmen down onto the bridgehead; cut before contact
           (no hit numbers, no blood in frame)
"""
import argparse, os, subprocess, sys, time
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
PROMO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, PROMO)
from capture_init import INIT
from scenes import COMMON_JS

# screen axes of the campaign map: P(u,v) -> world, the river's centre line c(v); the bridge spans v 55.5..58.5
CAMP_JS = r"""
window.__P = (u, v) => [(v + u) / 2, (v - u) / 2];
window.__c = v => 1.5 + 2.2 * Math.sin(v * 0.075 + 0.6);
window.__lookUV = (u, v, z) => { const p = __P(u, v); __look(p[0], p[1], z); };
window.__W = () => CAMP.heroes.sco;
"""
HIDE = """#hint,#hud,#resbar,#panel,#sword,#joyZone,#mmWrap,#toasts,#selBtn,#ppause,#tut,#wallBar,.ui,#objBox,#notice,#hintBox,#campHint,#bfHint{display:none!important}"""

SCENES = {
    # t = mission seconds after To Battle; the vanguard's route starts at t=10
    # (probe: the vanguard is on the deck from t=14 to t=18, across by t=19, and waits at u = -7.7 from t=23)
    "bridge": dict(skip_to=9, warm=4, dur=6,
                   cam="__lookUV(__lerp(__c(57) + 2.0, __c(57) - 2.5, __ease(f/6)), 57, __lerp(1.75, 1.85, f/6))"),
    "charge": dict(skip_to=9, warm=16, dur=5,
                   after_warm=r"""
                     const all = units.filter(u => !u.dead && u.team === 0 && (u.tag === 'craig' || u.hero));
                     const w = __P(__c(57) - 6.0, 57); __amove(all, w[0], w[1]);
                   """,
                   cam="const h = __W(); if (h && !h.dead) __track(f, [h], __lerp(1.6, 1.7, f/5), 2.4, -2.4, 0.12)"),
}

ap = argparse.ArgumentParser()
ap.add_argument("scene"); ap.add_argument("out"); ap.add_argument("--game", required=True)
ap.add_argument("--fps", type=int, default=30); ap.add_argument("--still", action="store_true")
ap.add_argument("--frames", type=int, default=0)
ap.add_argument("--probe", action="store_true", help="print where the vanguard is each mission second (no frames)")
a = ap.parse_args()
S = SCENES[a.scene]
nframes = a.frames or int(S["dur"] * a.fps)
fdir = os.path.join(a.out, "frames_" + a.scene); os.makedirs(fdir, exist_ok=True)
STUB = """window.webkit={messageHandlers:{}};for(const n of ['oelog','openURL','requestReview'])window.webkit.messageHandlers[n]={postMessage:()=>{}};
window.OE_NATIVE_INTRO=true;"""

with sync_playwright() as p:
    b = p.webkit.launch()
    ctx = b.new_context(viewport={"width": 540, "height": 960}, device_scale_factor=2, is_mobile=False, has_touch=True)
    ctx.add_init_script(INIT); ctx.add_init_script(STUB)
    pg = ctx.new_page(); pg.set_default_timeout(120000)
    pg.on("crash", lambda *_: (print("PAGE CRASHED", flush=True), os._exit(3)))
    pg.on("console", lambda m: m.type == "error" and print("console:", m.text[:200]))
    pg.on("pageerror", lambda e: print("pageerror:", str(e)[:300]))
    pg.goto("file://" + os.path.join(os.path.abspath(a.game), "index.html") + "#camp=1sco")
    pg.wait_for_timeout(2000)
    pg.evaluate("window.__step(3, 33.33)")
    print("brief:", pg.evaluate("document.getElementById('briefOv').style.display"), flush=True)
    pg.evaluate("PE_CAMP.begin()")
    pg.evaluate("window.__step(2, 33.33); hintEnd()")    # the opening hints pause the mission script (H.on)
    pg.evaluate("window.__step(2, 33.33)")
    pg.add_style_tag(content=HIDE)
    pg.evaluate(COMMON_JS.replace("aiThink = () => {}; ai.next = 1e9;", ""))   # keep the campaign's own script running
    pg.evaluate(CAMP_JS)
    pg.evaluate("__preloadAll()")
    for _ in range(120):
        left = pg.evaluate("__pending()")
        if left == 0: break
        pg.wait_for_timeout(500)
    print("pending images:", left, "state:", pg.evaluate("JSON.stringify(PE_CAMP.state())")[:300], flush=True)
    dtms = 1000.0 / a.fps
    if S.get("skip_to"): pg.evaluate(f"PE_CAMP.skip({S['skip_to']})")
    if a.probe:
        for _ in range(40):
            pg.evaluate(f"window.__step(30, {dtms})")
            print(pg.evaluate("""(() => { const v = units.filter(u => !u.dead && u.tag === 'van'), o = [];
              const uu = v.map(u => u.x - u.y), on = v.filter(u => Math.abs((u.x - u.y) - __c(u.x + u.y)) < 2.6).length;
              const h = CAMP.heroes.sco; return `t=${CAMP.t} van=${v.length} onBridge=${on} u[min,mean,max]=${Math.min(...uu).toFixed(1)},${(uu.reduce((a,b)=>a+b,0)/uu.length).toFixed(1)},${Math.max(...uu).toFixed(1)} wallace u=${(h.x-h.y).toFixed(1)} fallen=${CAMP.fallen}`; })()"""), flush=True)
        sys.exit(0)
    warm = int(S.get("warm", 2) * a.fps)
    for i in range(0, warm, 5):
        pg.evaluate(f"window.__step(5, {dtms})")
    print("warm ok, t =", pg.evaluate("CAMP.t"), flush=True)
    if S.get("after_warm"): pg.evaluate(S["after_warm"])
    cam = S.get("cam", "")
    picks = set(range(0, nframes, max(1, nframes // 4))) if a.still else None
    t0 = time.time()
    for f in range(nframes):
        if cam: pg.evaluate(f"(f=>{{ {cam} }})({f / a.fps})")
        pg.evaluate(f"window.__step(1, {dtms})")
        if picks is None or f in picks:
            pg.screenshot(path=os.path.join(fdir, f"{f:05d}.jpg"), type="jpeg", quality=94)
        if f % 60 == 0: print(f"frame {f}/{nframes} {time.time() - t0:.0f}s", flush=True)
    print("end state:", pg.evaluate("JSON.stringify(PE_CAMP.state())")[:300], flush=True)
    b.close()

if not a.still:
    mp4 = os.path.join(a.out, a.scene + ".mp4")
    subprocess.run(["nice", "ffmpeg", "-y", "-v", "error", "-framerate", str(a.fps), "-i", os.path.join(fdir, "%05d.jpg"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", mp4], check=True)
    print("wrote", mp4)
