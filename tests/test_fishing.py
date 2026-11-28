#!/usr/bin/env python3
"""FISHING BOAT AND FISH SHOALS (queue item 34; ios/WebGame/ships.js, ios/WebGame/window.js), headless WebKit against file:// in the roam world (England, Portsmouth: a coastal home).

    python3 tests/test_fishing.py [--browser webkit|chromium] [--out DIR]

a. Shoals: the roam world generates fish shoals on sea/lake water near a shore, deterministic from the seed; a shoal tile is 250 food (PE_WINDOW.FISH.tile), it draws with the vector school
   (window.__shoalDrawn) in the same camera as the player, and it is visible on the minimap colour.
b. The Harbour trains a fishing boat: 75 wood, 20 s, Feudal Age, hp 90, no deck slots; the card offers it like the cog; the boat appears on a water tile beside the Harbour
   and never leaves water on its way to a shoal (every sampled position is a WATER tile). Save and reload keep the boat, its catch and its shoal order.
c. Tasking: tapping a shoal with the boat selected gives it the fish order; it works the shoal at PE_SHIPS.fishRate() (GATHER_RATE x 1.1 = 1.21 food/s), carries 20, sails home,
   lands the catch in the food store (the existing food pill goes up) and returns to the shoal. The 10 s work probe measures 12.1 food taken from the shoal and put in the hold.
d. Depletion: a shoal tile worked down to 0 is deplete()d like a felled tree (dead, not drawn), and the boat moves to the next tile of the shoal or lands its catch.
e. A fishing boat has no deck: a villager selected with it is not offered Board and tapping the boat does not try to board it.
f. Spanish strings (Barco pesquero, Pesca, Banco de peces), with pe_lang=es the game itself names the boat; no page errors.
Screenshots in --out: fishing_shoal.png, fishing_boat_working.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0"

JS_HELPERS = """(() => {
  window.__tl = (x, y) => tiles[Math.floor(y) * MAP + Math.floor(x)];
  window.__look = (x, y) => { const st = PE_WINDOW.state(); PE_ENDLESS.lookAt(x + st.ox, y + st.oy); };
  window.__step = (n, dt) => { for (let i = 0; i < n; i++) { time += dt; update(dt); if (!window.__noshift) PE_ROAM.tick(); } };
  window.__runFish = (u, steps, dt) => {   /* the end-to-end trip: every sampled position wet, every catch landed counted */
    const out = { wet: 0, dry: 0, phases: {}, deliveries: [], f0: res[0].f, f1: res[0].f, minCarry: 1e9, maxCarry: 0, dryAt: null };
    let lastC = u.carry, lastF = res[0].f;
    for (let i = 0; i < steps; i++) {
      time += dt; update(dt); if (!window.__noshift) PE_ROAM.tick();
      const t = __tl(u.x, u.y); if (t === 2) out.wet++; else { out.dry++; if (!out.dryAt) out.dryAt = [i, u.x, u.y, t]; }
      if (u.order && u.order.type === 'fish') out.phases[u.order.phase] = (out.phases[u.order.phase] || 0) + 1;
      if (u.carry < lastC - 8) out.deliveries.push({ at: +(i * dt).toFixed(2), carry: Math.round(lastC * 100) / 100, food: Math.round((res[0].f - lastF) * 100) / 100 });
      out.minCarry = Math.min(out.minCarry, u.carry); out.maxCarry = Math.max(out.maxCarry, u.carry);
      lastC = u.carry; lastF = res[0].f;
    }
    out.f1 = res[0].f; out.food = Math.round((out.f1 - out.f0) * 100) / 100;
    return out;
  };
  return true; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--zoom", type=float, default=0.8)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 640}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))

        def start(civ="eng", home="en-portsmouth"):
            p.goto(URL + "#world"); p.wait_for_timeout(1500)
            ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', '%s'); PE_ROAM.begin({ fresh: true, civ: '%s', start: '%s' })" % (civ, civ, home))
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            ev(CALM); ev(JS_HELPERS)
            ev("res[0].w = 9000; res[0].g = 9000; res[0].s = 9000; res[0].f = 0; zoom = %f; paused = true; 0" % a.zoom)
            return err

        # ================================================================== a. the shoals
        err = start()
        check(err is None and ev("PE_ROAM.civ") == "eng", "England starts at Portsmouth (%s)" % (err or "ok"))
        num = ev("({ d: DEFS.fish, dock: DEFS.dock, rate: PE_SHIPS.fishRate(), x: PE_SHIPS.FISH, w: PE_WINDOW.FISH })")
        d = num["d"]
        check(d["cost"] == {"w": 75} and d["t"] == 20 and d["minAge"] == 2 and d["hp"] == 90 and d["gcap"] == 0 and d["ship"],
              "fishing boat: 75 wood, 20 s, Feudal Age, hp 90, no deck slots, a ship (%s)" % json.dumps({k: d[k] for k in ("cost", "t", "minAge", "hp", "gcap")}))
        check(num["x"] == {"carry": 20, "rate": 1.21, "seek": 26, "tile": 250} and abs(num["rate"] - 1.21) < 1e-9 and num["w"]["tile"] == 250,
              "numbers live in PE_SHIPS.FISH (carry 20, rate 1.21, tile 250) and PE_WINDOW.FISH (tile 250); fishRate() = %.2f food/s (%s)" % (num["rate"], json.dumps(num["x"])))
        # a Harbour on the nearest coast pad, as tests/test_ships_dock.py finds it
        pads = ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), c = [tc.cx, tc.cy]; let best = null, bd = 1e9;
            for (let ty = 0; ty < MAP - 3; ty++) for (let tx = 0; tx < MAP - 3; tx++) { if (!canPlace(tx, ty, 3, 'dock')) continue; const d = Math.hypot(tx + 1.5 - c[0], ty + 1.5 - c[1]); if (d < bd) { bd = d; best = [tx, ty]; } }
            return best; })()""")
        check(pads is not None, "a shore-water pad for the Harbour exists near Portsmouth: %s" % pads)
        ev("(i) => { selection = units.filter(u => u.team === 0 && u.type === 'vill').slice(0, 3); placing = null; startPlace('dock'); placing.ghost = [i[0] + 1.5, i[1] + 1.5]; tryPlace(i[0] + 1.5, i[1] + 1.5); }", pads)
        for _ in range(40):
            if ev("buildings.some(b => b.type === 'dock' && b.done)"):
                break
            ev("PE_ROAM.ff(20, 0.25)")
        if not ev("buildings.some(b => b.type === 'dock' && b.done)"):
            ev("completeB(buildings.find(b => b.type === 'dock')); 0")
        ev("window.__dock = buildings.find(b => b.type === 'dock' && b.done); 0")
        check(ev("!!__dock"), "the Harbour is built on the coast")
        shoals = ev("""(() => { const fish = resources.filter(r => r.kind === 'fish' && !r.dead), near = PE_SHIPS.shoalNear(__dock.cx, __dock.cy, 90);
            if (!near) return { n: fish.length, near: null };
            const wet = fish.every(r => tiles[r.ty * MAP + r.tx] === 2);
            const shore = (() => { for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) { const x = near.tx + i, y = near.ty + j; if (x >= 0 && y >= 0 && x < MAP && y < MAP && tiles[y * MAP + x] < 2) return true; } return false; })();
            const cluster = fish.filter(r => Math.hypot(r.gx - near.gx, r.gy - near.gy) <= 4).length;
            return { n: fish.length, near: [near.gx, near.gy], amt: near.amt, wet, shore, cluster, resMap: resMap.has(near.ty * MAP + near.tx) }; })()""")
        check(shoals["near"] is not None and shoals["n"] >= 4 and shoals["wet"] and shoals["shore"] and 4 <= shoals["cluster"] <= 6 and not shoals["resMap"],
              "shoals exist on water near the shore, 4-6 tiles to a cluster, 250 food a tile, claiming no resMap slot (%s)" % json.dumps(shoals))
        ev("window.__shoal = PE_SHIPS.shoalNear(__dock.cx, __dock.cy, 90); __look(__shoal.gx, __shoal.gy); 0")
        p.wait_for_timeout(1200)
        dr = ev("({ drawn: window.__shoalDrawn | 0, mm: (() => { let n = 0; for (const r of resources) if (r.kind === 'fish' && !r.dead) n++; return n; })() })")
        check(dr["drawn"] > 0, "the shoal draws in the player's camera (%d school draws, %d shoal tiles in the window)" % (dr["drawn"], dr["mm"]))
        shot("fishing_shoal.png")

        # ================================================================== b. the boat is trained at the Harbour
        acts = ev("(() => { selection = [__dock]; refreshPanel(true); return pActs.map(a => a.t); })()")
        check("fish" in acts and "cog" in acts, "the Harbour's command card offers the fishing boat beside the cog (%s)" % acts)
        nofish = ev("""(() => { const a = resources.filter(r => r.kind === 'fish'); a.forEach(r => { r.dead = true; }); selection = [__dock]; refreshPanel(true); const t = pActs.map(x => x.t); a.forEach(r => { r.dead = false; }); refreshPanel(true); return t; })()""")
        check("fish" not in nofish and "cog" in nofish, "with no shoal anywhere (a skirmish map) the Harbour offers no fishing boat, only the other hulls (%s)" % nofish)
        w0 = ev("res[0].w")
        ev("tryQueue(__dock, 'fish'); 0")
        check(ev("res[0].w") == w0 - 75, "queueing the fishing boat costs 75 wood (%d -> %d)" % (w0, ev("res[0].w")))
        for _ in range(40):
            if ev("units.some(u => u.type === 'fish' && !u.dead)"):
                break
            ev("PE_ROAM.ff(10, 0.25)")
        boat = ev("""(() => { const u = units.find(q => q.type === 'fish' && !q.dead); if (!u) return null; const d = __dock;
            const outside = !(d.tx <= Math.floor(u.x) && Math.floor(u.x) < d.tx + d.size && d.ty <= Math.floor(u.y) && Math.floor(u.y) < d.ty + d.size);
            return { id: u.id, x: u.x, y: u.y, wet: __tl(u.x, u.y) === 2, outside, hp: u.hp, gcap: u.gcap, garrison: u.garrison.length }; })()""")
        check(boat is not None and boat["wet"] and boat["outside"] and boat["hp"] == 90 and boat["gcap"] == 0 and boat["garrison"] == 0,
              "the boat appears on a free water tile beside the Harbour, never on land or on the dock (%s)" % json.dumps(boat))
        ev("window.__boat = units.find(u => u.type === 'fish' && !u.dead); 0")

        # ================================================================== c. task it onto the shoal
        ev("selection = [__boat]; refreshPanel(true); __look(__shoal.gx, __shoal.gy); window.__noshift = true; 0")
        hit = ev("PE_SHIPS.tap(0, 0, __shoal.gx, __shoal.gy, 'cmd', __shoal)")
        ordr = ev("({ type: __boat.order.type, res: __boat.order.res === __shoal, phase: __boat.order.phase })")
        check(hit and ordr["type"] == "fish" and ordr["res"] and ordr["phase"] in ("go", "work"), "tapping a shoal with the boat selected gives it the fish order (%s)" % json.dumps(ordr))
        amt0 = ev("__shoal.amt")
        run = ev("__runFish(__boat, 4800, 0.05)")   # 240 simulated seconds
        check(run["dry"] == 0 and run["wet"] > 0, "the boat never leaves water on the way to the shoal and home (%d water samples, %d dry%s)" % (run["wet"], run["dry"], "" if not run["dryAt"] else " at %s" % (run["dryAt"],)))
        check(len(run["deliveries"]) >= 1 and run["food"] > 15, "it lands its catch at the Harbour and the food store rises (%.1f food, %d deliveries %s)" % (run["food"], len(run["deliveries"]), run["deliveries"]))
        check(run["maxCarry"] >= 19.5 and run["minCarry"] == 0, "a trip fills the hold to 20 and the unload empties it (carry %.2f -> %.2f)" % (run["maxCarry"], run["minCarry"]))
        check(ev("__shoal.amt") < amt0, "the shoal is being worked down (%.1f -> %.1f food)" % (amt0, ev("__shoal.amt")))
        p.wait_for_timeout(900)
        pill = ev("({ txt: $('plf').textContent, f: res[0].f })")
        check(str(int(pill["f"])) in pill["txt"], "the existing food pill shows the landed catch (%s, food %.1f)" % (json.dumps(pill["txt"]), pill["f"]))
        shot("fishing_boat_working.png")
        # the rate itself, in isolation: 10 s over a shoal at 1.21 food/s
        rate = ev("""(() => { const u = __boat; let r = resources.find(q => q.kind === 'fish' && !q.dead && q.amt > 50); if (!r) { __shoal.dead = false; __shoal.amt = 250; r = __shoal; }
            window.__rateShoal = r; u.x = r.gx; u.y = r.gy; u.path = null; u.carry = 0; u.order = { type: 'fish', res: r, phase: 'work' };
            const a0 = r.amt; for (let i = 0; i < 100; i++) { time += 0.1; update(0.1); }
            return { took: Math.round((a0 - r.amt) * 100) / 100, carry: Math.round(u.carry * 100) / 100, rate: PE_SHIPS.fishRate() }; })()""")
        check(abs(rate["took"] - 12.1) < 0.25 and abs(rate["carry"] - 12.1) < 0.25 and abs(rate["rate"] - 1.21) < 1e-9,
              "10 s over a shoal takes 12.1 food (1.21 food/s) into the hold (%s)" % json.dumps(rate))

        # ================================================================== d. the shoal depletes
        dep = ev("""(() => { let r = resources.filter(q => q.kind === 'fish' && !q.dead && q !== __rateShoal)[0]; if (!r) { __rateShoal.dead = false; __rateShoal.amt = 250; r = __rateShoal; }
            r.amt = 2; const u = __boat; u.x = r.gx; u.y = r.gy; u.path = null; u.carry = 0; window.__dep = r; PE_SHIPS.fish([u], r); u.order.phase = 'work';
            for (let i = 0; i < 80; i++) { time += 0.1; update(0.1); }
            return { amt: r.amt, dead: r.dead, phase: u.order.type === 'fish' ? u.order.phase : u.order.type }; })()""")
        check(dep["amt"] == 0 and dep["dead"] and dep["phase"] in ("ret", "go", "work", "idle"), "a worked-out shoal tile depletes (amt 0, dead, the boat heads home or to the next tile: %s)" % json.dumps(dep))
        gone = ev("(() => { render(); return __dep.dead && resMap.get(__dep.ty * MAP + __dep.tx) === undefined; })()")
        check(gone, "the depleted tile draws nothing and claims no tile (dead fish tiles are skipped)")
        # a villager is refused the shoal, and a villager tapping the boat does not try to board it
        ev("selection = units.filter(u => u.team === 0 && u.type === 'vill').slice(0, 1); window.__vill = selection[0]; 0")
        refused = ev("(() => { setGather(__vill, __shoal); return { order: __vill.order.type, task: __vill.lastTask && __vill.lastTask.res === __shoal }; })()")
        check(refused["order"] != "gather" and not refused["task"], "a villager cannot be set to work a shoal (%s)" % json.dumps(refused))
        board = ev("""(() => { const v = __vill, b = __boat; selection = [v]; refreshPanel(true); const acts = pActs.map(a => a.t);
            const tap = PE_SHIPS.tap(0, 0, b.x, b.y, 'cmd', b); return { tap, boarded: b.garrison.length, villOrder: v.order.type, acts }; })()""")
        check(not board["tap"] and board["boarded"] == 0 and "boardship" not in board["acts"], "a fishing boat has no deck: no Board button, and tapping it boards nobody (%s)" % json.dumps(board))

        # ================================================================== e. save and reload keep the boat and its shoal
        ev("(() => { const u = __boat, r = resources.find(q => q.kind === 'fish' && !q.dead && q.amt > 20); u.carry = 7; u.order = { type: 'fish', res: r, phase: 'go' }; window.__savedShoal = r; return 1; })()")
        sv = ev("""(() => { const s = PE_SAVE.serialize(); const r = PE_SAVE.hydrate(JSON.parse(JSON.stringify(s)), { paused: false, gate: false, audio: false }); paused = true;
            const u = units.find(q => q.type === 'fish' && !q.dead), r2 = u && u.order && u.order.res;
            return { ok: r.ok, reason: r.reason || PE_SAVE.lastReason || null, boat: !!u, carry: u ? Math.round(u.carry * 100) / 100 : null, order: u && u.order ? u.order.type : null,
              phase: u && u.order ? u.order.phase : null, shoal: r2 ? { kind: r2.kind, live: resources.indexOf(r2) >= 0, amt: Math.round(r2.amt) } : null,
              resMapFish: resMap.size && Array.from(resMap.values()).some(q => q.kind === 'fish') }; })()""")
        check(sv["ok"] and sv["boat"] and abs(sv["carry"] - 7) < 0.01 and sv["order"] == "fish" and sv["shoal"] and sv["shoal"]["kind"] == "fish" and sv["shoal"]["live"] and not sv["resMapFish"],
              "save and reload keep the boat, its 7 food and its shoal order (the shoal re-linked, still on water, claiming no resMap slot: %s)" % json.dumps(sv))

        # ================================================================== f. strings
        es = ev("({ boat: ES['Fishing boat'], fish: ES['Fishing'], shoal: ES['Fish shoal'], catchk: ES['Catch'], none: ES['No shoal in these waters'], out: ES['The shoal is fished out'], land: ES['A fishing boat lands its catch at a Harbor'], works: ES['A fishing boat works a shoal'] })")
        check(es["boat"] == "Barco pesquero" and es["fish"] == "Pesca" and es["shoal"] == "Banco de peces" and all(es[k] for k in es), "the Spanish table has the fishing strings (%s)" % json.dumps(es))
        p.goto(URL + "#world"); p.wait_for_timeout(800)
        ev("localStorage.setItem('pe_lang', 'es'); 0"); p.goto(URL + "#world"); p.wait_for_timeout(1500)
        names = ev("[DEFS.fish.name, DEFS.cog.name, RESNAME.fish]")
        check(names == ["Barco pesquero", "Coca", "Banco de peces"], "with pe_lang=es the game itself names the boat (Barco pesquero), the cog (Coca) and the shoal (Banco de peces)")
        ev("localStorage.removeItem('pe_lang'); 0")
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
