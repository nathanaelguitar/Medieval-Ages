#!/usr/bin/env python3
"""SLEEPING OWN BUILDINGS ARE SELECTABLE (owner bug 2026-11-21: 'I can't click my Town Center'; it was drawn by the read-only ghost renderer because the window
was around the far-away group). Headless against file://.   python3 tests/test_roam_ghost_select.py [--browser webkit|chromium]

Setup: a roam start, a House built beside the Town Center, then the group is sent 150 tiles away (the window follows it; the village sleeps in dormant chunks).
The camera then looks at the village. Asserted: the Town Center and the house are drawn as ghosts (dormant, not live); a TAP on each wakes its chunk with one window
shift and selects the live building, the command panel offers Villager and queueing one works; a click (mode 'sel') does the same; a rubber-band box around the Town
Center wakes and selects it; a mouse hover over it says 'pointer' (the cursor) and away from it does not; the group that was left behind is a marching party (Back
to group works); a LIVE unit standing on top of the ghost wins the tap; no page errors."""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SETUP = """() => {
    const R = PE_ROAM, S = PE_WINDOW.state(), tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery);
    res[0].w = 2000; res[0].f = 2000; res[0].g = 2000; res[0].s = 2000;
    let house = null;
    for (let rr = 5; rr < 14 && !house; rr++) for (let a = 0; a < 24 && !house; a++) { const x = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * rr), y = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * rr); if (canPlace(x, y, 2)) house = mkBuilding(0, 'house', x, y, true); }
    if (!house) return { ok: false };
    const h = R.info().home; selection = units.filter(u => u.team === 0 && !u.dead);
    R.teleport(h.x + 150, h.y);
    return { ok: true, tcId: tc.id, houseId: house.id, ox: S.ox, oy: S.oy };
}"""

LOOK = """(id) => {
    const S = PE_WINDOW.state(); let b = buildings.find(x => x.id === id), ghost = false;
    if (!b) { S.dormant.forEach(r => r.buildings.forEach(x => { if (x.id === id) b = x; })); ghost = true; }
    if (!b) return null;
    const gx = ghost ? b.tx + b.size / 2 : b.tx + b.size / 2 + S.ox, gy = ghost ? b.ty + b.size / 2 : b.ty + b.size / 2 + S.oy;
    PE_ENDLESS.lookAt(gx, gy); render(); render();
    const q = w2s(gx - PE_WINDOW.state().ox, gy - PE_WINDOW.state().oy);
    return { ghost, sx: (q[0] - camX) * zoom + cw / 2, sy: (q[1] - camY) * zoom + ch / 2 - 10 * zoom, ox: S.ox, shifts: S.shifts, zoom };
}"""

