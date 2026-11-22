#!/usr/bin/env python3
"""(Castle Age trailer copy, 956x440 PNG stills at chosen seconds.) Campaign-mission capture for the history Shorts (wallace2, hyw_deep): ../wallace/capture_camp.py's deterministic
recorder (manual rAF clock, 540x960 @2x = 1080x1920, Playwright WebKit, file://), generalised: any mission
(#camp=<m><side>, #camp=hyw<m><side>), scenes from a module, and the promo staging (no damage numbers, no blood
decals: the scenes_lbe.py NOFX). Runs on the Oracle VM (niced), never the Mac or the Spark.

Usage: capture_hist.py SCENES.py SCENE OUTDIR --game DIR [--fps 30] [--still] [--probe]
A scene: hash (the boot hash), skip_to (mission seconds added at once), warm (seconds run before recording),
setup (JS right after To Battle), after_warm (JS), dur, cam (JS per frame, f = seconds), events [(t, JS)],
probe (a JS expression printed every mission second with --probe).
"""
import argparse, os, runpy, subprocess, sys, time
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
PROMO = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, PROMO); sys.path.insert(0, os.path.dirname(PROMO))
from capture_init import INIT
from scenes import COMMON_JS

CAMP_JS = r"""
window.__P = (u, v) => [(v + u) / 2, (v - u) / 2];
window.__lookUV = (u, v, z) => { const p = __P(u, v); __look(p[0], p[1], z); };
window.__T = tag => units.filter(u => !u.dead && u.tag === tag);
window.__N = nat => units.filter(u => !u.dead && u.team === CAMP.team[nat] && u.type !== 'vill');
window.__go = (list, u, v) => { const p = __P(u, v); __amove(list, p[0], p[1]); };
window.__cuv = list => { const a = list.filter(u => !u.dead); if (!a.length) return 'none'; let x = 0, y = 0;
  a.forEach(o => { x += o.x; y += o.y }); x /= a.length; y /= a.length; return `n=${a.length} u=${(x - y).toFixed(1)} v=${(x + y).toFixed(1)}`; };
"""
NOFX = r"""
class __NoPush extends Array { push() { return this.length; } }
texts = new __NoPush();
bleed = function () {}; addStain = function () {};
"""
HIDE = """#hint,#hud,#resbar,#panel,#sword,#joyZone,#mmWrap,#toasts,#selBtn,#ppause,#tut,#wallBar,.ui,#objBox,#notice,#hintBox,#campHint,#bfHint,#campNote,#stanceBar,#formBar{display:none!important}"""
STUB = """window.webkit={messageHandlers:{}};for(const n of ['oelog','openURL','requestReview'])window.webkit.messageHandlers[n]={postMessage:()=>{}};
window.OE_NATIVE_INTRO=true;"""

ap = argparse.ArgumentParser()
ap.add_argument("scenes"); ap.add_argument("scene"); ap.add_argument("out"); ap.add_argument("--game", required=True)
ap.add_argument("--fps", type=int, default=30); ap.add_argument("--still", action="store_true")
ap.add_argument("--frames", type=int, default=0); ap.add_argument("--probe", action="store_true")
ap.add_argument("--at", default=""); ap.add_argument("--vw", type=int, default=956); ap.add_argument("--vh", type=int, default=440); ap.add_argument("--dpr", type=float, default=3); ap.add_argument("--hud", action="store_true")
a = ap.parse_args()
S = runpy.run_path(a.scenes)["SCENES"][a.scene]
nframes = a.frames or int(S["dur"] * a.fps)
fdir = os.path.join(a.out, "frames_" + a.scene); os.makedirs(fdir, exist_ok=True)

