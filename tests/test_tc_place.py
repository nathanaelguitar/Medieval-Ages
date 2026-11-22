#!/usr/bin/env python3
"""TOWN CENTER PLACEMENT, THE REAL FLOW (owner bug 2026-11-21: 'I got to Castle Age and it's not letting me put down a Town Center: TC is in the options but it's not letting me
put it down. Also the hotkey should be Q -- Z.').  Headless WebKit against file://.   python3 tests/test_tc_place.py [--shots /tmp/ow_preview]

Root cause: the command bar's button handler said `if(DEFS[a.t]&&DEFS[a.t].size&&a.t!=='tc')startPlace(a.t)`, so the Town Center button fell through to the
train-a-unit branch and did nothing at all (no ghost, no toast). test_town_center called startPlace() directly and never touched the button.

Per mode (the open world #world and a skirmish): a villager is selected, then the keyboard path Q (Build economic) then Z arms the Town Center (badge Z, nothing else on
that page on Z); the ghost is drawn with the TRUE 3x3 footprint and green/red exactly as canPlace() says (read off the canvas fill calls, not recomputed); a click on bad
ground (on the first Town Center, on a tree, across a slope step) is refused with the toast and no cost, a click on good ground (near, 15+ tiles away, beside trees, next to
a slope) places the site, pays 275 wood + 100 stone, sends the selected villagers; the site is built (t:60), pop +5, drop-off picks the nearest Town Center, it trains villagers
and they appear. Touch: the flat bar's Town Center button then a tap places it."""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

HOOK = """() => { if (window.__fillLog) return; window.__fillLog = []; let pts = [];
  const P = CanvasRenderingContext2D.prototype, bp = P.beginPath, mt = P.moveTo, lt = P.lineTo, fl = P.fill;
  P.beginPath = function () { pts = []; return bp.apply(this, arguments) };
  P.moveTo = function (x, y) { pts.push([x, y]); return mt.apply(this, arguments) };
  P.lineTo = function (x, y) { pts.push([x, y]); return lt.apply(this, arguments) };
  P.fill = function () { const f = String(this.fillStyle); if (/^rgba\\((120, ?220, ?120|230, ?90, ?80)/.test(f)) window.__fillLog.push({ ok: /^rgba\\(120/.test(f), pts: pts.slice() }); return fl.apply(this, arguments) };
}"""

SPOTS = """() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), good = [], noTree = [], nearTree = [], slope = [], onTree = [];
  const why = (tx, ty) => { const e0 = elevAt(tx, ty); let r = null; for (let j = 0; j < 3 && !r; j++) for (let i = 0; i < 3 && !r; i++) { const x = tx + i, y = ty + j;
     if (x < 0 || y < 0 || x > MAP - 1 || y > MAP - 1) r = 'oob'; else { const k = y * MAP + x; if (tiles[k] === 2) r = 'water'; else if (grid[k] !== 1) r = 'grid'; else if (resMap.has(k)) r = 'res'; else if (elev[k] !== e0) r = 'elev' } } return r };
  for (let ty = 2; ty < MAP - 4; ty++) for (let tx = 2; tx < MAP - 4; tx++) { const d = Math.hypot(tx + 1.5 - tc.cx, ty + 1.5 - tc.cy), w = why(tx, ty);
    if (!w) { good.push([tx, ty, d]); let nt = false; for (let j = -1; j <= 3; j++) for (let i = -1; i <= 3; i++) if (resMap.has((ty + j) * MAP + tx + i)) nt = true; if (nt) nearTree.push([tx, ty, d]) }
    else if (w === 'elev' && d < 30) slope.push([tx, ty, d]); else if (w === 'res' && d < 30) onTree.push([tx, ty, d]) }
  const by = (l, lo, hi) => (l.filter(s => s[2] >= lo && s[2] <= hi).sort((a, b) => a[2] - b[2])[0] || null);
  const nearS = by(good, 6, 9), farS = by(good, 15, 60);   // the three sites are placed one after the other: a tree-side spot must not overlap the 3x3 of an earlier one
  const clear = s => [nearS, farS].every(o => !o || Math.max(Math.abs(s[0] - o[0]), Math.abs(s[1] - o[1])) >= 3);
  return { tc: [tc.tx, tc.ty, tc.size], near: nearS, far: farS, nearTree: by(nearTree.filter(clear), 5, 40), slope: slope.sort((a, b) => a[2] - b[2])[0] || null, onTree: onTree.sort((a, b) => a[2] - b[2])[0] || null, n: good.length } }"""

GO = """(([tx, ty]) => { const q = w2s(tx + 1.5, ty + 1.5); camX = q[0]; camY = q[1]; zoom = 2; if (typeof clampCam === 'function') clampCam(); render();
  const q2 = w2s(tx + 1.5, ty + 1.5); return [(q2[0] - camX) * zoom + cw / 2, (q2[1] - camY) * zoom + ch / 2] })"""

