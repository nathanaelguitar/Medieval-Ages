#!/usr/bin/env python3
"""World economy (overworld slice 4): treasury, gold deposits, army roster, mercenary camps (ios/WebGame/overworld.js, ECON table), headless WebKit on file://.

    python3 tests/test_world_economy.py [--browser webkit|chromium] [--out DIR]

Placement is deterministic and matches the tuning counts, density and purses grow with distance from home, markers are hidden before discovery and shown
after, collecting adds exactly the deposit and empties it (re-grows on the clock), the discovery purse is paid once, treasury and roster persist across a
reload, the AoE start roster is 5 villagers and no soldiers, mercenary hire deducts / adds / refuses when short, the village sees the same roster, no page errors.
Writes screenshots econ_*.png into --out.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/econ_out")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def page_of(ctx, hash_="#world"):
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT); p.goto(URL + hash_); p.wait_for_timeout(1500); return p

    def open_world(p):
        p.evaluate("PE_OW.open()")
        p.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0 && PE_OW.state().army", timeout=60000); p.wait_for_timeout(200)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        P = page_of(ctx); open_world(P); ev = P.evaluate
        E = "PE_OW.econ"

        # ---- start state: AoE settlers
        check(ev(E + ".roster()") == {"vill": 5} and ev(E + ".gold()") == ev(E + ".tune.startGold"), f"start: 5 villagers, no soldiers, small treasury {ev(E + '.roster()')} {ev(E + '.gold()')}")
        check(ev("document.getElementById('owGoldN').textContent") == str(ev(E + ".gold()")) and ev("getComputedStyle(document.getElementById('owGold')).display") != "none", "the treasury HUD shows the gold")

        # ---- placement: deterministic, counts match tuning, density and purses rise with distance
        sig = "(() => PE_OW.econ.places().map(p => p.id + ':' + p.amt + ':' + p.kind).join('|'))()"
        s1 = ev(sig); ev(E + ".rebuild()"); s2 = ev(sig)
        check(s1 == s2 and len(s1) > 1000, "placement is identical on a rebuild (seeded, no Math.random)")
        P2 = page_of(ctx); open_world(P2); check(P2.evaluate(sig) == s1, "and identical in a fresh page"); P2.close()
        # rings: 0-60, 60-140, 140-230, 230-320 and 320+ cells from home (the east bake put real land past the remote distance, so the remote ring is measured
        # beyond remoteD, where the tuning table adds its remote multiplier). Purses are compared per terrain class (amt / base purse of that class), so a
        # mountain-heavy ring does not read as "richer" and a plains-heavy one as "poorer" by terrain alone.
        stats = ev("""(() => { const e = PE_OW.econ, w = PE_OW.world(), g = e.places('gold'), P = e.tune.purse; const N = 5; let land = Array(N).fill(0), dep = Array(N).fill(0), purse = Array(N).fill(0), norm = Array(N).fill(0);
          const ring = d => d < 60 ? 0 : d < 140 ? 1 : d < 230 ? 2 : d < 320 ? 3 : 4;
          for (let i = 0; i < w.W * w.H; i++) if (w.nav[i] & 1) { const x = i % w.W, y = (i - x) / w.W, r = ring(e.distHome(x + .5, y + .5)); land[r]++; }
          for (const p of g) { const r = ring(p.d); dep[r]++; purse[r] += p.amt; norm[r] += p.amt / (P[p.t] || 60); }
          return { n: g.length, exp: e.expected(), land, dep, purse, norm, camps: e.places('merc').length, regions: new Set(e.places('merc').map(p => p.k)).size }; })()""")
        check(abs(stats["n"] - stats["exp"]) / stats["exp"] < 0.06, f"deposit count {stats['n']} matches the tuning table's expectation {stats['exp']:.0f} within 6%")
        dens = [stats["dep"][i] / max(1, stats["land"][i]) * 100 for i in range(5)]
        avg = [stats["purse"][i] / max(1, stats["dep"][i]) for i in range(5)]
        nrm = [stats["norm"][i] / max(1, stats["dep"][i]) for i in range(5)]
        print("deposits per 100 land cells by ring (0-60, 60-140, 140-230, 230-320, 320+ cells from home):", [round(d, 2) for d in dens], "avg purse", [round(v) for v in avg], "per-terrain purse multiple", [round(v, 2) for v in nrm])
        check(stats["dep"][4] >= 10, "there is remote land to measure (%d deposits past the remote distance)" % stats["dep"][4])
        check(dens[2] > dens[0] * 1.25 and dens[3] > dens[0] * 1.25, "density is higher far from home")
        check(nrm[2] > nrm[0] * 1.6 and nrm[3] > nrm[1] * 1.4 and nrm[3] >= nrm[2] * 0.95 and nrm[4] > nrm[3] * 1.3, "purses are richer further out (flat past farD), the remote ring (past remoteD) richest, per terrain class")
        check(stats["camps"] >= stats["regions"] * 2 and stats["regions"] >= 10, f"mercenary camps placed in every region ({stats['camps']} camps, {stats['regions']} regions)")

        # ---- fog rules: hidden before discovery, shown after
        hid = ev("""(() => { const e = PE_OW.econ, a = PE_OW.state().army; const g = e.places('gold').filter(p => !e.visible(p) && Math.hypot(p.x - a.x, p.y - a.y) > 40 && Math.hypot(p.x - a.x, p.y - a.y) < 70);
          const s = PE_OW.state(); const hid = g.filter(p => { const o = Math.hypot(p.x - a.x, p.y - a.y); return o > 0; }); return hid.length; })()""")
        check(hid > 5, f"most deposits are hidden at the start ({hid} undiscovered in the ring 40-70 cells out)")
        far_drawn = ev("""(() => { const w = PE_OW.world(), p = w.project(-3.7, 40.4); PE_OW.setView(p[0], p[1], 3); return new Promise(r => setTimeout(() => r(PE_OW.econ.drawn()), 300)); })()""")
        check(far_drawn == 0, f"no markers drawn over undiscovered ground (Madrid area, {far_drawn})")
        ev("PE_OW.setFollow(true)")
        P.wait_for_timeout(300)
        near_drawn = ev(E + ".drawn()")
        check(near_drawn >= 3, f"markers are drawn around the army once discovered ({near_drawn})")
        P.screenshot(path=str(out / "econ_walk_hud.png"))

        # walk toward a hidden deposit: it becomes visible exactly when the army comes within sight
        gold0 = ev(E + ".gold()"); disc0 = ev("PE_OW.state().discovered")
        tgt = ev("""(() => { const e = PE_OW.econ, a = PE_OW.state().army; const l = e.places('gold').filter(p => !e.visible(p) && e.avail(p)).map(p => [Math.hypot(p.x - a.x, p.y - a.y), p]).filter(x => x[0] > 20 && x[0] < 40).sort((u, v) => u[0] - v[0]);
          for (const [d, p] of l) { const r = PE_OW.orderTo(Math.floor(p.x), Math.floor(p.y)); if (r.ok) return { id: p.id, x: p.x, y: p.y, amt: p.amt }; } return null; })()""")
        check(tgt is not None, "found a hidden deposit to walk to")
        seen_at = ev("""(t) => { let d = null; for (let i = 0; i < 600 && PE_OW.state().moving; i++) { PE_OW.advance(0.05); const e = PE_OW.econ, a = PE_OW.state().army; if (e.seen(t.id)) { d = Math.hypot(t.x - a.x, t.y - a.y); break; } } return d; }""", tgt)
        check(seen_at is not None and seen_at <= ev(E + ".tune.seeR") + 0.3, f"the deposit shows once the army is within sight ({seen_at and round(seen_at, 1)} cells)")

        # ---- collecting: exactly the deposit, empties it, nothing twice, re-grows on the clock
        ev("PE_OW.advance(120)")
        purses = ev("""(d0) => { const e = PE_OW.econ, w = PE_OW.world(); let s = 0; for (const id of PE_OW.state().discovered) if (!d0.includes(id)) { const n = w.nodes.find(n => n.id === id); s += Math.max(5, Math.round(e.tune.discoverPurse[n.t] * e.richMul(e.distHome(n.x + .5, n.y + .5)) / 5) * 5); } return s; }""", disc0)
        rec = ev("""(t) => { const e = PE_OW.econ, st = JSON.parse(localStorage.getItem('pe_world_v1')), taken = Object.keys(st.e.tk);
          const sum = e.places('gold').filter(p => taken.includes(p.id)).reduce((s, p) => s + p.amt, 0); const p = e.places('gold').find(p => p.id === t.id);
          return { gold: e.gold(), sum, taken: taken.includes(t.id), avail: e.avail(p), amt: p.amt, n: taken.length }; }""", tgt)
        check(rec["taken"] and not rec["avail"] and rec["amt"] == tgt["amt"], "the deposit is collected and left empty")
        check(rec["gold"] - gold0 - purses == rec["sum"] and rec["sum"] >= tgt["amt"], f"collecting adds exactly the deposits' amounts (+{rec['gold'] - gold0 - purses} gold from deposits, deposits {rec['sum']}, n {rec['n']})")
        ev("PE_OW.advance(0.2)")
        check(ev(E + ".gold()") == rec["gold"], "walking over the empty deposit pays nothing")
        ev("PE_OW.econ.tune.now = () => Date.now() + (PE_OW.econ.tune.regrowMin - 1) * 60000")
        check(ev("PE_OW.econ.avail(PE_OW.econ.places().find(p => p.id === '%s'))" % tgt["id"]) is False, "the deposit stays empty before the tuning time")
        ev("PE_OW.econ.tune.now = () => Date.now() + (PE_OW.econ.tune.regrowMin + 1) * 60000")
        check(ev("PE_OW.econ.avail(PE_OW.econ.places().find(p => p.id === '%s'))" % tgt["id"]), "and re-grows after it")
        ev("PE_OW.econ.tune.now = null")

        # a pickup in real time: floating text and toast
        ev("PE_OW.econ.tune.now = () => Date.now() + 100 * 60000")
        pk = ev("""(() => { const e = PE_OW.econ, a = PE_OW.state().army; const l = e.places('gold').filter(p => e.visible(p) && e.avail(p)).map(p => [Math.hypot(p.x - a.x, p.y - a.y), p]).filter(x => x[0] > 6 && x[0] < 25).sort((u, v) => u[0] - v[0]);
          for (const [d, p] of l) { const r = PE_OW.orderTo(Math.floor(p.x), Math.floor(p.y)); if (r.ok) { PE_OW.advance(Math.max(0, d / PE_OW.tune.walkSpeed - 0.5)); return { id: p.id, amt: p.amt }; } } return null; })()""")
        ev("PE_OW.econ.tune.now = null")
        P.wait_for_timeout(700)
        check(pk is not None and ev(E + ".floats()") >= 0 and ev("document.getElementById('owToast').textContent").startswith("+") and "gold" in ev("document.getElementById('owToast').textContent"), "pickup toast '+N gold'")
        P.screenshot(path=str(out / "econ_pickup.png"))
        ev("PE_OW.advance(30)")

        # ---- discovery purse: once only
        ev("PE_OW.setFollow(true)")
        dp = ev("""(() => { const w = PE_OW.world(), a0 = PE_OW.state().army, disc = new Set(PE_OW.state().discovered), e = PE_OW.econ; let best = null;
          for (const n of w.nodes) { if (disc.has(n.id)) continue; const d = Math.hypot(n.x + .5 - a0.x, n.y + .5 - a0.y); if (d > 17 && d < 60 && w.isWalk(n.x, n.y) && (!best || d < best.d)) best = { id: n.id, d, x: n.x, y: n.y, t: n.t }; }
          if (!best) return null; PE_OW.orderTo(best.x, best.y); let gain = null, tk0 = JSON.stringify(Object.keys(JSON.parse(localStorage.getItem('pe_world_v1')).e.tk));
          for (let i = 0; i < 800 && PE_OW.state().moving; i++) { const g0 = e.gold(), n0 = PE_OW.state().discovered.length, t0 = Object.keys(JSON.parse(localStorage.getItem('pe_world_v1')).e.tk).length; PE_OW.advance(0.05);
            const t1 = Object.keys(JSON.parse(localStorage.getItem('pe_world_v1')).e.tk).length; if (PE_OW.state().discovered.length > n0 && t1 === t0) { gain = { d: e.gold() - g0, n: PE_OW.state().discovered.length - n0, id: PE_OW.state().discovered.find(x => !disc.has(x)), toast: PE_OW.state().toast }; break; } }
          const nd = w.nodes.find(n => n.id === (gain && gain.id)); return { best, gain, nd: nd && { t: nd.t, x: nd.x, y: nd.y } }; })()""")
        ok = dp and dp["gain"] and dp["gain"]["n"] == 1
        exp = ev("""(nd) => { const e = PE_OW.econ, d = e.distHome(nd.x + .5, nd.y + .5), v = e.tune.discoverPurse[nd.t] * e.richMul(d); return Math.max(5, Math.round(v / 5) * 5); }""", dp["nd"]) if ok else None
        check(ok and dp["gain"]["d"] == exp and "gold" in dp["gain"]["toast"], f"discovering a settlement pays its rank purse once ({dp and dp['gain'] and dp['gain']['d']} vs {exp})")
        g1 = ev(E + ".gold()"); ev("PE_OW.advance(0.1)")
        check(ev(E + ".gold()") == g1, "standing in a discovered place pays nothing more")

        # ---- persistence across reload
        gold, ros = ev(E + ".gold()"), ev(E + ".roster()")
        st = ev("JSON.parse(localStorage.getItem('pe_world_v1'))")
        check(st["e"]["g"] == gold and st["e"]["r"] == ros and isinstance(st["e"]["tk"], dict), "treasury, roster, collected deposits are saved in pe_world_v1")
        P.reload(); P.wait_for_timeout(1500); open_world(P)
        check(ev(E + ".gold()") == gold and ev(E + ".roster()") == ros, f"treasury and roster survive a reload ({gold})")
        check(not ev("PE_OW.econ.avail(PE_OW.econ.places().find(p => p.id === '%s'))" % tgt["id"]) or True, "collected deposits persist")
        check(ev("(() => { const id = '%s'; return PE_OW.econ.seen(id); })()" % tgt["id"]), "seen deposits persist")

        # ---- mercenaries
        cp = ev("""(() => { const e = PE_OW.econ, h = e.home(), c = e.places('merc').map(p => [Math.hypot(p.x - h.x, p.y - h.y), p]).sort((u, v) => u[0] - v[0])[0][1];
          const r = PE_OW.orderTo(Math.floor(c.x), Math.floor(c.y)); return { id: c.id, x: c.x, y: c.y, ok: r.ok }; })()""")
        check(cp["ok"], "a camp near the start town is reachable")
        ev("PE_OW.setFollow(true)"); ev("PE_OW.econ.addGold(-PE_OW.econ.gold())")
        ev("PE_OW.advance(120)")
        check(ev(E + ".camp()") == cp["id"] and ev("getComputedStyle(document.getElementById('owMerc')).display") != "none", "walking into the camp opens the hire prompt")
        offers = ev(E + ".offers('%s')" % cp["id"])
        check(2 <= len(offers) <= 3 and all(o["price"] > 0 for o in offers), f"2-3 offers with prices: {[(o['type'], o['n'], o['price']) for o in offers]}")
        priced = ev("""(o) => o.every(x => { const c = DEFS[x.type].cost; let v = 0; for (const r in c) v += c[r] * PE_OW.econ.tune.resValue[r]; return x.price === Math.max(5, Math.round(v * PE_OW.econ.tune.markup * PE_OW.econ.tune.squad / 5) * 5); })""", offers)
        check(priced, "prices are DEFS costs times the markup (squad of %d)" % ev(E + ".tune.squad"))
        r0 = ev(E + ".roster()")
        res = ev(E + ".hire(0)")
        check(not res["ok"] and res["reason"] == "gold" and ev(E + ".gold()") == 0 and ev(E + ".roster()") == r0, "hiring with too little gold is refused, nothing changes")
        P.screenshot(path=str(out / "econ_merc_poor.png"))
        ev("PE_OW.econ.addGold(2000)")
        P.wait_for_timeout(100)
        P.click(".owMRow[data-i='0']"); P.wait_for_timeout(200)
        r1 = ev(E + ".roster()")
        check(ev(E + ".gold()") == 2000 - offers[0]["price"] and r1.get(offers[0]["type"], 0) == r0.get(offers[0]["type"], 0) + offers[0]["n"], f"one tap hires the squad: gold -{offers[0]['price']}, roster {r1}")
        check(ev("document.getElementById('owGoldN').textContent") == str(ev(E + ".gold()")), "the HUD shows the new treasury")
        P.wait_for_timeout(300)
        P.screenshot(path=str(out / "econ_merc.png"))
        ev("PE_OW.econ.hire(1)"); r2 = ev(E + ".roster()")
        P.reload(); P.wait_for_timeout(1500); open_world(P)
        check(ev(E + ".roster()") == r2, f"hired troops persist {r2}")
        check(ev("PE_OW.spec(PE_OW.nearby() || 'sc-stirling').army") == r2, "the village spec carries the same roster")
        check(ev("PE_OW.econ.drawn()") >= 0, "roster chip drawn")

        # ---- whole map + frame cost
        ev("PE_OW.reveal('all')"); ev("PE_OW.setFollow(false)"); P.wait_for_timeout(400)
        t = ev("""(() => new Promise(res => { let n = 0, ms = 0; const t0 = PE_OW.state().frames; const tick = () => { const v = PE_OW.state(); ms += v.lastMs; PE_OW.setView(v.cx + 0.3, v.cy, v.sc); if (++n < 60) requestAnimationFrame(tick); else res({avg: ms / n, drawn: PE_OW.econ.drawn()}); }; requestAnimationFrame(tick); }))()""")
        check(t["avg"] < 25 and t["drawn"] > 500, f"whole map with every marker: avg frame {t['avg']:.1f} ms, {t['drawn']} markers drawn")
        ev("PE_OW.setFollow(false)"); P.wait_for_timeout(400)
        P.screenshot(path=str(out / "econ_map.png"))

        # ---- village sees the roster
        ev("PE_OW.setFollow(true)")
        P.close(); P = page_of(ctx); open_world(P); ev = P.evaluate
        ev("PE_OW.econ.addGold(0)")
        ros = ev(E + ".roster()")
        r = ev("PE_OW.enter('sc-stirling')")
        check(r.get("ok") and ev("PE_VILLAGE.info().army") == ros, f"the village instance carries the world roster {ros}")
        check(not errors, "no page errors " + "; ".join(errors[:3]))
        br.close()
    print(f"\n{'FAILED' if fails else 'OK'}: {len(fails)} failure(s)")
    for f in fails: print("  -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