with sync_playwright() as p:
    b = p.webkit.launch()
    ctx = b.new_context(viewport={"width": a.vw, "height": a.vh}, device_scale_factor=a.dpr, is_mobile=False, has_touch=True)
    ctx.add_init_script(INIT); ctx.add_init_script(STUB)
    pg = ctx.new_page(); pg.set_default_timeout(180000)
    pg.on("crash", lambda *_: (print("PAGE CRASHED", flush=True), os._exit(3)))
    pg.on("console", lambda m: m.type == "error" and print("console:", m.text[:200]))
    pg.on("pageerror", lambda e: print("pageerror:", str(e)[:300]))
    pg.goto("file://" + os.path.join(os.path.abspath(a.game), "index.html") + "#camp=" + S["hash"])
    pg.wait_for_timeout(2500)
    pg.evaluate("window.__step(3, 33.33)")
    pg.evaluate("PE_CAMP.begin()")
    pg.evaluate("window.__step(2, 33.33); try { hintEnd() } catch (e) {}")
    pg.evaluate("window.__step(2, 33.33)")
    pg.add_style_tag(content=(("#toasts{display:none!important}" if a.hud else HIDE)) + S.get("css", ""))
    pg.evaluate(COMMON_JS.replace("aiThink = () => {}; ai.next = 1e9;", "") + "\n;0")   # the campaign's own script keeps running
    pg.evaluate(CAMP_JS + "\n;0")
    if S.get("nofx", True): pg.evaluate(NOFX + "\n;0")
    # no fog of war on camera, and the mission never ends mid-shot (no end card over the battle)
    pg.evaluate("try { FOG = null } catch (e) {} ; campEnd = function () {}; 0")
    if S.get("setup"): pg.evaluate(S["setup"] + "\n;0")
    pg.evaluate("__preloadAll()")
    for _ in range(160):
        left = pg.evaluate("__pending()")
        if left == 0: break
        pg.wait_for_timeout(500)
    print("pending images:", left, "state:", pg.evaluate("JSON.stringify(PE_CAMP.state())")[:240], flush=True)
    dtms = 1000.0 / a.fps
    if S.get("skip_to"): pg.evaluate(f"PE_CAMP.skip({S['skip_to']})")
    if a.probe:
        for _ in range(int(S.get("probe_s", 60))):
            pg.evaluate(f"window.__step(30, {dtms})")
            print(pg.evaluate(f"`t=${{CAMP.t}} ` + ({S.get('probe', '0')})"), flush=True)
        sys.exit(0)
    warm = int(S.get("warm", 2) * a.fps)
    for i in range(0, warm, 5):
        pg.evaluate(f"window.__step(5, {dtms})")
    print("warm ok, t =", pg.evaluate("CAMP.t"), flush=True)
    if S.get("after_warm"): pg.evaluate(S["after_warm"] + "\n;0")
    events = {int(round(t * a.fps)): js for t, js in S.get("events", [])}
    cam = S.get("cam", "")
    picks = {int(round(float(x) * a.fps)) for x in a.at.split(",")} if a.at else (set(range(0, nframes, max(1, nframes // 6))) if a.still else None)
    t0 = time.time()
    for f in range(nframes):
        if f in events: pg.evaluate(events[f] + "\n;0")
        if cam: pg.evaluate(f"(f=>{{ {cam} }})({f / a.fps})")
        pg.evaluate(f"window.__step(1, {dtms})")
        if picks is None or f in picks:
            pg.screenshot(path=os.path.join(fdir, f"{f:05d}.png"), type="png")
        if f % 60 == 0: print(f"frame {f}/{nframes} {time.time() - t0:.0f}s", flush=True)
    print("end state:", pg.evaluate("JSON.stringify(PE_CAMP.state())")[:240], flush=True)
    b.close()

if not a.still and not a.at:
    mp4 = os.path.join(a.out, a.scene + ".mp4")
    subprocess.run(["nice", "ffmpeg", "-y", "-v", "error", "-framerate", str(a.fps), "-i", os.path.join(fdir, "%05d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", mp4], check=True)
    print("wrote", mp4)