GHOST = """() => { if (!placing) return null; const d = DEFS[placing.type], tx = clamp(Math.round(placing.ghost[0] - d.size / 2), 0, MAP - d.size), ty = clamp(Math.round(placing.ghost[1] - d.size / 2), 0, MAP - d.size);
  window.__fillLog.length = 0; render(); const g = window.__fillLog[window.__fillLog.length - 1] || null;
  const want = [[tx, ty], [tx + d.size, ty], [tx + d.size, ty + d.size], [tx, ty + d.size]].map(p => w2s(p[0], p[1]));
  const foot = !!g && g.pts.length >= 4 && want.every((w, i) => Math.abs(w[0] - g.pts[i][0]) < 0.6 && Math.abs(w[1] - g.pts[i][1]) < 0.6);
  return { tx, ty, canPlace: canPlace(tx, ty, d.size), drawnOk: g && g.ok, drawn: !!g, foot, size: d.size } }"""

STATE = """() => ({ placing: !!placing, tcs: buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead).length, w: res[0].w, s: res[0].s,
  toast: [...document.querySelectorAll('#toasts .toast')].map(d => d.textContent).join('|'),
  builders: units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'build' && u.order.b && u.order.b.type === 'tc').length })"""

PREP = """() => { const vs = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead); selection = vs.slice(0, 3); sheepSel = []; placing = null; bPage = null; garrisonPick = false; groundPick = false; refreshPanel(true);
  return selection.length }"""

