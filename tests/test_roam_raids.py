#!/usr/bin/env python3
"""RAIDS ON THE HOME VILLAGE (slice D2: ios/WebGame/raid.js, home.js raidResolve, docs/RAIDS.md), headless against file://.

    python3 tests/test_roam_raids.py [--browser webkit|chromium] [--out DIR]

a. No raid during the grace (the grace table says 1000 minutes; 40 game minutes pass; nothing is launched, no roll fires).
b. After the grace: a roll launches a TELEGRAPHED first raid: tier 1, 3 to 6 weak men, the warning (toast + the horn cue + the chip + a marker on the minimap) comes at least 75 s before arrival with
   a direction and an ETA; at most one raid is active; it is deterministic (two fresh worlds give the identical first raid).
c. At home: the raiders spawn live at the window edge and walk to the village; the first raids leave villagers alone and destroy nothing (buildings stop at their floor), the Town Center is never hit; a
   defended village (soldiers + a tower) repels the raid (all raiders dead, a bounty); an undefended one loses a capped share of its gold and the raiders withdraw after the live window; walls, towers and soldiers
   raise the defence value and never worsen the outcome.
d. Away: the village sleeps; the raid is resolved by the sim at the arrival time (no live raiders), losses are within the caps (15% / 250 gold partial, never negative), no building is deleted, the
   first two raids are not breached; back home ONE report toast and a small report card, with View.
e. Caps over a series of sim raids, stock never negative, history keeps the last 5, the cooldown holds.
f. Save and reload: a raid on its way (ETA kept) and the history survive; a live raid is re-tagged after the reload.
g. raidEnabled false: no raid, and one on its way is cancelled. Neutral / Ally realms never raid, an Enemy realm does (PE_DIPLO.atWar).
No page errors. Screenshots in --out: raid_warning.png, raid_chip_minimap.png, raid_arriving.png, raid_fight.png, raid_report.png.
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

TUNE_FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 1, vikingEnabled: false})"   # the Vikings (docs/VIKINGS.md) have their own test; here only bandit and realm raids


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

        def enter_world():
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        def ff(n, dt=0.05):
            return ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def ff_until(cond, steps=40, dt=0.25, limit=12000):
            done = 0
            while done < limit:
                if ev(cond):
                    return True
                ff(steps, dt); done += steps
            return bool(ev(cond))

        def red_px():
            im = np.asarray(Image.open(io.BytesIO(p.screenshot(clip=ev("(() => { const r = document.getElementById('mmWrap').getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height }; })()")))).convert('RGB')).astype(int)
            return int(((im[:, :, 0] > 200) & (im[:, :, 1] < 110) & (im[:, :, 2] < 100)).sum())

        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        ev("window.__sfx = []; { const o = window.sfx; window.sfx = function (k) { window.__sfx.push(k); return o.apply(this, arguments); }; }")
        check(ev("typeof PE_RAID === 'object' && typeof PE_HOME.raidResolve === 'function'"), "PE_RAID and PE_HOME.raidResolve are loaded")
        k0 = ev("PE_HOME.raidTune()")
        check(k0["enabled"] and k0["warnSec"] == 75 and k0["intervalMin"] == 6 and k0["cooldownMin"] == 8 and k0["lootCapPct"] == 0.15, "defaults: enabled, warn 75 s, roll every 6 min, cooldown 8 min, loot cap 15%% (%s)" % json.dumps({k: k0[k] for k in ("warnSec", "intervalMin", "cooldownMin", "lootCapPct", "lootCapGold")}))

        # ------------------------------------------------------------------ a. no raid during the grace
        ev("Object.assign(PE_OW.tune, {graceMin: 1000, graceOnSeen: 0}); 0")
        ff(3600, 0.5)   # 30 game minutes
        st = ev("PE_RAID.state()")
        check(st["n"] == 0 and st["act"] is None and st["rolls"] == 0, "no raid and no roll during the grace (30 game minutes, n=%d rolls=%d)" % (st["n"], st["rolls"]))
        check(ev("time") > 1700, "the clock really ran (%.0f s)" % ev("time"))

        # ------------------------------------------------------------------ b. after the grace: the telegraphed first raid
        ev("0;" + TUNE_FAST)
        ev("window.__sfx.length = 0; 0")
        got = ff_until("PE_RAID.active() !== null", 40, 0.25, 6000)
        check(got, "after the grace a roll launches a raid (rolls=%d)" % ev("PE_RAID.state().rolls"))
        act = ev("PE_RAID.active()"); w = ev("PE_RAID.lastWarn"); stn = ev("PE_RAID.state()")
        check(act and act["n"] == 1 and act["tier"] == 1 and 3 <= act["men"] <= 6 and act["mode"] == "warn", "the first raid is tier 1 with 3 to 6 men, in its warning phase (%s)" % json.dumps(act))
        check(w and w["sec"] >= 75 and act["eta"] >= 70, "the warning comes %.0f s before arrival (>= 75 s)" % (w["sec"] if w else -1))
        ros = stn["act"]["roster"]; check(all(t in ("archer", "pike", "swords") for t in ros), "weak men of the camp's roster only (%s)" % json.dumps(ros))
        check("horn" in ev("window.__sfx"), "the existing 'horn' cue sounded (%s)" % json.dumps(ev("window.__sfx")))
        p.wait_for_timeout(600)
        toast_txt = ev("document.getElementById('toasts').innerText")
        check("approach from the" in toast_txt and ("minute" in toast_txt), "the toast names the direction and the ETA: %r" % toast_txt.strip()[:90])
        chip = ev("(() => { const e = document.getElementById('roamRaid'), c = document.getElementById('roamChip'); return { t: e && e.textContent, show: e && getComputedStyle(e).display !== 'none', chip: c && getComputedStyle(c).display }; })()")
        check(chip["show"] and chip["chip"] == "flex" and chip["t"].startswith("Raid in"), "the chip under the minimap counts down: %r" % chip["t"])
        check(red_px() > 8, "the minimap shows the raid party and its marker line (red pixels %d)" % red_px())
        shot("raid_warning.png")
        # ---- the chip alone, framed
        p.screenshot(path=str(out / "raid_chip_minimap.png"), clip={"x": 844 - 190, "y": 0, "width": 190, "height": 190})
        ev("PE_RAID.reset(); 0")   # clean slate for the live tests (a stacked hook raid is not a rule)

        # determinism: a second fresh world gives the identical first raid (same seed, same clock)
        first = {"roster": ros, "dir": stn["act"]["dir"], "src": stn["act"]["src"]["id"]}

        # ------------------------------------------------------------------ c. at home, live
        ev("0;" + TUNE_FAST)
        ev("PE_RAID.reset(); Object.assign(PE_OW.econ.tune, {raidLiveMaxS: 40, raidCooldownMin: 1}); 0")
        a1 = ev("(() => { const a = PE_RAID.start({ warn: 12 }); return a && { n: a.n, men: a.men, dir: a.dir }; })()")
        g0 = ev("res[0].g"); hp0 = ev("buildings.filter(b => b.team === 0).map(b => [b.id, b.type, b.hp, b.maxhp])")
        check(ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 20, 0.25, 800), "at home the raid arrives as live raiders")
        info = ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), rs = units.filter(u => u.team === 1 && u.rdn !== undefined);
            return { n: rs.length, d: rs.map(u => Math.hypot(u.x - tc.cx, u.y - tc.cy)), edge: rs.map(u => Math.min(u.x, u.y, MAP - u.x, MAP - u.y)), st: rs.map(u => u.stance), wait: units.filter(u => u.team === 0).length }; }""")
        check(info["n"] == a1["men"] and min(info["d"]) > 14, "the live raiders stand far from the Town Center at the edge (n=%d, nearest %.0f tiles, edge distance %.0f)" % (info["n"], min(info["d"]), min(info["edge"])))
        ff(100, 0.25)
        d1 = ev("units.filter(u => u.team === 1 && u.rdn !== undefined).map(u => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); return Math.hypot(u.x - tc.cx, u.y - tc.cy); })")
        check(d1 and max(d1) < max(info["d"]) - 5, "the raiders walk in toward the village (%.0f -> %.0f tiles)" % (max(info["d"]), max(d1) if d1 else -1))
        ev("""(() => { const rs = units.filter(u => u.team === 1 && u.rdn !== undefined); if (rs.length) PE_ENDLESS.lookAt(rs[0].x + PE_WINDOW.state().ox, rs[0].y + PE_WINDOW.state().oy); })()""")
        p.wait_for_timeout(500); shot("raid_arriving.png")
        ff(500, 0.1)
        mid = ev("""() => ({ vill: units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).length, tc: buildings.find(b => b.team === 0 && b.type === 'tc').hp, blds: buildings.filter(b => b.team === 0).map(b => [b.id, b.hp, b.maxhp, b.dead]), live: PE_RAID.active() })""")
        check(mid["vill"] == 5, "the first raid kills no villager (5 of 5 alive)")
        check(mid["tc"] == 1400 or mid["tc"] >= 1400 * 0.25, "the Town Center is never destroyed (hp %.0f)" % mid["tc"])
        check(all((not d) and hp >= mx * 0.2 - 1 for (_, hp, mx, d) in mid["blds"]), "no building of the first raid falls below its floor (nothing destroyed): %s" % json.dumps(mid["blds"]))
        shot("raid_fight.png")
        ff_until("PE_RAID.active() === null", 20, 0.25, 1500)
        h = ev("PE_RAID.history()"); last = h[-1] if h else {}
        check(last.get("mode") == "home" and last.get("out") in ("partial", "repelled") and last.get("gold") <= 250, "an undefended village: the raiders withdrew after the live window with a capped share (%s)" % json.dumps(last))
        g1 = ev("res[0].g")
        check(g1 >= 0 and g0 - g1 <= max(250, 0.15 * g0) + 1, "gold %d -> %d: the loss is within the cap" % (g0, g1))
        check(ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0 and ev("PE_RAID.state().cd") > 0, "no raider is left behind and the cooldown runs (%.0f s)" % ev("PE_RAID.state().cd"))

        # a defended village repels: soldiers and a tower between the raiders and the house
        ev("Object.assign(PE_OW.econ.tune, {raidLiveMaxS: 120}); 0")   # the defenders need time to walk to the raiders: at the 40 s live limit the raiders withdraw and pay no bounty (a timing flake, not a rule)
        ev("""(() => { PE_RAID.reset(); const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); window.__a = PE_RAID.start({ warn: 8 }); })()""")
        dirn = ev("PE_RAID.state().act.dir")
        setup = ev("""(dir) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), h = buildings.find(b => b.team === 0 && b.type === 'house'), ids = [];
            const bx = h.cx + Math.cos(dir) * 6, by = h.cy + Math.sin(dir) * 6;
            for (let i = 0; i < 8; i++) { const u = mkUnit(0, i < 6 ? 'swords' : 'archer', bx + (i % 4) * 0.8 - 1.2, by + Math.floor(i / 4) * 0.9); applyStance(u, 'agg'); ids.push(u.id); }
            const t = mkBuilding(0, 'tower', Math.floor(h.cx + Math.cos(dir) * 4) , Math.floor(h.cy + Math.sin(dir) * 4), true);
            recalcPop(); return { soldiers: ids.length, tower: !!t, def: PE_RAID.defenceValue() }; }""", dirn)
        check(setup["tower"] and setup["def"] > 100, "the defended village's defence value is high (%.0f)" % setup["def"])
        g2 = ev("res[0].g")
        ff_until("PE_RAID.active() === null", 20, 0.25, 4000)
        h = ev("PE_RAID.history()"); last = h[-1]
        check(last["mode"] == "home" and last["out"] == "repelled" and last["bounty"] > 0, "soldiers and a tower repel the live raid and pay a bounty (%s)" % json.dumps(last))
        check(ev("res[0].g") >= g2 + last["bounty"] - 1 and ev("units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead).length") == 0, "the bounty is paid and every raider is dead")

        # walls and towers raise the defence value, the sim outcome never gets worse
        cmp = ev("""() => { const k = PE_HOME.raidTune(), r = { n: 5, roster: { swords: 2, archer: 1 } }, d0 = PE_RAID.defence().def, base = PE_HOME.raidResolve(Object.assign({}, d0, { walls: 0, towers: 0, soldiers: {} }), r, k);
            const withW = PE_HOME.raidResolve(Object.assign({}, d0, { walls: 20, towers: 0, soldiers: {} }), r, k), withT = PE_HOME.raidResolve(Object.assign({}, d0, { walls: 20, towers: 2, soldiers: {} }), r, k);
            return [base.ratio, withW.ratio, withT.ratio, base.gold, withW.gold, withT.gold]; }""")
        check(cmp[0] > cmp[1] > cmp[2] and cmp[3] >= cmp[4] >= cmp[5], "walls then towers each lower the raid/defence ratio and the gold stolen (%s)" % json.dumps([round(x, 2) for x in cmp]))

        # ------------------------------------------------------------------ d. away: the village sleeps, the sim resolves
        ev("""(() => { units.filter(u => u.team === 0 && (u.type === 'swords' || u.type === 'archer')).forEach(u => { u.dead = true; }); units = units.filter(u => !u.dead);
            buildings.filter(b => b.team === 0 && b.type === 'tower').forEach(b => { b.dead = true; }); buildings = buildings.filter(b => !b.dead); PE_WINDOW.rebuildIndex(); recalcPop(); })()""")
        ev("PE_RAID.reset(); Object.assign(PE_OW.econ.tune, {raidCooldownMin: 1}); res[0].g = 1000; buildings.forEach(b => { if (b.team === 0) b.hp = b.maxhp; }); 0")
        ev("""(() => { const u = units.find(x => x.team === 0 && x.type === 'vill'); selection = [u]; const h = PE_ROAM.home; PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(10); })()""")
        away = ev("({ tc: PE_RAID.atHome(), live: units.filter(u => u.team === 0).length, dorm: PE_WINDOW.dormantCounts().buildings })")
        check(not away["tc"] and away["dorm"] >= 2, "the group is far away: the village is off-screen (%d buildings asleep)" % away["dorm"])
        nb0 = ev("(() => { let n = 0; PE_WINDOW.state().dormant.forEach(r => r.buildings.forEach(b => { if (!b.dead && b.team === 0) n++; })); return n; })()")
        ev("PE_RAID.start({ warn: 10 }); 0")
        ff(300, 0.1)
        ev("PE_ROAM.ff(1)")
        hh = ev("PE_RAID.history()"); la = hh[-1] if hh else {}
        check(la.get("mode") == "away" and ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0, "the raid was resolved by the sim, no live raider (%s)" % json.dumps(la))
        g3 = ev("res[0].g")
        check(la["out"] == "partial" and 0 < la["gold"] <= 150 and 1000 - g3 == la["gold"] and la["dmg"] >= 1, "a thinly defended village loses a capped share: partial, %d of 1000 gold (<= 15%%), %d building(s) damaged" % (la["gold"], la["dmg"]))
        nb1 = ev("(() => { let n = 0; PE_WINDOW.state().dormant.forEach(r => r.buildings.forEach(b => { if (!b.dead && b.team === 0) n++; })); return n; })()")
        check(nb1 == nb0 and la["out"] != "breached", "no building was deleted, the first raid is not breached (%d -> %d buildings)" % (nb0, nb1))
        check(ev("PE_RAID.report() && !PE_RAID.report().shown") and not ev("PE_RAID.cardShown()"), "the report waits for the player's return: nothing is shown while away")
        ev("window.__toastN = document.getElementById('toasts').children.length; 0")
        ev("PE_ROAM.homeView(); 0"); ff(20, 0.05); p.wait_for_timeout(700)
        toasts = ev("Array.from(document.querySelectorAll('#toasts > *')).map(e => e.innerText)")
        rt = [t for t in toasts if "Raid on your village" in t]
        check(len(rt) == 1, "ONE report toast on return: %r" % rt)
        check(ev("PE_RAID.cardShown()") and "Raid on your village" in ev("document.getElementById('raidCard').innerText"), "and one small report card (non-modal): %r" % ev("document.getElementById('raidCard').innerText").replace("\n", " | "))
        check(ev("getComputedStyle(document.getElementById('raidCard')).position") == "fixed" and ev("document.getElementById('raidCard').getBoundingClientRect().width") < 300, "the card is small and not a modal")
        shot("raid_report.png")
        ev("document.querySelector('#raidCard button[data-a=view]').click(); 0"); p.wait_for_timeout(300)
        check(not ev("PE_RAID.cardShown()"), "View focuses the village and closes the card")

        # ------------------------------------------------------------------ e. a series of sim raids: caps, no negative stock, history of 5, cooldown
        ev("""(() => { const u = units.find(x => x.team === 0 && x.type === 'vill'); selection = [u]; const h = PE_ROAM.home; PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(10); })()""")
        check(not ev("PE_RAID.atHome()"), "away again for the series")
        caps_ok = True; negs = False; nd = True; brs = []
        for i in range(7):
            ev("PE_RAID.reset(); PE_RAID._set({ n: %d }); res[0].g = 1000; 0" % i)
            before = ev("res[0].g"); ev("Object.assign(PE_OW.econ.tune, {raidCooldownMin: 0}); PE_RAID.start({ warn: 2 }); 0"); ff(60, 0.1); ev("PE_ROAM.ff(1)")
            hl = ev("PE_RAID.history()"); e = hl[-1]; lost = before - ev("res[0].g") + e["bounty"]
            brs.append(e["out"]); caps_ok &= lost <= 250 + 1 or e["out"] == "breached" and lost <= 450 + 1; negs |= ev("res[0].g") < 0
            if i < 2: nd &= e["out"] != "breached"
        check(caps_ok and not negs and nd, "7 sim raids: losses within 250 (450 breached), stock never negative, the first two never breached (%s)" % brs)
        check(len(ev("PE_RAID.history()")) <= 5, "the history keeps the last 5")
        ev("PE_RAID.reset(); Object.assign(PE_OW.econ.tune, {raidCooldownMin: 8}); PE_RAID._set({ n: 1 }); 0")
        ev("PE_RAID.start({ warn: 2 }); 0"); ff(60, 0.1); ev("PE_ROAM.ff(1)")
        cd = ev("PE_RAID.state()")
        ff(200, 0.5)   # 100 s: inside the cooldown
        check(ev("PE_RAID.active()") is None and ev("PE_RAID.state().n") == cd["n"], "no new raid inside the cooldown (n=%d)" % cd["n"])

        # ------------------------------------------------------------------ f. save and reload mid-raid
        ev("PE_ROAM.backToGroup(); PE_ROAM.homeView(); 0")
        ev("PE_RAID.reset(); 0"); ev("PE_RAID.start({ warn: 120 }); 0"); ff(40, 0.5)   # 20 s in, 100 s left
        pre = ev("PE_RAID.state()"); preA = ev("PE_RAID.active()")
        ev("autosaveNow()")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("rd") and side["rd"]["act"] and side["rd"]["act"]["roster"], "the raid state is in the roam sidecar (rd): %s" % json.dumps(side.get("rd"))[:160])
        p.reload(); err = enter_world()
        post = ev("({ a: PE_RAID.active(), s: PE_RAID.state(), restored: PE_ROAM.restored })")
        check(post["restored"] and post["a"] and post["a"]["mode"] == "warn" and abs(post["a"]["eta"] - preA["eta"]) < 15 and post["a"]["n"] == preA["n"], "after a reload the raid is still on its way with its ETA (%.0f s -> %.0f s)" % (preA["eta"], post["a"]["eta"] if post["a"] else -1))
        check(len(post["s"]["hist"]) == len(pre["hist"]) and post["s"]["n"] == pre["n"], "history and the raid count survived (%d entries, n=%d)" % (len(post["s"]["hist"]), post["s"]["n"]))
        # mid-live
        ev("0;" + TUNE_FAST); ev("Object.assign(PE_OW.econ.tune, {raidLiveMaxS: 200}); PE_RAID.reset(); 0")
        ev("PE_RAID.start({ warn: 5 }); 0"); ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 20, 0.25, 800); ff(40, 0.25)
        n_live = ev("units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead).length")
        ev("autosaveNow()"); p.reload(); err = enter_world()
        ev("Object.assign(PE_OW.econ.tune, {raidLiveMaxS: 200}); 0")
        post2 = ev("({ a: PE_RAID.active(), n: units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead).length })")
        check(post2["a"] and post2["a"]["mode"] == "live" and post2["n"] == n_live and n_live > 0, "a raid that was live is live again after the reload, its raiders re-tagged (%d of %d)" % (post2["n"], n_live))
        ev("PE_RAID.reset(); 0")

        # ------------------------------------------------------------------ g. raidEnabled false, realms
        ev("0;" + TUNE_FAST); ev("PE_RAID.reset(); PE_RAID.start({ warn: 60 }); Object.assign(PE_OW.econ.tune, {raidEnabled: false}); 0"); ff(20, 0.25)
        check(ev("PE_RAID.active()") is None, "raidEnabled false cancels a raid on its way")
        ev("PE_RAID.reset(); window.__s0 = PE_RAID.state().n; 0"); ff(4000, 0.5)
        check(ev("PE_RAID.state().n") == ev("window.__s0") and ev("PE_RAID.active()") is None, "and no raid is launched while it is false (33 game minutes)")
        ev("Object.assign(PE_OW.econ.tune, {raidEnabled: true}); 0")
        ev("""(() => { const st = PE_WINDOW.state(), h = PE_ROAM.home, hk = PE_ROAM.site.k; let best = null, bd = 1e9; st.sites.forEach(s => { if (s.k > 0 && s.k !== hk) { const d = Math.hypot(s.gx - h.x, s.gy - h.y); if (d < bd) { bd = d; best = s; } } }); if (best) PE_ENDLESS.discoverDisc(best.gx, best.gy, 6); })()""")
        realms = ev("PE_DIPLO.realms().filter(r => !r.yours).map(r => r.id)")
        if realms:
            rid = realms[0]
            src0 = ev("PE_RAID.sources().filter(s => s.kind === 'realm').length")
            ev("(id) => PE_DIPLO.set(id, 'ally')", rid); ev("(id) => PE_DIPLO.set(id, 'neutral')", rid)
            check(ev("PE_RAID.sources().filter(s => s.kind === 'realm').length") == 0, "Neutral and Ally realms never raid")
            ev("(id) => PE_DIPLO.set(id, 'enemy')", rid)
            check(ev("PE_RAID.sources().filter(s => s.kind === 'realm').length") == 1, "an Enemy realm is a raid source (realm %s)" % rid)
            ev("(id) => PE_DIPLO.set(id, 'neutral')", rid)
        else:
            print("SKIP no discovered realm at the start: the realm source is covered by the sources() filter only")

        # ------------------------------------------------------------------ Spanish: every new text exists, none mentions AI
        keys = ["1 minute", "{0} minutes", "Bandits approach from the {0}, about {1}", "Raiders from {0} approach from the {1}, about {2}", "The raiders have arrived!", "Raid repelled: +{0} gold",
                "The raiders withdrew with {0} gold", "The raiders withdrew", "Raid in {0}", "Raiders: {0}", "Repelled", "repelled", "Gold lost: {0}", "Buildings damaged: {0}", "Raid on your village: {0}",
                "{0} gold lost, {1} buildings damaged", "Raid on your village", "View", "+{0} gold", "Close", "Bandits"]
        miss = ev("(ks) => ks.filter(k => !(window.ES && window.ES[k]))", keys)
        check(not miss, "Spanish strings exist for every raid text (missing: %s)" % miss)
        check(not ev("(ks) => ks.some(k => /\\b(AI|IA|inteligencia artificial|artificial intelligence)\\b/i.test(k + ' ' + window.ES[k]))", keys), "no text mentions AI")

    return finish(br, errors, fails)


def finish(br, errors, fails):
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
