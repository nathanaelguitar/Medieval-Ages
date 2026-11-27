#!/usr/bin/env python3
"""YOUR SLEEPING PEOPLE SEE (owner report 2026-11-21: 'if I am far away mining with my villagers, when I come back to my home and see my army, it should not be foggy;
everything I have discovered should not be foggy ... if I have actual units there, it should not be foggy at all'). Headless against file://.
    python3 tests/test_roam_home_sight.py [--browser webkit|chromium] [--measure]

Setup: a roam start; swords and villagers (team 0) are spawned around the Town Center and one more at the rim of the discovered home region; only the scout stays
selected, so when the group is sent 120 tiles away the army and the villagers sleep in dormant chunks. Asserted (PE_ENDLESS.fogAt = the overlay alpha the renderer uses):
  - each sleeping unit clears the fog in a disc of its sight (alpha ~0, in sight) and the ground between them; discovered ground far from any unit stays dimmed;
  - the unit at the rim of the home region discovers the ground it sees (undiscovered beyond its disc stays misted);
  - only buildings asleep (no units): unchanged (dimmed, not clear);
  - Home view: correct on the FIRST frame (no update, no ease) and Back to group too (no frame of mist over either group);
  - a sleeping unit that dies stops giving sight; a unit that wakes (tapped) keeps the ground clear; the minimap shows the discs as in sight;
  - AN ARMY of 12 knights ~40 km out as the marching party (standing and walking): fog alpha 0 at and around them, drawn as ghosts at FULL opacity (the ghost units used to be drawn at 0.7), the ghost ground next to them painted sharp (8 texels per tile, tile colour) when zoomed in and not costlier per frame;
  - no page errors; render cost with 100 sleeping units not more than 10 percent above 0 sleeping units (plus a small floor)."""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SETUP = """() => {
    const R = PE_ROAM, S = PE_WINDOW.state(), tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), h = R.info().home;
    const walk = (lx, ly) => { const gx = Math.floor(lx + S.ox), gy = Math.floor(ly + S.oy), gi = gy * S.G + gx; return S.T[gi] < 2 && !(S.FL[gi] & 4) && canPlace(Math.floor(lx), Math.floor(ly), 1); };
    const made = [], put = (type, lx, ly) => { const u = mkUnit(0, type, lx, ly); made.push({ id: u.id, type, gx: u.x + S.ox, gy: u.y + S.oy, sight: sightOf(u) * PE_ENDLESS.K.sightMul }); return u; };
    // the army and the villagers near the Town Center (spread so their discs overlap a little)
    const spots = []; for (let rr = 6; rr < 22 && spots.length < 9; rr += 4) for (let a = 0; a < 12 && spots.length < 9; a += 1) { const x = tc.cx + Math.cos(a / 12 * 6.283) * rr, y = tc.cy + Math.sin(a / 12 * 6.283) * rr; if (walk(x, y) && spots.every(q => Math.hypot(q[0] - x, q[1] - y) > 6)) spots.push([x, y]); }
    spots.slice(0, 6).forEach((q, i) => put('swords', q[0], q[1])); spots.slice(6).forEach(q => put('vill', q[0], q[1]));
    // a spot at the rim of the discovered home region (homeR = 36 tiles around the home): a sleeper is placed there after the group has left
    let rim = null; for (let r = 33; r >= 22 && !rim; r--) for (let a = 0; a < 48 && !rim; a++) { const gx = h.x + Math.cos(a / 48 * 6.283) * r, gy = h.y + Math.sin(a / 48 * 6.283) * r, lx = gx - S.ox, ly = gy - S.oy; if (lx > 3 && ly > 3 && lx < 52 && ly < 52 && walk(lx, ly)) rim = [gx, gy]; }
    const scout = units.find(u => u.team === 0 && u.type === 'hob'), grp = units.find(u => u.team === 0 && (u.type === 'hob' || u.sc)) || units.find(u => u.team === 0 && u.type === 'vill' && !made.some(m => m.id === u.id));
    return { ok: !!(grp && rim && made.length >= 7), made, rim, grpId: grp && grp.id, hx: h.x, hy: h.y, tcx: tc.cx + S.ox, tcy: tc.cy + S.oy, nU: made.length };
}"""

SPAWN = """(g) => {   // a sleeper placed straight into its dormant chunk record (global coordinates), as the marching party or a parked unit is
    const S = PE_WINDOW.state(), u = mkUnit(0, 'swords', 0, 0); units.splice(units.indexOf(u), 1); u.x = g[0]; u.y = g[1]; u.lx = u.x; u.ly = u.y; u.dx = u.x; u.dy = u.y;
    PE_WINDOW.recOf(Math.floor(u.x / S.CH) + ',' + Math.floor(u.y / S.CH)).units.push(u); S.dp = null;
    return { id: u.id, type: 'swords', gx: u.x, gy: u.y, sight: sightOf(u) * PE_ENDLESS.K.sightMul };
}"""

LEAVE = """(grpId) => {
    const R = PE_ROAM, h = R.info().home; selection = units.filter(u => u.id === grpId);
    R.teleport(h.x + 120, h.y); R.ff(8); return { dorm: PE_WINDOW.dormantCounts(), live: units.filter(u => u.team === 0).length };
}"""

# fog sampling: for each made unit, the fog at its tile, at 60 percent of its sight radius (several directions) and at 1.2 x sight + 2 (outside)
PROBE = """(made) => {
    const F = PE_ENDLESS.fogAt, out = [];
    made.forEach(m => {
        const rings = [0, 0.5, 0.8].map(k => { let mx = 0, mn = 1; for (let a = 0; a < 8; a++) { const q = F(m.gx + Math.cos(a * 0.785) * m.sight * k, m.gy + Math.sin(a * 0.785) * m.sight * k); if (q.a > mx) mx = q.a; if (q.vs < mn) mn = q.vs; } return { maxA: mx, minVs: mn }; });
        out.push({ id: m.id, type: m.type, rings });
    });
    return out;
}"""

