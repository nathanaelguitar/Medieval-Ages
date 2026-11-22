#!/usr/bin/env python3
"""MAP MONASTERIES = HEALING STATIONS + MERCENARY MONKS (owner 2026-11-22; ios/WebGame/monk.js, roamenc.js, encounters.js, roam.js; docs/MONASTERY_RELICS.md
"Open world: healing stations and mercenary monks"). Headless WebKit against file://.

    python3 tests/test_monastery_stations.py [--browser webkit|chromium] [--out DIR]

a. Players cannot build a Monastery: from the Castle Age the villager's build bar has no Monastery (K.playerMonastery false), no hotkey T; flipping the key brings it back.
b. The roam world has map monasteries: many, deterministic (a fresh page lists the same ones), none within 15 km of the home, the abbey sites are named after their abbey
   (Canterbury ...), they stand on land and are labelled 'Monastery' (the real med_monastery sprite), neutral, scenery (not attackable, not selectable as a target).
c. A wounded unit of yours next to one heals about 4 hp/s (villagers too), a unit 5 tiles from its centre does not, an enemy next to one does not; sparkles show, no beam;
   the Targets list shows 'Healing station' with no loot.
d. A mercenary camp offers 2 Monks for 170 gold from the Castle Age (not in the Feudal Age; Italy -15%); hiring takes the gold, may exceed the population cap, the monks
   appear next to your units, and they tag along on a march (behind the others) and heal a wounded soldier on the way.
e. Spanish strings (Monasterio, Contratar 2 monjes, Puesto de curacion). No page errors.
Screenshots in --out: monastery_station_heal.png (a wounded unit healing at a map monastery), monastery_station_merc.png (the camp's panel with the monk offer),
monastery_station_march.png (monks with the army).
"""
import argparse, json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

