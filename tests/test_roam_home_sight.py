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
  - no page errors; render cost with 100 sleeping units not more than 10 percent above 0 sleeping units (plus a small floor)."""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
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
        # buildings only: no unit asleep anywhere near the Town Center -> remembered ground dimmed, the old behaviour
        ev("() => { const S = PE_WINDOW.state(); S.dormant.forEach(r => { r.units = r.units.filter(u => u.team !== 0); }); S.dp = null; units.forEach(u => { if (u.team === 0 && u.type !== 'hob') u.dead = true; }); return 0; }")
        ev("PE_ROAM.ff(40)")
        tcp = ev(FOGPT, [s["tcx"], s["tcy"]]); check(tcp["disc"] == 1 and tcp["a"] > 0.2, "buildings only (no unit near): the village is remembered and dimmed as before (alpha %.2f)" % tcp["a"])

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

        errs = list(errors); check(not errs, "no page errors %s" % errs[:2])
        br.close()
    print("\n%d failed" % len(fails) if fails else "\nALL OK"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
