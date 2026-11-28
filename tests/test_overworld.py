#!/usr/bin/env python3
"""Headless WebKit checks for the OVERWORLD screen (ios/WebGame/overworld.js, docs/OPEN_WORLD_DATA.md), against file:// as the iOS app loads it.

    python3 tests/test_overworld.py [--browser webkit|chromium] [--out DIR]

a. Flag off (no #world, no pe_world): the main menu is exactly the normal one (no World card, no overworld DOM, world files never requested).
b. Flag on (#world, or localStorage pe_world=1): the World card sits between Skirmish and Learn to Play; the normal cards are all still there.
c. Decode: the bundled world decodes in the page to the same bytes as Python's zlib (checksums of terrain / elev / river / nav / region), the manifest grid (756 x 687 since the east extension),
   settlement / port / lane-vertex counts equal to the manifest, Paris projects onto its node; the pure-JS inflate fallback (no DecompressionStream) gives the same bytes.
d. Render: no page errors, frames drawn, the canvas is not blank (sea and land differ), the pre-render is built once, frame cost.
e. Tap a settlement: its card shows the name, rank, region and port line; tapping open sea dismisses it.
f. Pan / zoom: drag moves the view by the drag, wheel and pinch zoom, the view stays inside the map at every zoom, min zoom shows the whole map centred, max zoom is capped.
g. Back closes the overworld and the menu is intact; the skirmish setup still opens from the menu.
h. The bundled copies of world_decode.js / world_inline.js equal the bake output, and are inside the iOS resource folder.
i. Army world (slice 2): home start at Stirling with its surroundings discovered, drag-to-steer, tap-to-walk on land, refusal on water, auto-port sailing
   across the Channel, discovery by sight radius (and non-discovery of far places), fog/banner pipeline, Go jumps the camera only, Send army walks, state in
   localStorage pe_world_v1 restored on reload, marches pause while closed, layout (zoom buttons never overlap the card, readable hint strip, region not borough).
No page errors (but the audio decode error Linux WebKit always raises). Needs a way to see the page: also writes screenshots into --out.
"""
import argparse
import filecmp
import json
import math
import sys
import zlib
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
URL = (WEB / "index.html").as_uri()
OUT = ROOT / "art" / "source" / "world_out"
MAN = json.loads((OUT / "manifest.json").read_text())   # the grid / counts come from the bundle (the bake was extended east: 615 x 687 -> 756 x 687)
GW, GH = MAN["grid"]["width"], MAN["grid"]["height"]

INIT = "try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.removeItem('pe_world_v1');}}catch(_){};try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1');}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;"


def csum(buf):
    s = 2166136261
    for b in buf:
        s = ((s ^ b) * 16777619) & 0xFFFFFFFF
    return s


def py_layers():
    man = json.loads((OUT / "manifest.json").read_text())
    W, H = man["grid"]["width"], man["grid"]["height"]
    res = {}
    for k in ("terrain", "elev", "river", "nav", "region"):
        raw = bytearray(zlib.decompress((OUT / (k + ".z")).read_bytes()))
        assert len(raw) == W * H
        if k == "elev":
            for y in range(H):
                o = y * W
                for x in range(1, W):
                    raw[o + x] = (raw[o + x] + raw[o + x - 1]) & 255
        res[k] = csum(raw)
    return res