PIN = "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});"
INIT = INIT + PIN
INIT_ES = INIT + "try{localStorage.setItem('pe_lang','es')}catch(_){};"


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

        def new_page(init):
            q = ctx.new_page()
            q.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            q.add_init_script(init)
            q.goto(URL + "#world"); q.wait_for_timeout(1200); q.click("#mmWorld")
            q.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            q.wait_for_timeout(1200)
            return q

        p = new_page(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        check(ev("PE_ROAM.err") is None, "the roam world started")
        ff = lambda n, dt=0.05: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def goto_place(pid, dy=5):
            return ev("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap();
                const S = PE_WINDOW.state(); return { gx: P.gx, gy: P.gy, ox: S.ox, oy: S.oy }; }""", [pid, dy])

        # ---------------------------------------------------------------- a. no Monastery for the player
        ev("AGE[0] = 3; 0")
        check(ev("PE_MONK.K.playerMonastery") is False, "K.playerMonastery is off by default")
        vid = ev("units.find(u => u.team === 0 && u.type === 'vill').id")
        BAR = """(id) => { selection = [units.find(u => u.id === id)]; refreshPanel(true); try { bPage = 'mil'; } catch (_) {} refreshPanel(true); const b = document.querySelector('#panel .abtn[data-a="monastery"]');
            return { has: !!b, acts: pActs.map(a => a.t), hk: pActs.map(a => a.hk).filter(Boolean), siege: !!document.querySelector('#panel .abtn[data-a="siege"]') }; }"""
        bar = ev(BAR, vid)
        check(not bar["has"] and "monastery" not in bar["acts"] and "T" not in bar["hk"] and "castle" in bar["acts"],
              "Castle Age villager bar: Castle yes, Monastery gone, no hotkey T (%s)" % bar["acts"])
        ev("PE_MONK.K.playerMonastery = true; 0"); bar = ev(BAR, vid)
        check(bar["has"] and "monastery" in bar["acts"], "flipping K.playerMonastery brings the Monastery back (one switch)")
        ev("PE_MONK.K.playerMonastery = false; 0")
        check(ev("buildings.filter(b => b.team === 0 && b.type === 'monastery').length") == 0 and ev("(typeof ai !== 'undefined') && true"), "no Monastery of ours stands")
        ev("AGE[0] = 2; 0")

        # ---------------------------------------------------------------- b. the map monasteries
        info = ev("""() => { const l = PE_RENC.list('monastery'), h = PE_ROAM.home, S = PE_WINDOW.state();
            const st = l.filter(q => q.data.station); const abbeys = st.filter(q => q.data.abbey).map(q => q.data.abbey);
            const minKm = Math.min(...l.map(q => q.d * S.F)); return { n: l.length, stations: st.length, abbeys: abbeys, minKm: minKm, F: S.F,
              sig: l.map(q => q.id + ':' + q.cx + ',' + q.cy).join('|') }; }""")
        check(info["n"] >= 300 and info["stations"] >= 100, "the world has many map monasteries (%d, %d of them the new stations)" % (info["n"], info["stations"]))
        check(info["minKm"] >= 15, "none within 15 km of the home (nearest %.1f km)" % info["minKm"])
        check("Canterbury" in info["abbeys"] and len(info["abbeys"]) >= 5, "abbey sites carry their abbey: %s" % info["abbeys"])
        p2 = new_page(INIT)
        sig2 = p2.evaluate("PE_RENC.list('monastery').map(q => q.id + ':' + q.cx + ',' + q.cy).join('|')"); p2.close()
        check(sig2 == info["sig"], "the monasteries are the same in a fresh page (deterministic from the world seed, %d bytes)" % len(sig2))

        mon = ev("""() => { const l = PE_RENC.list('monastery').filter(q => q.data.station && !q.data.abbey).sort((a, b) => a.d - b.d); return { id: l[0].id, name: l[0].data.name, d: l[0].d }; }""")
        ab = ev("""() => { const l = PE_RENC.list('monastery').filter(q => q.data.abbey && PE_RENC.place(q.id)); return { n: l.length, id: l[0] && l[0].id, abbey: l[0] && l[0].data.abbey }; }""")
        pos = goto_place(mon["id"], 6)
        bi = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use), S = PE_WINDOW.state(), P = PE_RENC.place(id);
            return { type: b.type, size: b.size, scen: !!b.scenery, team: b.team, use: !!b.use, title: PE_RENC.title(b), spr: buildingSprite(b), img: !!spr(buildingSprite(b)), cx: b.cx, cy: b.cy,
              land: st_land(S, P.gx, P.gy), acts: PE_RENC.acts(b).map(a => a.l) }; function st_land(S, x, y) { let ok = true; for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) if (S.T[(y + j) * S.G + x + i] >= 2) ok = false; return ok; } }""", mon["id"])
        check(bi["type"] == "monastery" and bi["size"] == 3 and bi["scen"] and bi["use"] and bi["spr"] == "med_monastery" and bi["img"], "a map monastery is the real 3x3 med_monastery sprite, scenery (%s)" % {k: bi[k] for k in ("type", "size", "scen", "spr")})
        check(bi["team"] != 0 and bi["land"], "neutral (team %s) and on a 3x3 patch of land" % bi["team"])
        check(bi["title"] == "Monastery", "labelled 'Monastery' (%s)" % bi["title"])
        check(ab["n"] >= 3, "at least 3 abbey sites find room for their 3x3 monastery (%d)" % ab["n"])
        if ab["id"]:
            goto_place(ab["id"], 6)
            at = ev("(id) => { const b = buildings.find(q => q.enc === id && q.use); return b && PE_RENC.title(b); }", ab["id"])
            check(at == "Monastery \u00b7 " + ab["abbey"], "an abbey site is labelled with its abbey (%s)" % at)
            pos = goto_place(mon["id"], 6)

        # ---------------------------------------------------------------- c. healing
        FIELD = """([id]) => { const b = buildings.find(q => q.enc === id && q.use); units.filter(u => u.team === 0).forEach(u => { u.x = b.cx + 14; u.y = b.cy + 14; u.lx = u.x; u.ly = u.y; });
            const mk = (team, t, dx, dy, hp) => { const u = mkUnit(team, t, b.cx + dx, b.cy + dy); u.hp = hp; u.order = { type: 'idle' }; u.stance = 'stand'; return u.id; };
            return { near: mk(0, 'swords', 0, 3.0, 20), far: mk(0, 'swords', 0, 5.0, 20), vill: mk(0, 'vill', 3, 0, 5), foe: mk(1, 'swords', 0, -3.0, 20), cx: b.cx, cy: b.cy }; }"""
        f = ev(FIELD, [mon["id"]])
        HP = lambda i: ev("(id) => units.find(u => u.id === id).hp", i)
        h0 = {k: HP(f[k]) for k in ("near", "far", "vill", "foe")}
        ff(200)
        h1 = {k: HP(f[k]) for k in ("near", "far", "vill", "foe")}
        rate = (h1["near"] - h0["near"]) / 10
        check(3.6 <= rate <= 4.4, "a wounded soldier 3 tiles from the monastery heals about 4 hp/s (%.2f hp/s over 10 s)" % rate)
        check(h1["vill"] > h0["vill"], "a villager is healed too (%.1f -> %.1f)" % (h0["vill"], h1["vill"]))
        check(h1["far"] == h0["far"], "a soldier 5 tiles from its centre does not heal (%.1f)" % h1["far"])
        check(h1["foe"] == h0["foe"], "an enemy next to it does not heal (%.1f)" % h1["foe"])
        sp = ev("parts.filter(q => q.col === '#fff3c0' || q.col === '#f2d27a').length")
        check(sp > 0 and ev("PE_MONK.K.beam") is False, "healing sparkles rise from the healed unit (%d), no beam" % sp)
        ev("""([id]) => { const b = buildings.find(q => q.enc === id && q.use), w = w2s(b.cx, b.cy + 2); zoom = 1.25; camX = w[0]; camY = w[1] - 20; clampCam(); followMute = 6; document.getElementById('toasts').innerHTML = ''; }""", [mon["id"]])
        ff(4); p.wait_for_timeout(300); p.screenshot(path=str(out / "monastery_station_heal.png"))
        ff(500)
        check(HP(f["near"]) == ev("(id) => units.find(u => u.id === id).maxhp", f["near"]), "and he is healed to full, never above (%s)" % HP(f["near"]))
        check(HP(f["foe"]) <= 20.01, "the enemy is still hurt after 15 s")
        ev("(ids) => units.filter(u => ids.includes(u.id)).forEach(u => { u.dead = true; u.hp = 0; }); 0", [f["near"], f["far"], f["vill"], f["foe"]])
        # the Targets list and the minimap
        ev("PE_ROAM.teleport(%d, %d)" % (pos["gx"], pos["gy"] + 8)); ff(10)
        ev("([id]) => PE_RENC.markSeen(id); 0", [mon["id"]])
        tg = ev("""() => { PE_RENC.renderTargets && 0; const g = PE_ROAM.info().group; const s = PE_RENC.stations(g, 3); return { n: s.length, name: s[0] && s[0].name, loot: s[0] && s[0].loot, targets: PE_RENC.targets(g).some(t => /monast/i.test(t.name)) }; }""")
        check(tg["n"] >= 1 and tg["name"] == "Healing station" and tg.get("loot") is None and not tg["targets"], "the Targets list knows it as 'Healing station' (no loot, never a raid target): %s" % tg)

        # ---------------------------------------------------------------- d. mercenary monks
        merc = ev("""() => { const l = PE_RENC.list('merc').filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d); return { id: l[0].id }; }""")
        goto_place(merc["id"], 5)
        PANEL = """() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].map(b => ({ t: b.getAttribute('data-t'), cost: (b.querySelector('span') || {}).textContent || '' }))"""
        SEL = """(id) => { const b = buildings.find(q => q.enc === id && q.use); selection = [b]; refreshPanel(true); return !!b; }"""
        ev(SEL, merc["id"]); p.wait_for_timeout(150)
        pn = ev(PANEL)
        check(not any("Monk" in t["t"] for t in pn), "the camp offers no Monk in the Feudal Age: %s" % [t["t"] for t in pn])
        ev("AGE[0] = 3; 0"); ev(SEL, merc["id"]); ff(12); p.wait_for_timeout(250)
        pn = ev(PANEL); mk = [t for t in pn if "Monk" in t["t"]]
        check(len(mk) == 1 and mk[0]["t"].startswith("Hire 2 Monks") and "170" in mk[0]["cost"], "from the Castle Age the camp offers 2 Monks for 170 gold: %s" % [t["t"] for t in pn])
        ev("""() => { const b = buildings.find(q => q.enc === %s && q.use), w = w2s(b.cx, b.cy + 3); zoom = 1.0; camX = w[0]; camY = w[1] - 10; clampCam(); followMute = 6; document.getElementById('toasts').innerHTML = ''; }""" % json.dumps(merc["id"]))
        p.wait_for_timeout(300); p.screenshot(path=str(out / "monastery_station_merc.png"))
        it = ev("""() => { const o = PE_MONK.mercOffer(3)[0]; const old = TEAM_CIV[0]; TEAM_CIV[0] = 'ita'; const r = PE_ITALY.mercOffer(o).price; TEAM_CIV[0] = old; return r; }""")
        check(it == 145, "Italy's 15%% discount applies like for any camp offer (170 -> %s)" % it)
        ev("res[0].g = 100; 0"); g0 = ev("res[0].g")
        i = [k for k, t in enumerate(pn) if "Monk" in t["t"]][0]
        p.click('#panel .abtn[data-a="enc"] >> nth=%d' % i); p.wait_for_timeout(150)
        check(ev("res[0].g") == g0 and ev("units.filter(u => u.type === 'monk').length") == 0, "too poor: no monk is hired, no gold taken")
        ev("res[0].g = 1000; popCap[0] = popOf(0); 0"); g0 = ev("res[0].g"); pop0 = ev("popOf(0)"); cap = ev("popCap[0]")
        ev(SEL, merc["id"]); p.wait_for_timeout(100); p.click('#panel .abtn[data-a="enc"] >> nth=%d' % i); p.wait_for_timeout(200)
        h = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use), ms = units.filter(u => u.team === 0 && u.type === 'monk'); return { n: ms.length, g: res[0].g, pop: popOf(0), cap: popCap[0],
            near: ms.every(m => Math.hypot(m.x - b.cx, m.y - b.cy) < 14), hp: ms.map(m => m.hp), ids: ms.map(m => m.id) }; }""", merc["id"])
        check(h["n"] == 2 and h["g"] == g0 - 170, "hired 2 monks for 170 gold (%d -> %d)" % (g0, h["g"]))
        check(h["pop"] > h["cap"], "mercenary monks bypass the population cap (pop %d / %d)" % (h["pop"], h["cap"]))
        check(h["near"], "they appear next to your units")
        # tag along: send the whole group on a march, one soldier wounded
        ev("popCap[0] = 200; 0")
        sw = ev("() => { const b = buildings.find(q => q.enc === %s && q.use); const u = mkUnit(0, 'swords', b.cx + 1, b.cy + 5); u.hp = 30; u.order = { type: 'idle' }; return u.id; }" % json.dumps(merc["id"]))
        sw2 = ev("() => { const b = buildings.find(q => q.enc === %s && q.use); const u = mkUnit(0, 'swords', b.cx + 2, b.cy + 6); u.order = { type: 'idle' }; return u.id; }" % json.dumps(merc["id"]))
        ev("selection = units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill'); 0"); ff(4)
        MM = """([sw, mids, sw2]) => { const S = PE_WINDOW.state(); const ms = units.filter(u => mids.includes(u.id) && !u.dead), sd = units.filter(u => u.type === 'swords' && u.team === 0 && !u.dead);
            const c = a => a.length ? [a.reduce((s, u) => s + u.x, 0) / a.length + S.ox, a.reduce((s, u) => s + u.y, 0) / a.length + S.oy] : null;
            const w = units.find(u => u.id === sw); return { monks: ms.length, mc: c(ms), sc: c(sd), hp: w && w.hp, maxhp: w && w.maxhp, goal: PE_ROAM.goal, walkers: PE_ROAM.walkers && PE_ROAM.walkers.length }; }"""
        mm, moved = None, 0
        ev("if (window.PE_HOME) PE_HOME.away = null; 0")   # a marching party of the village left behind would take the order instead of the army here
        for dx, dy in ((60, 0), (0, 60), (-60, 0), (0, -60)):   # water or a cliff may stop one way: try the four directions until the army really walks
            ev("selection = units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill'); 0")
            st0 = ev("""() => { const g = PE_ROAM.info().group; return { gx: g.gx, gy: g.gy }; }""")
            ev("([gx, gy, dx, dy]) => { PE_ROAM.go(gx + dx, gy + dy); 0 }", [st0["gx"], st0["gy"], dx, dy])
            ff(240)
            mm = ev(MM, [sw, h["ids"], sw2])
            moved = mm["mc"] and math.hypot(mm["mc"][0] - st0["gx"], mm["mc"][1] - st0["gy"]) or 0
            if moved > 15: break
        print("  march state:", json.dumps(mm))
        check(mm["monks"] == 2 and moved > 15, "the hired monks walk with the army on a march (%.0f tiles)" % moved)
        check(mm["sc"] is not None and mm["mc"] is not None and abs(mm["mc"][0] - mm["sc"][0]) < 12, "and stay close to it (monks %.0f, soldiers %.0f)" % (mm["mc"][0], mm["sc"][0]))
        L = math.hypot(dx, dy); behind = ((mm["mc"][0] - mm["sc"][0]) * dx + (mm["mc"][1] - mm["sc"][1]) * dy) / L
        check(behind <= 1.0, "the monks trail at the back of the army (%.1f tiles behind the soldiers' centre)" % -behind)
        check(mm["hp"] is not None and mm["hp"] > 30, "a wounded soldier was healed on the way (30 -> %.1f)" % (mm["hp"] or 0))
        ev("""() => { const S = PE_WINDOW.state(); const ms = units.filter(u => u.type === 'monk' && u.team === 0)[0]; if (!ms) return; const w = w2s(ms.x, ms.y); zoom = 1.0; camX = w[0]; camY = w[1] - 10; clampCam(); followMute = 6; }""")
        p.wait_for_timeout(300); p.screenshot(path=str(out / "monastery_station_march.png"))

        # ---------------------------------------------------------------- e. Spanish
        q = new_page(INIT_ES); qe = lambda js, arg=None: q.evaluate(js, arg) if arg is not None else q.evaluate(js)
        qe("AGE[0] = 3; res[0].g = 1000; 0")
        m1 = qe("""() => { const l = PE_RENC.list('monastery').filter(x => x.data.station && !x.data.abbey).sort((a, b) => a.d - b.d); return l[0].id; }""")
        c1 = qe("""() => { const l = PE_RENC.list('merc').filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d); return l[0].id; }""")
        qe("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }""", [c1, 5])
        qe("(id) => { const b = buildings.find(q => q.enc === id && q.use); selection = [b]; refreshPanel(true); return 1 }", c1); q.wait_for_timeout(250)
        es = qe("() => [...document.querySelectorAll('#panel .abtn[data-a=\"enc\"]')].map(b => b.getAttribute('data-t'))")
        check(any(t.lower().startswith("contratar 2 monjes") for t in es), "Spanish: 'Contratar 2 monjes: 170g' (%s)" % es)
        qe("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }""", [m1, 6])
        tt = qe("(id) => { const b = buildings.find(q => q.enc === id && q.use); return PE_RENC.title(b); }", m1)
        check(tt == "Monasterio", "Spanish: the label is 'Monasterio' (%s)" % tt)
        st_name = qe("() => { const s = PE_RENC.stations({ gx: 0, gy: 0 }, 1); return tr('Healing station') + ' / ' + tr('No loot') + ' / ' + tr('Go there'); }")
        check(st_name == "Puesto de curación / Sin botín / Ir allí", "Spanish: Targets strings (%s)" % st_name)
        q.close()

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