STATE = """(id) => ({ live: buildings.some(b => b.id === id), sel: selection.map(e => e.id), kind: selection[0] && selection[0].kind, shifts: PE_WINDOW.state().shifts, ox: PE_WINDOW.state().ox, oy: PE_WINDOW.state().oy,
    away: !!PE_HOME.position(), panelVill: !!document.querySelector('#panel') && /vill|Villager/i.test(document.querySelector('#panel').innerHTML) })"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1000, "height": 600}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
        for target in ("tc", "house", "box", "click", "live"):
            s = ev(SETUP) if target == "tc" else None
            if target == "tc":
                check(bool(s and s["ok"]), "setup: a house beside the Town Center, the group sent 150 tiles away %s" % s)
                ids = {"tc": s["tcId"], "house": s["houseId"]}; ev("window.__ids = %s; 0" % json.dumps(ids))
                p.wait_for_timeout(300)
            ids = ev("window.__ids")
            if target in ("tc", "house", "click", "box"):
                key = "house" if target == "house" else "tc"
                if target != "tc":  # back to the sleeping state: bring the group away again from wherever the last pull left the window
                    ev("PE_ROAM.backToGroup(); 0"); ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 150, PE_ROAM.info().home.y); 0"); p.wait_for_timeout(300)
                info = ev(LOOK, ids[key]); check(info is not None and info["ghost"], "%s: the %s is asleep (a ghost) before the tap %s" % (target, key, info))
                ev("selection = []; 0"); sh0 = ev("PE_WINDOW.state().shifts")
                if target == "box":
                    ev("({x: %f, y: %f}) && (box = { x0: %f, y0: %f, x1: %f, y1: %f, active: true, ms: true }, selAdd = false, doBox(), box = null, 0)" % (info["sx"], info["sy"], info["sx"] - 50, info["sy"] - 50, info["sx"] + 50, info["sy"] + 50))
                elif target == "click":
                    ev("tap(%f, %f, 'sel')" % (info["sx"], info["sy"]))
                else:
                    ev("tap(%f, %f)" % (info["sx"], info["sy"]))
                st = ev(STATE, ids[key])
                check(st["live"] and st["sel"] == [ids[key]], "%s: the %s woke and is the selection %s" % (target, key, json.dumps(st)))
                check(st["shifts"] - sh0 == 1, "%s: exactly one window shift (%d)" % (target, st["shifts"] - sh0))
                check(st["panelVill"] or key == "house", "%s: the command panel is up (%s)" % (target, "villager button" if st["panelVill"] else "no villager button"))
                if key == "tc":
                    q0 = ev("buildings.find(b => b.id === %d).queue.length" % ids["tc"]); ev("tryQueue(buildings.find(b => b.id === %d), 'vill'); refreshPanel(true); 0" % ids["tc"])
                    check(ev("buildings.find(b => b.id === %d).queue.length" % ids["tc"]) == q0 + 1, "%s: a villager can be queued at the woken Town Center" % target)
                check(st["away"], "%s: the group left behind is a marching party (Back to group)" % target)
            if target == "live":
                ev("PE_ROAM.backToGroup(); 0"); ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 150, PE_ROAM.info().home.y); 0"); p.wait_for_timeout(300)
                info = ev(LOOK, ids["tc"])
                # a live unit of the group is made to stand exactly on the ghost's screen spot: the tap must give the unit, not wake the Town Center
                r = ev("""([sx, sy]) => { const u = units.find(x => x.team === 0 && !x.dead); const w = scr2wS(sx, sy + 10 * zoom - 16 * zoom);
                    // iso pixels of the spot -> tile coordinates of the window
                    const tx = (w[0] / TW2 + w[1] / TH2) / 2, ty = (w[1] / TH2 - w[0] / TW2) / 2; u.x = tx; u.y = ty; u.lx = tx; u.ly = ty; render();
                    const sh = PE_WINDOW.state().shifts; selection = []; const q = w2s(u.x, u.y), px = (q[0] - camX) * zoom + cw / 2, py = (q[1] - camY) * zoom + ch / 2 - 10 * zoom; tap(px, py);
                    return { unitSel: selection[0] === u, shifts: PE_WINDOW.state().shifts - sh, kind: selection[0] && selection[0].kind } }""", [info["sx"], info["sy"]])
                check(r["unitSel"] and r["shifts"] == 0, "a live unit on top of the ghost Town Center wins the tap (no shift) %s" % json.dumps(r))
        # hover affordance
        ev("PE_ROAM.backToGroup(); 0"); ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 150, PE_ROAM.info().home.y); 0"); p.wait_for_timeout(300)
        info = ev(LOOK, ev("window.__ids")["tc"])
        p.mouse.move(info["sx"], info["sy"]); p.wait_for_timeout(100)
        check(ev("document.querySelector('canvas').style.cursor || document.getElementById('cv') && document.getElementById('cv').style.cursor") == "pointer" or ev("cv.style.cursor") == "pointer", "hover over the sleeping Town Center shows the pointer cursor")
        p.mouse.move(40, 300); p.wait_for_timeout(100)
        check(ev("cv.style.cursor") != "pointer", "and not over empty ground")
        ctx.close(); br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
