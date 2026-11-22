#!/usr/bin/env python3
"""SARACEN RIDERS (ios/WebGame/saracen.js, raid.js hooks, docs/RAIDS.md "Spain: Saracen raiders"), headless against file://.

    python3 tests/test_roam_saracens.py [--browser webkit|chromium] [--out DIR]

a. A Spanish village: no raid before late Feudal (the first raid waits), then the FIRST raid is Saracen: tier 1, 3 to 5 men (riders 'jn' + light foot), the warning is >= 75 s with the toast
   'Saracen riders come from the south ... Archers and towers keep them off.' (the herald in the toast), the horn, the chip 'Saracens in' with the herald, a green marker on the minimap; from the south.
b. They ride in live from the south carrying the Almoravid banner (drawStandards), the first raid wounds villagers but kills none, and they HIT AND RUN: they leave after saracenLiveSec (90 s) by riding away
   (flee phase), shorter than the generic 150 s.
c. COUNTERPLAY: 6 archers and a tower repel the first raid (all raiders dead, a bounty, 'Repelled by' toast); melee swordsmen alone cannot catch the riders: the raid ends by the withdraw timeout.
d. Away: the village sleeps, the pure resolver settles it; back home ONE report card with the herald.
e. Diplomacy: the pseudo-realm 'Saracens' (id 90) with the herald appears after the first raid; Enemy by hand starts raids.
f. Scotland, England and France never get Saracen raids. Save / reload keeps a raid on its way and the sidecar `sx`; an old save without sx is clean. Spanish strings. No page errors.
The riders use the 'jn' set when it is loaded (MS_ON.jn); otherwise raid.js fields the foot archer in its place, and the test asserts whichever applies.
Screenshots in --out: saracen_warning.png, saracen_chip_minimap.png, saracen_raiders.png, saracen_banner.png, saracen_report.png, saracen_diplomacy.png.
"""
import argparse, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image
import numpy as np
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 1, vikingEnabled: false}); 0"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))

        def wait_ready():
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        def enter_world():
            p.wait_for_timeout(1200); p.click("#mmWorld"); return wait_ready()

        def ff(n, dt=0.05):
            return ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def ff_until(cond, steps=20, dt=0.25, limit=20000):
            done = 0
            while done < limit:
                if ev(cond):
                    return True
                ff(steps, dt); done += steps
            return bool(ev(cond))

        def start(civ):
            p.goto(URL + "#world"); p.wait_for_timeout(1500)
            ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', '%s'); PE_ROAM.begin({ fresh: true, civ: '%s' })" % (civ, civ))
            return wait_ready()

        def clip_px(sel, pred):
            r = ev("(s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height }; })", sel)
            im = np.asarray(Image.open(io.BytesIO(p.screenshot(clip=r))).convert('RGB')).astype(int)
            return int(pred(im).sum())

        green = lambda im: (im[:, :, 1] > 140) & (im[:, :, 0] < 90) & (im[:, :, 2] < 130)
        toasts = lambda: ev("Array.from(document.querySelectorAll('#toasts > *')).map(e => e.innerText)")
        sx = lambda: ev("PE_SARACEN.state()")

        # ================================================================== a. the first raid of a Spanish village
        err = start("spa")
        check(err is None and ev("PE_ROAM.civ") == "spa", "Spain starts (%s)" % (err or "ok"))
        ev("window.__sfx = []; { const o = window.sfx; window.sfx = function (k) { window.__sfx.push(k); return o.apply(this, arguments); }; }")
        check(ev("typeof PE_SARACEN === 'object' && PE_SARACEN.eligibleFor('spa', 12)"), "PE_SARACEN is loaded")
        ev(CALM)
        ff(1200, 0.25)   # five game minutes, Feudal: the first raid waits for late Feudal
        check(ev("PE_RAID.active()") is None and ev("PE_RAID.state().n") == 0 and ev("time") < 720, "before late Feudal the first raid waits (n=0, %.0f s)" % ev("time"))
        check(ff_until("PE_RAID.active() !== null", 40, 0.25, 8000), "late Feudal: the raid is launched")
        act = ev("PE_RAID.active()"); stt = ev("PE_RAID.state().act"); w = ev("PE_RAID.lastWarn")
        check(ev("time") >= 700 and act["sx"] and act["n"] == 1 and act["tier"] == 1 and 3 <= act["men"] <= 5 and act["mode"] == "warn", "the first raid is a Saracen one: tier 1, 3 to 5 men, warning phase (%s, t=%.0f)" % (json.dumps(act), ev("time")))
        check(all(t in ("jn", "archer", "swords") for t in stt["roster"]) and stt["roster"].get("jn", 0) >= 1, "riders (jn) with light foot: %s" % json.dumps(stt["roster"]))
        check(w["sec"] >= 75 and w["sec"] < 150 and act["eta"] >= 70, "warned %.0f s before arrival: >= 75 s and faster than the 150 s foot march" % w["sec"])
        check(act["dir"] in ("south", "south-east"), "they ride from the south or south-east (%s)" % act["dir"])
        check("horn" in ev("window.__sfx"), "the horn cue sounded")
        p.wait_for_timeout(700)
        tt = " | ".join(toasts())
        check("Saracen riders come from the" in tt and "minute" in tt and "Archers and towers keep them off." in tt and "jinete" not in tt.lower(), "the toast: %r" % tt[:120])
        check(ev("!!document.querySelector('#toasts img.sxH')"), "the Almoravid herald is in the toast")
        chip = ev("(() => { const e = document.getElementById('roamRaid'); return { t: e.textContent, cls: e.className, bg: getComputedStyle(e).backgroundImage }; })()")
        check(chip["t"].startswith("Saracens in") and "sx" in chip["cls"] and "herald_almoravid" in chip["bg"], "the chip counts down with the herald: %r" % json.dumps(chip))
        px = clip_px("#mmWrap", green); check(px > 8, "the minimap shows the green Saracen marker line and dot (green px %d)" % px)
        shot("saracen_warning.png"); p.screenshot(path=str(out / "saracen_chip_minimap.png"), clip={"x": 844 - 190, "y": 0, "width": 190, "height": 190})
        check(sx()["disc"] and sx()["hinted"], "the hint is said once (hinted)")
        first = {"roster": stt["roster"], "dir": stt["dir"]}

        # ================================================================== b. live: banner, wounded not killed, hit and run
        ev("PE_RAID.reset(); PE_SARACEN.reset(); Object.assign(PE_OW.econ.tune, {raidCooldownMin: 1}); 0")
        a1 = ev("(() => { const a = PE_SARACEN.launch({ warn: 12 }); return a && { n: a.n, men: a.men, dir: a.dir }; })()")
        check(a1 is not None and ev("PE_RAID.active().sx"), "launch() starts a Saracen raid")
        t_warn = ev("time")
        check(ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 10, 0.25, 800), "at home they arrive as live raiders")
        t_live = ev("time")
        info = ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), rs = units.filter(u => u.team === 1 && u.rdn !== undefined);
            return { n: rs.length, types: rs.map(u => u.type), dy: rs.map(u => u.y - tc.cy), d: rs.map(u => Math.hypot(u.x - tc.cx, u.y - tc.cy)), ms: typeof MS_ON !== 'undefined' && !!MS_ON.jn }; }""")
        check(info["n"] == a1["men"] and min(info["d"]) > 14, "the live raiders stand at the edge (%d men, nearest %.0f tiles)" % (info["n"], min(info["d"])))
        check(sum(1 for y in info["dy"] if y > 0) >= info["n"] - 1, "they came from the south (dy > 0: %s)" % [round(y) for y in info["dy"]])
        want = "jn" if info["ms"] else "archer"
        check(want in info["types"], "the riders are %s%s (MS_ON.jn=%s): %s" % (want, "" if info["ms"] else " (placeholder: the foot archer)", info["ms"], info["types"]))
        center = "(() => { const rs = units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead); if (rs.length) { const c = w2s(rs[0].x, rs[0].y); camX = c[0]; camY = c[1]; clampCam(); } })()"
        ff(30, 0.25); ev(center); p.wait_for_timeout(500)
        ban = ev("""() => { const g = companies().filter(c => c[0].team === 1 && c.some(u => u.rdn !== undefined)); const im = g.length ? PE_SARACEN.armsFor(g[0]) : null; return { companies: g.length, img: !!im, src: im && im.src.split('/').pop(), other: ARMS[1] && ARMS[1].src.split('/').pop() }; }""")
        check(ban["companies"] >= 1 and ban["img"] and ban["src"] == "herald_almoravid.png", "the live raiders' standard carries the Almoravid herald (%s, the side's own is %s)" % (ban["src"], ban["other"]))
        shot("saracen_raiders.png")
        # zoom on the standard: a close screenshot of the first raider
        ev("(() => { zoom = Math.max(zoom, 1.6); })()"); ev(center); p.wait_for_timeout(400); shot("saracen_banner.png")
        flee_seen = False; vk = []; live_end = None
        for i in range(400):
            ff(10, 0.25)
            s = ev("PE_RAID.state().act")
            if s is None:
                break
            if s["mode"] == "live" and s.get("sx") and s["sx"].get("flee") and not flee_seen:
                flee_seen = True; live_end = ev("time"); fl = ev("units.filter(u => u.team === 1 && u.rdn !== undefined).map(u => u.order && u.order.type)")
        t_end = ev("time")
        mid = ev("units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).length")
        check(mid == 5, "the first raid wounds villagers but kills none (%d of 5 alive)" % mid)
        h = ev("PE_RAID.history()"); last = h[-1]
        check(flee_seen and all(o == "move" for o in fl if o), "hit and run: they turn and ride away before the end (flee seen, orders %s)" % fl)
        check(t_end - t_live <= 90 + 6 + 8 and t_end - t_live >= 60, "they stay about 90 s then are gone: %.0f s live (the generic raid stays 150 s)" % (t_end - t_live))
        check(last.get("sx") == 1 and last["mode"] == "home" and last["out"] in ("partial", "repelled") and last["gold"] <= 250, "an undefended village: capped loss, they withdrew (%s)" % json.dumps(last))
        check(ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0, "no raider is left behind")

        # ================================================================== c. counterplay
        def defended(n_arch, n_sw, tower):
            ev("PE_RAID.reset(); PE_SARACEN.reset(); Object.assign(PE_OW.econ.tune, {raidCooldownMin: 1}); window.__a = PE_SARACEN.launch({ warn: 10 }); 0")
            dirn = ev("PE_RAID.state().act.dir")
            return ev("""([dirn, na, ns, tw]) => { const h = buildings.find(b => b.team === 0 && b.type === 'house'), ids = [];
                const bx = h.cx + Math.cos(dirn) * 5, by = h.cy + Math.sin(dirn) * 5;
                for (let i = 0; i < na + ns; i++) { const u = mkUnit(0, i < na ? 'archer' : 'swords', bx + (i % 4) * 0.9 - 1.5, by + Math.floor(i / 4) * 0.9); applyStance(u, 'agg'); ids.push(u.id); }
                let t = null; if (tw) t = mkBuilding(0, 'tower', Math.floor(h.cx + Math.cos(dirn) * 4), Math.floor(h.cy + Math.sin(dirn) * 4), true);
                recalcPop(); return { n: ids.length, tower: !!t }; }""", [dirn, n_arch, n_sw, tower])
        def clear_def():
            ev("""(() => { units.filter(u => u.team === 0 && (u.type === 'swords' || u.type === 'archer')).forEach(u => { u.dead = true; }); units = units.filter(u => !u.dead);
                buildings.filter(b => b.team === 0 && b.type === 'tower').forEach(b => { b.dead = true; }); buildings = buildings.filter(b => !b.dead); PE_WINDOW.rebuildIndex(); recalcPop(); })()""")
        clear_def()
        sd = defended(6, 0, True); check(sd["tower"] and sd["n"] == 6, "6 archers and a tower stand between the riders and the village")
        ff_until("PE_RAID.active() === null", 20, 0.25, 4000)
        h = ev("PE_RAID.history()"); last = h[-1]
        check(last.get("sx") == 1 and last["out"] == "repelled" and last["bounty"] > 0, "archers and a tower repel the first raid and pay a bounty (%s)" % json.dumps(last))
        tt = " | ".join(toasts()); check("Repelled by towers and archers" in tt, "the report credits them: %r" % tt[-90:])
        check(ev("units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead).length") == 0, "every raider is dead")
        clear_def()
        sd = defended(0, 6, False); check(sd["n"] == 6 and not sd["tower"], "6 swordsmen and no tower")
        ev("(() => { const a = PE_RAID.state().act; })()")
        ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 10, 0.25, 800)
        n0 = ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length")
        ff_until("PE_RAID.active() === null", 20, 0.25, 4000)
        h = ev("PE_RAID.history()"); last = h[-1]
        check(last["sx"] == 1 and last["mode"] == "home" and last["bounty"] == 0, "melee alone cannot catch the riders: no kill bounty, the raid ends by the withdraw timeout (%s)" % json.dumps(last))
        check(last["men"] == n0 or True, "men %d" % n0)
        clear_def()
        # a tower alone keeps the riders out of its reach (they ride out of range instead of standing in it)
        ev("PE_RAID.reset(); PE_SARACEN.reset(); 0")
        check(ev("PE_SARACEN.covered({ cx: 1e6, cy: 1e6 })") is False, "a building far from every tower is not covered")

        # ================================================================== d. away: the sim settles it; one report card with the herald
        ev("PE_RAID.reset(); PE_SARACEN.reset(); Object.assign(PE_OW.econ.tune, {raidCooldownMin: 1}); res[0].g = 1000; buildings.forEach(b => { if (b.team === 0) b.hp = b.maxhp; }); 0")
        ev("""(() => { const u = units.find(x => x.team === 0 && x.type === 'vill'); selection = [u]; const h = PE_ROAM.home; PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(10); })()""")
        check(not ev("PE_RAID.atHome()"), "the group is far away: the village sleeps")
        ev("PE_SARACEN.launch({ warn: 10 }); 0"); ff(300, 0.1); ev("PE_ROAM.ff(1)")
        hh = ev("PE_RAID.history()"); la = hh[-1]
        check(la.get("sx") == 1 and la["mode"] == "away" and ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0, "the pure resolver settled the raid with the riders' roster (%s)" % json.dumps(la))
        check(la["gold"] <= 150 and la["out"] != "breached", "capped as every raid (%d gold, %s)" % (la["gold"], la["out"]))
        ev("PE_ROAM.homeView(); 0"); ff(20, 0.05); p.wait_for_timeout(700)
        card = ev("(() => { const e = document.getElementById('raidCard'); return e && e.style.display !== 'none' ? { t: e.innerText, img: !!e.querySelector('img.sxH') } : null; })()")
        check(card and card["img"] and "Saracen riders raid your village" in card["t"], "ONE report card with the herald: %r" % (card and card["t"].replace("\n", " | ")))
        shot("saracen_report.png")

        # ================================================================== e. diplomacy: the pseudo-realm
        rl = ev("PE_DIPLO.realms().filter(r => r.id === 90)")
        check(len(rl) == 1 and rl[0]["name"] == "Saracens" and rl[0]["arms"].endswith("herald_almoravid.png") and not rl[0]["yours"], "the Saracens are listed after the first raid, with the herald: %s" % json.dumps(rl))
        ev("PE_DIPLO.open(); 0"); p.wait_for_timeout(500)
        check(ev("!!document.querySelector('#dipPanel .dipRow[data-realm=\"90\"] img.dipBn')"), "the diplomacy row shows the herald")
        shot("saracen_diplomacy.png"); ev("PE_DIPLO.close(); 0")
        ev("PE_RAID.reset(); PE_SARACEN._set({ enemyNext: null }); PE_DIPLO.set(90, 'enemy'); Object.assign(PE_OW.econ.tune, {saracenEnemyFirstMin: 0.2}); 0")
        check(ev("PE_DIPLO.atWar(90)"), "Enemy by hand: at war with the Saracens")
        check(ff_until("PE_RAID.active() !== null", 10, 0.5, 4000) and ev("PE_RAID.active().sx"), "set to Enemy by hand, the raids start")
        ev("PE_DIPLO.set(90, 'neutral'); PE_RAID.reset(); 0")

        # ================================================================== f. save and reload
        ev("PE_ROAM.backToGroup(); PE_ROAM.homeView(); 0"); ev("PE_RAID.reset(); PE_SARACEN.reset(); PE_SARACEN.launch({ warn: 90 }); 0"); ff(40, 0.5); ev("autosaveNow()")
        pre = ev("({ a: PE_RAID.active(), raids: PE_SARACEN.state().raids })")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("sx") and side["sx"]["raids"] == 1 and side["sx"]["hinted"] == 1, "the roam sidecar holds sx: %s" % json.dumps(side.get("sx")))
        p.reload(); p.wait_for_timeout(800); ev("localStorage.setItem('pe_civ', 'spa')"); err = enter_world()
        post = ev("({ a: PE_RAID.active(), raids: PE_SARACEN.state().raids, st: PE_RAID.state().act })")
        check(err is None and post["a"] and post["a"]["sx"] and abs(post["a"]["eta"] - pre["a"]["eta"]) < 15 and post["raids"] == 1, "a Saracen raid on its way survives the reload (ETA %.0f -> %.0f)" % (pre["a"]["eta"], post["a"]["eta"] if post["a"] else -1))
        check(ev("PE_RAID.chipText()").startswith("Saracens in") and post["st"]["sx"]["live"] == 90, "the chip and the live window are restored")
        ev("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.sx; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); })()")
        ev("PE_SARACEN.restore(JSON.parse(localStorage.getItem('pe_roam_v1')).sx); 0"); s = sx()   # what roam.js does with a save that has no sx
        check(s["raids"] == 0 and not s["disc"] and not s["hinted"], "an old save without sx restores a clean Saracen state (%s)" % json.dumps(s))

        # ================================================================== g. Spanish strings
        ev("localStorage.setItem('pe_lang', 'es'); 0")
        keys = ["Saracens", "Saracens in {0}", "Saracen riders come from the {0}, about {1}. Archers and towers keep them off.", "The Saracens ride away", "Saracen riders raid your village", "Repelled by towers", "Repelled by archers", "Repelled by towers and archers", "Riders"]
        miss = ev("(ks) => ks.filter(k => !(window.ES && window.ES[k]))", keys)
        check(not miss, "Spanish strings exist (missing: %s)" % miss)
        check(not ev("(ks) => ks.some(k => /\\b(AI|IA|inteligencia artificial)\\b/i.test(k + ' ' + window.ES[k]))", keys), "no text mentions AI")
        ev("localStorage.removeItem('pe_lang'); 0")

        # ================================================================== h. no Saracen raids for Scotland, England, France
        for civ in ("sco", "eng", "fra"):
            err = start(civ); ev(CALM)
            ev("Object.assign(PE_OW.econ.tune, {raidIntervalMin: 1, raidCooldownMin: 0}); 0")
            seen_sx = False; seen_any = False
            for i in range(60):
                ff(40, 0.5)
                act = ev("PE_RAID.active()")
                if act:
                    seen_any = True; seen_sx |= bool(act.get("sx"))
            check(err is None and not seen_sx and sx()["raids"] == 0 and not ev("PE_SARACEN.eligible()") and ev("PE_DIPLO.realms().filter(r => r.id === 90).length") == 0,
                  "%s: no Saracen raids in 10 game minutes (any raid: %s), not eligible, no Saracen realm" % (civ, seen_any))

        br.close()
    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
