#!/usr/bin/env python3
"""RAID PRESSURE: regional raiders, camp strength by power, the difficulty geography, the siege alert and Sortie.

    python3 tests/test_raid_pressure.py [--browser webkit|chromium] [--out DIR]
    (--host is accepted as an alias of --browser: the suite runs on webkit)

a. PE_ENEMY geo rows: the first fortified town at 120 km (Easy), 80 (Medium), 50 (Hard); the other keys per level;
   PE_ENEMY.K.lag 0 (a camp fights at your age) and hamletLag 1; campMul floor 0.8, 1.75 at power 90, cap 2.2, +10% per age.
b. The first fortified town of a home inside geo.fortFirstKm at every level (pure PE_REALM.plan), the same plan twice,
   no fort 3 inside geo.fort3MinKm. Es-burgos on Hard is the one baked-map exception: no settlement inside 50 km, so the
   nearest one is promoted at 68 km (the frontier-outpost lever is not built; recorded in docs/FORTIFIED_TOWNS.md).
c. Atlantic homes meet Berserker-only Vikings (Scotland), Iberian homes Jinetes-only Saracens (Spain): the plan is
   {berserker} / {jn} at Feudal and Castle, no siege, bigger with more player power, and the warning names the raiders.
d. The siege alert: a bandit ram says "Bandits are sieging", a realm raid says "<Realm> is sieging"; one toast, one horn,
   one ping, lastNote, the card with Sortie; no re-fire inside 30 s, a re-fire after it; a far engine and a raid without
   an engine stay quiet.
e. The card's Sortie releases the garrison, they attack-move the ram and re-garrison after it dies; the Map's Targets row
   has its own Sortie button.
f. Every new player-facing string has a Spanish key, and neither the English nor the Spanish new copy has an em dash.
No page errors. Screenshots in --out: raid_pressure_alert.png, raid_pressure_targets.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidEnabled: false}); 0"
FOLD = "{13: 12, 20: 16}"

# every player-facing string this slice adds (siege.js, the themed raid warning in raid.js, the Targets row)
NEW_KEYS = [
    "Raiders", "your village", "your {0}", "1 ram", "{0} rams", "1 mangonel", "{0} mangonels", "1 springald", "{0} springalds",
    "1 bombard", "{0} bombards", "{0} is sieging {1}: {2}", "{0} are sieging {1}: {2}",
    "{0} approach from the {1}, about {2}",
    "{0} approach from the {1}, about {2}. Your army is {3} km from home: tap \u00bb to send it home.",
    "Siege alert", "Sortie", "No enemy siege near", "No soldiers are garrisoned nearby",
    "{0} man sorties from {1}", "{0} men sortie from {1}", "Vikings", "Saracens",
]


def mk_init(civ):
    init = INIT.replace("'pe_civ','sco'", "'pe_civ','%s'" % civ)
    if civ == "spa":
        init = init.replace("'pe_foe','eng'", "'pe_foe','por'")
    return init


def report(errors, fails):
    for e in errors:
        print("PAGEERROR " + e)
    print("%d FAILED" % len(fails))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", "--host", dest="browser", default="webkit")
    ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def new_page(civ):
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("%s: %s" % (civ, e)))
            p.add_init_script(mk_init(civ))
            p.goto(URL + "#world")
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = p.evaluate("PE_ROAM.err")
            p.wait_for_timeout(800)
            return ctx, p, err

        # ==================================================================== Scotland: a, b, c, d, e, f
        ctx, p, err = new_page("sco")
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            ctx.close(); br.close(); return report(errors, fails)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))
        ev(FAST)

        def ff(n, dt=0.05):
            return ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def ff_until(cond, steps=20, dt=0.25, limit=4000):
            done = 0
            while done < limit:
                if ev(cond):
                    return True
                ff(steps, dt); done += steps
            return bool(ev(cond))

        # ---------------------------------------------------------------- a. the tables
        g = ev("() => ({easy: PE_ENEMY.geo('easy'), medium: PE_ENEMY.geo('medium'), hard: PE_ENEMY.geo('hard'), K: PE_ENEMY.K})")
        want = {
            "easy":   {"fortFirstKm": 120, "hostileFirstKm": 70, "campFirstKm": 41, "tierFactor": 1.0, "capitalKm": 0, "fort3MinKm": 120, "density": 1.0},
            "medium": {"fortFirstKm": 80,  "hostileFirstKm": 45, "campFirstKm": 30, "tierFactor": 0.6, "capitalKm": 350, "fort3MinKm": 100, "density": 1.3},
            "hard":   {"fortFirstKm": 50,  "hostileFirstKm": 30, "campFirstKm": 25, "tierFactor": 0.4, "capitalKm": 250, "fort3MinKm": 60, "density": 1.7},
        }
        for lv, row in want.items():
            got = g[lv]
            ok = all(abs(got[k] - v) < 1e-6 for k, v in row.items())
            check(ok, "%s geography: first fort %d km, first hostile %d km, first camp %d km, tier x%.1f, capital %d, fort3 from %d, density x%.1f %s"
                  % (lv, row["fortFirstKm"], row["hostileFirstKm"], row["campFirstKm"], row["tierFactor"], row["capitalKm"], row["fort3MinKm"], row["density"], "OK" if ok else json.dumps(got)))
        check(g["easy"]["fortFirstKm"] > g["medium"]["fortFirstKm"] > g["hard"]["fortFirstKm"], "the first fortified town comes closer as the level rises (120 > 80 > 50)")
        check(g["K"]["lag"] == 0 and g["K"]["hamletLag"] == 1 and g["K"]["lagTier"] == 1,
              "K.lag 0 (a camp fights at your age), hamletLag 1 (a hamlet keeps one age back), lagTier 1 (%s)" % json.dumps({k: g["K"][k] for k in ("lag", "hamletLag", "lagTier")}))

        cm = ev("""() => { const out = []; for (let p = 0; p <= 2000; p += 50) out.push(PE_ENEMY.campMul(p, 2));
            return { p0: PE_ENEMY.campMul(0, 2), p90: PE_ENEMY.campMul(90, 2), cap: PE_ENEMY.campMul(5000, 2), castle: PE_ENEMY.campMul(0, 3), imperial: PE_ENEMY.campMul(0, 4),
                     mono: out.every((v, i) => !i || v >= out[i - 1]) }; }""")
        check(abs(cm["p0"] - 0.8) < 1e-9, "campMul floor: an empty village still meets a real camp (0.8 at power 0)")
        check(abs(cm["p90"] - 1.75) < 1e-9, "campMul 1.75 at player power 90 (0.75 + 90/90)")
        check(abs(cm["cap"] - 2.2) < 1e-9, "campMul caps at 2.2")
        check(cm["mono"], "campMul never shrinks as the player's power grows")
        check(abs(cm["castle"] - 0.88) < 1e-9 and abs(cm["imperial"] - 0.96) < 1e-9, "campMul adds 10%% per age above Feudal at the floor (Castle %.2f, Imperial %.2f)" % (cm["castle"], cm["imperial"]))
        ea = ev("() => ({camp: PE_ENEMY.effAge(1, 4), hamlet: PE_ENEMY.effAge(1, 4, 'hamlet'), town: PE_ENEMY.effAge(2, 4, 'town')})")
        check(ea["camp"] == 4 and ea["hamlet"] == 3 and ea["town"] == 4, "effAge: a tier-1 camp is the full age (4), a hamlet one behind (3), a town the full age (%s)" % json.dumps(ea))

        # ---------------------------------------------------------------- b. the geography of the plan
        plans = ev("""async () => { const w = await PE_ROAM.getWorld(), nodes = w.nodes, fold = k => (%s)[k] || k;
            const homes = ['sc-stirling', 'en-winchester', 'fr-tours', 'es-burgos'].map(id => nodes.find(n => n.id === id));
            const res = {};
            ['easy', 'medium', 'hard'].forEach(lv => {
              PE_ENEMY.setLevel(lv); const geo = PE_ENEMY.geo(lv); res[lv] = {geo: geo, homes: {}};
              homes.forEach(h => {
                const sig = plan => JSON.stringify(plan.map(t => [t.id, Math.round(t.km * 1e4) / 1e4, t.ft, t.gt, t.men]));
                const plan = PE_REALM.plan(nodes, {x: h.x, y: h.y}, fold(h.k), PE_REALM.tune());
                const first = plan.filter(t => t.ft >= 2)[0] || null, near = plan[0] || null;
                res[lv].homes[h.id] = { first: first ? {name: first.name, km: Math.round(first.km * 10) / 10, ft: first.ft, promoted: !!first.promoted} : null,
                  nearest: near ? {name: near.name, km: Math.round(near.km * 10) / 10} : null,
                  f3: plan.filter(t => t.ft >= 3).map(t => ({name: t.name, km: Math.round(t.km * 10) / 10})).slice(0, 4),
                  same: sig(plan) === sig(PE_REALM.plan(nodes, {x: h.x, y: h.y}, fold(h.k), PE_REALM.tune())) };
              });
            });
            PE_ENEMY.setLevel('medium'); return res; }""" % FOLD)
        for lv in ("easy", "medium", "hard"):
            geo = plans[lv]["geo"]
            for home, h in plans[lv]["homes"].items():
                f = h["first"]
                if f is None:
                    check(False, "[%s/%s] no fortified town at all" % (lv, home)); continue
                inside = f["km"] <= geo["fortFirstKm"] + 0.1
                if not inside and home == "es-burgos":
                    check(f["km"] <= h["nearest"]["km"] + 0.1,
                          "[%s/%s] no settlement inside %d km on the baked map: the nearest (%s, %.1f km) is promoted (%s, %.1f km)"
                          % (lv, home, geo["fortFirstKm"], h["nearest"]["name"], h["nearest"]["km"], f["name"], f["km"]))
                else:
                    check(inside, "[%s/%s] first fortified town %s at %.1f km (within %d km, fort %d%s)"
                          % (lv, home, f["name"], f["km"], geo["fortFirstKm"], f["ft"], ", promoted" if f["promoted"] else ""))
                check(f["ft"] >= 2, "[%s/%s] %s is really fortified (fort %d)" % (lv, home, f["name"], f["ft"]))
                bad = [t for t in h["f3"] if t["km"] < geo["fort3MinKm"] - 0.1]
                check(not bad, "[%s/%s] no fort 3 closer than %d km (%s)" % (lv, home, geo["fort3MinKm"], "none" if not h["f3"] else json.dumps(h["f3"])))
                check(h["same"], "[%s/%s] the same world gives the same plan twice" % (lv, home))

        # ---------------------------------------------------------------- c. themed raiders and camp strength
        th = ev("""() => { Object.assign(PE_OW.econ.tune, {raidEnabled: false}); PE_ROAM.ff(30, 0.25);
            const srcs = PE_RAID.sources().map(s => ({id: s.id, k: s.kind, name: s.name, theme: s.theme, tier: s.tier, d: Math.round(s.d)}));
            return {vk: PE_VIKING.themeOk(), sx: PE_SARACEN.themeOk(), srcs: srcs, vforce: PE_VIKING.force(1, 0), vforce25: PE_VIKING.force(10, 0.25),
                    frac: PE_VIKING.tune().archerFrac, por: PE_SARACEN.eligibleFor('por', 12), ita: PE_SARACEN.eligibleFor('ita', 5)}; }""")
        check(th["vk"] and not th["sx"], "a Scottish home is Atlantic (Viking theme, no Saracen theme)")
        camp = [s for s in th["srcs"] if s["k"] == "camp"]
        check(bool(camp) and all(s["theme"] == "vk" and s["name"] == "Vikings" for s in camp), "its camps are Viking camps named Vikings: %s" % json.dumps(camp[:3]))
        check(th["vforce"] == {"berserker": 5} and th["frac"] == 0, "Viking force 1 is 5 Berserkers, no archers: the archer minority is off by default (frac %s)" % th["frac"])
        check(th["vforce25"] == {"berserker": 18, "archer": 6},
              "the optional archer minority (vikingArcherFrac 0.25) is 6 archers in a band of 24, never more: %s" % json.dumps(th["vforce25"]))
        check(th["por"] and not th["ita"], "the Iberian rule covers Portugal and not Italy (Portugal %s, Italy %s)" % (th["por"], th["ita"]))
        tp = ev("""id => { PE_RAID.reset(); const a = PE_RAID.start({src: id, warn: 600}); const st = PE_RAID.state().act;
            return {ok: !!a, roster: st && st.roster, men: st && st.men, tier: st && st.tier, theme: st && st.src.theme, name: st && st.src.name, pw: Math.round(PE_RAID.defenceValue())}; }""", camp[0]["id"])
        check(tp["ok"] and set(tp["roster"]) == {"berserker"} and 3 <= tp["men"] <= 6 and tp["theme"] == "vk", "a Viking camp raid is Berserkers only, 3 to 6 men: %s" % json.dumps(tp))
        toast = ev("Array.from(document.querySelectorAll('#toasts > *')).map(e => e.innerText)")
        check(any("Vikings approach from the" in t for t in toast) and not any("Bandits approach" in t for t in toast),
              "the warning names the Vikings, not the bandits: %r" % (toast[-1] if toast else ""))
        high = ev("""id => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            for (let i = 0; i < 12; i++) { const u = mkUnit(0, 'knight', tc.cx + 3 + i * 0.4, tc.cy + 3); u.hp = u.maxhp = 9999; }
            PE_RAID.reset(); const a = PE_RAID.start({src: id, warn: 600}); const st = PE_RAID.state().act;
            return {roster: st && st.roster, men: st && st.men, pw: Math.round(PE_RAID.defenceValue())}; }""", camp[0]["id"])
        check(high["men"] > tp["men"] and set(high["roster"]) == {"berserker"},
              "a stronger village meets more Berserkers (%d at power %d -> %d at power %d), still no siege and no archers" % (tp["men"], tp["pw"], high["men"], high["pw"]))
        campstrength = ev("""() => { units.filter(u => u.team === 0 && u.type === 'knight').forEach(u => u.dead = true); PE_ROAM.ff(2, 0.1);
            PE_ENEMY.ctx = {camp: 1};
            const now = PE_ENEMY.roster({archer: 4, pike: 2}, 1, 'eng');
            const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            for (let i = 0; i < 16; i++) mkUnit(0, 'knight', tc.cx + 3 + i * 0.3, tc.cy + 3);
            const big = PE_ENEMY.roster({archer: 4, pike: 2}, 1, 'eng'); PE_ENEMY.ctx = null;
            return {now: now, big: big, m0: PE_ENEMY.campMul(PE_ENEMY.playerPower(), 2)}; }""")
        n0 = sum(campstrength["now"].values()); n1 = sum(campstrength["big"].values())
        check(n1 > n0, "PE_ENEMY.roster with ctx.camp scales the camp with player power (%d -> %d men): %s -> %s"
              % (n0, n1, json.dumps(campstrength["now"]), json.dumps(campstrength["big"])))
        ev("PE_RAID.reset(); units.filter(u => u.team === 0 && u.type === 'knight').forEach(u => u.dead = true); PE_ROAM.ff(2, 0.1); 0")

        # ---------------------------------------------------------------- d. the siege alert
        ev("""() => { window.__toasts = []; const o = window.toast; window.toast = function (m) { __toasts.push(String(m)); return o.apply(this, arguments); };
            window.__horn = 0; window.__horn0 = attackHorn; attackHorn = function () { __horn++; return __horn0.apply(this, arguments); };
            window.__pings = []; const p0 = window.ping; ping = function (x, y, c) { __pings.push([x, y, c]); return p0.apply(this, arguments); };
            lastNote = null; PE_SIEGE.reset(); return 1; }""")
        bandit = ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            const u = mkUnit(1, 'ram', tc.cx + 8, tc.cy); u.hp = u.maxhp = 5000; u.order = {type: 'idle'}; u.peace = true; u.stance = 'stand'; u.enc = 1; window.__ram = u;
            PE_SIEGE.tick();
            return {rows: PE_SIEGE.rows(), alerts: PE_SIEGE.alerts(), toasts: __toasts.slice(), horn: __horn, pings: __pings.length, note: lastNote,
                    card: PE_SIEGE.cardShown(), html: (document.getElementById('siegeCard') || {}).innerText || ''}; }""")
        check(len(bandit["rows"]) == 1 and "Bandits are sieging" in bandit["rows"][0]["text"] and "1 ram" in bandit["rows"][0]["text"],
              "a bandit ram at the walls is one row: %r" % (bandit["rows"][0]["text"] if bandit["rows"] else ""))
        check(len(bandit["toasts"]) == 1 and "Bandits are sieging" in bandit["toasts"][0], "the toast says it once: %r" % bandit["toasts"])
        check(bandit["horn"] == 1 and bandit["pings"] == 1 and bandit["note"], "the attack horn, a world ping and lastNote fired (horn %d, ping %d, note %s)"
              % (bandit["horn"], bandit["pings"], json.dumps(bandit["note"])))
        check(bandit["card"] and "Siege alert" in bandit["html"] and "Sortie" in bandit["html"], "the alert card is up with a one-tap Sortie: %r" % bandit["html"][:100])
        shot("raid_pressure_alert.png")
        rep = ev("""() => { PE_SIEGE.tick(); PE_SIEGE.tick(); const a = PE_SIEGE.alerts(); PE_ROAM.ff(310, 0.1); PE_SIEGE.tick();
            return {a: a, b: PE_SIEGE.alerts(), toasts: __toasts.length}; }""")
        check(rep["a"] == 1 and rep["b"] == 2, "one alert per site per 30 s: no re-fire on the next ticks (%d), a re-fire after 31 s (%d)" % (rep["a"], rep["b"]))
        quiet = ev("""() => { window.__ram.dead = true; PE_SIEGE.tick(); const a = PE_SIEGE.alerts(); const rows = PE_SIEGE.rows().length;
            const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            const far = mkUnit(1, 'ram', Math.min(MAP - 3, tc.cx + 30), tc.cy); far.hp = far.maxhp = 5000; far.order = {type: 'idle'}; far.peace = true; far.stance = 'stand';
            const sw = mkUnit(1, 'swords', tc.cx + 4, tc.cy + 4); sw.order = {type: 'idle'}; sw.peace = true; sw.stance = 'stand';
            PE_SIEGE.tick(); const b = PE_SIEGE.alerts();
            far.dead = true; sw.dead = true; return {a: a, rows: rows, b: b}; }""")
        check(quiet["rows"] == 0 and quiet["a"] == rep["b"] and quiet["b"] == rep["b"], "with the engine gone no row stays; a ram 26+ tiles away and a raid without an engine raise nothing (%s)" % json.dumps(quiet))
        realm = ev("""() => { Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); AGE[0] = 3; PE_ENEMY.sync();
            PE_DIPLO.reveal(1); PE_DIPLO.set(1, 'enemy'); PE_RAID.reset(); PE_ROAM.ff(20, 0.25);
            const src = PE_RAID.sources().filter(s => s.kind === 'realm')[0]; if (!src) return {none: true, srcs: PE_RAID.sources().map(s => s.id)};
            PE_SIEGE.reset(); window.__toasts = []; __horn = 0; __pings = []; lastNote = null;
            PE_RAID.start({src: src.id, warn: 600}); const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            const u = mkUnit(1, 'ram', tc.cx + 8, tc.cy); u.hp = u.maxhp = 5000; u.order = {type: 'idle'}; u.peace = true; u.stance = 'stand'; u.rdn = PE_RAID.state().act.n;
            PE_SIEGE.tick(); return {none: false, realm: src.name, rows: PE_SIEGE.rows(), toasts: __toasts.slice(), horn: __horn, pings: __pings.length, note: lastNote}; }""")
        if realm.get("none"):
            check(False, "no realm raid source was discovered after revealing realm 1 (%s)" % json.dumps(realm.get("srcs")))
        else:
            check(bool(realm["rows"]) and realm["realm"] in realm["rows"][0]["text"] and "is sieging" in realm["rows"][0]["text"],
                  "a realm ram names the realm: %r" % (realm["rows"][0]["text"] if realm["rows"] else ""))
            check(any(realm["realm"] + " is sieging" in t for t in realm["toasts"]) and realm["horn"] == 1 and realm["pings"] == 1 and realm["note"],
                  "the realm alert has its own toast, horn, ping and note: %r" % (realm["toasts"][:1],))
        ev("units.filter(u => u.team === 1).forEach(u => u.dead = true); PE_SIEGE.reset(); PE_RAID.reset(); 0")

        # ---------------------------------------------------------------- e. Sortie, card and Targets row
        ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            for (let i = 0; i < 4; i++) { const u = mkUnit(0, 'archer', tc.cx + 0.5, tc.cy + 0.5); enterGarrison(u, tc); }
            window.__tc = tc; PE_SIEGE.reset(); window.__toasts = [];
            const u = mkUnit(1, 'ram', tc.cx + 8, tc.cy); u.hp = u.maxhp = 80; u.order = {type: 'idle'}; u.peace = true; u.stance = 'stand'; u.enc = 1; window.__ram2 = u;
            PE_SIEGE.tick(); return {gar: tc.garrison.length, card: PE_SIEGE.cardShown()}; }""")
        check(ev("PE_SIEGE.cardShown()") and ev("!!document.querySelector('#siegeCard button[data-a=\"sortie\"]')"), "the card is up and its Sortie button is there")
        ev("document.querySelector('#siegeCard button[data-a=\"sortie\"]').click(); 0")
        s1 = ev("""() => { const tc = __tc, out = units.filter(u => u.team === 0 && u.type === 'archer' && !u.dead);
            return {gar: tc.garrison.length, out: out.filter(u => !u.garrisoned).length, amove: out.filter(u => u.order && u.order.type === 'amove').length,
                    tgt: out.filter(u => u.order && u.order.tgt === __ram2).length, toasts: __toasts.slice()}; }""")
        check(s1["gar"] == 0 and s1["out"] == 4 and s1["amove"] == 4 and s1["tgt"] == 4,
              "one tap on the card's Sortie sends all 4 men out on an attack-move at the ram (garrison %d, out %d, amove %d, target %d)" % (s1["gar"], s1["out"], s1["amove"], s1["tgt"]))
        check(any("men sortie from" in t or "man sorties from" in t for t in s1["toasts"]), "the sortie is announced: %s" % json.dumps(s1["toasts"]))
        dead = ff_until("!window.__ram2 || window.__ram2.dead", 20, 0.25, 1200)
        check(dead, "the archers kill the ram")
        back = ff_until("buildings.find(b => b.type === 'tc' && b.team === 0).garrison.filter(u => !u.dead).length >= 4", 40, 0.25, 4000)
        check(back, "they walk back into the Town Center when idle (garrison %d)" % ev("buildings.find(b => b.type === 'tc' && b.team === 0).garrison.length"))

        # the Map's Targets row has its own Sortie
        ev("""() => { const tc = __tc; PE_SIEGE.reset();
            const u = mkUnit(1, 'ram', tc.cx + 8, tc.cy); u.hp = u.maxhp = 5000; u.order = {type: 'idle'}; u.peace = true; u.stance = 'stand'; u.enc = 1; window.__ram3 = u;
            PE_SIEGE.tick(); return 1; }""")
        ev("PE_ROAM.openMap()")
        try:
            p.wait_for_function("document.querySelectorAll('#rtTargets .rtSiege button[data-sortie]').length > 0", timeout=20000)
        except Exception:
            pass
        row = ev("""() => { const r = document.querySelector('#rtTargets .rtSiege'); return r ? {text: r.innerText, btn: !!r.querySelector('button[data-sortie]')} : null; }""")
        check(row and row["btn"] and "sieging" in row["text"], "the Map lists the siege with its Sortie button: %r" % (row["text"] if row else ""))
        shot("raid_pressure_targets.png")
        ev("document.querySelector('#rtTargets .rtSiege button[data-sortie]').click(); 0")
        s2 = ev("""() => { const tc = __tc; return {gar: tc.garrison.length, out: units.filter(u => u.team === 0 && u.type === 'archer' && !u.dead && !u.garrisoned).length, map: PE_OW.isOpen()}; }""")
        check(s2["gar"] == 0 and s2["out"] == 4 and not s2["map"], "the row's Sortie releases the garrison too and closes the Map (%s)" % json.dumps(s2))
        ev("__ram3.dead = true; PE_SIEGE.reset(); units.filter(u => u.team === 1).forEach(u => u.dead = true); 0")

        # ---------------------------------------------------------------- f. Spanish keys, no em dash
        es = ev("keys => keys.map(k => [k, typeof ES[k], ES[k] === undefined ? null : ES[k]])", NEW_KEYS)
        missing = [k for k, t, v in es if t != "string" or not v]
        check(not missing, "all %d new player-facing strings have a Spanish key%s" % (len(NEW_KEYS), "" if not missing else ": " + json.dumps(missing)))
        em = [k for k, t, v in es if "\u2014" in k or (v and "\u2014" in v)]
        check(not em, "no em dash in the new English or Spanish copy%s" % ("" if not em else ": " + json.dumps(em)))
        text = ev("(PE_SIEGE.rows()[0] || {}).text || ''")
        check("\u2014" not in text, "the live alert text has no em dash: %r" % text)

        ctx.close()

        # ==================================================================== Spain: the Iberian theme
        ctx2, p2, err2 = new_page("spa")
        check(err2 is None, "Spain: the World card started the roam (%s)" % (err2 or "ok"))
        if not err2:
            ev2 = lambda js, arg=None: p2.evaluate(js, arg) if arg is not None else p2.evaluate(js)
            ev2(FAST)
            sp = ev2("""() => { PE_ROAM.ff(30, 0.25); const srcs = PE_RAID.sources().map(s => ({id: s.id, k: s.kind, name: s.name, theme: s.theme, d: Math.round(s.d)}));
                return {sx: PE_SARACEN.themeOk(), vk: PE_VIKING.themeOk(), srcs: srcs, f1: PE_SARACEN.force(1), f2: PE_SARACEN.force(2)}; }""")
            check(sp["sx"] and not sp["vk"], "a Spanish home is Iberian (Saracen theme, no Viking theme)")
            scamp = [s for s in sp["srcs"] if s["k"] == "camp"]
            check(bool(scamp) and all(s["theme"] == "sx" and s["name"] == "Saracens" for s in scamp), "its camps are Saracen camps named Saracens: %s" % json.dumps(scamp[:3]))
            check(sp["f1"] == {"jn": 4} and sp["f2"] == {"jn": 6}, "the Saracen pool is Jinetes only (tier 1: 4, tier 2: 6): %s" % json.dumps([sp["f1"], sp["f2"]]))
            ev2("AGE[0] = 3; PE_ENEMY.sync(); 0")
            t2 = ev2("""id => { PE_RAID.reset(); PE_ROAM.ff(2, 0.1); const a = PE_RAID.start({src: id, warn: 600}); const st = PE_RAID.state().act;
                return {ok: !!a, roster: st && st.roster, men: st && st.men, theme: st && st.src.theme, name: st && st.src.name, pw: Math.round(PE_RAID.defenceValue())}; }""", scamp[0]["id"])
            check(t2["ok"] and set(t2["roster"]) == {"jn"} and 3 <= t2["men"] <= 6 and t2["theme"] == "sx",
                  "a Saracen camp raid at the Castle Age is Jinetes only, never siege: %s" % json.dumps(t2))
            tt = ev2("Array.from(document.querySelectorAll('#toasts > *')).map(e => e.innerText)")
            check(any("Saracens approach from the" in t for t in tt) and not any("Bandits approach" in t for t in tt),
                  "the Iberian warning names the Saracens: %r" % (tt[-1] if tt else ""))
            big = ev2("""id => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
                for (let i = 0; i < 14; i++) { const u = mkUnit(0, 'knight', tc.cx + 4 + i * 0.3, tc.cy + 4); u.hp = u.maxhp = 9999; }
                PE_RAID.reset(); const a = PE_RAID.start({src: id, warn: 600}); const st = PE_RAID.state().act;
                return {roster: st && st.roster, men: st && st.men}; }""", scamp[0]["id"])
            check(big["men"] > t2["men"] and set(big["roster"]) == {"jn"}, "a stronger Spanish village meets more Jinetes (%d -> %d), still no archers and no siege" % (t2["men"], big["men"]))
            ctx2.close()

    return report(errors, fails)


if __name__ == "__main__":
    sys.exit(main())