JS_SUMS = """(() => { const w = PE_OW.world(); const f = a => { let s = 2166136261; for (let i = 0; i < a.length; i++) s = Math.imul(s ^ a[i], 16777619) >>> 0; return s; };
  return { terrain: f(w.terrain), elev: f(w.elev), river: f(w.river), nav: f(w.navBake || w.nav), patched: w.navBake ? w.navBake.reduce((c, v, i) => c + (v !== w.nav[i] ? 1 : 0), 0) : 0, region: f(w.region), W: w.W, H: w.H, nodes: w.nodes.length,
    ports: w.nodes.filter(n => n.port > 0).length, lanes: w.lanes.vx.length, paris: w.project(2.3522, 48.8566), parisNode: w.nodes.find(n => n.id === 'fr-paris') }; })()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/ow_out")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    def page_of(ctx, hash_="", init="", reqs=None):
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(f"{hash_ or 'plain'}: {e}"))
        if reqs is not None:
            p.on("request", lambda r: reqs.append(r.url))
        p.add_init_script(INIT + init)
        p.goto(URL + hash_)
        p.wait_for_timeout(1800)
        return p

    ev = lambda p, js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
    py = py_layers()

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)

        # ---------------------------------------------------------------- a. flag off
        reqs = []
        P = page_of(ctx, "#menu", reqs=reqs)
        ids = ev(P, "[...document.querySelectorAll('#mainMenu > *')].map(e => e.id || e.className)")
        check(ids == ["mmCont", "mmCamp", "mmSkir", "mmLearn", "mmSoon", "mmLinks"] or ids == ["mmCont", "mmCamp", "mmSkir", "mmLearn", "mmSoon", "mmLinks"][:len(ids)] and "mmWorld" not in ids,
              f"flag off: the main menu has its normal cards only {ids}")
        check(ev(P, "!document.getElementById('mmWorld') && !document.getElementById('owOv') && !PE_OW.enabled()"), "flag off: no World card, no overworld DOM")
        check(not [r for r in reqs if "world_" in r], "flag off: the world files are never requested")
        P.click("#mmSkir")
        P.wait_for_timeout(300)
        check(ev(P, "getComputedStyle(document.getElementById('skSetup')).display !== 'none'"), "flag off: Skirmish card still opens the setup")
        P.close()

        # ---------------------------------------------------------------- b. flag on (hash and localStorage)
        P = page_of(ctx, "#world")
        ids = ev(P, "[...document.querySelectorAll('#mainMenu > *')].map(e => e.id)")
        check(ids.index("mmWorld") == ids.index("mmSkir") + 1 == ids.index("mmLearn") - 1 and all(i in ids for i in ("mmCamp", "mmSkir", "mmLearn")),
              f"#world: World card sits between Skirmish and Learn {ids}")
        check(ev(P, "document.getElementById('mmWorld').textContent.includes('World')"), "card text")
        P.close()
        P = page_of(ctx, "#menu", init="localStorage.setItem('pe_world','1');")
        check(ev(P, "!!document.getElementById('mmWorld')"), "pe_world=1 shows the card without the hash")
        P.close()

        # ---------------------------------------------------------------- c/d. open: decode + render
        reqs = []
        P = page_of(ctx, "#world", reqs=reqs)
        P.evaluate("PE_OW.open()")
        P.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
        s = ev(P, "PE_OW.state()")
        print("prepare ms", s["prepMs"], "first frame ms", round(s["lastMs"], 2), "lod", s["lod"])
        sums = ev(P, JS_SUMS)
        check(sums["W"] == GW and sums["H"] == GH, f"grid {GW} x {GH}")
        mc = MAN["counts"]
        check(sums["nodes"] == mc["nodes"] and sums["ports"] == mc["ports"] and sums["lanes"] == mc["lane_vertices"], f"{mc['nodes']} nodes, {mc['ports']} ports, {mc['lane_vertices']} lane vertices {sums['nodes']} {sums['ports']} {sums['lanes']}")
        py_keys = [k for k in py if k != "patched"]
        # w.nav carries the decoder's mountain-pass patch (world_decode.js: pass cells are walkable, 14 cells); w.navBake is the layer as baked, which is what zlib gives
        check(all(sums[k] == py[k] for k in py_keys), "layers decode to the bytes Python's zlib gives (" + ", ".join(k for k in py_keys if sums[k] != py[k]) + ")")
        check(0 < sums["patched"] <= 14, f"the decoder's pass patch touches only a few nav cells ({sums['patched']}, at most 14)")
        pr, pn = sums["paris"], sums["parisNode"]
        check(abs(pr[0] - pn["x"] - 0.5) < 1.5 and abs(pr[1] - pn["y"] - 0.5) < 1.5, f"Paris projects onto its node {pr} vs {pn['x']},{pn['y']}")
        # requests to the production Workers (remote config, telemetry) are aborted by tests/pw_common.py and recorded; they are not what this checks (the world files being fetched)
        _prod = getattr(sys.modules.get("pw_common"), "PROD", None)
        check(not [r for r in reqs if r.startswith("http") and not (_prod and _prod.match(r))], "no network requests (other than the blocked production Worker hosts)")
        check(ev(P, "getComputedStyle(document.getElementById('owOv')).display") == "block", "overworld is showing")

        def px(page, x, y):
            return page.evaluate("([x, y]) => { const c = document.getElementById('owCv'); const d = c.getContext('2d').getImageData(Math.round(x * c.width / innerWidth), Math.round(y * c.height / innerHeight), 1, 1).data; return [d[0], d[1], d[2]]; }", [x, y])

        # a view over the Channel: sea at the bottom of the strait, land inland
        ev(P, "PE_OW.setView(PE_OW.world().project(1.2, 50.6)[0], PE_OW.world().project(1.2, 50.6)[1], 4)")
        P.wait_for_timeout(300)
        try:
            sea = ev(P, "(() => { const w = PE_OW.world(); const s = PE_OW.screenOf; let p = w.project(1.0, 50.9); setTimeout(()=>{}, 0); return [p[0], p[1]]; })()")
            sc = ev(P, "PE_OW.state().sc")
            st = ev(P, "PE_OW.state()")
            def scr(lon, lat):
                return ev(P, "([lo, la]) => { const w = PE_OW.world(), p = w.project(lo, la), s = PE_OW.state(); return [(p[0] - (s.cx - s.vw / 2 / s.sc)) * s.sc, (p[1] - (s.cy - s.vh / 2 / s.sc)) * s.sc]; }", [lon, lat])
            sx, sy = scr(2.6, 51.9)     # North Sea off Zeeland, open water
            lx, ly = scr(1.9, 50.2)     # Picardy, land
            a1, b1 = px(P, sx, sy), px(P, lx, ly)
            check(a1[2] > a1[0] + 30 and b1[1] >= b1[2], f"canvas not blank: sea {a1} blue, land {b1} green-brown")
        except Exception as e:                                  # a tainted canvas must not hide the rest
            check(False, f"pixel readback failed: {e}")
        ev(P, "(() => { window.__fr = PE_OW.state().frames; })()")
        t = ev(P, """(() => new Promise(res => { let n = 0, ms = 0; const t0 = performance.now(); const tick = () => { const s = PE_OW.state(); ms += s.lastMs; const v = PE_OW.state();
          PE_OW.setView(v.cx + 0.4, v.cy + 0.25, v.sc); if (++n < 90) requestAnimationFrame(tick); else res({fr: PE_OW.state().frames - window.__fr, avg: ms / n, wall: performance.now() - t0}); }; requestAnimationFrame(tick); }))()""")
        print("90 panned frames:", t)
        check(t["fr"] >= 60 and t["avg"] < 25, f"frames are drawn on demand and cheap (avg {t['avg']:.1f} ms, {t['fr']} frames)")
        P.wait_for_timeout(300)
        idle = ev(P, "PE_OW.state().frames")
        P.wait_for_timeout(500)
        check(ev(P, "PE_OW.state().frames") == idle, "idle view draws no frames")
        shot = Path(a.out) / "overworld_ingame.png"
        ev(P, "(() => { const w = PE_OW.world(), p = w.project(-0.5, 49.6); PE_OW.setView(p[0], p[1], 2.2); })()")
        P.wait_for_timeout(300)
        P.screenshot(path=str(shot))

        # ---------------------------------------------------------------- e. tap a settlement
        ev(P, "PE_OW.reveal('all')")
        ev(P, "(() => { const w = PE_OW.world(), n = w.nodes.find(n => n.n === 'London'); PE_OW.setView(n.x + 0.5, n.y + 0.5, 5); })()")
        # a frame is drawn on request, one per animation frame: wait for the frame that shows the new view (a loaded box
        # can miss a fixed 300 ms and the drawn list, which is the previous frame's, is empty until then)
        try:
            P.wait_for_function("PE_OW.drawnIds().indexOf('en-london') >= 0", timeout=30000)
        except Exception:
            pass                                                       # the check below reports it
        x, y = ev(P, "PE_OW.screenOf(PE_OW.world().nodes.find(n => n.n === 'London').id)")
        check("en-london" in ev(P, "PE_OW.drawnIds()"), "settlements are drawn at zoom 5")
        P.mouse.click(x, y)
        P.wait_for_timeout(200)
        st = ev(P, "PE_OW.state()")
        card = ev(P, "[document.getElementById('owName').textContent, document.getElementById('owSub').textContent, document.getElementById('owPort').textContent]")
        print("card:", card)
        check(st["cardShown"] and card[0] == "London" and "England" in card[1], "tapping London shows its card (name, rank, region)")
        check("ships can dock" in card[2], "London card shows the port line")
        check("Lambeth" not in card[1] and card[1].startswith("Great city"), f"great city shows the region, not a borough: {card[1]!r}")
        P.screenshot(path=str(Path(a.out) / "overworld_card.png"))
        P.mouse.click(8, 330)
        try: P.wait_for_function("() => !PE_OW.state().cardShown", timeout=15000)   # the empty-ground tap lands 280 ms after the click
        except Exception: pass                                                       # the check below reports it
        check(not ev(P, "PE_OW.state().cardShown"), "tapping empty ground dismisses the card")

        # ---------------------------------------------------------------- f. pan / zoom / bounds
        ev(P, "PE_OW.setView(300, 330, 3)")
        P.wait_for_timeout(150)
        b = ev(P, "PE_OW.state()")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(460, 230, steps=4); P.wait_for_timeout(200); P.mouse.up()   # a pause before letting go: no glide
        P.wait_for_timeout(150)
        c = ev(P, "PE_OW.state()")
        check(abs((b["cx"] - c["cx"]) - 60 / 3) < 0.6 and abs((b["cy"] - c["cy"]) - 30 / 3) < 0.6, f"drag pans by the drag ({b['cx']-c['cx']:.1f}, {b['cy']-c['cy']:.1f} cells for 60,30 px at 3x)")
        check(not ev(P, "PE_OW.state().cardShown"), "a drag does not open a card")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(-4000, -4000, steps=3); P.mouse.up()   # throw the map far away
        P.wait_for_timeout(150)
        d = ev(P, "PE_OW.state()")
        hw, hh = d["vw"] / 2 / d["sc"], d["vh"] / 2 / d["sc"]
        check(abs(d["cx"] - GW + hw) < 1e-6 and abs(d["cy"] - GH + hh) < 1e-6, "pan stops at the map's south-east edge (no void beyond)")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(9000, 9000, steps=3); P.mouse.up()
        d = ev(P, "PE_OW.state()")
        check(abs(d["cx"] - d["vw"] / 2 / d["sc"]) < 1e-6 and abs(d["cy"] - d["vh"] / 2 / d["sc"]) < 1e-6, "pan stops at the north-west edge")
        for _ in range(12):
            P.mouse.move(420, 195); P.mouse.wheel(0, 400)
        P.wait_for_timeout(150)
        d = ev(P, "PE_OW.state()")
        check(abs(d["sc"] - d["minSc"]) < 1e-9 and abs(d["cx"] - GW / 2) < 1e-6 and abs(d["cy"] - GH / 2) < 1e-6, f"wheel out stops at min zoom {d['sc']:.3f}, whole map centred")
        check(d["minSc"] * GW <= d["vw"] + 1e-6 and d["minSc"] * GH <= d["vh"] + 1e-6, "min zoom fits the whole map on screen")
        for _ in range(30):
            P.mouse.move(420, 195); P.mouse.wheel(0, -400)
        P.wait_for_timeout(150)
        d = ev(P, "PE_OW.state()")
        check(abs(d["sc"] - d["maxSc"]) < 1e-9 and d["lod"] == 1, f"wheel in stops at max zoom {d['sc']:.1f} (sharp 3x level)")
        # zoom keeps the point under the cursor
        ev(P, "PE_OW.setView(300, 330, 3)")
        w0 = ev(P, "(() => { const s = PE_OW.state(); return [s.cx + (500 - s.vw / 2) / s.sc, s.cy + (120 - s.vh / 2) / s.sc]; })()")
        P.mouse.move(500, 120); P.mouse.wheel(0, -300)
        P.wait_for_timeout(100)
        w1 = ev(P, "(() => { const s = PE_OW.state(); return [s.cx + (500 - s.vw / 2) / s.sc, s.cy + (120 - s.vh / 2) / s.sc]; })()")
        check(abs(w0[0] - w1[0]) < 1e-6 and abs(w0[1] - w1[1]) < 1e-6, "wheel zoom keeps the point under the cursor")
        # pinch (two synthetic pointers)
        ev(P, "PE_OW.setView(300, 330, 3)")
        s0 = ev(P, "PE_OW.state().sc")
        ev(P, """(() => { const c = document.getElementById('owCv'); const f = (t, id, x, y) => c.dispatchEvent(new PointerEvent(t, {pointerId: id, clientX: x, clientY: y, bubbles: true, cancelable: true, isPrimary: id === 1}));
          f('pointerdown', 1, 380, 200); f('pointerdown', 2, 460, 200); for (let i = 1; i <= 6; i++) { f('pointermove', 1, 380 - i * 10, 200); f('pointermove', 2, 460 + i * 10, 200); } f('pointerup', 1, 320, 200); f('pointerup', 2, 520, 200); })()""")
        s1 = ev(P, "PE_OW.state()")
        check(s1["sc"] > s0 * 1.8 and not s1["cardShown"], f"pinch out zooms in {s0:.2f} -> {s1['sc']:.2f}")

        # ---------------------------------------------------------------- g. back
        P.click("#owBack")
        P.wait_for_timeout(200)
        check(ev(P, "getComputedStyle(document.getElementById('owOv')).display") == "none" and ev(P, "getComputedStyle(document.getElementById('mainMenu')).display") != "none",
              "Back closes the overworld, the menu is intact")
        P.evaluate("PE_OW.open()")
        P.wait_for_timeout(500)
        check(ev(P, "PE_OW.state().open && PE_OW.state().frames > 0") and ev(P, "PE_OW.state().prepMs.total") == s["prepMs"]["total"], "reopening reuses the pre-render (built once)")
        check(not errors, "no page errors so far " + "; ".join(errors[:3]))
        P.close()

        # ---------------------------------------------------------------- c2. pure-JS inflate fallback
        P = page_of(ctx, "#world", init="delete window.DecompressionStream; window.__nods = true;")
        check(ev(P, "typeof DecompressionStream") == "undefined" and ev(P, "!!window.fflate"), "fallback: no DecompressionStream, JS inflate installed")
        P.evaluate("PE_OW.open()")
        P.wait_for_function("PE_OW.state().ready", timeout=60000)
        sums2 = ev(P, JS_SUMS)
        check(all(sums2[k] == py[k] for k in py if k != "patched"), "fallback inflate decodes to the same bytes")
        P.close()

        # ---------------------------------------------------------------- portrait phone too
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True)
        P = page_of(ctx2, "#world")
        ev(P, "PE_OW.open()")
        P.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
        s = ev(P, "PE_OW.state()")
        check(abs(s["sc"] - 390 / 150) < 1e-6 or s["sc"] >= s["minSc"], f"portrait phone first view sc {s['sc']:.2f}")
        P.screenshot(path=str(Path(a.out) / "overworld_portrait.png"))
        P.close()


        # ---------------------------------------------------------------- i. army world
        ctx3 = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        ShotDir = Path(a.out)

        def open_world(page):
            page.evaluate("PE_OW.open()")
            page.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0 && PE_OW.state().army", timeout=60000)
            page.wait_for_timeout(200)

        HELP = """(() => { window.W_ = PE_OW.world();
          window.cellScr = (cx, cy) => { const s = PE_OW.state(); return [(cx + 0.5 - (s.cx - s.vw / 2 / s.sc)) * s.sc, (cy + 0.5 - (s.cy - s.vh / 2 / s.sc)) * s.sc]; };
          window.nodeCell = id => { const n = W_.nodes.find(n => n.id === id); return [n.x, n.y]; }; })()"""

        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        s0 = ev(P, "PE_OW.state()")
        st_id = ev(P, "(() => { const n = W_.nodes.find(n => n.id === 'sc-stirling'); return [n.x + 0.5, n.y + 0.5]; })()")
        check(abs(s0["army"]["x"] - st_id[0]) < 0.01 and abs(s0["army"]["y"] - st_id[1]) < 0.01 and s0["civ"] == "sco", f"Scotland starts at quiet Stirling {s0['army']}")
        d0 = set(s0["discovered"])
        check("sc-stirling" in d0 and "sc-perth" in d0 and 6 <= len(d0) < 60, f"home surroundings discovered at start ({len(d0)} places)")
        check("en-london" not in d0 and "fr-paris" not in d0 and "es-madrid" not in d0, "far cities start hidden")
        check(set(ev(P, "PE_OW.drawnIds()")) <= d0, "only discovered settlements are drawn")
        check(s0["follow"] and abs(s0["cx"] - s0["army"]["x"]) < 1e-6, "the camera follows the army at the start")
        save = ev(P, "JSON.parse(localStorage.getItem('pe_world_v1'))")
        check(save and save["civ"] == "sco" and set(save["disc"]) == d0, "state saved in pe_world_v1 (civ, army, discovered ids)")
        check(ev(P, "PE_OW.tune.sight") > 0 and ev(P, "PE_OW.tune.walkSpeed") > 0 and ev(P, "PE_OW.tune.graceMin") > 0, "tuning table exposes sight, walk speed, grace period")
        P.wait_for_timeout(300)
        P.screenshot(path=str(ShotDir / "ow2_start.png"))

        # tap anywhere on land (real mouse tap) -> the army walks there on its own over land only
        tap = ev(P, """(() => { const s = PE_OW.state(); const best = [];
          for (let a = 0; a < 360; a += 15) for (const r of [110, 140]) { const px = s.vw / 2 + Math.cos(a * Math.PI / 180) * r, py = s.vh / 2 + Math.sin(a * Math.PI / 180) * r;
            const cx = Math.floor(s.cx + (px - s.vw / 2) / s.sc), cy = Math.floor(s.cy + (py - s.vh / 2) / s.sc);
            if (W_.isWalk(cx, cy) && !W_.nodes.some(n => Math.hypot(n.x - cx, n.y - cy) < 2.5)) best.push([px, py, cx, cy]); } return best[0]; })()""")
        P.mouse.click(tap[0], tap[1])
        try: P.wait_for_function("() => PE_OW.state().moving || PE_OW.state().pending", timeout=15000)   # the tap order lands 280 ms after the click
        except Exception: pass                                                                            # the check below reports it
        if ev(P, "PE_OW.state().pending"):                      # a march farther than 20 km asks once: tap the same spot again
            check(not ev(P, "PE_OW.state().moving"), "a far tap only asks first")
            P.mouse.click(tap[0], tap[1])
            try: P.wait_for_function("() => PE_OW.state().moving || PE_OW.state().pending", timeout=15000)
            except Exception: pass
        s1 = ev(P, "PE_OW.state()")
        check(s1["moving"] and s1["route"] == "walk", f"tap on land starts a walk {s1['route']}")
        P.wait_for_timeout(2300)
        s2 = ev(P, "PE_OW.state()")
        check(s2["moving"] and abs(s2["army"]["x"] - s0["army"]["x"]) + abs(s2["army"]["y"] - s0["army"]["y"]) > 1.5, "the army walks in real time while open")
        check(abs(s2["cx"] - s2["army"]["x"]) < 1e-6, "follow camera stays on the walking army")
        P.screenshot(path=str(ShotDir / "ow2_midwalk.png"))
        walked = ev(P, """(() => new Promise(res => { const bad = []; let n = 0; const t = setInterval(() => { const s = PE_OW.state(); if (!W_.isWalk(Math.floor(s.army.x), Math.floor(s.army.y))) bad.push(s.army); n++;
          if (!s.moving || n > 400) { clearInterval(t); res({bad, n, army: s.army}); } }, 100); setTimeout(() => PE_OW.advance(60), 0); }))()""")
        check(not walked["bad"] and abs(walked["army"]["x"] - (tap[2] + 0.5)) < 0.01 and abs(walked["army"]["y"] - (tap[3] + 0.5)) < 0.01, f"arrives on the tapped cell, every step on land (bad {len(walked['bad'])})")

        # discovery by sight radius: walk toward the nearest hidden town in reach, check discovered == within sight of the path, nothing else
        res = ev(P, """(() => { PE_OW.setFollow(true); const a0 = PE_OW.state().army, disc = new Set(PE_OW.state().discovered); const W = W_.W;
          let best = null; for (const n of W_.nodes) { if (disc.has(n.id)) continue; const d = Math.hypot(n.x + .5 - a0.x, n.y + .5 - a0.y); if (d > PE_OW.tune.sight + 4 && (!best || d < best.d)) { const r = PE_OW.orderTo(n.x, n.y); if (r.ok && r.route === 'walk') { best = { d, id: n.id, name: n.n }; break; } } }
          return best; })()""")
        check(res is not None, f"found a hidden town to walk toward {res}")
        info = ev(P, """(() => { const disc0 = new Set(PE_OW.state().discovered), pos = []; let toast = '', pulses = 0, first = null;
          for (let i = 0; i < 400 && PE_OW.state().moving; i++) { PE_OW.advance(0.2); const s = PE_OW.state(); pos.push([s.army.x, s.army.y]);
            if (!first && s.discovered.length > disc0.size) { first = s.discovered.find(id => !disc0.has(id)); toast = s.toast; pulses = s.pulses; window.__shotNow = true; break; } }
          return { first, toast, pulses, disc0: [...disc0], pos }; })()""")
        P.wait_for_timeout(250)
        P.screenshot(path=str(ShotDir / "ow2_discovered.png"))
        check(info["first"] is not None and info["toast"].startswith("Discovered ") and info["pulses"] >= 1, f"coming near a town discovers it: toast {info['toast']!r}, pulse {info['pulses']}")
        ev(P, "PE_OW.advance(200)")
        sfinal = ev(P, "PE_OW.state()")
        far = ev(P, """(a) => { const s = PE_OW.state(), disc = new Set(s.discovered), R = PE_OW.tune.sight; const d0 = new Set(a);
          const far = W_.nodes.filter(n => !disc.has(n.id)).length; const bad = W_.nodes.filter(n => disc.has(n.id) && !d0.has(n.id) && Math.hypot(n.x + .5 - s.army.x, n.y + .5 - s.army.y) > 400).length;
          return { far, bad, total: W_.nodes.length, n: disc.size }; }""", info["disc0"])
        check(far["far"] > 700 and far["n"] < 80, f"far places stay hidden ({far['far']} of {far['total']} undiscovered)")
        # exact rule: undiscovered nodes were never within sight of the sampled path or the start
        pos = info["pos"]
        near_never = ev(P, """(pos) => { const d = new Set(PE_OW.state().discovered), R = PE_OW.tune.sight; const a0 = pos[0]; let missed = 0, extra = 0;
          for (const n of W_.nodes) { const dm = Math.min(...pos.map(p => Math.hypot(n.x + .5 - p[0], n.y + .5 - p[1]))); if (dm < R - 0.7 && !d.has(n.id)) missed++; }
          return missed; }""", pos)
        check(near_never == 0, "every town the path passed within sight of is discovered")
        ok_hidden = ev(P, """(info) => { const R = PE_OW.tune.sight, d0 = new Set(info.disc0); const first = info.first; const pos = info.pos;
          // at the moment of discovery, towns that are not in the start set must be within sight of the final sampled position
          const n = W_.nodes.find(n => n.id === first), p = pos[pos.length - 1]; return Math.hypot(n.x + .5 - p[0], n.y + .5 - p[1]) <= R + 0.3; }""", info)
        check(ok_hidden, "a town is discovered only once the army is within the sight radius")
        P.close()

        # water: refusal on open sea, auto-port sailing across the Channel
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        sea = ev(P, "(() => { for (let y = 200; y < 260; y++) for (let x = 250; x < 300; x++) if (W_.terrain[y * W_.W + x] === 0 && !W_.isWalk(x, y)) return [x, y]; })()")
        a0 = ev(P, "PE_OW.state().army")
        r = ev(P, "([x, y]) => PE_OW.orderTo(x, y)", sea)
        P.wait_for_timeout(100)
        s = ev(P, "PE_OW.state()")
        check(not r["ok"] and r["reason"] == "water" and not s["moving"] and s["army"] == a0 and "land only" in s["toast"], f"a tap on open sea is refused ({s['toast']!r})")
        par = ev(P, "(() => { const n = W_.nodes.find(n => n.id === 'fr-paris'); return [n.x, n.y]; })()")
        r = ev(P, "([x, y]) => PE_OW.orderTo(x, y)", par)
        s = ev(P, "PE_OW.state()")
        check(r["ok"] and r["route"] == "sail" and s["routeInfo"] and "sail" in s["toast"].lower(), f"a tap across water walks to a port and sails: {s['routeInfo']} {s['toast']!r}")
        out = ev(P, """(() => { let sail = 0, off = 0, landBad = 0, steps = 0; const ri = PE_OW.state().routeInfo, pa = W_.nodes.find(n => n.id === ri.from), pb = W_.nodes.find(n => n.id === ri.to);
          for (let i = 0; i < 4000 && PE_OW.state().moving; i++) { PE_OW.advance(0.5); const s = PE_OW.state(), cx = Math.floor(s.army.x), cy = Math.floor(s.army.y); steps++;
            if (s.sailing) { sail++; if (!W_.isSail(cx, cy)) { const near = Math.min(Math.hypot(s.army.x - pa.x - .5, s.army.y - pa.y - .5), Math.hypot(s.army.x - pb.x - .5, s.army.y - pb.y - .5)); if (near > 4) off++; } }
            else if (!W_.isWalk(cx, cy)) landBad++; }
          return { sail, off, landBad, steps, army: PE_OW.state().army }; })()""")
        check(out["sail"] > 20 and out["off"] == 0 and out["landBad"] == 0, f"sailed {out['sail']} samples on sea cells (only the boarding steps at a port touch the shore), walked on land only {out}")
        check(abs(out["army"]["x"] - (par[0] + 0.5)) < 0.01 and abs(out["army"]["y"] - (par[1] + 0.5)) < 0.01, "arrives at Paris after sailing and walking on")
        sv = ev(P, "JSON.parse(localStorage.getItem('pe_world_v1'))")
        check(sorted(sv["disc"]) == sorted(ev(P, "PE_OW.state().discovered")) and len(sv["disc"]) > len(s0["discovered"]), "discoveries made on the way are saved")
        P.close()

        # ---------------------------------------------------------------- j. the crossing comment lands before the march
        # One tap still; a crossing draws the line and says what lies between the army and the ground,
        # holds the army for a readable beat (TUNE.crossHold, 0.6 s), then moves. A tap during the beat
        # replaces the order, and a plain walk never waits.
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        par = ev(P, "(() => { const n = W_.nodes.find(n => n.id === 'fr-paris'); return [n.x, n.y]; })()")
        beat = ev(P, """([tx, ty]) => { const n0 = PE_OW.state().routeInfo;
          const st = PE_OW.state(); const [px, py] = [st.cx, st.cy];
          const r = PE_OW.orderTo(tx, ty); const s = PE_OW.state();
          return { r, toast: s.toast, info: s.routeInfo, hold: s.hold, route: s.route, moving: s.moving, army: s.army }; }""", par)
        ports = ev(P, "(ri) => [W_.nodes.find(n => n.id === ri.from).n, W_.nodes.find(n => n.id === ri.to).n]", beat["info"])
        check(beat["r"]["ok"] and beat["r"]["route"] == "sail" and beat["route"] == "sail" and beat["info"], f"a crossing is still one tap {beat['r']}")
        check(beat["moving"] and 0.5 <= beat["hold"] <= 0.7, f"the crossing holds the army for a readable beat ({beat['hold']} s)")
        check(beat["toast"].startswith("The sea lies between us and that ground.") and all(n in beat["toast"] for n in ports),
              f"the comment names the sea and both harbours {ports}: {beat['toast']!r}")
        check("Water between us" not in beat["toast"], "the old placeholder wording is gone")
        a0 = beat["army"]
        ev(P, "PE_OW.advance(0.4)")
        s = ev(P, "PE_OW.state()")
        check(abs(s["army"]["x"] - a0["x"]) < 1e-9 and abs(s["army"]["y"] - a0["y"]) < 1e-9 and 0 < s["hold"] <= 0.2,
              f"the army has not moved 0.4 s in ({s['hold']} s left)")
        ev(P, "PE_OW.advance(0.3)")
        s = ev(P, "PE_OW.state()")
        check((s["army"]["x"] != a0["x"] or s["army"]["y"] != a0["y"]) and s["hold"] == 0 and s["moving"], "the army starts by itself when the beat ends")
        out = ev(P, """(() => { let n = 0; while (PE_OW.state().moving && n < 4000) { PE_OW.advance(0.5); n++; } return { n, army: PE_OW.state().army }; })()""")
        check(abs(out["army"]["x"] - (par[0] + 0.5)) < 0.01 and abs(out["army"]["y"] - (par[1] + 0.5)) < 0.01, "then it sails and walks on to the tapped ground")
        P.close()

        # a plain land march starts at once: no hold, no water comment
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        walk = ev(P, """(() => { const before = PE_OW.state().army; let cell = null;
          for (let r = 2; r <= 5 && !cell; r++) for (let dy = -r; dy <= r && !cell; dy++) for (let dx = -r; dx <= r; dx++) {
            if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue; const x = Math.floor(before.x) + dx, y = Math.floor(before.y) + dy;
            if (W_.isWalk(x, y) && !W_.nodes.some(n => Math.hypot(n.x - x, n.y - y) < 2.5)) cell = [x, y]; }
          const r = PE_OW.orderTo(cell[0], cell[1]), s = PE_OW.state(); PE_OW.advance(0.1); const t = PE_OW.state();
          return { before, cell, r, hold: s.hold, route: s.route, toast: s.toast, moving: s.moving, moved: t.army }; })()""")
        check(walk["r"]["ok"] and walk["r"]["route"] == "walk" and walk["hold"] == 0 and walk["moving"], "a plain land march has no hold")
        check("between us" not in walk["toast"], "a plain land march shows no water comment")
        check(walk["moved"] != walk["before"], "a plain land march is moving in the same frame it was ordered")
        P.close()

        # a second order during the beat replaces the first, including across water
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        rt = ev(P, """([tx, ty]) => { const before = PE_OW.state().army, r1 = PE_OW.orderTo(tx, ty), s1 = PE_OW.state();
          let pick = null, r2 = null;
          for (const id of ['fr-bordeaux', 'fr-marseille', 'es-burgos', 'de-ulm']) {
            const n = W_.nodes.find(q => q.id === id); if (!n) continue; const rr = PE_OW.orderTo(n.x, n.y);
            if (rr.ok && rr.route === 'sail') { pick = [id, n.x, n.y]; r2 = rr; break; } }
          const s2 = PE_OW.state();
          return { before, r1, r2, pick, s1: { hold: s1.hold, info: s1.routeInfo, toast: s1.toast },
                   s2: { hold: s2.hold, info: s2.routeInfo, toast: s2.toast, route: s2.route, moving: s2.moving, army: s2.army } }; }""", par)
        check(rt["r1"]["route"] == "sail" and rt["s1"]["hold"] > 0 and rt["pick"] is not None, f"first crossing held ({rt['r1']}), a second crossing found ({rt['pick']})")
        check(rt["s2"]["route"] == "sail" and rt["s2"]["info"] != rt["s1"]["info"] and rt["s2"]["hold"] > 0,
              f"the second order replaces the first at once ({rt['s1']['info']} -> {rt['s2']['info']})")
        check(rt["s2"]["army"] == rt["before"], "the army has not moved for the abandoned order")
        end = ev(P, """([x, y]) => { let n = 0; while (PE_OW.state().moving && n < 4000) { PE_OW.advance(0.5); n++; }
          return { n, army: PE_OW.state().army }; }""", rt["pick"][1:])
        check(abs(end["army"]["x"] - (rt["pick"][1] + 0.5)) < 0.01 and abs(end["army"]["y"] - (rt["pick"][2] + 0.5)) < 0.01,
              f"the army ends at the second ground, not the abandoned one ({rt['pick'][0]})")
        P.close()

        # a real tap during the beat replaces the order: the second tap wins
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        tap2 = ev(P, """([tx, ty]) => { const before = PE_OW.state().army, r = PE_OW.orderTo(tx, ty), s = PE_OW.state(); let cell = null;
          for (let r2 = 3; r2 <= 7 && !cell; r2++) for (let dy = -r2; dy <= r2 && !cell; dy++) for (let dx = -r2; dx <= r2; dx++) {
            if (Math.max(Math.abs(dx), Math.abs(dy)) !== r2) continue;
            const x = Math.floor(before.x) + dx, y = Math.floor(before.y) + dy;
            if (!W_.isWalk(x, y) || W_.nodes.some(n => Math.hypot(n.x - x, n.y - y) < 3)) continue;
            const [px, py] = cellScr(x, y), st = PE_OW.state();
            if (px < 40 || py < 70 || px > st.vw - 40 || py > st.vh - 60) continue;
            if (W_.nodes.some(n => { const q = PE_OW.screenOf(n.id); return q && Math.hypot(q[0] - px, q[1] - py) < 34; })) continue;
            if (Math.hypot(px - st.vw / 2, py - st.vh / 2) < 40) continue;
            cell = [x, y, px, py]; }
          return { before, r, hold: s.hold, info: s.routeInfo, toast: s.toast, cell }; }""", par)
        check(tap2["r"]["route"] == "sail" and tap2["hold"] > 0 and tap2["cell"] is not None, "a crossing is under way and an empty-ground tap point exists")
        P.mouse.click(tap2["cell"][2], tap2["cell"][3])
        # the tap abandons the held crossing at once (tapAt cancels it on pointerup) but the new order
        # lands only after the 280 ms deferral: wait for the army's destination to be the tapped cell
        try: P.wait_for_function("([x, y]) => { const g = PE_OW.armyGoal(); return !!g && Math.hypot(g.x - x, g.y - y) < 0.6; }", arg=[tap2["cell"][0] + 0.5, tap2["cell"][1] + 0.5], timeout=15000)
        except Exception: pass                                                       # the check below reports it
        s = ev(P, "PE_OW.state()")
        gone = s["routeInfo"] is None or s["routeInfo"] != tap2["info"]
        check(gone, f"the tap drops the crossing to the abandoned ground ({tap2['info']} -> {s['routeInfo']})")
        end = ev(P, """([x, y]) => { let n = 0; while (PE_OW.state().moving && n < 4000) { PE_OW.advance(0.5); n++; }
          return { n, army: PE_OW.state().army }; }""", tap2["cell"][:2])
        check(abs(end["army"]["x"] - (tap2["cell"][0] + 0.5)) < 0.01 and abs(end["army"]["y"] - (tap2["cell"][1] + 0.5)) < 0.01,
              f"the army goes to the new spot, never to the abandoned one ({tap2['cell'][:2]})")

        # a tap on the army's own cell is a walk of zero: no shuffle to the cell centre, no hold, no comment
        same = ev(P, """(() => { PE_OW.econ.warp(211.5, 122.5); const b = PE_OW.state().army; const r = PE_OW.orderTo(211, 122);
          const s = PE_OW.state(); PE_OW.advance(0.6); return { b, r, s, a: PE_OW.state().army }; })()""")
        check(same["r"]["ok"] and same["r"]["route"] == "walk" and same["s"]["hold"] == 0 and same["a"] == same["b"] and same["s"]["toast"] == "",
              f"a tap on the army's own cell is a walk of zero, no hold, no comment (army stayed at {same['a']})")

        # no harbour on either shore: the comment names this shore, and the men still march to the nearest ground
        far = ev(P, """(() => { PE_OW.econ.warp(368.5, 3.5); const b = PE_OW.state().army; const r = PE_OW.orderTo(465, 46); const s = PE_OW.state();
          PE_OW.advance(6.0); return { b, r, s, a: PE_OW.state().army }; })()""")
        d0 = math.hypot(far["b"]["x"] - 465.5, far["b"]["y"] - 46.5)
        d1 = math.hypot(far["a"]["x"] - 465.5, far["a"]["y"] - 46.5)
        check(far["r"]["reason"] == "noport" and far["r"].get("partial") and far["s"]["moving"],
              f"no harbour on either shore: a partial march, not a stall ({far['r']})")
        check(far["s"]["toast"].startswith("The sea lies between us and that ground.") and "No harbour on this shore to sail from." in far["s"]["toast"],
              f"the comment names the sea and the shore without a boat ({far['s']['toast']!r})")
        check(d1 < d0 - 1.0, f"the men walk toward the closest ground they can reach ({d0:.1f} -> {d1:.1f} cells in 6 s)")
        P.close()

        # drag to steer + camera jump + send army + marches pause while closed + persistence across reload
        P = page_of(ctx3, "#world")
        open_world(P); ev(P, HELP)
        dr = ev(P, """(() => { const a = PE_OW.state().army; for (let k = 0; k < 360; k += 20) { const dx = Math.cos(k * Math.PI / 180), dy = Math.sin(k * Math.PI / 180); let ok = true;
          for (let t = 1; t <= 14; t++) if (!W_.isWalk(Math.floor(a.x + dx * t), Math.floor(a.y + dy * t))) ok = false; if (ok) return [dx, dy]; } return null; })()""")
        s = ev(P, "PE_OW.state()")
        cx0, cy0 = s["vw"] / 2, s["vh"] / 2
        a0 = s["army"]
        v0 = (s["cx"], s["cy"])
        P.mouse.move(cx0, cy0); P.mouse.down(); P.mouse.move(cx0 + dr[0] * 120, cy0 + dr[1] * 120, steps=6)
        P.wait_for_timeout(900)
        s1 = ev(P, "PE_OW.state()")
        check(not s1["moving"] and s1["army"] == a0 and not s1["follow"] and math.hypot(s1["cx"] - v0[0], s1["cy"] - v0[1]) > 1.0, f"dragging pans the view, the army stays (owner 2026-11-21; view moved {math.hypot(s1['cx'] - v0[0], s1['cy'] - v0[1]):.1f} cells)")
        P.mouse.up(); P.wait_for_timeout(400)
        s2 = ev(P, "PE_OW.state()")
        check(not s2["moving"] and s2["army"] == a0, "letting go leaves the army where it was")

        # Go jumps the camera, not the army; Send army walks it
        ev(P, "PE_OW.advance(0)")
        P.wait_for_timeout(100)
        army_before = ev(P, "PE_OW.state().army")
        ev(P, "PE_OW.setFollow(true)")
        P.wait_for_timeout(150)
        target = ev(P, """(() => { const a = PE_OW.state().army; const d = PE_OW.state().discovered.map(id => W_.nodes.find(n => n.id === id)).filter(n => Math.hypot(n.x + .5 - a.x, n.y + .5 - a.y) > 6 && n.t <= 3).sort((p, q) => Math.hypot(p.x - a.x, p.y - a.y) - Math.hypot(q.x - a.x, q.y - a.y)); return d[0] && d[0].id; })()""")
        xy = ev(P, "(id) => PE_OW.screenOf(id)", target)
        P.mouse.click(xy[0], xy[1])
        P.wait_for_timeout(200)
        check(ev(P, "PE_OW.state().cardShown") and ev(P, "document.getElementById('owGo').offsetWidth > 0 && document.getElementById('owSend').offsetWidth > 0"), f"a discovered town ({target}) opens its card with Go and Send army")
        P.screenshot(path=str(ShotDir / "ow2_card.png"))
        P.click("#owGo")
        P.wait_for_timeout(200)
        s3 = ev(P, "PE_OW.state()")
        tn = ev(P, "(id) => { const n = W_.nodes.find(n => n.id === id); return [n.x + 0.5, n.y + 0.5]; }", target)
        check(abs(s3["cx"] - tn[0]) < 0.01 and abs(s3["cy"] - tn[1]) < 0.01 and not s3["follow"] and not s3["cardShown"], "Go jumps the camera onto the town at once")
        check(s3["army"] == army_before and not s3["moving"], "the army did not move")
        xy = ev(P, "(id) => PE_OW.screenOf(id)", target)
        P.mouse.click(xy[0], xy[1]); P.wait_for_timeout(150)
        ev(P, "PE_OW.tune.walkSpeed = 1.2")     # slow: the army no longer starts displaced by a steer, so the march must outlast the close / reopen below
        P.click("#owSend")
        P.wait_for_timeout(150)
        s4 = ev(P, "PE_OW.state()")
        check(s4["moving"] and s4["route"] == "walk" and not s4["cardShown"] and abs(s4["cx"] - tn[0]) < 0.01, "Send army starts the march (map style: the camera stays)")
        P.wait_for_timeout(500)
        # a march continues only while the world is open
        P.click("#owBack"); P.wait_for_timeout(100)
        a_closed = ev(P, "PE_OW.state().army"); f_closed = ev(P, "PE_OW.state().frames")
        P.wait_for_timeout(700)
        check(ev(P, "PE_OW.state().army") == a_closed and ev(P, "PE_OW.state().frames") == f_closed, "closed: the march is paused (no progress, no frames)")
        P.evaluate("PE_OW.open()")
        P.wait_for_timeout(900)
        a_open = ev(P, "PE_OW.state().army")
        check(abs(a_open["x"] - a_closed["x"]) + abs(a_open["y"] - a_closed["y"]) > 0.5, "reopened: the march resumes in real time")
        ev(P, "PE_OW.tune.walkSpeed = 3")
        # persistence across reload
        ev(P, "PE_OW.advance(120)")
        # A march still running when the page reloads would be saved a frame or two later by pagehide,
        # so the reload check below needs a settled army, not a snapshot of a moving one.
        settled = ev(P, """(() => { let n = 0; while (PE_OW.state().moving && n < 4000) { PE_OW.advance(0.5); n++; }
          return { n, moving: PE_OW.state().moving, army: PE_OW.state().army }; })()""")
        check(not settled["moving"], f"the march is settled before the reload check ({settled['n']} extra half-seconds)")
        pre = ev(P, "PE_OW.state()")
        raw = ev(P, "localStorage.getItem('pe_world_v1')")
        check(raw is not None and len(raw) < 20000, f"saved state is small JSON ({len(raw or '')} bytes)")
        P.reload()
        P.wait_for_timeout(1500)
        open_world(P)
        post = ev(P, "PE_OW.state()")
        same_army = abs(post["army"]["x"] - pre["army"]["x"]) < 0.01 and abs(post["army"]["y"] - pre["army"]["y"]) < 0.01
        same_disc = sorted(post["discovered"]) == sorted(pre["discovered"])
        check(same_army and same_disc and post["civ"] == pre["civ"],
              f"reload restores army, discovered places ({len(post['discovered'])}) and civ "
              f"(army {pre['army']} -> {post['army']}, disc {sorted(pre['discovered'])} -> {sorted(post['discovered'])}, civ {pre['civ']} -> {post['civ']})")
        check(not post["moving"], "after a reload the army stands still (app-closed progress is a later slice)")
        P.close()

        # layout: zoom buttons never overlap the card, readable hint strip, banner sprite present
        for vw_, vh_ in ((320, 568), (390, 844), (844, 390), (667, 375)):
            cx_ = br.new_context(viewport={"width": vw_, "height": vh_}, device_scale_factor=1, has_touch=True)
            P = page_of(cx_, "#world")
            open_world(P); ev(P, HELP)
            ev(P, "PE_OW.reveal(['en-london'])")
            tid = ev(P, "PE_OW.state().discovered.find(id => id === 'sc-perth') || PE_OW.state().discovered[0]")
            xy = ev(P, "(id) => PE_OW.screenOf(id)", tid)
            if 0 <= xy[0] <= vw_ and 0 <= xy[1] <= vh_:
                P.mouse.click(xy[0], xy[1])
            else:
                ev(P, "(id) => { const n = W_.nodes.find(n => n.id === id); PE_OW.setView(n.x + .5, n.y + .5, 4); }", tid)
                xy = ev(P, "(id) => PE_OW.screenOf(id)", tid); P.mouse.click(xy[0], xy[1])
            P.wait_for_timeout(200)
            rects = ev(P, """(() => { const r = id => { const b = document.getElementById(id).getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
              return { card: r('owCard'), zoom: r('owZoom'), hint: r('owHint'), bar: r('owFollow'), shown: PE_OW.state().cardShown, bg: getComputedStyle(document.getElementById('owHint')).backgroundColor, W: innerWidth, H: innerHeight }; })()""")
            ov = lambda A, B: A[0] < B[2] and A[2] > B[0] and A[1] < B[3] and A[3] > B[1]
            check(rects["shown"] and not ov(rects["card"], rects["zoom"]) and not ov(rects["card"], rects["hint"]) and not ov(rects["zoom"], rects["hint"]) and rects["card"][0] >= 0 and rects["card"][2] <= vw_,
                  f"{vw_}x{vh_}: the card overlaps neither the zoom buttons nor the hint strip")
            check(not ov(rects["zoom"], rects["bar"]), f"{vw_}x{vh_}: zoom buttons clear the top bar button")
            check("rgba" in rects["bg"] and float(rects["bg"].split(",")[3].strip(" )")) >= 0.8, f"{vw_}x{vh_}: the hint line has a backing strip {rects['bg']}")
            if vw_ == 390:
                P.screenshot(path=str(ShotDir / "ow2_card_portrait.png"))
            P.close(); cx_.close()
        check(not errors, "no page errors in the army world " + "; ".join(errors[:3]))

        # ---------------------------------------------------------------- h. bundled files
        for f in ("world_decode.js",):
            check(filecmp.cmp(ROOT / "art" / "pipeline" / f, WEB / f, shallow=False), f"{f} in the bundle equals the pipeline copy")
        check(filecmp.cmp(OUT / "world_inline.js", WEB / "world_inline.js", shallow=False), "world_inline.js in the bundle equals the bake output (rerun the bake, then copy it)")
        check((ROOT / "release" / "open-empire-mobile").resolve() == WEB.resolve(), "release/open-empire-mobile (the iOS resource folder) is ios/WebGame, so overworld.js and the world files ship")
        check(not errors, "no page errors " + "; ".join(errors[:3]))
        br.close()

    print(f"\n{'FAILED' if fails else 'OK'}: {len(fails)} failure(s)")
    for f in fails:
        print("  -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
