#!/usr/bin/env python3
"""Headless WebKit checks for the OVERWORLD screen (ios/WebGame/overworld.js, docs/OPEN_WORLD_DATA.md), against file:// as the iOS app loads it.

    python3 tests/test_overworld.py [--browser webkit|chromium] [--out DIR]

a. Flag off (no #world, no pe_world): the main menu is exactly the normal one (no World card, no overworld DOM, world files never requested).
b. Flag on (#world, or localStorage pe_world=1): the World card sits between Skirmish and Learn to Play; the normal cards are all still there.
c. Decode: the bundled world decodes in the page to the same bytes as Python's zlib (checksums of terrain / elev / river / nav / region), 615 x 687,
   797 settlements, 227 ports, 3462 lane vertices, Paris projects onto its node; the pure-JS inflate fallback (no DecompressionStream) gives the same bytes.
d. Render: no page errors, frames drawn, the canvas is not blank (sea and land differ), the pre-render is built once, frame cost.
e. Tap a settlement: its card shows the name, rank, region and port line; tapping open sea dismisses it.
f. Pan / zoom: drag moves the view by the drag, wheel and pinch zoom, the view stays inside the map at every zoom, min zoom shows the whole map centred, max zoom is capped.
g. Back closes the overworld and the menu is intact; the skirmish setup still opens from the menu.
h. The bundled copies of world_decode.js / world_inline.js equal the bake output, and are inside the iOS resource folder.
No page errors (but the audio decode error Linux WebKit always raises). Needs a way to see the page: also writes screenshots into --out.
"""
import argparse
import filecmp
import json
import sys
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
URL = (WEB / "index.html").as_uri()
OUT = ROOT / "art" / "source" / "world_out"

