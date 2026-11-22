#!/usr/bin/env python3
"""HOME VIEW MUST NOT IDLE THE VILLAGE (owner bug 2026-11-21: 'I hit Home and my villagers went idle; some I could send back to a resource with the Idle button, but 2 of
them were not even selectable, even with box select'). Headless against file://.

    python3 tests/test_roam_home_idle.py [--browser webkit|chromium] [--out DIR] [--report]

Scenario: a roam start; villagers are put to work at about 15, 30 and 45 tiles from the Town Center (trees, berries, gold, resolved with the engine's own
findResByKind) plus a farmer at the Town Center. Two ways to reach the Home view:
  away   : the player's scout walked far off (the window is away, the village sleeps in dormant chunks), then Home is pressed;
  offset : the window is at home but a chunk off centre (the group followed the workers), nothing selected, then Home is pressed.
After Home (and after Back to group) it measures: awake / dormant / idle workers, their orders, whether each is selectable by TAP and by BOX SELECT, what the
ghost renderer draws, and the stock over simulated time. --report prints the numbers and asserts nothing about them (the before-fix run).
Asserted (the fix): zero idle workers, every worker selectable by tap and box, every awake worker's order bound to a live object, stock grows, shift times
inside budget, the marching party that was sent away keeps its walk.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

PLANT = """([kinds, mode]) => {
    const R = PE_ROAM, S = PE_WINDOW.state(), CH = S.CH, lim = Math.floor((S.G - MAP) / CH) * CH, cl = v => Math.max(0, Math.min(lim, v));
    const org = (gx, gy) => [cl(Math.round((gx - MAP / 2) / CH) * CH), cl(Math.round((gy - MAP / 2) / CH) * CH)];
    const home = R.info().home, W = [];
    const go = (gx, gy) => { const o = org(gx, gy); if (S.ox !== o[0] || S.oy !== o[1]) PE_WINDOW.shiftTo(o[0], o[1]); };
    const near = (r) => { for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, 1]]) if (passable(r.tx + dx, r.ty + dy)) return [r.tx + dx + 0.5, r.ty + dy + 0.5]; return null; };
    kinds.forEach(([kind, d, ang]) => {
        for (let a = 0; a < 12; a++) {
            const th = ang + a * 0.55, px = home.x + Math.cos(th) * d, py = home.y + Math.sin(th) * d; go(px, py);
            const r = findResByKind(kind, px - S.ox, py - S.oy, 9); if (!r) continue; const pos = near(r); if (!pos) continue;
            const u = mkUnit(0, 'vill', pos[0], pos[1]); setGather(u, r);
            W.push({ id: u.id, kind, d: Math.round(Math.hypot(r.gx + S.ox - home.x, r.gy + S.oy - home.y)), gx: r.gx + S.ox, gy: r.gy + S.oy }); return;
        }
    });
    go(home.x, home.y);   // the farmer, beside the Town Center
    const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery); let farm = null;
    for (let rr = 4; rr < 14 && !farm; rr++) for (let a = 0; a < 24 && !farm; a++) { const x = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * rr), y = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * rr); if (canPlace(x, y, 2)) farm = mkBuilding(0, 'farm', x, y, true); }
    if (farm) { const u = mkUnit(0, 'vill', farm.cx + 0.5, farm.cy + 2.2); setGather(u, farm); W.push({ id: u.id, kind: 'farm', d: Math.round(Math.hypot(farm.cx + S.ox - home.x, farm.cy + S.oy - home.y)), gx: farm.cx + S.ox, gy: farm.cy + S.oy }); }
    const scout = units.find(u => u.team === 0 && u.type !== 'vill' && !u.sc && !u.dead) || mkUnit(0, 'swords', tc.cx + 2, tc.cy + 4);
    window.__W = W; window.__scout = scout.id;
    if (mode === 'away') { selection = [scout]; }
    else { const mx = Math.max.apply(null, W.map(w => w.gx)), o = org(Math.min(mx - 6, home.x + 26), home.y); PE_WINDOW.shiftTo(o[0], o[1]); selection = []; }
    return { W, home, ox: S.ox, oy: S.oy };
}"""

MEASURE = """() => {
    const S = PE_WINDOW.state(), out = { ox: S.ox, oy: S.oy, workers: [], idleBtn: idleOf(0), live: 0, dorm: 0, idle: 0, ghostU: 0, ghostIds: [], stock: res[0].w + res[0].f + res[0].g + res[0].s, t: time };
    PE_HOME.ghostU(-1e7, 1e7, -1e7, 1e7, 1).forEach(g => out.ghostIds.push(g.id)); out.ghostU = out.ghostIds.length;
    const idl = new Set(PE_HOME.idleList().map(u => u.id)); out.lost = 0;
    const dorm = new Map(); S.dormant.forEach(rec => rec.units.forEach(u => dorm.set(u.id, u)));
    const live = o => !o || typeof o !== 'object' || o.kind === undefined || units.includes(o) || buildings.includes(o) || resources.includes(o);
    window.__W.forEach(w => {
        let u = units.find(x => x.id === w.id), where = 'live';
        if (!u) { u = dorm.get(w.id); where = u ? 'dormant' : 'none'; }
        const o = u && u.order || {}, rec = { id: w.id, kind: w.kind, d: w.d, where, order: o.type || null, job: !!(u && u.job), bound: where === 'live' ? live(o.res) : null, away: !!(PE_HOME.away && PE_HOME.away.units.includes(u)) };
        rec.idle = where === 'none' ? true : (where === 'live' ? o.type === 'idle' : (o.type === 'idle' && !rec.job));
        rec.listed = idl.has(w.id); if (rec.idle && where === 'dormant' && !rec.listed) out.lost++;
        out.workers.push(rec); if (where === 'live') out.live++; else if (where === 'dormant') out.dorm++; if (rec.idle) out.idle++;
    });
    return out;
}"""

SELECT = """(id) => {
    const S = PE_WINDOW.state(); let u = units.find(x => x.id === id), ghost = false;
    if (!u) { S.dormant.forEach(r => r.units.forEach(x => { if (x.id === id) u = x; })); ghost = true; }
    if (!u) return { tap: false, box: false, where: 'none' };
    const gx = ghost ? u.x : u.x + S.ox, gy = ghost ? u.y : u.y + S.oy;
    const scr = () => { const p = w2s(gx - PE_WINDOW.state().ox, gy - PE_WINDOW.state().oy); return [(p[0] - camX) * zoom + cw / 2, (p[1] - camY) * zoom + ch / 2]; };
    PE_ENDLESS.lookAt(gx, gy); render(); render();
    let q = scr(); selection = []; tap(q[0], q[1] - 12 * zoom, 'sel'); const tapOK = selection.some(e => e.id === id);
    PE_ENDLESS.lookAt(gx, gy); render(); q = scr(); selection = [];
    box = { x0: q[0] - 14, y0: q[1] - 30, x1: q[0] + 14, y1: q[1] + 8, active: true, ms: true }; selAdd = false; doBox(); const boxOK = selection.some(e => e.id === id); box = null;
    return { tap: tapOK, box: boxOK, ghost };
}"""

REBIND = """() => {
    const S = PE_WINDOW.state(), CH = S.CH, ox0 = S.ox, oy0 = S.oy; let best = null;
    for (const r of resources) { if (r.dead || r.kind !== 'tree' || r.tx > CH - 2 || r.tx < 4 || r.ty < 8 || r.ty > MAP - 8) continue; if (!best || r.tx > best.tx) best = r; }
    if (!best) return { ok: false, why: 'no tree' };
    let pos = null; for (let y = best.ty; y < best.ty + 6 && !pos; y++) for (let x = CH + 1; x < CH + 6 && !pos; x++) if (passable(x, y)) pos = [x + 0.5, y + 0.5];
    if (!pos) return { ok: false, why: 'no spot' };
    const u = mkUnit(0, 'vill', pos[0], pos[1]); setGather(u, best); u.order.phase = 'go';
    const old = best; PE_WINDOW.shiftTo(ox0 + CH, oy0);
    const o = u.order, live = o.res && resources.includes(o.res) && !o.res.dead;
    return { ok: true, order: o.type, bound: !!live, moved: o.res !== old, kind: o.res && o.res.kind, job: !!u.job, inWin: units.includes(u) };
}"""

IDLEBTN = """() => {
    const S = PE_WINDOW.state(), CH = S.CH, base = idleOf(0); let pos = null;
    for (let y = 12; y < MAP - 12 && !pos; y++) for (let x = 6; x < CH - 6 && !pos; x++) if (passable(x, y) && passable(x + 1, y)) pos = [x + 0.5, y + 0.5];
    if (!pos) return { ok: false };
    const u = mkUnit(0, 'vill', pos[0], pos[1]); const id = u.id;
    units.forEach(v => { if (v !== u && v.team === 0 && v.type === 'vill' && v.order.type === 'idle') v.order = { type: 'move', rg: 1 }; });
    const b0 = idleOf(0); PE_WINDOW.shiftTo(S.ox + CH, S.oy);
    const asleep = !units.includes(u), counted = idleOf(0), n = (PE_HOME.idleAsleep(), PE_HOME.idleList().length);
    selectIdle(); const sel = selection.some(e => e.id === id), awake = units.includes(u);
    return { ok: true, b0, asleep, counted, n, sel, awake };
}"""

STOCK = "() => res[0].w + res[0].f + res[0].g + res[0].s"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--report", action="store_true")
    ap.add_argument("--modes", default="away,offset,rebind,idlebtn")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else ("INFO " if a.report else "FAIL ")) + msg)
        if not ok and not a.report:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for mode in a.modes.split(","):
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','fra');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
            ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
            shot = lambda name: p.screenshot(path=str(out / ("homeidle_%s_%s.png" % (mode, name))))
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            ev("PE_ROAM.begin()"); p.wait_for_timeout(2500)
            print("=== mode %s" % mode)
            if mode == "idlebtn":
                ib = ev(IDLEBTN)
                print("idlebtn:", json.dumps(ib))
                check(ib.get("ok") and ib["asleep"] and ib["counted"] >= ib["b0"] and ib["n"] >= 1, "an idle villager asleep in a chunk still counts on the Idle counter (%s)" % json.dumps(ib))
                check(ib.get("ok") and ib["sel"] and ib["awake"], "the Idle button wakes and selects him")
                ctx.close(); continue
            if mode == "rebind":
                rb = ev(REBIND)
                print("rebind:", json.dumps(rb))
                check(rb.get("ok") and rb["order"] == "gather" and rb["bound"] and rb["moved"], "a worker whose tree is parked by a window shift is re-bound to a live tree of the same kind (%s)" % json.dumps(rb))
                ctx.close(); continue
            plan = [["tree", 15, 0.3], ["berry", 30, 0.6], ["tree", 45, 0.2], ["gold", 30, 1.5], ["tree", 45, 3.4], ["stone", 20, 4.4]]
            setup = ev(PLANT, [plan, mode])
            W = setup["W"]
            print("workers:", json.dumps([(w["kind"], w["d"]) for w in W]))
            check(len(W) >= 5, "workers placed at several distances (%d: %s)" % (len(W), sorted(set(w["d"] for w in W))))
            if mode == "away":
                ev("(s) => { const sc = units.find(u => u.id === s); selection = [sc]; const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 150, g.gy); }", ev("window.__scout"))
                ev("PE_ROAM.ff(1000)")   # a long walk still under way: far enough that Home leaves the scout outside the window
            m0 = ev(MEASURE)
            print("before Home (%s): live %d dormant %d idle %d" % (mode, m0["live"], m0["dorm"], m0["idle"]))
            ev("PE_ROAM.ff(120)")
            s0 = ev(STOCK)
            t_home = ev("(() => { const t0 = performance.now(); const ok = PE_ROAM.homeView(); return { ok, ms: performance.now() - t0 }; })()")
            ev("PE_ROAM.ff(2)"); p.wait_for_timeout(300)
            m1 = ev(MEASURE)
            print("AFTER Home: live %d dormant %d idle %d idleBtn %d ghostU %d" % (m1["live"], m1["dorm"], m1["idle"], m1["idleBtn"], m1["ghostU"]))
            print(json.dumps([(w["kind"], w["d"], w["where"], w["order"], w["job"], w["bound"], w["away"]) for w in m1["workers"]]))
            ev("(h) => PE_ENDLESS.lookAt(h.x, h.y)", ev("PE_ROAM.info().home")); ev("render()"); shot("home")
            if mode == "away":
                pa = ev("PE_HOME.position()")
                check(pa is not None and pa["goal"] is not None, "the marching party exists while Home is shown, with its long-walk goal %s" % json.dumps(pa))
                ev("PE_ROAM.ff(200)"); pb = ev("PE_HOME.position()")
                check(pa is not None and pb is not None and (pb["x"] - pa["x"]) > 2, "the group that was sent away keeps its walk (%s -> %s)" % (pa and round(pa["x"], 1), pb and round(pb["x"], 1)))
            sel = {}
            for w in W:
                sel[w["id"]] = ev(SELECT, w["id"])
            ntap = sum(1 for v in sel.values() if v["tap"]); nbox = sum(1 for v in sel.values() if v["box"])
            print("selectable: tap %d/%d box %d/%d ; ghosts %s" % (ntap, len(W), nbox, len(W), [(w["kind"], w["d"]) for w in W if sel[w["id"]].get("ghost")]))
            check(t_home["ok"], "Home view ran (%.1f ms)" % t_home["ms"])
            check(m1["idle"] == 0, "no worker is idle after Home (%d idle of %d: %s)" % (m1["idle"], len(W), [(w["kind"], w["d"], w["where"]) for w in m1["workers"] if w["idle"]]))
            check(all(w["bound"] in (True, None) for w in m1["workers"]), "awake workers have orders bound to live objects")
            check(ntap == len(W) and nbox == len(W), "every worker is selectable by tap (%d) and by box (%d) of %d" % (ntap, nbox, len(W)))
            m2 = ev(MEASURE)
            check(m2["idle"] == 0, "no worker idle after selecting each one (%d, idle button %d)" % (m2["idle"], m2["idleBtn"]))
            ev("selection = []"); ev("PE_ROAM.ff(1200)")
            s1 = ev(STOCK); m3 = ev(MEASURE)
            check(s1 > s0, "resources keep flowing at home: stock %d -> %d over 60 s+" % (s0, s1))
            check(m3["idle"] == 0, "still no idle worker a minute later (%d)" % m3["idle"])
            if mode == "away":
                ev("PE_ROAM.backToGroup()"); ev("PE_ROAM.ff(3)"); p.wait_for_timeout(300)
                m4 = ev(MEASURE)
                print("AFTER Back to group: live %d dormant %d idle %d idleBtn %d" % (m4["live"], m4["dorm"], m4["idle"], m4["idleBtn"]))
                print("workers after Back to group:", json.dumps([(w["kind"], w["d"], w["where"], w["order"], w["job"]) for w in m4["workers"]]))
                check(m4["lost"] == 0 and m4["idle"] <= 1, "after Back to group nobody is lost: a worker whose berry patch ran out in the long sleep (%d) is idle AND listed for the Idle button (unlisted: %d)" % (m4["idle"], m4["lost"]))
                ev("PE_ROAM.homeView()"); ev("PE_ROAM.ff(3)")
                m5 = ev(MEASURE)
                check(m5["lost"] == 0 and m5["idle"] <= 1, "same after Home again (idle %d, unlisted %d)" % (m5["idle"], m5["lost"]))
            log = ev("PE_WINDOW.state().log.slice(-6).map(r => r.ms)")
            check(max(log) < 80, "window shift times within budget (last shifts ms %s)" % [round(x, 1) for x in log])
            shot("end")
            ctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