FOGPT = """(p) => PE_ENDLESS.fogAt(p[0], p[1])"""
FRAME = """() => { render(); render(); return 0; }"""
PERF = """() => { const N = 20, t0 = performance.now(); for (let i = 0; i < N; i++) { PE_ENDLESS.update(); render(); } return (performance.now() - t0) / N; }"""


PE_TC_SIGHT = 8   # K.bldSight.tc


def main():
    import math
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--before", action="store_true", help="measure the old behaviour (K.sleepSight off): the checks are expected to fail"); ap.add_argument("--shots", default="", help="path prefix for screenshots (home view with the army)"); a = ap.parse_args()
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
        if a.before: ev("PE_ENDLESS.K.sleepSight = false; 0")
        s = ev(SETUP); check(bool(s and s["ok"]), "setup: %d own units around the Town Center (the scout is the group that leaves)" % (s or {}).get("nU", 0))
        made = s["made"]; hx, hy = s["hx"], s["hy"]; rimG = s["rim"]
        dist = lambda x, y, m: math.hypot(x - m["gx"], y - m["gy"])
        away = lambda x, y, k=4: all(dist(x, y, m) > m["sight"] + k for m in made) and math.hypot(x - rimG[0], y - rimG[1]) > 12.5 * 2.5 + k   # not near any unit nor the rim sleeper
        far = None
        for r in range(34, 6, -1):
            for ang in range(0, 360, 10):
                gx, gy = hx + math.cos(math.radians(ang)) * r, hy + math.sin(math.radians(ang)) * r
                if away(gx, gy) and ev(FOGPT, [gx, gy])["disc"] == 1: far = [gx, gy]; break
            if far: break
        und = next(([hx + math.cos(math.radians(g)) * 80, hy + math.sin(math.radians(g)) * 80] for g in range(0, 360, 10) if away(hx + math.cos(math.radians(g)) * 80, hy + math.sin(math.radians(g)) * 80) and ev(FOGPT, [hx + math.cos(math.radians(g)) * 80, hy + math.sin(math.radians(g)) * 80])["disc"] == 0), None)
        check(far is not None and und is not None, "a far remembered point %s and an undiscovered point %s exist" % (far, und))
        ev("PE_ROAM.ff(8)")
        lv = ev(LEAVE, s["grpId"])
        check(lv["dorm"]["units"] >= len(made), "the group is 120 tiles away; the army and the villagers sleep in dormant chunks (%s)" % json.dumps(lv))
        # the rim sleeper: placed in its dormant record; the ground it will see beyond the discovered home region is undiscovered until it exists
        rd = math.hypot(rimG[0] - hx, rimG[1] - hy); ux, uy = (rimG[0] - hx) / rd, (rimG[1] - hy) / rd
        beyond = [rimG[0] + ux * 10, rimG[1] + uy * 10]; outside = [rimG[0] + ux * 40, rimG[1] + uy * 40]
        b0 = ev(FOGPT, beyond); check(b0["disc"] == 0, "before the rim sleeper exists the ground 10 tiles beyond the rim point is undiscovered (disc %d)" % b0["disc"])
        rimU = ev(SPAWN, rimG); made.append(rimU)
        ev("PE_ROAM.ff(20)")
        ev("PE_ENDLESS.lookAt(%f, %f); 0" % (hx, hy)); ev(FRAME)
        probe = ev(PROBE, made)
        for q in probe: print("INFO  %-6s %d  fog alpha at unit / 0.5 sight / 0.8 sight = %s" % (q["type"], q["id"], ["%.2f (vs %.2f)" % (r["maxA"], r["minVs"]) for r in q["rings"]]))
        bad = [q for q in probe if any(r["maxA"] > 0.05 or r["minVs"] < 0.9 for r in q["rings"][:2])]
        check(not bad, "every sleeping unit: the ground at its tile and out to half its sight is fully clear (%d of %d misted or dimmed)" % (len(bad), len(probe)))
        bad8 = [q for q in probe if q["rings"][2]["maxA"] > 0.12 and q["id"] != rimU["id"]]
        check(not bad8, "...and out to 0.8 of its sight radius (alpha <= 0.12; %d of %d dimmed)" % (len(bad8), len(probe)))
        mids = []
        for i in range(len(made)):
            for j in range(i + 1, len(made)):
                A, B = made[i], made[j]
                if dist(A["gx"], A["gy"], B) < min(A["sight"], B["sight"]): mids.append([(A["gx"] + B["gx"]) / 2, (A["gy"] + B["gy"]) / 2])
        worst = max([ev(FOGPT, m)["a"] for m in mids] or [1])
        check(len(mids) >= 5 and worst < 0.05, "the ground between the units is clear (%d midpoints, worst alpha %.2f)" % (len(mids), worst))
        fp = ev(FOGPT, far); check(fp["disc"] == 1 and fp["a"] > 0.2, "remembered ground far from any unit stays dimmed (alpha %.2f)" % fp["a"])
        up = ev(FOGPT, und); check(up["disc"] == 0 and up["a"] > 0.8, "undiscovered ground stays misted (alpha %.2f)" % up["a"])
        rb = ev(FOGPT, beyond); check(rb["disc"] == 1 and rb["a"] < 0.1, "the rim sleeper discovered what it sees: ground 10 tiles beyond the rim is discovered and clear (alpha %.2f)" % rb["a"])
        fo = ev(FOGPT, outside); check(fo["disc"] == 0 and fo["a"] > 0.8, "beyond the rim sleeper's disc the ground stays undiscovered and misted (alpha %.2f)" % fo["a"])
        mmv = ev("""() => { PE_ENDLESS.drawMM(document.getElementById('mm').getContext('2d'), document.getElementById('mm')); return 1; }""")
        check(ev(FOGPT, [made[0]["gx"], made[0]["gy"]])["vs"] > 0.9, "the sight field the minimap paints (vs) is in sight at a sleeping unit")
        if a.shots:
            ev("PE_ENDLESS.lookAt(%f, %f); 0" % (hx, hy)); ev(FRAME); p.screenshot(path=a.shots + "_home_desktop.png")
            p.set_viewport_size({"width": 844, "height": 390}); p.wait_for_timeout(400); ev("PE_ENDLESS.lookAt(%f, %f); 0" % (hx, hy)); ev(FRAME); p.screenshot(path=a.shots + "_home_phone.png")
            p.set_viewport_size({"width": 1000, "height": 600}); p.wait_for_timeout(300)

        # HOME VIEW (the button): the window shifts to the village; the sleeping army wakes. The very first frame (no update, no ease) is already clear, around the army and around the scout
        ev("PE_ROAM.ff(3)")
        ev("PE_ROAM.homeView(); 0")
        probe1 = ev(PROBE, made)
        bad1 = [q for q in probe1 if any(r["maxA"] > 0.05 or r["minVs"] < 0.9 for r in q["rings"][:2])]
        check(not bad1, "Home view, first frame (no update ran): the units' ground is clear (%d of %d misted or dimmed)" % (len(bad1), len(probe1)))
        woke = ev("units.filter(u => u.team === 0 && !u.dead).length")
        ev(FRAME); probe2 = ev(PROBE, made); bad2 = [q for q in probe2 if any(r["maxA"] > 0.05 for r in q["rings"][:2])]
        check(woke >= 8 and not bad2, "...and after the first rendered frame (%d own units are live now, %d of %d dimmed)" % (woke, len(bad2), len(probe2)))
        sc = ev("""() => { const g = PE_HOME.position(); return g ? { gx: g.x, gy: g.y } : null; }""")
        if sc is None: print("INFO  no marching party after Home view (the scout rides on his own): the party checks below use the scout's own sight"); sc = ev("""() => { let r = null; PE_WINDOW.state().dormant.forEach(rec => rec.units.forEach(u => { if (u.team === 0 && u.type === 'hob') r = { gx: u.x, gy: u.y }; })); return r || { gx: PE_ROAM.info().home.x, gy: PE_ROAM.info().home.y }; }""")
        sa = ev(FOGPT, [sc["gx"], sc["gy"]]) if sc else None
        check(sa is not None and sa["a"] < 0.05 and sa["vs"] > 0.9, "the group that left (the marching party, asleep) still sees where it stands (alpha %.2f)" % (sa["a"] if sa else -1))
        # Back to group: the window goes back, the army sleeps again; first frame again
        ev("PE_ROAM.backToGroup(); 0")
        probe3 = ev(PROBE, made); bad3 = [q for q in probe3 if any(r["maxA"] > 0.05 or r["minVs"] < 0.9 for r in q["rings"][:2])]
        sa2 = ev(FOGPT, [sc["gx"], sc["gy"]])
        check(not bad3 and sa2["a"] < 0.05, "Back to group, first frame: the sleepers stay clear and so does the group's ground (%d bad, group alpha %.2f)" % (len(bad3), sa2["a"]))
        # a sleeper woken by hand keeps its ground clear
        ev("(id) => { const S = PE_WINDOW.state(); let u = null; S.dormant.forEach(r => r.units.forEach(x => { if (x.id === id) u = x; })); if (u) PE_WINDOW.wakeUnits([u]); return !!u; }", made[1]["id"])
        ev("PE_ROAM.ff(4)")
        w1 = ev(FOGPT, [made[1]["gx"], made[1]["gy"]]); check(w1["a"] < 0.05, "a sleeper woken by hand keeps the ground around it clear (alpha %.2f)" % w1["a"])

        # a sleeping unit that dies stops giving sight; the others keep theirs
        solo = ev(SPAWN, [hx - 24, hy + 26]); made.append(solo)
        ev("PE_ROAM.ff(10)")
        sp = ev(FOGPT, [solo["gx"], solo["gy"]]); check(sp["a"] < 0.05, "a lone sleeper sees (alpha %.2f)" % sp["a"])
        ev("(id) => { PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.id === id) u.dead = true; })); return 0; }", solo["id"])
        ev("PE_ROAM.ff(30)")
        alone = ev("""(m) => { let mx = 0; for (let a = 0; a < 8; a++) mx = Math.max(mx, PE_ENDLESS.fogAt(m.gx + Math.cos(a) * 2, m.gy + Math.sin(a) * 2).a); return mx; }""", solo)
        near = [m["id"] for m in made if m["id"] not in (solo["id"], made[1]["id"]) and dist(solo["gx"], solo["gy"], m) < m["sight"] * 0.8]
        check(alone > 0.2 or near, "the dead sleeper no longer lights its ground (alpha %.2f; units whose sight still covers the spot: %s)" % (alone, near))
        iso = [m for m in made[3:] if all(dist(m["gx"], m["gy"], o) > 0 for o in [solo])]
        check(ev(FOGPT, [iso[0]["gx"], iso[0]["gy"]])["a"] < 0.05, "the other sleepers still see (alpha %.2f)" % ev(FOGPT, [iso[0]["gx"], iso[0]["gy"]])["a"])
        # buildings only (no unit asleep near the Town Center): the village still SEES (owner 2026-11-21: anywhere I have buildings I have line of sight): a clear disc around the Town Center,
        # the ground beyond the disc stays remembered and dimmed
        ev("() => { const S = PE_WINDOW.state(); S.dormant.forEach(r => { r.units = r.units.filter(u => u.team !== 0); }); S.dp = null; units.forEach(u => { if (u.team === 0 && u.type !== 'hob') u.dead = true; }); return 0; }")
        ev("PE_ROAM.ff(40)")
        tcp = ev(FOGPT, [s["tcx"], s["tcy"]]); check(tcp["disc"] == 1 and tcp["a"] < 0.05 and tcp["vs"] > 0.9, "buildings only (no unit near): the Town Center sees, its ground is clear (alpha %.2f)" % tcp["a"])
        rTC = (PE_TC_SIGHT + 1.5) * 2.5
        edge = ev(FOGPT, [s["tcx"] + rTC * 0.8, s["tcy"]]); check(edge["a"] < 0.12, "...out to 0.8 of its sight radius (alpha %.2f)" % edge["a"])
        beyond_tc = ev(FOGPT, [s["tcx"] + rTC + 9, s["tcy"]]); check(beyond_tc["disc"] == 1 and beyond_tc["a"] > 0.2, "...and beyond its disc the remembered ground is dimmed as before (alpha %.2f)" % beyond_tc["a"])

        # performance: 100 sleeping units (the ghost renderer already draws them; that cost is not ours): sight on vs off (K.sleepSight), min of 5 runs, 0.4 ms floor for timer noise
        ev("PE_ENDLESS.lookAt(%f, %f); 0" % (hx, hy))
        ev("""(c) => { const S = PE_WINDOW.state(); for (let i = 0; i < 100; i++) { const u = mkUnit(0, i % 3 ? 'swords' : 'vill', 0, 0); units.splice(units.indexOf(u), 1); const gx = c[0] - 40 + (i % 10) * 8, gy = c[1] - 40 + Math.floor(i / 10) * 8; u.x = gx; u.y = gy; u.lx = gx; u.ly = gy; u.dx = gx; u.dy = gy; PE_WINDOW.recOf(Math.floor(gx / S.CH) + ',' + Math.floor(gy / S.CH)).units.push(u); } S.dp = null; return 0; }""", [hx, hy])
        ev("PE_ENDLESS.K.sleepSight = false; PE_ROAM.ff(10); 0"); base = min(ev(PERF) for _ in range(3))
        ev("PE_ENDLESS.K.sleepSight = true; PE_ROAM.ff(10); 0"); heavy = min(ev(PERF) for _ in range(3))
        print("INFO  sleepers lit: %s" % ev("PE_ENDLESS.stats.sleepers"))
        check(heavy <= base * 1.10 + 0.4, "100 sleeping units: frame cost %.2f ms with their sight vs %.2f ms without (limit +10%% +0.4 ms)" % (heavy, base))
        walk = min(ev("""() => { const N = 12, t0 = performance.now(); for (let i = 0; i < N; i++) { PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.team === 0 && !u.dead) PE_WINDOW.moveUnit(u, u.x + 0.05, u.y); })); PE_ENDLESS.update(); render(); } return (performance.now() - t0) / N; }""") for _ in range(2))
        ev("PE_ENDLESS.K.sleepSight = false; 0"); walk0 = min(ev("""() => { const N = 12, t0 = performance.now(); for (let i = 0; i < N; i++) { PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.team === 0 && !u.dead) PE_WINDOW.moveUnit(u, u.x + 0.05, u.y); })); PE_ENDLESS.update(); render(); } return (performance.now() - t0) / N; }""") for _ in range(2))
        check(walk <= walk0 * 1.10 + 1.5, "100 sleepers all walking every frame (worse than any real party): %.2f ms per frame with sight vs %.2f without" % (walk, walk0))

        # ---- an ARMY of 12 knights, ~24 km (tiles) from home, drawn as the marching party / ghosts (owner 2026-11-21: 'I still see fog of war over my knights'): a fresh world ----
        ctx2 = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); q = ctx2.new_page(); q.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        q.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;window.__PE_TEST__=1;")   # __PE_TEST__ exposes PE_ENDLESS._test, the read-only handle tests/unit/harness.cjs also uses, so the ground LOD can be asked for directly
        qe = lambda js, arg=None: q.evaluate(js, arg) if arg is not None else q.evaluate(js)
        q.goto(URL + "#world"); q.wait_for_timeout(1800); qe("PE_ROAM.begin()"); q.wait_for_function("PE_ROAM.ready", timeout=60000); q.wait_for_timeout(1500)
        home = qe("() => { const h = PE_ROAM.info().home; const c = PE_WINDOW.group()[0]; for (let i = 0; i < 12; i++) mkUnit(0, 'knight', c.x + (i % 4) * 0.8, c.y + Math.floor(i / 4) * 0.8); selection = units.filter(u => u.team === 0 && u.type === 'knight'); return { x: h.x, y: h.y }; }")
        for dd in (30, 36, 42):      # the party must end up outside the live window (it follows the village): 30 tiles NW of home, farther when the chunk-aligned window happens to hold it
            qe("PE_ROAM.backToGroup(); 0"); qe("(g) => { PE_ROAM.teleport(g[0], g[1]); 0 }", [home["x"] - dd, home["y"] - dd]); qe("PE_ROAM.ff(20)"); qe("PE_ROAM.homeView(); 0"); qe("PE_ROAM.ff(20)")
            if qe("units.filter(u => u.type === 'knight' && !u.dead).length") == 0: break
        KN = """() => { const o = [], F = PE_ENDLESS.fogAt; PE_HOME.eachSleeper(u => { if (u.type !== 'knight') return; let m = 0, v = 1; [0, 1.5, 3, 5].forEach(r => { for (let a = 0; a < 8; a++) { const t = F(u.x + Math.cos(a) * r, u.y + Math.sin(a) * r); if (t.a > m) m = t.a; if (t.vs < v) v = t.vs; } }); o.push([m, v]); });
            const S = PE_WINDOW.state(), a = PE_HOME.away, pos = a ? [a.x, a.y] : null; return { n: o.length, maxA: Math.max(0, ...o.map(x => x[0])), minVs: Math.min(1, ...o.map(x => x[1])), pos, win: [S.ox, S.oy, S.WIN], live: units.filter(u => u.type === 'knight' && !u.dead).length }; }"""
        k0 = qe(KN)
        inwin = bool(k0["pos"]) and k0["win"][0] <= k0["pos"][0] < k0["win"][0] + k0["win"][2] and k0["win"][1] <= k0["pos"][1] < k0["win"][1] + k0["win"][2]
        check(k0["n"] == 12 and k0["live"] == 0 and k0["pos"] and not inwin and math.hypot(k0["pos"][0] - home["x"], k0["pos"][1] - home["y"]) > 30, "12 knights stand as a sleeping party outside the live window (%s)" % json.dumps({k: k0[k] for k in ("n", "live", "pos", "win")}))
        check(k0["maxA"] < 0.05 and k0["minVs"] > 0.9, "standing party: fog alpha at and around the knights is 0 (max %.3f, min sight %.2f)" % (k0["maxA"], k0["minVs"]))
        qe("(g) => { PE_ENDLESS.lookAt(g[0], g[1]); zoom = 1; 0 }", k0["pos"])
        SPY = """() => { window._ga = []; if (!window._du) { window._du = drawUnit; } drawUnit = function (u) { if (u.ghostHome && u.type === 'knight') window._ga.push([ctx.globalAlpha, u.ghostHome]); return window._du.apply(this, arguments); }; render(); render(); drawUnit = window._du; return window._ga; }"""
        qe("() => { PE_ENDLESS.K.sharpZoom = 0.7; window._b0 = { ms: PE_ENDLESS.stats.buildMs, n: PE_ENDLESS.stats.built }; return 0; }")
        ga = qe(SPY)
        check(len(ga) >= 12 and all(x[0] == 1 for x in ga), "the knights are drawn as ghosts at full opacity, no translucent tint (%d draws, alphas %s)" % (len(ga), sorted(set(x[0] for x in ga))))
        # the ground around the party: sharp texels (pxHi) when zoomed in, soft ones when far out; and sharper on screen
        lst = qe("() => PE_ENDLESS._list.filter(e => e.tex).map(e => e.tex.px)")
        check(len(lst) > 0 and all(x == 8 for x in lst), "zoom 1: the ghost ground around the party is painted at 8 texels per tile (%s)" % sorted(set(lst)))
        import io
        from PIL import Image
        import numpy as np
        # Two things changed since this was written. A chunk that holds one of your own sleeping units or buildings is
        # painted sharp at any zoom (owner report 2026-11-23: your own people stood on blurry ground until they were
        # tapped), so the old crop over the party reads the same at both zooms and could never show a difference. And
        # the texture canvases cannot be read back here: the ground patterns come from images loaded over file://,
        # which taints a canvas in WebKit, so getImageData throws. The checks below therefore ask the renderer which
        # chunks are sharp and why, and compare two screenshots of the SAME ground that holds none of your own.
        CHUNKS = r"""() => { const st = PE_WINDOW.state(), CH = st.CH, g = document.getElementById('game'), W = g.clientWidth, H = g.clientHeight;
            return PE_ENDLESS._list.filter(e => e.tex).map(e => { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
              [[0,0],[CH,0],[0,CH],[CH,CH]].forEach(pt => { const sp = w2s(e.cx * CH + pt[0], e.cy * CH + pt[1]);
                const px = (sp[0] - camX) * zoom + W / 2, py = (sp[1] - camY) * zoom + H / 2;
                x0 = Math.min(x0, px); x1 = Math.max(x1, px); y0 = Math.min(y0, py); y1 = Math.max(y1, py); });
              return { cx: e.cx, cy: e.cy, px: e.tex.px, box: [Math.max(0, x0 / W), Math.max(0, y0 / H), Math.min(1, x1 / W), Math.min(1, y1 / H)] }; }); }"""
        OWN = r"""() => { const st = PE_WINDOW.state(), CH = st.CH, own = {};
            st.dormant.forEach(rec => { rec.units.forEach(u => { if (u.team === 0 && !u.dead) own[Math.floor(u.x / CH) + ',' + Math.floor(u.y / CH)] = 1; });
              rec.buildings.forEach(b => { if (b.team === 0 && !b.dead && !b.scenery) own[Math.floor((b.tx + b.size / 2) / CH) + ',' + Math.floor((b.ty + b.size / 2) / CH)] = 1; }); });
            return Object.keys(own); }"""
        own = set(tuple(int(v) for v in k.split(",")) for k in qe(OWN))
        qe("() => { PE_ENDLESS.K.sharpZoom = 9; render(); render(); render(); return 0; }")
        far = qe(CHUNKS)
        sharp = [(c["cx"], c["cy"]) for c in far if c["px"] == 8]
        soft = [(c["cx"], c["cy"]) for c in far if c["px"] == 4]
        check(len(sharp) > 0 and len(soft) > 0, "zoomed out, only the chunks with your own sleepers are sharp (%d sharp, %d soft)" % (len(sharp), len(soft)))
        check(set(sharp) <= own, "every chunk painted sharp at zoom 1 with sharpZoom at 9 holds one of your own sleepers (%s of %s)" % (sharp, sorted(own)))
        check(len(own) > 0 and any(k in own for k in sharp), "the party's own chunk is the one that stays sharp (%d own chunks)" % len(own))
        qe("() => { PE_ENDLESS.K.sharpZoom = 0.7; render(); render(); render(); return 0; }")
        near = qe(CHUNKS)
        check(len(near) > 0 and all(c["px"] == 8 for c in near), "zoomed in, the whole ghost ground is painted at 8 texels per tile (%s)" % sorted(set(c["px"] for c in near)))
        qe("() => { zoom = 0.5; render(); render(); return 0; }"); half = qe(CHUNKS)
        lo = [c["px"] for c in half]
        check(len(lo) > 0 and all(x in (4, 8) for x in lo) and any(x == 4 for x in lo),
              "zoom 0.5: the cheap 4 texels per tile ground is kept away from your own sleepers (%s)" % sorted(set(lo)))
        check(set((c["cx"], c["cy"]) for c in half if c["px"] == 8) <= own,
              "zoom 0.5: every 8 texel chunk holds one of your own sleepers (%d of %d)" % (len([c for c in half if c["px"] == 8]), len(half)))
        # The same ground, painted soft then sharp: the sharp one must carry visibly more detail. A chunk is
        # 28 tiles, wider than the screen, so at zoom 1 the party's own chunk fills the view. That chunk stays
        # sharp at every zoom by design (endless.js keeps a chunk holding one of your own sleepers sharp, gh),
        # so a crop of it can never show the difference. Sample ground near home that holds none of your own,
        # outside the live window (inside it the engine draws the real tiles) and discovered (undiscovered
        # ground sits under mist at alpha 0.94, which hides most of either texture), on a crop that is mostly
        # land (open water is a smooth gradient at both sizes, so a water crop says nothing about the pattern).
        def detail(box):
            im = np.asarray(Image.open(io.BytesIO(q.screenshot())).convert("L"), dtype=float); h, w = im.shape
            reg = im[int(h * box[1]):int(h * box[3]), int(w * box[0]):int(w * box[2])]
            if reg.size == 0: return 0.0
            return float(np.abs(np.diff(reg, axis=1)).mean() + np.abs(np.diff(reg, axis=0)).mean())
        # the overview stands in under every chunk while one of them is still being painted (endless.js, `missing`),
        # and that underlay adds detail to both screenshots; wait for every chunk on screen to carry its own texture
        SETTLE = """(ok) => { for (let i = 0; i < 120; i++) { render(); const s = PE_ENDLESS.stats,
            px = PE_ENDLESS._list.filter(e => e.tex).map(e => e.tex.px);
            if (s.missing === 0 && px.length && px.every(x => ok.includes(x))) return { frames: i + 1, px: [...new Set(px)], missing: 0 }; }
            return { frames: 120, px: [...new Set(PE_ENDLESS._list.filter(e => e.tex).map(e => e.tex.px))], missing: PE_ENDLESS.stats.missing }; }"""
        # The window is 56 tiles, wider than the viewport at zoom 1, so looking straight at home shows no ghost
        # chunk at all. Search the rings around home for a point outside the window whose crop is discovered
        # and mostly land, then look there; the chunk under the crop is checked to be soft below.
        PICK = """() => { const st = PE_WINDOW.state(), h = PE_ROAM.info().home, F = PE_ENDLESS.fogAt, SM = PE_ENDLESS.sample;
            let best = null;
            for (let r = 20; r <= 42; r += 2) for (let a = 0; a < 24; a++) {
              const gx = h.x + Math.cos(a / 24 * 6.283) * r, gy = h.y + Math.sin(a / 24 * 6.283) * r;
              if (gx > st.ox - 6 && gx < st.ox + st.WIN + 6 && gy > st.oy - 6 && gy < st.oy + st.WIN + 6) continue;
              let land = 0, ok = true;
              for (let dy = -5; dy <= 5 && ok; dy += 2.5) for (let dx = -5; dx <= 5 && ok; dx += 2.5) {
                if (F(gx + dx, gy + dy).a > 0.4) { ok = false; break; }
                if (SM(Math.floor(gx + dx), Math.floor(gy + dy)).t !== 2) land++; }
              if (ok && land >= 21 && (!best || land > best.land)) best = { gx: +gx.toFixed(2), gy: +gy.toFixed(2), land: land, r: r }; }
            return best; }"""
        qe("() => { PE_ENDLESS.K.sharpZoom = 9; render(); render(); render(); return 0; }")
        spot = qe(PICK)
        check(spot is not None, "found discovered ghost ground outside the window, on a crop that is mostly land (%s)" % (spot,))
        spot = spot or {"gx": 896.5, "gy": 682.0}
        qe("(g) => { PE_ENDLESS.lookAt(g.gx, g.gy); zoom = 1; PE_ENDLESS.K.sharpZoom = 9; return 0; }", spot)
        print("INFO  soft ground near %s settled: %s" % (spot, qe(SETTLE, [4, 8])))
        CH = qe("() => PE_WINDOW.state().CH")
        under = sorted(set((math.floor((spot["gx"] + dx) / CH), math.floor((spot["gy"] + dy) / CH))
                           for dx in (-5, 0, 5) for dy in (-5, 0, 5)))
        px = {(c["cx"], c["cy"]): c["px"] for c in qe(CHUNKS)}
        check(all(px.get(k) == 4 for k in under) and not any(k in own for k in under),
              "the sampled crop is soft ghost ground with none of your own (%s of %s)" % ([(k, px.get(k)) for k in under], sorted(own)))
        # the crop is a third of the screen, so the chooser keeps the whole crop clear of the window and the mist
        box = [0.35, 0.35, 0.65, 0.65]
        softD = detail(box)
        qe("() => { PE_ENDLESS.K.sharpZoom = 0.4; return 0; }")
        print("INFO  sharp ground near %s settled: %s" % (spot, qe(SETTLE, [8])))
        check(all(c["px"] == 8 for c in qe(CHUNKS)), "the same patch is painted at 8 texels per tile at sharpZoom 0.4")
        shD = detail(box)
        print("INFO  ground detail near %s (mean luminance step between neighbouring pixels): soft %.2f vs sharp %.2f" % (spot, softD, shD))
        check(shD > softD * 1.5, "the ground is sharper and has detail once zoomed in (%.2f vs %.2f soft)" % (shD, softD))
        qe("(g) => { PE_ENDLESS.lookAt(g[0], g[1]); zoom = 1; render(); render(); return 0; }", k0["pos"])
        # frame cost: steady state at zoom 1 with the sharp ground vs the soft one, and the cost of painting a sharp chunk
        P2 = """() => { const N = 20, t0 = performance.now(); for (let i = 0; i < N; i++) { PE_ENDLESS.update(); render(); } return (performance.now() - t0) / N; }"""
        qe("PE_ENDLESS.K.sharpZoom = 9; 0"); qe(P2); softMs = min(qe(P2) for _ in range(4))
        qe("PE_ENDLESS.K.sharpZoom = 0.7; 0"); qe(P2); sharpMs = min(qe(P2) for _ in range(4))
        print("INFO  render at zoom 1 next to the party: %.2f ms with the soft ground, %.2f ms with the sharp one" % (softMs, sharpMs))
        check(sharpMs <= softMs * 1.15 + 1.0, "frame cost with the sharp ghost ground: %.2f ms vs %.2f ms (limit +15%% +1 ms)" % (sharpMs, softMs))
        bt = qe("""() => { for (let i = 0; i < 30; i++) render(); const s = PE_ENDLESS.stats; return { ms: s.buildMs - window._b0.ms, n: s.built - window._b0.n }; }""")
        print("INFO  painting the sharp chunks: %d chunks, %.1f ms in total (%.1f ms each)" % (bt["n"], bt["ms"], bt["ms"] / max(1, bt["n"])))
        check(bt["n"] == 0 or bt["ms"] / bt["n"] < 60, "one sharp ghost chunk paints in under 60 ms (budgeted 2 per frame, the soft one stands in meanwhile)")
        # a walking party: it moves every frame; the fog follows it and stays clear
        qe("(g) => { PE_ROAM.go(g[0], g[1], true); 0 }", [home["x"] - 52, home["y"] - 52])
        p0 = qe(KN)["pos"]; qe("PE_ROAM.ff(30)"); k1 = qe(KN)
        moved = k1["pos"] and math.hypot(k1["pos"][0] - p0[0], k1["pos"][1] - p0[1]) > 1
        check(moved and k1["n"] == 12, "the party walks on (moved %.1f tiles)" % (math.hypot(k1["pos"][0] - p0[0], k1["pos"][1] - p0[1]) if k1["pos"] else -1))
        check(k1["maxA"] < 0.05 and k1["minVs"] > 0.9, "walking party: fog alpha at and around the knights is 0 (max %.3f, min sight %.2f)" % (k1["maxA"], k1["minVs"]))
        qe("() => { const S = PE_WINDOW.state(); let u0 = null; PE_HOME.eachSleeper(u => { if (!u0 && u.type === 'knight') u0 = u; }); PE_ENDLESS.lookAt(u0.x, u0.y); zoom = 1; return 0; }"); ga2 = qe(SPY)
        check(len(ga2) >= 2 and all(x[0] == 1 for x in ga2), "walking party: the knights on screen are drawn at full opacity (%d draws)" % len(ga2))
        # ---- the house sprite at negative local tiles (a ghost house left/above the window drew as the vector box) ----
        bad = qe("() => { const o = []; for (let x = -13; x <= 13; x++) for (let y = -13; y <= 13; y++) if (!buildingSprite({ type: 'house', tx: x, ty: y, size: 2, team: 0, scenery: false })) o.push([x, y]); return o; }")
        check(not bad, "buildingSprite(house) is a real sprite at every local tile, negative too (%d of 729 empty)" % len(bad))
        # ---- buildings see, asleep or awake, finished or a site ----
        BP = """(a) => { const S = PE_WINDOW.state(), mk = (t, gx, gy, done) => { const d = DEFS[t], b = mkBuilding(0, t, 5, 5, done); buildings.splice(buildings.indexOf(b), 1); b.tx = gx; b.ty = gy; b.cx = gx + d.size / 2; b.cy = gy + d.size / 2; PE_WINDOW.recOf(Math.floor(gx / S.CH) + ',' + Math.floor(gy / S.CH)).buildings.push(b); return [gx + d.size / 2, gy + d.size / 2, d.size]; };
            const r = [mk('castle', a[0], a[1], true), mk('house', a[2], a[3], true), mk('castle', a[4], a[5], false)]; S.dp = null; return r; }"""
        cs = qe(BP, [home["x"] - 100, home["y"] + 20, home["x"] - 100, home["y"] + 70, home["x"] - 60, home["y"] + 90]); qe("PE_ROAM.ff(20)")
        K9 = (9 + cs[0][2] / 2) * 2.5; K4 = (4 + cs[1][2] / 2) * 2.5
        c0 = qe(FOGPT, cs[0][:2]); check(c0["disc"] == 1 and c0["a"] < 0.05, "a sleeping Castle far from home sees: its centre is discovered and clear (alpha %.2f, disc %d)" % (c0["a"], c0["disc"]))
        c1 = qe(FOGPT, [cs[0][0] + K9 * 0.8, cs[0][1]]); check(c1["disc"] == 1 and c1["a"] < 0.12, "...out to 0.8 of its radius of %.1f tiles (alpha %.2f)" % (K9, c1["a"]))
        c2 = qe(FOGPT, [cs[0][0] + K9 + 6, cs[0][1]]); check(c2["disc"] == 0 and c2["a"] > 0.8, "...and beyond its radius the ground stays undiscovered and misted (alpha %.2f)" % c2["a"])
        h0 = qe(FOGPT, cs[1][:2]); h1 = qe(FOGPT, [cs[1][0] + K4 + 5, cs[1][1]]); check(h0["a"] < 0.05 and h1["disc"] == 0 and h1["a"] > 0.8, "a sleeping House sees a smaller disc (%.1f tiles): clear at its centre (%.2f), misted 5 tiles beyond it (%.2f)" % (K4, h0["a"], h1["a"]))
        s0 = qe(FOGPT, cs[2][:2]); check(s0["disc"] == 1 and s0["a"] < 0.05, "a Castle site (not finished) asleep sees too (alpha %.2f)" % s0["a"])
        qe("() => { const S = PE_WINDOW.state(); S.dormant.forEach(r => { r.buildings = r.buildings.filter(b => b.team !== 0 || !(b.type === 'house' && b.tx < 800)); }); S.dp = null; return 0; }"); qe("PE_ROAM.ff(30)")
        h2 = qe(FOGPT, cs[1][:2]); check(h2["a"] > 0.2, "a removed sleeping building stops lighting its ground (alpha %.2f)" % h2["a"])
        # ---- the party walks HOME: every step the 12 knights are ghosts or live (none neither), fog clear around them, drawn opaque; the castle is placed at the arrival ----
        qe("PE_ROAM.sendHome(); 0")
        steps, bad, last = 0, [], None
        CNT = """() => { const S = PE_WINDOW.state(); let g = 0, mist = 0, v = 1; PE_HOME.eachSleeper(u => { if (u.type === 'knight') { g++; const t = PE_ENDLESS.fogAt(u.x, u.y); if (t.a > mist) mist = t.a; if (t.vs < v) v = t.vs; } });
            const lv = units.filter(u => u.type === 'knight' && !u.dead); lv.forEach(u => { const t = PE_ENDLESS.fogAt(u.x + S.ox, u.y + S.oy); if (t.a > mist) mist = t.a; if (t.vs < v) v = t.vs; });
            return { g, l: lv.length, mist, v, away: !!PE_HOME.away }; }"""
        while steps < 900:
            qe("PE_ROAM.ff(1)"); steps += 1; last = qe(CNT)
            if last["g"] + last["l"] != 12 or last["mist"] > 0.05 or last["v"] < 0.9: bad.append((steps, last))
            if steps % 60 == 0 and last["g"]:
                pa = qe("() => { const a = PE_HOME.away; return a ? [a.x, a.y] : null }")
                if pa: qe("(g) => { PE_ENDLESS.lookAt(g[0], g[1]); zoom = 1; 0 }", pa); ga3 = qe(SPY); bad += [(steps, "alpha", x) for x in ga3 if x[0] != 1]
            if last["l"] == 12 and not last["away"] and steps > 5: break
        print("INFO  after the walk home: %s" % qe("() => { const a = PE_HOME.away, S = PE_WINDOW.state(), o = []; PE_HOME.eachSleeper(u => { if (u.type === 'knight') o.push([+u.x.toFixed(1), +u.y.toFixed(1)]); }); return { away: a ? { n: a.units.length, x: +a.x.toFixed(1), y: +a.y.toFixed(1), goal: a.goal, arrived: a.arrived } : null, win: [S.ox, S.oy], asleep: o, live: units.filter(u => u.type === 'knight').map(u => [+(u.x + S.ox).toFixed(1), +(u.y + S.oy).toFixed(1)]), home: PE_ROAM.info().home }; }"))
        check(last["l"] == 12 and steps < 900, "the party walked home and woke at the village after %d steps (live %d, asleep %d)" % (steps, last["l"], last["g"]))
        check(not bad, "on the way home, at every step: 12 knights are ghosts or live (never neither), fog alpha 0 around them, ghosts opaque (%d bad %s)" % (len(bad), bad[:2]))
        # the window shifts when a big building goes up beside the army: castle placed at the window's far edge, then the window moves one chunk: the knights keep their sight and stay 12
        SH = """() => { const S = PE_WINDOW.state(), k = units.find(u => u.type === 'knight'); const b = mkBuilding(0, 'castle', Math.max(2, Math.round(k.x) - 3), Math.max(2, Math.round(k.y) - 3), false); b.progress = 0.3;
            const ox = S.ox, oy = S.oy, CH = S.CH; PE_WINDOW.shiftTo(Math.max(0, ox + (ox > 300 ? -CH : CH)), oy); return { moved: S.ox !== ox, castle: [b.cx + S.ox, b.cy + S.oy] }; }"""
        sh = qe(SH); c = qe(CNT)
        check(sh["moved"] and c["g"] + c["l"] == 12 and c["mist"] < 0.05, "a Castle site beside the army + a window shift: still 12 knights (live %d, asleep %d), no mist on them (%.2f)" % (c["l"], c["g"], c["mist"]))
        qe("PE_ROAM.ff(2)"); cc = qe(CNT); check(cc["g"] + cc["l"] == 12 and cc["mist"] < 0.05 and cc["v"] > 0.9, "...and after two more frames (live %d, asleep %d)" % (cc["l"], cc["g"]))
        # a TIGHT cull of the sleepers: the same 12 knights, far from every window: counted once
        q.close()

        errs = list(errors); check(not errs, "no page errors %s" % errs[:2])
        br.close()
    print("\n%d failed" % len(fails) if fails else "\nALL OK"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