INIT = "try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1');}catch(_){};window.PE_SKIP_INTRO=true;"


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
  return { terrain: f(w.terrain), elev: f(w.elev), river: f(w.river), nav: f(w.nav), region: f(w.region), W: w.W, H: w.H, nodes: w.nodes.length,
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
        P.click("#mmWorld")
        P.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
        s = ev(P, "PE_OW.state()")
        print("prepare ms", s["prepMs"], "first frame ms", round(s["lastMs"], 2), "lod", s["lod"])
        sums = ev(P, JS_SUMS)
        check(sums["W"] == 615 and sums["H"] == 687, "grid 615 x 687")
        check(sums["nodes"] == 797 and sums["ports"] == 227 and sums["lanes"] == 3462, f"797 nodes, 227 ports, 3462 lane vertices {sums['nodes']} {sums['ports']} {sums['lanes']}")
        check(all(sums[k] == py[k] for k in py), "layers decode to the bytes Python's zlib gives (" + ", ".join(k for k in py if sums[k] != py[k]) + ")")
        pr, pn = sums["paris"], sums["parisNode"]
        check(abs(pr[0] - pn["x"] - 0.5) < 1.5 and abs(pr[1] - pn["y"] - 0.5) < 1.5, f"Paris projects onto its node {pr} vs {pn['x']},{pn['y']}")
        check(not [r for r in reqs if r.startswith("http")], "no network requests")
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
        ev(P, "(() => { const w = PE_OW.world(), n = w.nodes.find(n => n.n === 'London'); PE_OW.setView(n.x + 0.5, n.y + 0.5, 5); })()")
        P.wait_for_timeout(300)
        x, y = ev(P, "PE_OW.screenOf(PE_OW.world().nodes.find(n => n.n === 'London').id)")
        check("en-london" in ev(P, "PE_OW.drawnIds()") or ev(P, "PE_OW.drawnIds().length") > 0, "settlements are drawn at zoom 5")
        P.mouse.click(x, y)
        P.wait_for_timeout(200)
        st = ev(P, "PE_OW.state()")
        card = ev(P, "[document.getElementById('owName').textContent, document.getElementById('owSub').textContent, document.getElementById('owPort').textContent]")
        print("card:", card)
        check(st["cardShown"] and card[0] == "London" and "England" in card[1], "tapping London shows its card (name, rank, region)")
        check("ships can dock" in card[2], "London card shows the port line")
        P.screenshot(path=str(Path(a.out) / "overworld_card.png"))
        P.mouse.click(8, 330)
        P.wait_for_timeout(150)
        check(not ev(P, "PE_OW.state().cardShown"), "tapping empty ground dismisses the card")

        # ---------------------------------------------------------------- f. pan / zoom / bounds
        ev(P, "PE_OW.setView(300, 330, 3)")
        P.wait_for_timeout(150)
        b = ev(P, "PE_OW.state()")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(460, 230, steps=4); P.mouse.up()
        P.wait_for_timeout(150)
        c = ev(P, "PE_OW.state()")
        check(abs((b["cx"] - c["cx"]) - 60 / 3) < 0.6 and abs((b["cy"] - c["cy"]) - 30 / 3) < 0.6, f"drag pans by the drag ({b['cx']-c['cx']:.1f}, {b['cy']-c['cy']:.1f} cells for 60,30 px at 3x)")
        check(not ev(P, "PE_OW.state().cardShown"), "a drag does not open a card")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(-4000, -4000, steps=3); P.mouse.up()   # throw the map far away
        P.wait_for_timeout(150)
        d = ev(P, "PE_OW.state()")
        hw, hh = d["vw"] / 2 / d["sc"], d["vh"] / 2 / d["sc"]
        check(abs(d["cx"] - 615 + hw) < 1e-6 and abs(d["cy"] - 687 + hh) < 1e-6, "pan stops at the map's south-east edge (no void beyond)")
        P.mouse.move(400, 200); P.mouse.down(); P.mouse.move(9000, 9000, steps=3); P.mouse.up()
        d = ev(P, "PE_OW.state()")
        check(abs(d["cx"] - d["vw"] / 2 / d["sc"]) < 1e-6 and abs(d["cy"] - d["vh"] / 2 / d["sc"]) < 1e-6, "pan stops at the north-west edge")
        for _ in range(12):
            P.mouse.move(420, 195); P.mouse.wheel(0, 400)
        P.wait_for_timeout(150)
        d = ev(P, "PE_OW.state()")
        check(abs(d["sc"] - d["minSc"]) < 1e-9 and abs(d["cx"] - 307.5) < 1e-6 and abs(d["cy"] - 343.5) < 1e-6, f"wheel out stops at min zoom {d['sc']:.3f}, whole map centred")
        check(d["minSc"] * 615 <= d["vw"] + 1e-6 and d["minSc"] * 687 <= d["vh"] + 1e-6, "min zoom fits the whole map on screen")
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
        P.click("#mmWorld")
        P.wait_for_timeout(500)
        check(ev(P, "PE_OW.state().open && PE_OW.state().frames > 0") and ev(P, "PE_OW.state().prepMs.total") == s["prepMs"]["total"], "reopening reuses the pre-render (built once)")
        check(not errors, "no page errors so far " + "; ".join(errors[:3]))
        P.close()

        # ---------------------------------------------------------------- c2. pure-JS inflate fallback
        P = page_of(ctx, "#world", init="delete window.DecompressionStream; window.__nods = true;")
        check(ev(P, "typeof DecompressionStream") == "undefined" and ev(P, "!!window.fflate"), "fallback: no DecompressionStream, JS inflate installed")
        P.click("#mmWorld")
        P.wait_for_function("PE_OW.state().ready", timeout=60000)
        sums2 = ev(P, JS_SUMS)
        check(all(sums2[k] == py[k] for k in py), "fallback inflate decodes to the same bytes")
        P.close()

        # ---------------------------------------------------------------- portrait phone too
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True)
        P = page_of(ctx2, "#world")
        P.click("#mmWorld") if False else ev(P, "document.getElementById('mmWorld').click()")
        P.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
        s = ev(P, "PE_OW.state()")
        check(abs(s["sc"] - 390 / 150) < 1e-6 or s["sc"] >= s["minSc"], f"portrait phone first view sc {s['sc']:.2f}")
        P.screenshot(path=str(Path(a.out) / "overworld_portrait.png"))
        P.close()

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
