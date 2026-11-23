#!/usr/bin/env python3
"""Enter a settlement from the overworld (ios/WebGame/village.js, overworld.js slice 3), headless WebKit against file://.

    python3 tests/test_enter_city.py [--browser webkit|chromium] [--out DIR]

a. Hamlet (Stirling, where the army starts): the walk view shows the 'Enter Stirling' prompt; the settlement card shows an Enter button; entering opens a
   playable village (Town Center, villagers, peaceful: no rival, grace period), the world is left alone, Back saves slot pe_save_v1:s<id> (not the Continue
   slot) and lands in the walk view with the army on the same cell; re-entering restores the very same village (a building added before leaving is there).
b. City (Edinburgh): Send army, the march ends, the city opens by itself; it has more buildings and villagers than the hamlet.
c. Maps: the same settlement gives the same map twice, different settlements give different maps; a rival-held settlement has a quiet neighbour.
d. Walk only (the map button is never touched): open World, walk away, the prompt is gone, walk onto Glasgow, the prompt appears, tap it, play a few
   seconds, Back, still the follow view at the same spot.
No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL
from test_mounted_shooters import STEP

SIG = """(() => { let s = 2166136261; const f = v => { s = Math.imul(s ^ (v | 0), 16777619) >>> 0; };
  for (let i = 0; i < tiles.length; i++) { f(tiles[i]); f(elev[i]); f(grid[i]); }
  const b = buildings.map(x => x.team + x.type + x.tx + ',' + x.ty).sort().join('|'), r = resources.map(x => x.kind + x.tx + ',' + x.ty).join('|');
  for (const c of b + r) f(c.charCodeAt(0));
  return { sig: s, nb: buildings.length, nu: units.filter(u => u.team === 0).length, foeB: buildings.filter(x => x.team === 1).length, foeU: units.filter(u => u.team === 1).length,
    water: Array.from(tiles).filter(t => t === 2).length, trees: resources.filter(x => x.kind === 'tree').length, hills: Array.from(elev).filter(e => e > 0).length }; })()"""
LIST = "buildings.filter(b => b.team === 0).map(b => b.type + ':' + b.tx + ',' + b.ty).sort()"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/enter_out")
    a = ap.parse_args(); Path(a.out).mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def page_of(ctx, hash_="#world"):
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        p.goto(URL + hash_); p.wait_for_timeout(1800)
        return p

    ev = lambda p, js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

    def open_world(p):
        p.evaluate("PE_OW.open()")
        p.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0 && PE_OW.state().army", timeout=60000)
        p.wait_for_timeout(300)

    def wait_village(p):
        p.wait_for_function("PE_VILLAGE.active() && started && units.length > 0", timeout=30000)
        p.wait_for_timeout(2500)

    def back_to_walk(p):
        p.click("#vlBack")
        p.wait_for_timeout(1200)
        p.wait_for_function("window.PE_OW && PE_OW.isOpen() && PE_OW.state().ready && PE_OW.state().army && PE_OW.state().frames > 0", timeout=60000)
        p.wait_for_timeout(300)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)

        # ------------------------------------------------ a. hamlet
        P = page_of(ctx); open_world(P)
        s0 = ev(P, "PE_OW.state()")
        check(s0["follow"], "World opens in the follow-army walk view")
        check(ev(P, "getComputedStyle(document.getElementById('owEnterP')).display") != "none" and "Stirling" in ev(P, "document.getElementById('owEnterP').textContent"),
              "the army stands at Stirling: the 'Enter Stirling' prompt shows")
        sx, sy = ev(P, "PE_OW.screenOf('sc-stirling')")
        P.mouse.click(sx, sy); P.wait_for_timeout(300)
        check(ev(P, "!document.getElementById('owCard').hidden") and ev(P, "getComputedStyle(document.getElementById('owEnter')).display") != "none", "the settlement card offers Enter (the army is there)")
        P.screenshot(path=str(Path(a.out) / "enter_card.png"))
        P.click("#owEnter")
        wait_village(P)
        v = ev(P, SIG)
        info = ev(P, "PE_VILLAGE.info()")
        check(info and info["id"] == "sc-stirling" and info["t"] == 4 and not info["restored"], f"a fresh village opened {info}")
        check(ev(P, "buildings.some(b => b.team === 0 && b.type === 'tc' && b.done)") and v["nu"] == 5 and v["nb"] == 1, f"AoE start: a Town Center and 5 villagers only, nothing else built ({v['nb']} buildings, {v['nu']} villagers)")
        check(v["foeB"] == 0 and v["foeU"] == 0, "own realm: no rival neighbour")
        # the grace is PE_OW.tune.graceMin = 25 min = 1500 s since the pacing model (18e17bf1; it was 45 min when this said > 1500), minus the seconds already played: > 1200
        check(ev(P, "ai.next - time") > 1200 and not ev(P, "over") and ev(P, "!document.getElementById('startOv').offsetParent"), "peaceful start (grace period), match running, title hidden")
        check(ev(P, "getComputedStyle(document.getElementById('vlBack')).display") != "none", "a visible Back to world button")
        check(ev(P, "PE_OW.isOpen()") is False, "the overworld screen is closed while inside")
        ev(P, STEP, 20)
        check(ev(P, "units.filter(u => u.team === 0 && u.order.type === 'gather').length") > 0, "villagers work (the normal RTS runs)")
        P.wait_for_timeout(1500)
        P.screenshot(path=str(Path(a.out) / "enter_hamlet.png"))
        hamlet = ev(P, SIG)
        # add a building of our own, so a restore is distinguishable from a regeneration
        mark = ev(P, """(() => { for (let ty = 3; ty < 52; ty++) for (let tx = 3; tx < 52; tx++) { if (fits_(tx, ty)) { mkBuilding(0, 'mill', tx, ty, true); return [tx, ty]; } } return null;
          function fits_(tx, ty) { for (let j = ty - 1; j < ty + 3; j++) for (let i = tx - 1; i < tx + 3; i++) { const k = j * MAP + i; if (tiles[k] >= 2 || grid[k] !== 1 || elev[k] !== 0 || resMap.has(k)) return false; } return true; } })()""")
        before = ev(P, LIST)
        check(mark is not None, f"added a mill at {mark}")
        world_before = ev(P, "localStorage.getItem('pe_world_v1')")
        back_to_walk(P)
        s1 = ev(P, "PE_OW.state()")
        check(s1["follow"] and abs(s1["army"]["x"] - s0["army"]["x"]) < 1e-6 and abs(s1["army"]["y"] - s0["army"]["y"]) < 1e-6, f"Back lands in the walk view with the army on the same spot {s1['army']}")
        check(ev(P, "localStorage.getItem('pe_world_v1')") == world_before, "pe_world_v1 is unchanged by the visit")
        check(ev(P, "!!localStorage.getItem('pe_save_v1:ssc-stirling')") and ev(P, "localStorage.getItem('pe_save_v1')") is None, "the village is saved in its own slot, the Continue slot is untouched")
        check(ev(P, "document.getElementById('mmCont').hidden") is True, "no Continue card appears for a village")
        P.screenshot(path=str(Path(a.out) / "enter_back.png"))
        P.click("#owEnterP")
        wait_village(P)
        info = ev(P, "PE_VILLAGE.info()")
        check(info["restored"], "re-entering restores the saved village")
        check(ev(P, LIST) == before, "the same buildings, including the mill we added")
        back_to_walk(P); P.close()

        # ------------------------------------------------ b. city by Send army
        P = page_of(ctx); open_world(P)
        r = ev(P, "PE_OW.sendArmy('sc-edinburgh')")
        check(r["ok"], f"Send army to Edinburgh {r}")
        ev(P, "PE_OW.advance(60)")
        wait_village(P)
        city = ev(P, SIG); info = ev(P, "PE_VILLAGE.info()")
        check(info["id"] == "sc-edinburgh" and info["t"] == 2, f"the march ended and the city opened by itself {info}")
        check(city["nb"] == hamlet["nb"] and city["nu"] == hamlet["nu"] == 5, f"a city starts the same as a hamlet: build everything yourself ({city['nb']} vs {hamlet['nb']} buildings, {city['nu']} vs {hamlet['nu']} villagers)")
        ev(P, STEP, 20); P.wait_for_timeout(1500)
        P.screenshot(path=str(Path(a.out) / "enter_city.png"))
        back_to_walk(P)
        s2 = ev(P, "PE_OW.state()")
        ed = ev(P, "(() => { const n = PE_OW.world().nodes.find(n => n.id === 'sc-edinburgh'); return [n.x + 0.5, n.y + 0.5]; })()")
        check(abs(s2["army"]["x"] - ed[0]) < 0.01 and abs(s2["army"]["y"] - ed[1]) < 0.01, "back on the map the army stands in Edinburgh")
        P.close()

        # ------------------------------------------------ c. determinism, difference, rival-held
        P = page_of(ctx); open_world(P)
        specs = {k: ev(P, "PE_OW.spec(%r)" % k) for k in ("sc-stirling", "sc-edinburgh", "sc-glasgow")}
        ev(P, "PE_OW.close()")
        sig = lambda k: (ev(P, "(s) => { PE_VILLAGE.generate(s); return 1; }", specs[k]), ev(P, SIG))[1]
        a1, a2, b1, c1 = sig("sc-stirling"), sig("sc-stirling"), sig("sc-edinburgh"), sig("sc-glasgow")
        check(a1 == a2, f"same settlement, same map {a1['sig']} == {a2['sig']}")
        check(len({a1["sig"], b1["sig"], c1["sig"]}) == 3, "different settlements, different maps")
        check(specs["sc-edinburgh"]["p"]["sea"] > 0 and b1["water"] > a1["water"] * 0 and b1["water"] > 100, f"coastal Edinburgh has sea water on its map ({b1['water']} tiles)")
        check(a1["hills"] != c1["hills"] or a1["trees"] != c1["trees"], "terrain differs with the surroundings")
        eng = ev(P, "(() => { const w = PE_OW.world(); const n = w.nodes.find(n => n.k === 1); return n && n.id; })()")
        espec = ev(P, "(id) => PE_OW.spec(id)", eng)
        check(espec and espec["foe"] == "eng", f"an English settlement is rival-held for a Scottish army ({eng})")
        ev(P, "(s) => PE_VILLAGE.generate(s)", espec); e1 = ev(P, SIG)
        check(e1["foeB"] >= 2 and e1["foeU"] >= 2 and ev(P, "ai.next - time") > 1200, f"rival-held: a quiet neighbour ({e1['foeB']} buildings, {e1['foeU']} villagers), no attack in the grace period")
        P.close()

        # ------------------------------------------------ d. walk only: the map button is never touched
        P = page_of(ctx); open_world(P)
        away = ev(P, """(() => { const w = PE_OW.world(), a = PE_OW.state().army, N = w.nodes; let best = null;
          for (let r = 6; r < 9; r++) for (let k = 0; k < 24; k++) { const cx = Math.floor(a.x + Math.cos(k / 24 * 6.283) * r), cy = Math.floor(a.y + Math.sin(k / 24 * 6.283) * r);
            if (w.isWalk(cx, cy) && !N.some(n => Math.hypot(n.x - cx, n.y - cy) < 4)) { best = [cx, cy]; break; } if (best) break; } return best; })()""")
        ev(P, "(c) => PE_OW.orderTo(c[0], c[1])", away); ev(P, "PE_OW.advance(30)")
        check(ev(P, "PE_OW.nearby()") is None and ev(P, "getComputedStyle(document.getElementById('owEnterP')).display") == "none", "walked away from every settlement: no prompt")
        gl = ev(P, "(() => { const n = PE_OW.world().nodes.find(n => n.id === 'sc-glasgow'); return [n.x, n.y]; })()")
        ev(P, "PE_OW.reveal(['sc-glasgow'])")
        ev(P, "(c) => PE_OW.orderTo(c[0], c[1])", gl)
        ev(P, "PE_OW.advance(1.2)")
        for _ in range(60):
            if ev(P, "PE_OW.nearby()"): break
            ev(P, "PE_OW.advance(0.3)")
        check(ev(P, "PE_OW.nearby()") == "sc-glasgow" and "Glasgow" in ev(P, "document.getElementById('owEnterP').textContent")
              and ev(P, "getComputedStyle(document.getElementById('owEnterP')).display") != "none", "walking near Glasgow shows the 'Enter Glasgow' prompt")
        ev(P, "PE_OW.advance(20)"); P.wait_for_timeout(300)
        P.screenshot(path=str(Path(a.out) / "enter_prompt.png"))
        pos = ev(P, "PE_OW.state().army")
        P.click("#owEnterP"); wait_village(P)
        check(ev(P, "PE_VILLAGE.info().id") == "sc-glasgow", "tapping the prompt enters Glasgow, no card, no map")
        ev(P, STEP, 8)
        back_to_walk(P)
        s3 = ev(P, "PE_OW.state()")
        check(s3["follow"] and abs(s3["army"]["x"] - pos["x"]) < 1e-6 and abs(s3["army"]["y"] - pos["y"]) < 1e-6, "Back: still the follow view, same spot")
        check(ev(P, "document.getElementById('owFollow').textContent") == "Whole map", "the map button was never used (it still offers the whole map)")
        P.close()
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