STEP = """((secs) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); } return time; })"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--shots", default="/tmp/ow_preview"); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    os.makedirs(a.shots, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for mode in ("roam", "skirmish"):
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
            ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
            if mode == "roam":
                p.goto(URL + "#world"); p.wait_for_timeout(1800); ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
            else:
                p.goto(URL); p.wait_for_timeout(2500); ev("document.getElementById('startBtn').click()"); p.wait_for_timeout(500)
                ev("applyLevel(1)")
            ev("advanceAge(0); advanceAge(1); res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; popCap[1] = 0; 0")
            ev(HOOK)
            sp = ev(SPOTS); print(mode, "spots", sp)
            check(sp["near"] and sp["far"], "%s: open ground exists near (6-9 tiles) and far (15+ tiles) from the Town Center" % mode)
            hk = ev("HK.tc"); check(hk == "Z", "%s: HK.tc is Z (was %s)" % (mode, hk))

            def arm_by_keys():
                n = ev(PREP); p.keyboard.press("q"); p.wait_for_timeout(80)
                page = ev("[bPage, [...document.querySelectorAll('.abtn')].map(b => [b.dataset.a, (b.querySelector('kbd') || {}).textContent])]")
                p.keyboard.press("z"); p.wait_for_timeout(80)
                return n, page, ev("placing && placing.type")

            n, page, plc = arm_by_keys()
            check(n >= 1, "%s: villagers selected (%d)" % (mode, n))
            check(page[0] == "eco", "%s: Q opens the Economic build page" % mode)
            tcb = [b for b in page[1] if b[0] == "tc"]
            check(len(tcb) == 1 and tcb[0][1] == "Z", "%s: the Town Center button is on the page and its badge shows Z %s" % (mode, tcb))
            check(len([b for b in page[1] if b[1] == "Z"]) == 1, "%s: nothing else on the Economic page uses Z" % mode)
            check(plc == "tc", "%s: Q then Z arms the Town Center (placing=%s)" % (mode, plc))
            st0 = ev(STATE)

            def aim(spot):
                sx, sy = ev(GO, spot[:2]); p.mouse.move(sx, sy, steps=3); p.wait_for_timeout(120)
                return sx, sy

            def shot(name):
                p.wait_for_timeout(150); ev("render()"); p.screenshot(path=os.path.join(a.shots, "tcplace_%s_%s.png" % (mode, name)))

            # ghost on valid ground: green, 3x3 true footprint, the same verdict as canPlace
            sx, sy = aim(sp["near"]); g = ev(GHOST)
            check(g and g["size"] == 3 and g["foot"], "%s: the ghost's drawn footprint is the true 3x3 diamond %s" % (mode, g))
            check(g and g["canPlace"] and g["drawnOk"], "%s: valid ground (near) -> canPlace true and the ghost is green %s" % (mode, g)); shot("ghost_valid")
            # invalid grounds: ghost red = canPlace false, click refused, no cost, still armed
            for key, label in (("onTree", "on a tree"), ("slope", "across a slope step")):
                if not sp[key]: print("SKIP %s: no %s spot" % (mode, label)); continue
                aim(sp[key]); g = ev(GHOST)
                check(g and (not g["canPlace"]) and g["drawnOk"] is False and g["foot"], "%s: %s -> canPlace false and the ghost is red %s" % (mode, label, g))
                shot("ghost_invalid_" + key)
                p.mouse.down(); p.mouse.up(); p.wait_for_timeout(150); s = ev(STATE)
                check(s["tcs"] == st0["tcs"] and s["w"] == st0["w"] and s["s"] == st0["s"] and s["placing"] and "build there" in s["toast"], "%s: a click %s is refused with the toast, no cost, still armed %s" % (mode, label, s))
            tx0, ty0, _ = sp["tc"]; aim([tx0, ty0]); g = ev(GHOST)
            check(g and not g["canPlace"] and g["drawnOk"] is False, "%s: on top of the first Town Center -> red" % mode)
            # the real placements
            placed = []
            for key in ("near", "far", "nearTree"):
                if not sp[key]: print("SKIP %s: no %s spot" % (mode, key)); continue
                if not ev("!!placing"): arm_by_keys()
                aim(sp[key]); g = ev(GHOST); before = ev(STATE)
                check(g and g["canPlace"] and g["drawnOk"], "%s: %s ground: green and canPlace %s" % (mode, key, g))
                p.mouse.down(); p.mouse.up(); p.wait_for_timeout(200); s = ev(STATE)
                check(s["tcs"] == before["tcs"] + 1, "%s: %s: the click places a Town Center site (%d -> %d)" % (mode, key, before["tcs"], s["tcs"]))
                check(s["w"] == before["w"] - 275 and s["s"] == before["s"] - 100, "%s: %s: 275 wood + 100 stone paid" % (mode, key))
                check(s["builders"] >= 1 and not s["placing"], "%s: %s: the selected villagers were sent to build (%d) and the placement ended" % (mode, key, s["builders"]))
                placed.append(key)
                if key == "near": shot("site"); ev("selection = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).slice(0, 3); 0")
            # finish the first new site: the villagers build it
            pop0 = ev("popCap[0]")
            for _ in range(8):
                ev(STEP, 40)
                if ev("buildings.filter(b => b.team === 0 && b.type === 'tc' && b.done && !b.dead && !b.scenery).length") >= 2: break
            ev("""(() => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead && !b.scenery); window.__done = tcs.filter(b => b.done).length; window.__all = tcs.length })()""")
            nd, na = ev("window.__done"), ev("window.__all")
            check(nd >= 2, "%s: villagers finished at least one new Town Center in ~320 s (%d of %d done)" % (mode, nd, na))
            ev("recalcPop(); 0"); pop1 = ev("popCap[0]")
            check(pop1 >= pop0 + 5 or pop1 == ev("POP_MAX()"), "%s: finished Town Centers add +5 population each (%s -> %s)" % (mode, pop0, pop1))
            # production + drop-off at the second Town Center
            r = ev("""(() => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc' && b.done && !b.dead && !b.scenery), nb = tcs[tcs.length - 1], v = units.find(u => u.team === 0 && u.type === 'vill' && !u.dead);
              v.x = nb.cx + 3; v.y = nb.cy; v.order = {type: 'idle', ctype: 'w'}; const drop = findDrop(v);
              const n0 = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).length; res[0].f = 5000; popCap[0] = 200; const q = tryQueue(nb, 'vill');
              selection = [nb]; refreshPanel(true); const btn = !!document.querySelector('.abtn[data-a=vill]'); return { dropIsNew: drop === nb, n0, q: !!nb.queue.length, btn, id: nb.id } })()""")
            check(r["dropIsNew"], "%s: a villager beside the new Town Center drops off there (nearest)" % mode)
            check(r["q"] and r["btn"], "%s: the new Town Center offers and queues a Villager %s" % (mode, r))
            ev(STEP, 25)
            n1 = ev("units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).length")
            check(n1 >= r["n0"] + 1, "%s: the second Town Center trains a villager (%d -> %d)" % (mode, r["n0"], n1))
            ev("(() => { const b = buildings.find(x => x.id === %d); selection = [b]; centreOn([b]); render(); })()" % r["id"]); shot("finished")
            ctx.close()

        # touch: the flat bar's Town Center button, then a tap
        ctx = br.new_context(viewport={"width": 900, "height": 420}, has_touch=True, is_mobile=True); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1800); ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
        ev("advanceAge(0); res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; 0"); ev(HOOK); sp = ev(SPOTS)
        ev(PREP); p.wait_for_timeout(100)
        check(ev("!DESK"), "touch: the touch bar is up (not the desktop card)")
        btn = p.locator(".abtn[data-a=tc]"); check(btn.count() == 1, "touch: the bar offers Town Center")
        before = ev(STATE)
        btn.first.dispatch_event("click"); p.wait_for_timeout(100)
        check(ev("placing && placing.type") == "tc", "touch: tapping the button arms the Town Center")
        sx, sy = ev(GO, sp["near"][:2]); p.touchscreen.tap(sx, sy); p.wait_for_timeout(250); s = ev(STATE)
        check(s["tcs"] == before["tcs"] + 1 and s["w"] == before["w"] - 275 and s["builders"] >= 1, "touch: tapping open ground places the site and sends the villagers %s" % s)
        ctx.close(); br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
